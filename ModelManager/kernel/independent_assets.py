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


def protect(state,root):
    paths=set(retained(state['project']))
    for row in state.get('sources',[]):
        if row.get('root_path'):paths.add(folder(row['root_path']))
    for m in state['models']:
        r=m.get('source_recipe') or {}
        for p in [r.get('source_path'),*r.get('dependency_roots',[])]:
            if p:paths.add(folder(p))
    dest=Path(root).resolve()
    for p in paths:
        if dest.is_relative_to(p):raise ValueError('导出目录不能位于游戏、宿主或来源目录内 '+str(p))


def digest(p):
    with p.open('rb') as f:
        return hashlib.file_digest(f,'sha256').hexdigest()



def isolate_block(code, aliases, paths):
    """Remap declaration identities and typed references, never state or locator names."""
    from hio4_source_scan import parse
    top,=parse(code,spans=True)
    kind=top['key'].lower()
    edits=[]
    def visit(nodes,parent):
        for node in nodes:
            key=(node['key'] or '').lower()
            val=node['value']
            if isinstance(val,list):
                visit(val,key)
                continue
            replacement=None
            if key=='name' and parent is None:
                replacement=aliases.get((kind,val))
            elif key=='pdxmesh':replacement=aliases.get(('pdxmesh',val))
            elif key=='type' and parent=='animation':replacement=aliases.get(('animation',val))
            elif (parent=='attach' and key!='name') or key=='clone':
                replacement=aliases.get(('entity',val))
            elif key=='file' and kind=='pdxmesh':
                replacement=paths.get(val.replace(chr(92),'/').casefold())
            if replacement:
                edits.append((node['value_start'],node['end'],json.dumps(replacement)))
    visit(top['value'],None)
    for start,end,value in reversed(edits):code=code[:start]+value+code[end:]
    return code

def check_infantry_states(graph, entity):
    """A resolved model can still request an absent *local* mesh animation ID."""
    from hio4_source_scan import fields, scalar
    body=graph.effective('entity',entity)['nodes']
    if not any(isinstance(a,list) and (scalar(a,'name') or '').lower().startswith('rifle')
               for a in fields(body,'attach')):return
    name=scalar(body,'pdxmesh')
    if not name:return
    mesh=graph.effective('pdxmesh',name)['nodes']
    ids={scalar(a,'id') for a in fields(mesh,'animation') if isinstance(a,list)}
    missing=[(scalar(s,'name') or '?')+' → '+anim for s in fields(body,'state')
             if isinstance(s,list) and (anim:=scalar(s,'animation')) and anim not in ids]
    if missing:raise ValueError('步兵网格缺少动作编号 '+entity+' / '+name+' · '+' / '.join(missing))


def stage(state,library,audit,patch):
    from cross_export import words
    from hio4_source_icons import resolve_designer_icon
    base=retained(state['project'])
    sources={s['source_uid']:s.get('root_path') for s in state['sources']}
    resources={r['resource_uid']:r for r in state['resources']}
    graphs={}
    declarations={}
    blocks=defaultdict(list)
    origin={}
    entities=set()
    icons=set()
    labels=set()
    donors=set()
    resolved=set()
    isolate=state['project'].get('isolate_host_symbols') is True and len(base)>1
    mesh_paths={}
    namespace='mmp_'+hashlib.sha256(patch.name.encode()).hexdigest()[:12]+'_'

    def builtin(path):
        return any(Path(path).resolve().is_relative_to(p) for p in base)

    def relative(token):
        raw,_=game_resource_path(token)
        if raw.split('/')[0].lower() not in ('gfx','interface','sound') or not (patch/raw).resolve().is_relative_to(patch.resolve()):
            raise ValueError('独立资源路径无效 '+raw)
        return Path(raw)

    def copy(info,roots,name=None):
        src=Path(info['path']).resolve()
        if not any(src.is_relative_to(p) for p in roots):raise ValueError('资源越过来源目录 '+src.name)
        rel=relative(name or info['relative'])
        if rel.suffix.lower() not in ('.dds','.tga','.mesh','.anim','.png','.bmp','.wav','.ogg'):
            raise ValueError('不支持独立复制该资源 '+rel.as_posix())
        if origin.get(rel)==src:return
        if rel in origin and digest(origin[rel])!=digest(src):raise ValueError('同路径资源内容冲突 '+rel.as_posix())
        origin[rel]=src
        if builtin(src) and not name:return
        if isolate and rel.suffix.lower()=='.mesh' and (base[-1]/rel).is_file() and digest(src)!=digest(base[-1]/rel):
            renamed=rel.with_name(namespace+rel.name)
            if (base[-1]/renamed).exists():raise ValueError('独立网格与宿主重名 '+str(renamed))
            mesh_paths[rel.as_posix().casefold()]=renamed.as_posix()
            rel=renamed
        dest=patch/rel
        if dest.exists():
            if digest(src)!=digest(dest):raise ValueError('组合文件冲突 '+rel.as_posix())
            return
        dest.parent.mkdir(parents=True,exist_ok=True)
        shutil.copyfile(src,dest)

    for row in audit:
        m=library[row.get('model_uid') or row['uid']]
        r=m.get('source_recipe') or {}
        source=r.get('source_path') or sources.get(m.get('source_uid'))
        roots=tuple(dict.fromkeys([*base,*(folder(p) for p in r.get('dependency_roots',[]) if p)]))
        if source and not r.get('scene'):
            p=folder(source)
            if not p.is_dir():raise ValueError('请重新连接来源 '+str(p))
            roots=tuple(x for x in roots if x!=p)+(p,)
        if roots not in graphs and roots:
            graphs[roots]=SourceGraph(roots[-1],roots[:-1],asset_mode=True)
            donors.update(p for p in roots if p not in base)
        graph=graphs.get(roots)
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
            key=(roots,entity,m.get('source_mesh_override'))
            if key in resolved:continue
            resolved.add(key)
            result=graph.resolve(dict(entity=entity,mesh=key[-1]),reference_only=True)
            if result['unresolved']:raise ValueError(entity+' · '+' / '.join(result['unresolved']))
            for item in result['runtime_dependencies']:
                if not builtin(item['file']):raise ValueError(entity+' 使用外部特效或声音，请先改用补丁 '+item['name'])
            for d in result['declarations']:
                kind,name=d['kind'],d['name']
                code=d['code']
                if d.get('reference_repair'):code=kind+' = {\n'+render(override(d['nodes'],'name',name))+'\n}'
                k=(kind,name)
                if k in declarations:
                    if declarations[k]!=code:raise ValueError('同名声明内容冲突 '+name)
                    continue
                declarations[k]=code
                if builtin(d['path']) and not d.get('reference_repair') and not (key[-1] and name==entity):continue
                suffix='.gfx' if kind=='pdxmesh' else '.asset'
                dest=relative(d['relative']).parent/('zz_mmp_selected_'+patch.name+suffix)
                blocks[dest].append(code)
            for f in result['files']:copy(f,roots)
        for icon in items('icons',row['icon']):
            icons.add(icon)
            info=resources.get(row.get('icon_resource_uid')) if icon==row['icon'] else None
            path=sources.get((info or {}).get('source_uid'))
            if info and path and info.get('relative_path'):
                src=folder(path)/relative(info['relative_path'])
                if info.get('original_path') and src.resolve()!=Path(info['original_path']).resolve():
                    raise ValueError('图标登记路径与来源目录不一致，请重新关联 '+icon)
                if not src.is_file():raise ValueError('找不到已关联图标 '+icon)
                if info.get('sha256') and digest(src)!=info['sha256']:raise ValueError('图标内容已变化，请重新关联 '+icon)
                copy({'path':src,'relative':icon},[folder(path)],icon if not builtin(src) or info['relative_path']!=icon else None)
                continue
            if not graph:raise ValueError('找不到图标来源 '+icon)
            copy(resolve_designer_icon(graph,icon),roots)

    if isolate:
        host_keys={key for graph in graphs.values() for key,records in graph.index.items()
                   if key in declarations and any(Path(rec['path']).is_relative_to(base[-1]) for rec in records)}
        # Public entry names are still referenced by the work manifest.
        aliases={(kind,name):namespace+name for kind,name in host_keys
                 if kind in ('animation','pdxmesh','entity') and (kind!='entity' or name not in entities)
                 and any(not builtin(rec['path']) for graph in graphs.values()
                         for rec in graph.index.get((kind,name),()))}
        if any((kind,new) in declarations or any((kind,new) in g.index for g in graphs.values())
               for (kind,_),new in aliases.items()):raise ValueError('独立声明命名冲突')
    for rel,rows in blocks.items():
        if isolate:rows=[isolate_block(row,aliases,mesh_paths) for row in rows]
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
                if table.sites[key][1]<len(base):continue
                if not re.fullmatch(r'[\w.-]+',key):raise ValueError('本地化键无效 '+key)
                lines.append(' '+key+':0 '+json.dumps(table[key],ensure_ascii=False))
                pending.extend(re.findall(r'\$([\w.-]+)(?:\|[^$]*)?\$',table[key]))
            if len(lines)>1:
                dest=patch/'localisation'/lang/('mmp_selected_'+patch.name+'_l_'+lang+'.yml')
                dest.parent.mkdir(parents=True,exist_ok=True)
                dest.write_text('\n'.join(lines)+'\n','utf-8-sig')
    # Never use donor declarations in this pass.
    reopened=SourceGraph(patch,base,asset_mode=True)
    for entity in sorted(entities):
        issues=reopened.resolve(dict(entity=entity),reference_only=True,include_declarations=False)['unresolved']
        if issues:raise ValueError('独立回读失败 '+entity+' · '+' / '.join(issues))
        check_infantry_states(reopened,entity)
    for icon in icons:resolve_designer_icon(reopened,icon)
    manifest={p.relative_to(patch).as_posix():digest(p) for p in sorted(patch.rglob('*'))
              if p.is_file() and p.relative_to(patch).parts[0].lower() in ('gfx','interface','localisation','sound')}
    (patch.parent.parent/'resource_manifest.json').write_text(json.dumps(manifest,ensure_ascii=False,indent=2),'utf8')
    return dict(files=len(manifest),entities=len(entities),icons=len(icons))
