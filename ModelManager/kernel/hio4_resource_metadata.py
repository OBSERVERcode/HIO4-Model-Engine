"""Infer unambiguous resource metadata; preserve material/animation declarations."""
import hashlib
import re
from pathlib import Path
from hio4_core import new_uid
from hio4_game import _balanced
from hio4_symbols import author_namespace

def blocks(text,kind):
    text=re.sub(r'"(?:\\.|[^"\\])*"|#[^\n]*',lambda m:m.group() if m.group().startswith('"') else ' '*len(m.group()),text)
    result={}
    for match in re.finditer(r'\b'+kind+r'\s*=\s*\{',text):
        declaration,_=_balanced(text,match.start())
        name=re.search(r'\bname\s*=\s*"([^"\n]+)"',declaration)
        if name:result[name.group(1)]=declaration
    return result

def discover_companions(paths):
    result=list(paths)
    for raw in paths:
        mesh=Path(raw)
        if not mesh.is_file() or mesh.suffix.lower()!='.mesh':continue
        result.extend(str(f) for f in mesh.parent.iterdir() if f.is_file() and f.suffix.lower() in ('.dds','.tga','.anim','.asset','.gfx'))
        gfx=next((p for p in mesh.parents if p.name.lower()=='gfx'),None)
        if gfx:
            names=[]
            for file in (gfx/'entities').glob('*.gfx'):
                text=file.read_text('utf-8-sig',errors='replace')
                selected={k:v for k,v in blocks(text,'pdxmesh').items() if mesh.name in v}
                if selected:result.append(str(file));names.extend(selected)
            for file in (gfx/'entities').glob('*.asset'):
                text=file.read_text('utf-8-sig',errors='replace')
                if any(re.search(r'\bpdxmesh\s*=\s*"'+re.escape(name)+r'"',text) for name in names):result.append(str(file))
    return list(dict.fromkeys(result))

def infer_metadata(state,source,appearance,config,binding):
    root=Path(source['root_path']);rows=[r for r in state['resources'] if r['source_uid']==source['source_uid']]
    entities={};meshes={};warnings=[]
    # Imported declarations are source metadata. The builder emits its own selected .asset/.gfx.
    for row in rows:
        if row['file_type'] not in ('entity','mesh_definition'):continue
        path=root/row['relative_path'];text=path.read_text('utf-8-sig',errors='replace')
        def relocate(match):
            original=match.group(1).replace('\\','/')
            if (root/original).is_file():return match.group()
            candidates=[r for r in rows if Path(r['original_path']).name==Path(original).name]
            return '"'+candidates[0]['relative_path']+'"' if len(candidates)==1 else match.group()
        text=re.sub(r'"([^"\r\n]+\.(?:mesh|dds|tga|anim))"',relocate,text,flags=re.I)
        if text!=path.read_text('utf-8-sig',errors='replace'):
            path.write_text(text,'utf-8');row['sha256']=hashlib.sha256(path.read_bytes()).hexdigest();row['size']=path.stat().st_size
        entities.update(blocks(text,'entity'));meshes.update(blocks(text,'pdxmesh'))
    mesh_rows=[r for r in rows if r['file_type']=='mesh']
    if not binding.get('source_mesh') and len(mesh_rows)==1:binding['source_mesh']=mesh_rows[0]['relative_path']
    selected_mesh=binding.get('source_mesh')
    mesh_names=[k for k,v in meshes.items() if selected_mesh and '"'+selected_mesh+'"' in v]
    if not mesh_names and len(meshes)==1:mesh_names=list(meshes)
    entity=binding.get('source_entity')
    candidates=[k for k,v in entities.items() if any(re.search(r'\bpdxmesh\s*=\s*"'+re.escape(name)+r'"',v) for name in mesh_names)]
    if entity not in entities:entity=candidates[0] if len(candidates)==1 else next(iter(entities)) if len(entities)==1 else None
    appearance['detected_entities']=list(entities)
    appearance['animation_resource_uids']=[r['resource_uid'] for r in rows if r['file_type']=='animation']
    for slot,pattern in [('diffuse',r'(diff|diffuse|albedo|color)(?:_\d+)?$'),('normal',r'(normal|norm|_n)(?:_\d+)?$'),('specular',r'(spec|specular|_s)(?:_\d+)?$')]:
        candidates=[r for r in rows if r['file_type']=='texture' and re.search(pattern,Path(r['relative_path']).stem,re.I)]
        if len(candidates)==1:appearance.setdefault('file_slots',{}).setdefault(slot,candidates[0]['resource_uid'])
    slug=re.sub(r'[^A-Za-z0-9_]+','_',config.get('symbol_slug') or source['name']).strip('_') or 'model'
    stem=f"{author_namespace(config.get('author'))}_{slug}_{source['source_uid'][:8]}"
    if entity or len(mesh_names)==1:
        alias=stem+'_entity'
        declaration=f'entity = {{ name = "{alias}" '+(f'clone = "{entity}"' if entity else f'pdxmesh = "{mesh_names[0]}"')+' }\n'
        path=root/'gfx/entities'/f'{stem}.asset';path.parent.mkdir(parents=True,exist_ok=True);path.write_text(declaration,'utf-8')
        record={'resource_uid':new_uid(),'source_uid':source['source_uid'],'relative_path':path.relative_to(root).as_posix(),'original_path':str(path),'file_type':'entity','generated':True,'sha256':hashlib.sha256(path.read_bytes()).hexdigest(),'size':path.stat().st_size}
        state['resources'].append(record);appearance['resource_uids'].append(record['resource_uid']);binding['source_entity']=alias
        appearance['resource_status']='metadata_detected'
        if not entity and appearance['animation_resource_uids']:
            appearance['resource_status']='needs_metadata';warnings.append('动画已批量登记，但没有原始状态配置；不能仅凭文件名确定播放状态、循环与速度。')
    else:
        appearance['resource_status']='needs_metadata'
        warnings.append('网格材质槽、着色器或实体选择尚不能确定；可补充原始声明目录，无需手工编写输出代码。')
    return warnings
