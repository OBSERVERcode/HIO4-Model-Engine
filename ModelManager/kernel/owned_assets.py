"""Give staged, owned assets a project namespace. Host and protocol keys are inputs."""
from hashlib import sha256
from pathlib import Path
from collections import defaultdict
import json
import re
import shutil

from hio4_source_graph import SourceGraph, declaration_signature, file_stamp, patch_textures, texture_names
from hio4_source_scan import fields, parse, scalar
from hio4_host_profiles import host
from independent_assets import check_infantry_states, digest, retained
from local_mod import identity
from standalone_layout import Layout
from mesh_layout import MeshPlan
from semantic_assets import Semantic
from asset_closure import EFFECTS, check_paths, verify_effects

BINARY = {'.mesh', '.anim', '.dds', '.tga', '.png', '.bmp', '.ogg', '.wav'}
TEXTURES = {'texturefile', 'texture_diffuse', 'texture_specular', 'texture_normal',
            'masking_texture', 'animationtexturefile'}
# HOI4 registers animations in a 64-byte buffer including the trailing NUL.
# Apply the same conservative budget to all private declarations, never public IDs.
MAX_SYMBOL = 63
PREFIX_RULES = json.loads((Path(__file__).resolve().parents[1]/'shared/asset_prefix.json').read_text('utf8'))
MAX_PREFIX = PREFIX_RULES['maxOutput']
MAX_ANIMATION = 37
MAX_RELATIVE = 128  # Internal budget for generated resource paths, not a game ABI.


def namespace(project):
    from hio4_symbols import author_initials
    file = project.get('file_prefix')
    fallback = project.get('symbol_prefix', '')
    if [file, fallback] == PREFIX_RULES['legacyDefault']:
        fallback = ''
    settings = project.get('export_settings') or {}
    author = str(settings.get('author', project.get('author')) or '').strip()
    initials = author_initials(author).upper()
    parts = [file]
    if not author and fallback:
        parts.append(fallback)
    if any(not isinstance(p, str) or not re.fullmatch(r'[a-zA-Z][a-zA-Z0-9_]*', p) for p in parts):
        raise ValueError('资源前缀须以英文字母开头，只能包含英文字母、数字和下划线')
    prefix = '_'.join(dict.fromkeys(p.upper() for p in parts))
    if len(prefix) > PREFIX_RULES['maxCombined']:
        raise ValueError(f"资源前缀合并后不能超过 {PREFIX_RULES['maxCombined']} 个字符")
    if initials and initials != prefix:
        prefix += '_' + initials
    # Older major-country libraries stored the collection name in both fields.
    source = PREFIX_RULES['legacy'].get(prefix, prefix)
    dependency = host(project).upper()
    if not re.fullmatch(r'[A-Z][A-Z0-9_]*', dependency):
        raise ValueError('独立资源宿主标识无效')
    if not source.startswith(dependency + '_'):
        source = dependency + '_' + source
    return source[:MAX_PREFIX].rstrip('_')


def resource_id(work, value):
    # Projects sharing UTT_GEO still need distinct files and symbols.
    return sha256((work + '\0' + value).encode()).hexdigest()[:16]


def private_name(work, value, prefix='', suffix='', label=None, *, budget=MAX_SYMBOL):
    """Trim only the readable part. Keep the work-scoped ID and type intact."""
    head = prefix + '_' if prefix else ''
    tail = '_' + resource_id(work, value) + suffix
    room = min(32, budget - len(head) - len(tail))
    if room < 1:
        raise ValueError('独立资源名称超出游戏长度限制')
    stem = re.sub('[^A-Za-z0-9_]+', '_', label or Path(value).stem).strip('_')
    if suffix.startswith('_') and stem.lower().endswith(suffix):
        stem = stem[:-len(suffix)]
    return head + (stem[:room].rstrip('_') or 'x') + tail


def declarations(text):
    for item in parse(text, spans=True):
        if (item['key'] or '').lower() == 'objecttypes':
            yield from item['value']
        else:
            yield item


def local_reference(owner, target):
    # The engine prepends the containing directory even to "gfx/..." tokens.
    if Path(owner).parent != Path(target).parent:
        raise ValueError('动作或材质与引用方不在同一目录 ' + owner + ' → ' + target)
    return Path(target).name


def rewrite_script(text, rel, symbols, resource, *, output=None, staging=False, overrides=None):
    edits = []
    def visit(nodes, parent, kind, context):
        for node in nodes:
            field = (node['key'] or '').lower()
            value = node['value']
            if isinstance(value, list):
                visit(value, field, kind, context)
                continue
            target = None
            if field == 'name' and parent is None:
                target = kind
            elif field == 'pdxmesh':
                target = 'pdxmesh'
            elif field == 'clone':
                target = kind
            elif parent == 'attach' and field != 'name':
                target = 'entity'
            elif field == 'type' and parent == 'animation':
                target = 'animation'
            elif field in ('particle','soundeffect','light') and kind=='entity':
                target = 'pdxparticle' if field=='particle' and value in symbols.get('pdxparticle',{}) else field
            elif kind=='pdxparticle' and field=='type':
                target = 'particle'
            elif kind=='soundeffect' and field in ('sound','falloff'):
                target = field
            new = symbols.get(target, {}).get(value)
            if field == 'file' or field in TEXTURES:
                new = resource(value, rel if field == 'file' else context)
                if not staging and kind == 'animation' and field == 'file':
                    new = local_reference(output or rel, new)
                elif kind=='sound' and field=='file':
                    new = new.removeprefix('sound/')
                elif not staging and kind == 'pdxmesh' and field in TEXTURES:
                    new = local_reference(resource(context, rel), new)
            if new and new != value:
                edits.append((node['value_start'], node['end'], json.dumps(new)))
    for top in declarations(text):
        kind = top['key'].lower()
        body = top['value']
        context = rel
        if kind == 'pdxmesh' and scalar(body, 'file'):
            context = resource(scalar(body, 'file'), rel, original=True)
        visit(body, None, kind, context)
        if overrides and kind=='pdxmesh' and (extra:=overrides(context)):
            end=top['end']-1
            if text[end]!='}':raise ValueError('网格声明缺少结束符 '+rel)
            edits.append((end,end,'\n'+extra+'\n'))
    for start, end, new in reversed(edits):
        text = text[:start] + new + text[end:]
    return text



def owners(state, bindings, graph, layout,semantic):
    """Index each reachable resource by its actual model users before naming it."""
    from cross_export import words
    roots, visited = {}, set()
    for row in bindings:
        uid = row.get('model_uid') or row['uid']
        rule=row.get('rule') or {}
        native=row['export_mode']!='managed' and not row.get('fallback_reason')
        for icon in (words(rule.get('native_icons') or '') if native else []) or [row.get('icon')]:
            if icon:
                layout.files[icon.replace('h4_b2_air/',identity(state['project'])+'/').lower()].add(uid)
        if row['export_mode']=='icons':continue
        for entity in (words(rule.get('native_models') or '') if native else []) or [row.get('entity')]:
            if not entity or (entity,uid) in visited:continue
            visited.add((entity,uid))
            roots[entity]=uid
            record=graph.resolve(dict(entity=entity),reference_only=True)
            if record['unresolved']:raise ValueError(entity+' · '+' / '.join(record['unresolved']))
            layout.register(uid,record,graph)
            root=next(d for d in record['declarations'] if d['kind']=='entity' and d['name']==entity)
            semantic.register(uid,entity,scalar(root['nodes'],'pdxmesh'))
            for declaration in record['declarations']:
                if declaration['kind']=='pdxmesh':
                    for block in fields(declaration['nodes'],'animation'):
                        if isinstance(block,list):
                            semantic.actions[scalar(block,'type')].add(scalar(block,'id'))
    return roots


def material_override(graph, raw, rel, token):
    # Only substitute a missing embedded filename when every use of that
    # material slot has the same explicit replacement. Do not guess by name.
    from hio4_asset_resources import mesh_images, overridden_images
    images, slots = mesh_images(*file_stamp(str(raw/rel)))
    uses = [(slot, ch) for slot, ch, old in images if old == token]
    targets = set()
    for (kind,_), records in graph.index.items():
        if kind != 'pdxmesh':
            continue
        for item in records:
            if item['layer'] != len(graph.roots)-1:
                continue
            body = item['node']['value']
            path = scalar(body, 'file')
            if not path or graph.file(path,item['relative'])['relative'].lower() != rel.lower():
                continue
            settings = [s for s in fields(body,'meshsettings') if isinstance(s,list)]
            for slot, ch in uses:
                choices = [scalar(s,ch) for s in settings if (slot,ch) in overridden_images(slots,[s])]
                if not choices:
                    raise ValueError('网格缺少贴图 '+rel+' / '+token)
                targets.update(graph.file(value,rel)['relative'] for value in choices)
    if len(targets) != 1:
        raise ValueError('网格缺少唯一的材质覆盖 '+rel+' / '+token)
    return targets.pop()


def colocate(raw, graph, files, groups, *, consumers=None):
    # PDX mesh materials commonly store a bare filename. Keep all meshes and
    # their embedded textures in the same directory, even across model families.
    from collections import defaultdict
    adjacent = defaultdict(set)
    images = defaultdict(dict)
    owned = {rel.lower() for rel in files}
    for rel in files:
        if not rel.lower().endswith('.mesh'):
            continue
        for token in texture_names((raw/rel).read_bytes()):
            try:
                image = graph.file(token, rel)['relative']
            except ValueError as exc:
                if not str(exc).startswith('Missing file:'):
                    raise
                image = material_override(graph, raw, rel, token)
            images[rel][token] = image
            target = image.lower()
            if target in owned:
                adjacent[rel.lower()].add(target)
                adjacent[target].add(rel.lower())
    # Explicit material replacements are resolved relative to the mesh as well.
    for (kind, _), records in graph.index.items():
        if kind != 'pdxmesh':
            continue
        for item in records:
            if item['layer'] != len(graph.roots)-1:
                continue
            body = item['node']['value']
            path = scalar(body, 'file')
            if not path:
                continue
            mesh = graph.file(path, item['relative'])['relative']
            for settings in [body, *fields(body, 'meshsettings')]:
                for node in settings:
                    if (node['key'] or '').lower() in TEXTURES:
                        target = graph.file(node['value'], mesh)['relative'].lower()
                        if mesh.lower() in owned and target in owned:
                            adjacent[mesh.lower()].add(target)
                            adjacent[target].add(mesh.lower())
    if consumers is not None:
        for key,others in adjacent.items():
            if key.endswith('.mesh'):
                for texture in others:consumers[texture].add(key)
        return set(adjacent),images
    visited = set()
    for key in adjacent:
        if key in visited:
            continue
        stack, component = [key], set()
        while stack:
            node = stack.pop()
            if node not in component:
                component.add(node)
                stack.extend(adjacent[node])
        visited.update(component)
        folders = {groups.get(node,'shared') for node in component}
        folder = folders.pop() if len(folders) == 1 else 'shared'
        for node in component:
            groups[node] = folder
    return visited, images

def audit_mesh_files(graph, name, body, *, inputs=None, review=None):
    """Don't accept a global filename search as proof the game's local path works."""
    mesh = scalar(body,'file')
    if not mesh:
        raise ValueError('独立网格缺少文件 '+name)
    item = graph.files.get(mesh.replace('\\','/').lower())
    if not item:
        raise ValueError('独立网格必须从游戏根目录读取 '+name+' → '+mesh)
    from hio4_asset_resources import mesh_images, overridden_images
    images,slots = mesh_images(*file_stamp(item['path']))
    skip = overridden_images(slots,[s for s in fields(body,'meshsettings') if isinstance(s,list)])
    tokens = {raw for slot,ch,raw in images if (slot,ch) not in skip}
    embedded = tokens.copy()
    for settings in [body,*fields(body,'meshsettings')]:
        if isinstance(settings,list):
            tokens.update(n['value'] for n in settings if (n['key'] or '').lower() in TEXTURES)
    for token in sorted(tokens,key=str):
        if not token or Path(token).name!=token or (Path(item['relative']).parent/token).as_posix().lower() not in graph.files:
            # A read-only dependency may already contain a non-local embedded
            # reference. Preserve the bytes and flag it, never certify a local hit.
            if (inputs and token in embedded and item['relative'] in inputs
                    and token and Path(token).name==token and review is not None):
                target = graph.file(token,item['relative'])
                if target['relative'] in inputs and target['relative'].lower().startswith('gfx/models/'):
                    review.append(dict(declaration=name,mesh=mesh,texture=token,candidate=target['relative']))
                    continue
            raise ValueError('独立材质必须可从网格所在虚拟目录直接读取 '+mesh+' → '+str(token))


def audit_names(graph, *, inputs=None, review=None):
    """Simulate byte-limited registration and full-string lookup, including host clips."""
    registered = defaultdict(set)
    meshes = []
    maxima = dict(animation=0, entity=0, pdxmesh=0)
    layer = len(graph.roots)-1
    for (kind,name),records in graph.index.items():
        if kind == 'animation':
            registered[name.encode()[:MAX_SYMBOL]].add(name)
        if kind not in maxima or records[-1]['layer'] != layer:
            continue
        size = len(name.encode())
        maxima[kind] = max(maxima[kind], size)
        record = records[-1]
        body = record['node']['value']
        if kind == 'animation':
            token = scalar(body,'file')
            if size > MAX_ANIMATION or not token or '/' in token or '\\' in token or (
                    Path(record['relative']).parent/token).as_posix().lower() not in graph.files:
                raise ValueError('独立动画名称过长或文件不在同一目录 '+name)
        elif kind == 'pdxmesh':
            audit_mesh_files(graph,name,body,inputs=inputs,review=review)
            meshes.append((name,body))
    count = 0
    for name,body in meshes:
        for item in fields(body,'animation'):
            if not isinstance(item,list):
                continue
            token = scalar(item,'type')
            if not token or registered.get(token.encode()) != {token}:
                raise ValueError('按游戏 63 字节登记后无法唯一匹配动画 '+name+' → '+str(token))
            count += 1
    return dict(max_bytes=maxima, meshes=len(meshes), animation_references=count)


def isolate(stage, mod, state, bindings, plan, *, trace=None):
    """Called only on the private export stage before publication, after pool compilation."""
    project = state["project"]
    prefix = namespace(project)
    base = retained(project)
    trace = trace or {}
    reference = trace.get('reference',False)
    base = list(dict.fromkeys([*base,*map(Path,trace.get('providers',()))]))
    raw = stage.parent/'unprefixed'
    if mod.parent != stage/'mod' or mod.name != identity(project) or raw.exists():
        raise ValueError('独立资源暂存目录无效')
    mod.rename(raw)
    graph = SourceGraph(raw, base, asset_mode=True)
    inputs = check_paths(graph,trace.get('inputs',{}))
    layout=Layout(state,mod.name,prefix)
    semantic=Semantic(state,layout,prefix)
    roots=owners(state,bindings,graph,layout,semantic)
    for key,path in trace.get('sprites',{}).items():
        layout.files[path.lower()].update(layout.files[key.lower()])
    files=sorted(p.relative_to(raw).as_posix() for p in raw.rglob('*') if p.is_file())
    materials,images=colocate(raw,graph,files,{},consumers=layout.materials)
    paths,labels={},{}
    meshes=MeshPlan(raw,graph,state,semantic,images,paths,MAX_RELATIVE,trace)
    symbols={k:{} for k in ('entity','pdxmesh','animation',*EFFECTS)}
    occupied={(kind,n.casefold()) for (kind,n),rows in graph.index.items()
              if any(r['layer']<len(base) for r in rows)}
    names=set()
    blocks=defaultdict(list)
    declarations_out=defaultdict(set)
    clip_groups=defaultdict(list)
    by_hash=defaultdict(list)
    for rel in files:
        if rel.lower().endswith('.anim'):
            by_hash[digest(raw/rel)].append(rel)
    for sha,items in by_hash.items():
        ids=set().union(*(layout.files[q.lower()] for q in items))
        group=layout.animation_group(ids)
        directory=f'gfx/models/units/{layout.domain}/animations/{group}'
        target=directory+'/'+semantic.file(min(items),directory)
        for q in items:paths[q]=target

    for rel in files:
        path=Path(rel)
        ext=path.suffix.lower()
        if rel in paths:continue
        dest=rel
        if ext in BINARY and path.parts[0].lower() in ('gfx','interface','sound'):
            folder=('gfx/interface/equipmentdesigner' if rel.lower() not in materials and rel.lower().startswith(('gfx/interface/','interface/'))
                    else 'sound' if ext in ('.wav','.ogg') else 'gfx/models/units')
            group=layout.group(rel)
            directory=f'{folder}/{layout.domain}/{group}'
            if folder=='sound':
                directory=f'sound/{layout.domain}'
            elif rel.lower().startswith('gfx/particles/') and rel.lower() not in materials:
                directory=f'gfx/particles/{layout.domain}'
            elif folder=='gfx/interface/equipmentdesigner' and not layout.files.get(rel.lower()):
                directory=f'{folder}/{layout.domain}/production'
            if rel.lower() not in materials or ext=='.mesh':
                dest=directory+'/'+semantic.file(rel,directory)
        elif ext in ('.asset','.gfx','.sfx'):
            text=(raw/rel).read_text('utf-8-sig')
            # Only public aliases retain the exact names required by the plugin.
            if path.name=='zzzz_'+mod.name+'.asset':
                dest=rel.replace(mod.name,prefix)
                blocks[dest].append((rel,text))
                declarations_out[rel].add(dest)
                continue
            for top in declarations(text):
                kind=top['key'].lower()
                name=scalar(top['value'],'name')
                if kind not in symbols or not name or name in symbols[kind]:
                    raise ValueError('独立资源声明重复或不支持 '+str(name))
                new=semantic.symbol(kind,name)
                category='particle' if kind=='pdxparticle' else kind
                if (category,new.casefold()) in occupied or new.casefold() in names:
                    raise ValueError('独立资源符号冲突 '+new)
                names.add(new.casefold())
                symbols[kind][name]=new
                if kind=='animation':
                    token=scalar(top['value'],'file')
                    clip=graph.file(token,rel)['relative'] if token else ''
                    if clip not in paths and clip not in inputs:raise ValueError('动画文件未收录 '+name+' · '+clip)
                    actual = paths.get(clip,clip)
                    directory=Path(actual).parent
                    dest=(directory/(layout.domain+'_animations.asset' if reference else
                                     layout.domain+'_'+directory.name+'_animations.asset')).as_posix()
                    # A distinct speed, playback parameter or unknown field forbids folding.
                    spec=declaration_signature([n for n in top['value'] if n['key'] not in ('name','file')])
                    clip_groups[actual,spec].append((name,rel,top['code'],dest))
                elif kind in EFFECTS:
                    dest=(path.parent/(prefix+'_effects'+ext)).as_posix()
                    blocks[dest].append((rel,top['code']))
                else:
                    dest=layout.declaration(kind,name)
                    blocks[dest].append((rel,top['code']))
                declarations_out[rel].add(dest)
            continue
        elif ext=='.yml' and path.name.startswith('mmp_selected_'):
            dest=rel.replace('mmp_selected_'+mod.name,'mmp_selected_'+prefix)
            for key in re.findall(r'^\s+([\w.-]+):',(raw/rel).read_text('utf-8-sig'),re.M):
                if key not in labels:
                    labels[key]=semantic.symbol('name',key)
        elif ext in ('.txt','.yml') and mod.name in path.name:
            dest=path.with_name(path.name.replace(mod.name,prefix)).as_posix()
        paths[rel]=dest
    for entries in clip_groups.values():
        selected,origin,code,dest=min(entries)
        for name,_,_,_ in entries:symbols['animation'][name]=symbols['animation'][selected]
        blocks[dest].append((origin,code))

    # Give each concrete mesh folder a local copy of any common texture.
    # A shared track texture must not pull all tanks into a single shared folder.
    extra=defaultdict(list)
    by_lower={r.lower():r for r in paths}
    local_images={}
    # Directory isolation does not protect the game's basename texture cache.
    semantic.material_names.used.update(Path(p).name.casefold() for p in paths.values())
    semantic.material_names.used.update(Path(p).name.casefold() for p,item in graph.files.items()
                                        if item['layer']<len(base) and p.endswith(('.dds','.tga','.png','.bmp')))
    # Allocate in owner order, so an identical texture keeps its primary name.
    copies={}
    jobs=[(mesh,texture) for texture,users in layout.materials.items() for mesh in users]
    for mesh,texture in sorted(jobs,key=lambda pair:(meshes.order(pair[0]),pair[1])):
        rel=by_lower[texture]
        directory=Path(paths[by_lower[mesh]]).parent.as_posix()
        key=directory,meshes.image_key(rel)
        if key not in copies:
            copies[key]=directory+'/'+meshes.material(rel,directory,mesh)
        target=copies[key]
        local_images[mesh,texture]=target
        if paths.get(rel)==rel:paths[rel]=target
        elif paths[rel]!=target and target not in extra[rel]:extra[rel].append(target)
    planned={}
    outputs = [(k,[v,*extra.get(k,())]) for k,v in paths.items()]
    outputs.extend((k,[k]) for k in blocks)
    for rel,targets in outputs:
        for target in targets:
            prior=planned.setdefault(target.casefold(),rel)
            if prior!=rel:
                if target.endswith('.mesh') and meshes.aliases.get(rel,rel)==meshes.aliases.get(prior,prior):continue
                if (target.endswith('.anim') or rel.lower() in layout.materials) and digest(raw/prior)==digest(raw/rel):continue
                raise ValueError('独立资源输出路径冲突 '+target)
            if target!=rel or target in blocks:
                hit=graph.files.get(target.lower())
                if (hit and hit['layer']<len(base)) or any((root/target).exists() for root in base):
                    raise ValueError('独立资源将覆盖宿主文件 '+target)
                if len(target.encode('utf8'))>MAX_RELATIVE:raise ValueError('独立资源相对路径过长 '+target)
    lookup={k.casefold():v for k,v in paths.items() if k!=v}
    def mapped(value):
        return lookup.get(value.replace('\\','/').lstrip('/').casefold(),value)
    def resource(value,context,original=False):
        if not value:return value
        source=graph.file(value,context)['relative']
        if original:return source
        return local_images.get((context.lower(),source.lower()),mapped(source))

    entities = symbols['entity']
    # Keep the physical graph and source reports keyed by the original name.
    # Temporary compiler identifiers are only valid in generated references.
    originals=trace.get('compiler_entities',{})
    compiled=dict(entities)
    for token,original in originals.items():
        if token in entities or original not in entities:
            raise ValueError('无法重建来源实体 '+original)
        compiled[token]=entities[original]
    sprite_map = {}
    for key,path in sorted(trace.get('sprites',{}).items()):
        uid_set = layout.files[key.lower()]
        sprite_map[key]=semantic.names.take(semantic.stem(uid_set,key),head='GFX_'+prefix+'_')
    def icon(value):
        return sprite_map.get(value,mapped(value.replace('h4_b2_air/', mod.name + '/')))

    def rewrite_table(rel, text):
        lines = []
        for line in text.splitlines():
            fields = line.split('\t')
            # Host/stock exclusions (H/O) must continue to point to the originals.
            if rel in ('hio4/selection.tsv','hio4/selection_scoped.tsv') and fields[0] == 'K':
                fields[3] = compiled.get(fields[3], fields[3])
            elif rel == 'hio4/inherited.tsv':
                fields[-1] = compiled.get(fields[-1], fields[-1])
            lines.append('\t'.join(icon(v) if v.lower().endswith('.dds') or v in sprite_map else v for v in fields))
        return '\n'.join(lines) + ('\n' if text.endswith('\n') else '')

    def rewrite_pool(text):
        def replace(match):
            key, values = match.groups()
            convert = icon if key == 'icons' else lambda s: compiled.get(s, s)
            body = re.sub(r'[^\s"]+', lambda m: convert(m[0]), values)
            return key + ' = {' + body + '}'
        return re.sub(r'\b(models|icons)\s*=\s*\{([^{}]*)\}', replace, text)

    if sprite_map:
        target='interface/'+prefix+'_icons.gfx'
        declarations_text=['spriteTypes = {']
        for key,name in sprite_map.items():
            texture=mapped(trace['sprites'][key])
            declarations_text.append(' spriteType = { name = '+json.dumps(name)+' texturefile = '+json.dumps(texture)+' }')
        if target.casefold() in planned or target.lower() in graph.files:
            raise ValueError('精灵文件路径冲突 '+target)
        (mod/target).parent.mkdir(parents=True,exist_ok=True)
        (mod/target).write_text('\n'.join([*declarations_text,'}','']),'utf8',newline='\n')
        symbols['spritetype']=sprite_map
    for target,rows in sorted(blocks.items()):
        table={**symbols,'entity':compiled} if Path(target).name=='zzzz_'+prefix+'.asset' else symbols
        text = '\n'.join(rewrite_script(code,origin,table,resource,output=target,
                                         overrides=lambda mesh:meshes.overrides(mesh,local_images))
                         for origin,code in rows)
        if target.endswith('.gfx'):
            text = 'objectTypes = {\n'+text+'\n}'
        dest = mod/target
        dest.parent.mkdir(exist_ok=True, parents=True)
        dest.write_text(text.rstrip()+'\n','utf8',newline='\n')
    for rel, target in paths.items():
        if rel in meshes.aliases:continue
        src = raw/rel
        dest = mod/target
        dest.parent.mkdir(exist_ok=True, parents=True)
        if src.suffix.lower() == '.mesh':
            data = src.read_bytes()
            updates = {}
            for token, source in images[rel].items():
                image = local_images.get((rel.lower(),source.lower()),mapped(source))
                updates[token] = local_reference(target, image)
            dest.write_bytes(patch_textures(data, updates) if updates else data)
            continue
        elif rel.endswith('.yml'):
            text = src.read_text('utf-8-sig')
            if src.name.startswith('mmp_selected_'):
                text = re.sub(r'^([ \t]+)([\w.-]+)(?=:)', lambda m: m[1]+labels[m[2]], text, flags=re.M)
            text = '\ufeff' + re.sub(r'\$([\w.-]+)(?=[|$])', lambda m: '$'+labels.get(m[1], m[1]), text)
        elif rel.endswith('.tsv'):
            text = rewrite_table(rel, src.read_text('utf8'))
        elif rel == 'hio4/manifest.json':
            info = json.loads(src.read_text('utf8'))
            # The 027 reader uses models as an origin identity for cross-work
            # deduplication. The actual clone targets are in our .asset files.
            info['models']={k:originals.get(v,v) for k,v in info['models'].items()}
            targets = {k: entities.get(v,v) for k,v in info['models'].items()}
            if reference:
                info['private_targets'] = targets
                # Quoted source names are valid in .asset but not F3 identities.
                # Keep valid donor identities for cross-work deduplication.
                info['models']={k:(v if len(v)<=180 and re.fullmatch(r'[A-Za-z0-9_]+_entity',v)
                                   else targets[k]) for k,v in info['models'].items()}
            else:
                info['models'] = targets
            text = json.dumps(info, ensure_ascii=False, indent=2)
        elif '/graphic_db/' in rel and rel.endswith('.txt'):
            text = rewrite_pool(src.read_text('utf8'))
        else:
            if not ((target.endswith('.anim') or rel.lower() in layout.materials) and dest.exists()):
                shutil.copyfile(src, dest)
            for second in extra.get(rel,()):
                (mod/second).parent.mkdir(exist_ok=True, parents=True)
                shutil.copyfile(src,mod/second)
            continue
        dest.write_text(text, 'utf8', newline='\n')

    # Author reports keep the source identity alongside the final in-game references.
    for row in [*bindings, *plan['跨国']['models'].values()]:
        for key, convert in [('entity', lambda s: entities.get(s,s)), ('icon', icon)]:
            old = row.get(key)
            if key=='entity':old=originals.get(old,old)
            if old and convert(old) != old:
                row.setdefault('source_'+key,old)
                row[key] = convert(old)
    for pool in plan['原生池']:
        if pool.get('models'):
            pool['models'] = [compiled.get(s,s) for s in pool['models']]
        if pool.get('icons'):
            pool['icons'] = [icon(s) for s in pool['icons']]
    reopened = SourceGraph(mod, base if reference else [], asset_mode=True, physical_dependencies=True)
    review = []
    audit = audit_names(reopened,inputs=inputs,review=review)
    audit['material_review']=len(review)
    audit['mesh_reuse']=len(meshes.aliases)
    audit['material_overrides']=len(meshes.changes)
    for kind, mapping in symbols.items():
        for name in mapping.values():
            category='particle' if kind=='pdxparticle' else kind
            if len(name.encode('utf8')) > MAX_SYMBOL or (category, name) not in reopened.index:
                raise ValueError('独立资源声明过长或无法回读 ' + name)
    from hio4_source_icons import resolve_designer_icon
    for line in (mod/'gfx/interface/equipmentdesigner/graphic_db').glob('*.txt'):
        data = line.read_text('utf-8-sig')
        for tokens in re.findall(r'\bicons\s*=\s*\{([^{}]*)\}',data):
            for value in tokens.replace('"','').split():
                resolve_designer_icon(reopened,value)
        for tokens in re.findall(r'\bmodels\s*=\s*\{([^{}]*)\}',data):
            for value in tokens.replace('"','').split():
                roots.setdefault(value, 'pool')
    for name in entities.values():
        failures = reopened.resolve(dict(entity=name),reference_only=True,include_declarations=False)['unresolved']
        if failures:
            raise ValueError('独立资源回读失败 '+name+' · '+' / '.join(failures))
        check_infantry_states(reopened,name)
    host_graph=None
    for name in roots:
        if name in entities:
            continue
        # Rebuilt declarations must resolve in the output. A manual pool may
        # explicitly reference a host entity, never a donor-only declaration.
        check=reopened
        if reference and roots[name]=='pool' and ('entity',name) not in reopened.index:
            hosts=retained(project)
            if hosts:
                if host_graph is None:host_graph=SourceGraph(hosts[-1],hosts[:-1],asset_mode=True)
                check=host_graph
        found = check.resolve(dict(entity=name), reference_only=True, include_declarations=False)
        if found['unresolved']:
            raise ValueError('独立资源回读失败 '+name+' · '+' / '.join(found['unresolved']))
        check_infantry_states(check,name)
    renamed = {k:v for k,v in paths.items() if k!=v}
    renamed.update({k:min(v) for k,v in declarations_out.items() if k not in v})
    audit['event_chain']=verify_effects(reopened,entities.values())
    audit['private_max_bytes']={kind:max((len(v.encode()) for v in values.values()),default=0)
                                for kind,values in symbols.items()}
    from asset_conflicts import check_peers, enabled_folders, key_for
    peers,notes = enabled_folders(mod.name)
    peers = list(dict.fromkeys([*(p for p in peers if p not in base),
                               *(Path(p).resolve() for p in project.get('asset_peers',()))]))
    material_files=set(local_images.values())
    audit['external_mods']=check_peers(mod,reopened,inputs,peers,labels=labels.values(),
                                      materials=material_files)
    audit['material_basenames']=len(material_files)
    audit['warnings']=notes
    original_keys={key_for(k,n) for (k,n),rows in graph.index.items() if rows[0]['layer']<len(base)}
    for kind,name in reopened.index:
        if key_for(kind,name) in original_keys:
            raise ValueError('依赖中已有同名声明 '+name)
    # Public equipment keys intentionally override host artwork. Keep them
    # separate from private sprite renaming and include them in the manifest.
    manual={key:icon(path) for key,path in trace.get('manual_sprites',{}).items()}
    if manual:
        lines=['spriteTypes = {']
        for key,texture in sorted(manual.items()):
            if ('spritetype',key) in reopened.index:raise ValueError('作品中已有同名图标 '+key)
            resolve_designer_icon(reopened,texture)
            lines.append(' spriteType = { name = '+json.dumps(key)+' texturefile = '+json.dumps(texture)+' }')
        target=mod/'interface'/('zz_'+prefix+'_manual_icons.gfx')
        target.parent.mkdir(exist_ok=True)
        with target.open('x',encoding='utf8',newline='\n') as stream:
            stream.write('\n'.join([*lines,'}','']))
    report = dict(prefix=prefix, symbols=symbols, files=renamed, labels=labels,
                  mode='physical' if reference else 'standalone', physical_inputs=inputs, material_review=review,
                  model_names={u:semantic.stems[u] for u in layout.describe()['models']},
                  declaration_files={k:sorted(v) for k,v in declarations_out.items()},
                  texture_copies={k:v for k,v in extra.items() if v},
                  physical_layout=layout.describe(), name_audit=audit)
    if manual:report['manual_sprites']=manual
    if trace.get('source_variants'):
        report['source_variants']=[
            dict(entities={name:entities[token] for name,token in branch['entities'].items()},
                 files={rel:paths[token] for rel,token in branch['files'].items()})
            for branch in trace['source_variants']]
    (stage/'resource_map.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),'utf8')
    manifest = {p.relative_to(mod).as_posix():digest(p) for p in sorted(mod.rglob('*'))
                if p.is_file() and p.relative_to(mod).parts[0] in ('gfx','interface','sound','localisation')}
    (stage/'resource_manifest.json').write_text(json.dumps(manifest,indent=2),'utf8')
    return dict(prefix=prefix, renamed=len(renamed), declarations=sum(len(set(m.values())) for m in symbols.values()),
                files=len(manifest), name_audit=audit)
