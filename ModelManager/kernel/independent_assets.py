"""Trace only selected appearances into a staged mod and reopen without donor roots."""
from pathlib import Path
from collections import defaultdict
import hashlib
import json
import re
import shutil

from hio4_source_graph import SourceGraph, game_resource_path, override, render
from hio4_portable import game_root


def folder(raw):
    p=Path(raw).resolve()
    return p.parent if p.name.lower()=='gfx' else p


def retained(project):
    opts=project.get('model_import') or {}
    host=opts.get('host_path') if opts.get('host_kind','vanilla')!='vanilla' else None
    return list(dict.fromkeys(folder(p) for p in (project.get('game_root') or game_root(),host) if p and Path(p).is_dir()))


def protect(state,root,*,replacing=False):
    paths=set(retained(state['project']))
    for row in state.get('sources',[]):
        if row.get('root_path'):paths.add(folder(row['root_path']))
    for m in state['models']:
        r=m.get('source_recipe') or {}
        for p in [r.get('source_path'),*r.get('dependency_roots',[])]:
            if p:paths.add(folder(p))
    dest=Path(root).resolve()
    for p in paths:
        if replacing and p.is_relative_to(dest):
            raise ValueError('旧导出包含当前项目的来源目录，已保留 '+str(p))
        if dest.is_relative_to(p):raise ValueError('导出目录不能位于游戏、宿主或来源目录内 '+str(p))


def digest(p):
    with p.open('rb') as f:
        return hashlib.file_digest(f,'sha256').hexdigest()



def check_infantry_states(graph, entity):
    """A resolved model can still request an absent *local* mesh animation ID."""
    from hio4_source_scan import fields, scalar, attachment_edges
    body=graph.effective('entity',entity)['nodes']
    if not any((slot or '').lower().startswith('rifle') or joint.lower() in ('right_hand_node','left_hand_node')
               for a in fields(body,'attach') if isinstance(a,list)
               for slot,joint,_ in attachment_edges(a)):return
    name=scalar(body,'pdxmesh')
    if not name:return
    mesh=graph.effective('pdxmesh',name)['nodes']
    ids={scalar(a,'id') for a in fields(mesh,'animation') if isinstance(a,list)}
    missing=[(scalar(s,'name') or '?')+' → '+anim for s in fields(body,'state')
             if isinstance(s,list) and (anim:=scalar(s,'animation')) and anim not in ids]
    if missing:raise ValueError('步兵网格缺少动作编号 '+entity+' / '+name+' · '+' / '.join(missing))


def model_roots(model,base,sources):
    recipe=model.get('source_recipe') or {}
    source=recipe.get('source_path') or sources.get(model.get('source_uid'))
    roots=tuple(dict.fromkeys([*base,*(folder(p) for p in recipe.get('dependency_roots',[]) if p)]))
    if source and not recipe.get('scene'):
        p=folder(source)
        if not p.is_dir():raise ValueError('请重新连接来源 '+str(p))
        roots=tuple(x for x in roots if x!=p)+(p,)
    return roots


def reference_conflict(rel,first,second):
    return ValueError(f'同路径资源内容冲突 {rel} · {first} / {second}。'
                      '引用模式只能读取同一路径的一份文件，请选“整个项目 → 独立资源”或只保留一个来源')


class ModelInputs:
    """Resolve each donor separately before combining standalone model pools."""
    def __init__(self,state,library):
        self.base=retained(state['project'])
        self.sources={s['source_uid']:s.get('root_path') for s in state['sources']}
        from standalone_layout import positions
        self.countries={uid:p['country'] for uid,p in positions(state).items()}
        self.library=library
        self.graphs={}
        self.records={}
        self.variants={}
        self.scene_prefixes={}

    def graph(self,roots):
        if roots and roots not in self.graphs:
            self.graphs[roots]=SourceGraph(roots[-1],roots[:-1],asset_mode=True)
        return self.graphs.get(roots)

    def resolve(self,key):
        roots,entity,mesh=key
        if key in self.records:return self.records[key]
        graph=self.graph(roots)
        if not graph:raise ValueError('未关联模型来源 '+entity)
        result=graph.resolve(dict(entity=entity,mesh=mesh),reference_only=True)
        if result['unresolved']:raise ValueError(entity+' · '+' / '.join(result['unresolved']))
        return result

    def variant(self,model,roots):
        return self.variants.get((roots,self.countries[model['model_uid']]))

    def prepare(self,prepared,*,reference=False):
        from cross_export import words
        groups=defaultdict(dict)
        scenes=defaultdict(dict)
        for card,rule,_,_ in prepared:
            uid=card.get('model_uid') or card['uid']
            model=self.library[uid]
            mode=rule.get('mode','managed')
            if mode=='icons':continue
            if (model.get('source_recipe') or {}).get('scene'):
                scenes[model['source_entity']][uid]=self.countries[uid]
                continue
            roots=model_roots(model,self.base,self.sources)
            mesh=model.get('source_mesh_override')
            names=words(rule.get('native_models','')) if mode!='managed' else []
            for entity in names or [card['entity']]:
                groups[roots,self.countries[model['model_uid']]][uid,entity]=mesh
        for entity,users in scenes.items():
            if len(set(users.values()))>1:
                for uid,country in users.items():
                    self.scene_prefixes[uid]=entity.removesuffix('_p0_entity')+'_'+country
        if len(groups)<2 or (reference and len({roots for roots,_ in groups})==1):return
        paths,definitions,hashes={},{},{}
        mesh_owners={}
        def fingerprint(path):
            if path not in hashes:hashes[path]=digest(Path(path))
            return hashes[path]
        # Stable model IDs decide which group retains its source names. A folder
        # move or a change in recipient order must not switch texture ownership.
        for index,((roots,country),entries) in enumerate(sorted(groups.items(),key=lambda pair:min(pair[1]))):
            files,decls={},{}
            for (_,entity),mesh in entries.items():
                key=(roots,entity,mesh)
                record=self.records[key]=self.resolve(key)
                for f in record['files']:files[f['relative'].casefold()]=f['path']
                for d in record['declarations']:decls[d['kind'],d['name']]=d['code']
            collision=next((k for k,f in sorted(files.items())
                            if k in paths and paths[k]!=f and fingerprint(paths[k])!=fingerprint(f)),None)
            duplicate=next((k for k,code in decls.items() if k in definitions and definitions[k]!=code),None)
            # A single virtual mesh used by two source countries needs two local
            # material contexts. Reference-only exports keep the host's path.
            meshes=[k for k in files if k.endswith('.mesh')]
            separate=not reference and any(k in mesh_owners and mesh_owners[k]!=country for k in meshes)
            if collision or duplicate or separate:
                if reference:
                    if collision:raise reference_conflict(collision,paths[collision],files[collision])
                    raise ValueError('同名声明内容冲突 '+duplicate[1]+'，请改用独立资源或只保留一个来源')
                self.variants[roots,country]=SourceVariant(index,decls,files)
            else:
                mesh_owners.update(dict.fromkeys(meshes,country))
                paths.update(files)
                definitions.update(decls)

    def bind(self,card,rule):
        if rule.get('mode')=='icons':return card,rule
        from cross_export import words
        model=self.library[card.get('model_uid') or card['uid']]
        if prefix:=self.scene_prefixes.get(model['model_uid']):
            old=model['source_entity']
            new=prefix+'_p0_entity'
            if card['entity']==old:card=dict(card,source_entity=old,entity=new)
            if rule.get('native_models'):
                rule=dict(rule,native_models=' '.join(new if n==old else n for n in words(rule['native_models'])))
            return card,rule
        if not self.variants or (model.get('source_recipe') or {}).get('scene'):return card,rule
        branch=self.variant(model,model_roots(model,self.base,self.sources))
        if not branch:return card,rule
        names=branch.symbols['entity']
        if rule.get('mode','managed')!='managed' and words(rule.get('native_models','')):
            rule=dict(rule,native_models=' '.join(names[n] for n in words(rule['native_models'])))
        elif card['entity'] in names:
            card=dict(card,source_entity=card['entity'],entity=names[card['entity']])
        return card,rule


class SourceVariant:
    """Temporary paths and names, consumed by owned_assets.isolate before publication."""
    def __init__(self,index,decls,files):
        self.symbols=defaultdict(dict)
        prefix=f'MMP_Source{index}_'
        for i,(kind,name) in enumerate(sorted(decls)):
            self.symbols[kind][name]=f'{prefix}{i}_{kind}'
        self.original={new:old for old,new in self.symbols['entity'].items()}
        self.paths={}
        for i,rel in enumerate(sorted(files)):
            path=Path(rel)
            channel=re.search(r'_(normal|diffuse|specular|[nds])$',path.stem)
            tail=channel[0] if channel else ''
            self.paths[rel]=f'gfx/models/units/{prefix}{i}{tail}{path.suffix}'

    def script(self,graph,code,rel):
        from owned_assets import rewrite_script
        def resource(token,context,original=False):
            source=graph.file(token,context)['relative']
            return source if original else self.paths[source.casefold()]
        return rewrite_script(code,rel,self.symbols,resource,staging=True)

    def mesh(self,graph,src,rel):
        from hio4_source_graph import texture_names,patch_textures
        data=src.read_bytes()
        changes={}
        for token in texture_names(data):
            try:
                info=graph.file(token,rel)
                image=self.paths.get(info['relative'].casefold())
            except ValueError as exc:
                if not str(exc).startswith('Missing file:'):raise
                image=None
            # A meshsettings override can omit the embedded file. Never let
            # the original token silently bind to a different donor on reopen.
            changes[token]=image or f'{self.paths[rel.casefold()]}_override_{len(changes)}.dds'
        return patch_textures(data,changes) if changes else data


def stage(state,library,audit,patch,*,trace=None,reference=False,images=None,inputs=None):
    from cross_export import words
    from hio4_source_icons import resolve_designer_icon
    inputs=inputs or ModelInputs(state,library)
    from project_resources import Resources
    registry=Resources(state)
    base,sources=inputs.base,inputs.sources
    resources={r['resource_uid']:r for r in state['resources']}
    declarations={}
    blocks=defaultdict(list)
    origin={}
    entities=set()
    icons=set()
    labels=set()
    donors=set()
    resolved=set()
    effects_seen={}
    rebuild=trace is not None
    if rebuild:
        trace.update(inputs={},providers=[],reference=reference,sprites={})
        if inputs.variants:
            trace['source_variants']=[dict(entities=b.symbols['entity'],files=b.paths) for b in inputs.variants.values()]
    def builtin(path):
        return any(Path(path).resolve().is_relative_to(p) for p in base)

    def relative(token):
        raw,_=game_resource_path(token)
        if raw.split('/')[0].lower() not in ('gfx','interface','sound') or not (patch/raw).resolve().is_relative_to(patch.resolve()):
            raise ValueError('独立资源路径无效 '+raw)
        return Path(raw)

    def copy(info,roots,name=None,variant=None,*,owned=False):
        src=Path(info['path']).resolve()
        if not any(src.is_relative_to(p) for p in roots):raise ValueError('资源越过来源目录 '+src.name)
        rel=relative(name or info['relative'])
        if variant:rel=relative(variant.paths[rel.as_posix().casefold()])
        if rel.suffix.lower() not in ('.dds','.tga','.mesh','.anim','.png','.bmp','.wav','.ogg'):
            raise ValueError('不支持独立复制该资源 '+rel.as_posix())
        if origin.get(rel)==src:return
        if rel in origin and digest(origin[rel])!=digest(src):
            if reference:raise reference_conflict(rel.as_posix(),origin[rel],src)
            raise ValueError(f'同路径资源内容冲突 {rel.as_posix()} · {origin[rel]} / {src}')
        origin[rel]=src
        if reference and not owned:
            provider=next(p for p in reversed(roots) if src.is_relative_to(p))
            if str(provider) not in trace['providers']:
                trace['providers'].append(str(provider))
            trace['inputs'][rel.as_posix()]=digest(src)
            return
        if builtin(src) and not name and not rebuild:return
        dest=patch/rel
        if dest.exists():
            if digest(src)!=digest(dest):raise ValueError('组合文件冲突 '+rel.as_posix())
            return
        dest.parent.mkdir(parents=True,exist_ok=True)
        if variant and rel.suffix.lower()=='.mesh':
            dest.write_bytes(variant.mesh(inputs.graph(roots),src,info['relative']))
        else:shutil.copyfile(src,dest)

    for row in audit:
        m=library[row.get('model_uid') or row['uid']]
        r=m.get('source_recipe') or {}
        roots=model_roots(m,base,sources)
        graph=inputs.graph(roots)
        donors.update(p for p in roots if p not in base)
        branch=inputs.variant(m,roots) if not r.get('scene') else None
        mode=row['export_mode']
        if row.get('name_key') and mode=='managed':labels.add(row['name_key'])
        def items(kind,default):
            if mode not in (kind,'native','managed'):return []
            values=words(row['rule'].get('native_'+kind,'')) if mode!='managed' and not row.get('fallback_reason') else []
            return values or [default]
        for entity in items('models',row['entity']):
            entities.add(entity)
            if r.get('scene'):continue
            if not graph:raise ValueError('未关联模型来源 '+entity)
            original=branch.original[entity] if branch else entity
            key=(roots,original,m.get('source_mesh_override'))
            if (key,branch) in resolved:continue
            resolved.add((key,branch))
            result=inputs.resolve(key)
            inputs.records.pop(key,None)
            if rebuild:
                from asset_closure import effects
                effects(graph,result['runtime_dependencies'],effects_seen,blocks,lambda info:copy(info,roots))
            else:
                for item in result['runtime_dependencies']:
                    if not builtin(item['file']):raise ValueError(entity+' 使用外部特效或声音，请先改用补丁 '+item['name'])
            for d in result['declarations']:
                kind,name=d['kind'],d['name']
                code=d['code']
                if d.get('reference_repair'):code=kind+' = {\n'+render(override(d['nodes'],'name',name))+'\n}'
                if branch:
                    code=branch.script(graph,code,d['relative'])
                    name=branch.symbols[kind][name]
                k=(kind,name)
                if k in declarations:
                    if declarations[k]!=code:raise ValueError('同名声明内容冲突 '+name)
                    continue
                declarations[k]=code
                if not rebuild and builtin(d['path']) and not d.get('reference_repair') and not (key[-1] and name==entity):continue
                suffix='.gfx' if kind=='pdxmesh' else '.asset'
                dest=relative(d['relative']).parent/('zz_mmp_selected_'+patch.name+suffix)
                blocks[dest].append(code)
            for f in result['files']:copy(f,roots,variant=branch)
        for icon in items('icons',row['icon']):
            icons.add(icon)
            if images and icon in images:
                from rendered_icons import write_image
                write_image(patch,icon,images[icon])
                continue
            info=resources.get(row.get('icon_resource_uid')) if icon==row['icon'] else None
            path=sources.get((info or {}).get('source_uid'))
            if info and path and info.get('relative_path'):
                src=folder(path)/relative(info['relative_path'])
                managed=registry.managed_icon(info)
                if not managed and info.get('original_path') and src.resolve()!=Path(info['original_path']).resolve():
                    raise ValueError('图标登记路径与来源目录不一致，请重新关联 '+icon)
                if not src.is_file():raise ValueError('找不到已关联图标 '+icon)
                if info.get('sha256') and digest(src)!=info['sha256']:raise ValueError('图标内容已变化，请重新关联 '+icon)
                copy({'path':src,'relative':icon},[folder(path)],icon if not builtin(src) or info['relative_path']!=icon else None,owned=bool(managed))
                continue
            if not graph:raise ValueError('找不到图标来源 '+icon)
            image=resolve_designer_icon(graph,icon)
            if rebuild and icon.startswith('GFX_'):
                if trace['sprites'].setdefault(icon,image['relative'])!=image['relative']:
                    raise ValueError('同名图标精灵绑定不同资源 '+icon)
            copy(image,roots)

    for rel,rows in blocks.items():
        script='\n'.join(rows)+'\n'
        if rel.suffix=='.gfx':script='objectTypes = {\n'+script+'}\n'
        dest=patch/rel
        dest.parent.mkdir(parents=True,exist_ok=True)
        with dest.open('x',encoding='utf8') as f:f.write(script)
    if labels:
        from original_routes import localisation
        loc=localisation([*base,*sorted(donors)])
        for lang,table in loc.items():
            pending=list(labels)
            seen=set()
            lines=['l_'+lang+':']
            while pending:
                key=pending.pop()
                if key in seen:continue
                seen.add(key)
                if key in table.conflicts:raise ValueError('本地化键同层冲突 '+key)
                if key not in table:
                    if not any(key in t for t in loc.values()):raise ValueError('找不到本地化键 '+key)
                    continue
                if not rebuild and table.sites[key][1]<len(base):continue
                if not re.fullmatch(r'[\w.-]+',key):raise ValueError('本地化键无效 '+key)
                lines.append(' '+key+':0 '+json.dumps(table[key],ensure_ascii=False))
                pending.extend(re.findall(r'\$([\w.-]+)(?:\|[^$]*)?\$',table[key]))
            if len(lines)>1:
                dest=patch/'localisation'/lang/('mmp_selected_'+patch.name+'_l_'+lang+'.yml')
                dest.parent.mkdir(parents=True,exist_ok=True)
                dest.write_text('\n'.join(lines)+'\n','utf-8-sig')
    manifest={p.relative_to(patch).as_posix():digest(p) for p in sorted(patch.rglob('*'))
              if p.is_file() and p.relative_to(patch).parts[0].lower() in ('gfx','interface','localisation','sound')}
    (patch.parent.parent/'resource_manifest.json').write_text(json.dumps(manifest,ensure_ascii=False,indent=2),'utf8')
    return dict(files=len(manifest),entities=len(entities),icons=len(icons))
