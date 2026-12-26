"""On-demand preview for the active host equipment. No permanent project imports."""
from pathlib import Path
from functools import lru_cache
from decimal import Decimal, InvalidOperation
import base64,re
from native_fields import roots,read_nodes
from hio4_source_scan import scalar,fields
from hio4_tier_plan import catalog,host


def image(project,tag,code):
    keys=[f'GFX_{tag}_{code}_medium',f'GFX_{code}_medium',f'GFX_{tag}_{code}',f'GFX_{code}']
    lookup=sprites(tuple(roots(project)))
    return next((lookup[k] for k in keys if k in lookup),None)


@lru_cache(maxsize=2)
def sprites(sources):
    out={}
    for label,root in sources:
        for folder in ('interface/replace','interface'):
            for path in sorted((root/folder).glob('*.gfx')):
                # UTT stores air, helicopter and naval tech sprites outside Technologies.gfx.
                if 'technologies' not in path.stem.lower() and not path.stem.lower().startswith('ie_'):continue
                for group in read_nodes(path):
                    if str(group['key']).lower()!='spritetypes' or not isinstance(group['value'],list):continue
                    for n in group['value']:
                        if str(n['key']).lower()!='spritetype' or not isinstance(n['value'],list):continue
                        key=scalar(n['value'],'name')
                        tex=scalar(n['value'],'texturefile')
                        if key and tex:
                            from field_tree import block
                            out.setdefault(key,dict(key=key,texturefile=tex,tree=block(label,folder+'/'+path.name,n,'图标'),file=f"{label} · {folder}/{path.name} · L{n['line']}"))
    return out


def bitmap(sources,entry):
    if not entry:return None
    rel=entry['texturefile'].replace(chr(92),'/')
    if not rel.lower().startswith('gfx/') or '..' in rel or ':' in rel:return None
    for _,root in sources:
        try:
            path=(root/rel).resolve()
            if path.suffix.lower() not in ('.dds','.png') or not path.is_relative_to(root.resolve()) or not path.is_file():continue
            if path.stat().st_size>4*1024*1024:continue
            return dict(**entry,data=base64.b64encode(path.read_bytes()).decode())
        except OSError:continue
    return None


def main_image_slots(window):
    """Prefer the chassis itself. Some host layouts only provide an overlay slot."""
    images=[icon for icon in fields(window,'iconType') if isinstance(icon,list)
            and scalar(icon,'name') in ('equipment_image','equipment_image_overlay')]
    return sorted(images,key=lambda item:scalar(item,'name')!='equipment_image')


@lru_cache(maxsize=6)
def blueprint_index(sources,kind):
    """Resolve only designer image slots. Module overlays are not the chassis."""
    layouts, textures = {}, {}
    for _, root in sources:
        for folder in ('interface/replace', 'interface'):
            directory = root / folder
            for path in sorted((directory/'equipmentdesigner'/kind).glob('*.gui')):
                for group in fields(read_nodes(path), 'guiTypes'):
                    if not isinstance(group,list):continue
                    for window in fields(group,'containerWindowType'):
                        if not isinstance(window,list):continue
                        name = scalar(window,'name') or ''
                        if not name.startswith('equipment_designer_'):continue
                        for icon in main_image_slots(window):
                            sprite = scalar(icon,'spriteType')
                            if sprite:layouts.setdefault(name.removeprefix("equipment_designer_").lower(),sprite)
            for path in sorted(directory.glob('*.gfx')):
                if not any(part in path.stem.lower() for part in ('blueprint','designer')):continue
                for group in fields(read_nodes(path),'spriteTypes'):
                    if not isinstance(group,list):continue
                    for sprite in fields(group,'spriteType'):
                        if not isinstance(sprite,list):continue
                        name,tex=scalar(sprite,'name'),scalar(sprite,'texturefile')
                        if name and tex:textures.setdefault(name,dict(key=name,texturefile=tex))
    return layouts,textures


def blueprint_art(sources,tag,role,tier):
    if 'chassis' in role:kind,background='tanks','GFX_generic_tank_blueprint_background'
    elif 'airframe' in role:kind,background='planes','GFX_generic_plane_blueprint_background'
    elif 'ship_hull' in role:kind,background='ships','GFX_ship_view_bg'
    else:return {}
    layouts,textures=blueprint_index(sources,kind)
    vanilla=tuple((label,root) for label,root in sources if label=='原版')
    # Resolve both the sprite declaration and its texture without any mod layers.
    backdrop=bitmap(sources,textures.get(background))
    original=backdrop if vanilla==sources else bitmap(vanilla,blueprint_index(vanilla,kind)[1].get(background))
    layers=dict(backdrop=backdrop,vanillaBackdrop=original)
    base=tier.get('base') or tier['equipment']
    names=dict.fromkeys((tier['equipment'],role,base,re.sub(r'_\d+$','',base)))
    for name in names:
        for suffix in ('_'+tag.lower(),''):
            sprite=layouts.get(name.lower()+suffix)
            if sprite in textures:
                art=bitmap(sources,textures[sprite])
                if art:return dict(blueprint=art,**layers)
    return layers


def model_layers(project):
    """Installed, unpacked art only. Do not change import, script or export roots."""
    layers=tuple(roots(project))
    if host(project)!='vanilla' or len(layers)!=1:return layers
    game=layers[0][1]
    packs=[]
    from hio4_game_library import packages
    for path in packages(game.resolve()):
        if not re.match(r'dlc[0-9]{3}',path.name,re.I):continue
        if not (path/'gfx/entities').is_dir() and not (path/'gfx/interface/equipmentdesigner/graphic_db').is_dir():continue
        if any(path.glob('*.dlc')):
            packs.append((path.relative_to(game.resolve()).as_posix(),path))
    return layers+tuple(packs)


@lru_cache(maxsize=128)
def pool_nodes(file,version):
    return read_nodes(file)


@lru_cache(maxsize=1024)
def entity_names(file,version):
    try:raw=file.read_bytes()
    except OSError:return ()
    return tuple(m[1].decode('ascii') for m in re.finditer(
        rb'(?m)(?:^|{)\s*name\s*=\s*"?([a-zA-Z0-9_.-]+_entity)\b',raw))


def declarations(folder,sub,nested,watched=None):
    # A mod can organise its units by type in subdirectories. Do not follow
    # junctions to unrelated trees or expand every installed DLC while scrolling.
    root=folder/sub
    if not root.is_dir():return
    todo=[root]
    while todo:
        path=todo.pop()
        if not path.resolve().is_relative_to(folder.resolve()):continue
        if watched is not None:watched[str(path)]=stamp(path)
        for p in path.iterdir():
            if p.is_symlink() or getattr(p,'is_junction',lambda:False)():continue
            if nested and p.is_dir():todo.append(p)
            elif p.suffix.lower() in ('.asset','.gfx') and p.is_file():yield p


def pick(sources,tag,eq,unit,*,model_only=(),vanilla=False,trace=None):
    # Vanilla graphic_db/_documentation.info defines ordering BETWEEN pools.
    # A model array inside one pool is not an ordered default-model declaration.
    pool_order=0
    model_pools={}
    options={'models':{},'icons':{}}
    seen=set()
    for layer,root in tuple(sources)+tuple(model_only):
        models_only=(layer,root) in model_only
        for file in sorted((root/'gfx/interface/equipmentdesigner/graphic_db').glob('*.txt')):
            if file.name.lower() in seen:continue
            seen.add(file.name.lower())
            # Keep large unrelated mod files out of the preview cache.
            if not models_only:
                try:
                    if eq.encode() not in file.read_bytes():continue
                except OSError:continue
            for country in pool_nodes(file,tuple(stamp(file) or ())):
                if country['key'] not in (tag,'default') or not isinstance(country['value'],list):continue
                for group in fields(country['value'],eq):
                    if not isinstance(group,list):continue
                    for pool in fields(group,'pool'):
                        pool_order+=1
                        if not isinstance(pool,list):continue
                        if any(n['key'] not in ('weight','models_weight','icons_weight','models','icons','sub_units') for n in pool):continue
                        units={v['value'] for x in fields(pool,'sub_units') if isinstance(x,list) for v in x if isinstance(v['value'],str)}
                        if units and unit not in units:continue
                        for kind,table in options.items():
                            if models_only and kind=='icons':continue
                            try:w=Decimal(scalar(pool,kind+'_weight') or scalar(pool,'weight') or '1')
                            except InvalidOperation:continue
                            if not w.is_finite() or w<=0:continue
                            national=country['key']==tag
                            rank=(national,w)
                            if vanilla and kind=='models':
                                rank=(w,national,file.name.casefold(),pool_order)
                            for block in fields(pool,kind):
                                if not isinstance(block,list):continue
                                for node in block:
                                    v=node['value']
                                    if node['key'] is None and isinstance(v,str) and (v not in table or rank>table[v]):
                                        table[v]=rank
                                        if trace is not None and kind=='models':
                                            trace[v]=dict(via='pool',file=file.name,layer=layer,line=node['line'],
                                                          weight=str(w),scope=country['key'],units=sorted(units))
                                        if vanilla and kind=='models' and rank not in model_pools:
                                            model_pools[rank]=dict(file=file.name,layer=layer,line=node['line'],
                                                                   weight=str(w),scope=country['key'])
    result={}
    for kind,table in options.items():
        if not table:continue
        top=max(table.values())
        names=[k for k,v in table.items() if v==top]
        if len(names)==1:result[kind]=names[0]
        else:
            result[kind+'_tie']=len(names)
            if kind=='models':result['models_candidates']=names
        if vanilla and kind=='models':result['models_pool']=model_pools[top]
    return result


def project_match(state,sources,eq,tag,production,technology):
    # A current deployment alone does not establish the host's original choice.
    src={r['source_uid']:Path(r['root_path']) for r in state.get('sources',[]) if r.get('root_path')}
    appearances={a['appearance_uid']:a for a in state.get('appearances',[])}
    roots={root for _,root in sources}
    exact=[]
    entities={}
    for m in state.get('models',[]):
        if m.get('deleted') or m.get('source_mesh_override') or m.get('reuse_model_uid'):continue
        recipe=m.get('source_recipe') or {}
        a=appearances.get(m.get('appearance_uid'),{})
        origin=Path(recipe['source_path']) if recipe.get('source_path') else src.get(a.get('source_uid'))
        if origin not in roots or a.get('texture_overrides'):continue
        entity=recipe.get('entity') or m.get('source_entity')
        if not entity:continue
        entities.setdefault(entity,[]).append(m)
        info=m.get('registration_record') or {}
        if not any(row.get('country')==tag and row.get('equipment')==eq for row in (m.get('source_inventory') or {}).get('memberships',[])):continue
        if origin!=sources[0][1] or info.get('国家')!=tag or (info.get('UTT原装备') or info.get('具体装备'))!=eq:continue
        def same(key,image):
            return image and info.get(key) and info[key].replace(chr(92),'/').casefold()==image['texturefile'].casefold()
        if same('原生产专属图标',production) or same('原科技图标候选',technology):
            exact.append(entity)
    return (exact[0] if len(set(exact))==1 else None),entities,src


def declared_field(sources,tier,research,field):
    folder,filename,group,code=(('common/technologies','tech_file','technologies','technology')
        if research else ('common/units/equipment','equipment_file','equipments','equipment'))
    filename=tier.get(filename)
    if not filename or Path(filename).name!=filename:return None
    for _,root in sources:
        path=root/folder/filename
        if not path.is_file():continue
        for entries in fields(read_nodes(path),group):
            if not isinstance(entries,list):continue
            for nodes in fields(entries,tier[code]):
                if isinstance(nodes,list):
                    return scalar(nodes,field) or (scalar(nodes,'entity') if field=='model' else None)
        break
    return None


def select_model(available,tag,q,t,research,declared,level,pool,vanilla,match=None):
    eq=t['equipment']
    def named(*names):
        for prefix in ((tag+'_','') if tag else ('',)):
            for name in names:
                if not name:continue
                key=prefix+name.removesuffix('_entity')+'_entity'
                if key in available:return key

    code=t['technology'] if research else eq
    direct=named(declared)
    if direct:
        result=dict(models=direct,via='declaration')
    elif match:
        result=dict(models=match,via='registry',viaRegistry=True)
    elif research and (candidate:=named(code)):
        result=dict(models=candidate,via='technology')
    elif pool.get('models') or pool.get('models_tie'):
        result={k:v for k,v in pool.items() if k.startswith('models')}
        result['via']='pool'
    else:
        sprite,unit=q.get('sprite'),q.get('unit')
        numbered=[]
        if vanilla and re.fullmatch(r'[0-9]+',str(level)):
            numbered=[f'{key}_{level}' for key in (sprite,unit) if key]
        candidate=named(eq,*numbered,sprite,unit)
        if candidate and numbered and candidate==named(*numbered):
            result=dict(models=candidate,via='visual',visualLevel=str(level))
        else:
            result=dict(models=candidate,viaSprite=True,via='sprite') if candidate else {}
    return result


def preview(project,q,state=None):
    tag=q.get('tag','')
    eq=q.get('equipment','')
    if not re.fullmatch('[A-Z0-9]{3}',tag):raise ValueError('国家代码无效')
    entry=next(((role,t) for role,r in catalog(host(project)).items() for t in r['tiers'] if t['equipment']==eq),None)
    if not entry:
        from special_positions import project_outputs
        special=project_outputs(project,eq).get(eq)
        if not special:raise ValueError('未登记的宿主装备')
        entry=(special['role'],special)
    role,t=entry
    sources=tuple(roots(project))
    if not sources:return {}
    state=state or {}
    prod=image(project,tag,eq)
    research_art=image(project,tag,t['technology'])
    tech=research_art or prod
    production_match,entities,src=project_match(state,sources,eq,tag,prod,None)
    research_match=project_match(state,sources,eq,tag,None,research_art)[0] if research_art else None
    layers=model_layers(project)
    vanilla=host(project)=='vanilla'
    trace={} if host(project)=='utt' else None
    pool=pick(sources,tag,eq,q.get('unit'),model_only=layers[len(sources):],vanilla=vanilla,trace=trace)
    level=declared_field(sources,t,False,'visual_level') if vanilla else None
    if level is None:level=t.get('level')
    available=set()
    # Read the visible host's entity identifiers once for both stages.
    for layer,root in layers:
        files=declarations(root,'gfx/entities',True) if not vanilla and layer!='原版' else (root/'gfx/entities').glob('*.asset')
        for file in files:
            available.update(entity_names(file,tuple(stamp(file) or ())))
    if trace is not None:
        # A derived chassis uses its base visual level, but the role's own sprite.
        # This is an alternative to inspect, never a claim about the runtime winner.
        base=t.get('base') or eq
        art_level=declared_field(sources,t,False,'visual_level')
        if art_level is None and base!=eq:
            art_level=declared_field(sources,dict(t,equipment=base),False,'visual_level')
        if art_level is None:art_level=level
        if re.fullmatch('[0-9]+',str(art_level)):
            for sprite in dict.fromkeys((q.get('sprite'),q.get('unit'))):
                if not sprite:continue
                for prefix in (tag+'_',''):
                    name=f'{prefix}{sprite}_{art_level}_entity'
                    if name in available:trace.setdefault(name,dict(via='visual',level=str(art_level),base=base,
                                                                   file=t.get('equipment_file',''),sprite=sprite))

    def choose(research):
        match=research_match if research else production_match
        declared=declared_field(sources,t,research,'model')
        result=select_model(available,tag,q,t,research,declared,level,pool,vanilla,match)
        if vanilla and result.get('models') and len(layers)>len(sources):
            result['artScope']='installed'
        if vanilla and role=='ship_hull_heavy' and q.get('unit')=='battleship':
            result['previewUnit']='battleship'
        if trace:
            choices={name:info for name,info in trace.items() if name in available}
            if choices:result['previewOptions']=choices
        candidates=entities.get(result.get('models'),[])
        if len(candidates)==1:result['libraryUid']=candidates[0]['model_uid']
        return result

    research_model=choose(True)
    production_model=choose(False)
    # Preserve the production result for older callers of interface_host_art.
    selected={**{k:v for k,v in pool.items() if k.startswith('icons')},**production_model,
              'researchModel':research_model,'productionModel':production_model}
    if not prod and selected.get('icons'):
        ref=selected['icons']
        prod=sprites(sources).get(ref) or dict(texturefile=ref,key=ref)
    def art(entry):
        if not entry:return None
        path=entry['texturefile'].replace(chr(92),'/').casefold()
        for _,root in sources:
            matches=[r for r in state.get('resources',[]) if src.get(r.get('source_uid'))==root and
                     (r.get('relative_path') or '').replace(chr(92),'/').casefold()==path and not r.get('deleted')]
            if matches and (root/matches[0]['relative_path']).is_file():
                return dict(**entry,resource_uid=matches[0]['resource_uid'])
            if (root/entry['texturefile']).is_file():break
        return bitmap(sources,entry)
    return dict(tech=art(tech),production=art(prod),**selected,**blueprint_art(sources,tag,role,t))


def host_model(project,uid):
    from hio4_mesh_preview import preview_recipe
    entity=uid[len('@host:'):]
    if not re.fullmatch(r'[a-zA-Z0-9_.-]{1,240}',entity):raise ValueError('无效的宿主实体')
    paths=[str(path) for _,path in model_layers(project)]
    if not paths:raise ValueError('宿主目录未连接')
    return preview_recipe(dict(source_path=paths[0],dependency_roots=paths[1:],entity=entity,host_visible=True,lookup_version=2),graph_class=CurrentEntityGraph)

from hio4_preview_graph import PreviewGraph,stamp
from hio4_source_graph import game_resource_path,SourceGraph
from hio4_source_scan import walk


def preview_nodes(path):
    nodes=read_nodes(path)
    if nodes or path.suffix.lower()!='.gfx':return nodes
    # Some installed plane packs omit only the final objectTypes brace.
    # Never recover a partial mesh, or relax parsing during import/export.
    from hio4_source_scan import parse
    try:
        blocks=parse(path.read_text('utf-8-sig')+'\n}')
    except (OSError,ValueError,RecursionError):
        return []
    if len(blocks)!=1 or blocks[0]['key']!='objectTypes':return []
    entries=blocks[0]['value']
    if not isinstance(entries,list) or any((item['key'] or '').lower()!='pdxmesh'
            or not isinstance(item['value'],list) for item in entries):return []
    return blocks


class CurrentEntityGraph(PreviewGraph):
    """Resolve just the requested entity/mesh. Never index whole DLC trees while scrolling."""
    def _load(self,root,rank):
        if not hasattr(self,'files_by_root'):
            self.files_by_root=[]
            for folder in [root,*self.dependencies]:
                for sub in ('gfx/entities','gfx/models'):
                    path=folder/sub
                    self.watched[str(path)]=stamp(path)
                    nested=folder==root and not (folder/'hoi4.exe').is_file() and not (folder/'hoi4').is_file()
                    if path.is_dir():self.files_by_root.append((folder,sorted(declarations(folder,sub,nested,self.watched))))

    def definition(self,kind,name):
        if (kind,name) in self.definition_cache:return self.definition_cache[kind,name]
        if not name or kind not in ('entity','pdxmesh','animation'):raise ValueError('无效的宿主模型引用')
        for i,(folder,files) in enumerate(self.files_by_root):
            if kind=='animation' and (folder/'hoi4.exe').is_file():
                files=[*files,*declarations(folder,'gfx/models/units',False,self.watched)]
            for p in files:
                if p in self.loaded or not p.resolve().is_relative_to(folder):continue
                if name.encode() not in p.read_bytes():continue
                self.loaded.add(p)
                self.watched[str(p)]=stamp(p)
                for n in walk(preview_nodes(p)):
                    node_kind=(n['key'] or '').lower()
                    if node_kind not in ('entity','pdxmesh','animation') or not isinstance(n['value'],list):continue
                    k=scalar(n['value'],'name')
                    if k:self.index.setdefault((node_kind,k),[]).append(dict(layer=100000-i,path=str(p),relative=p.relative_to(folder).as_posix(),kind=node_kind,name=k,node=n))
            if (kind,name) in self.index:break
        return SourceGraph.definition(self,kind,name)

    def fallback_roots(self):
        # Only search the host layers that participated in this preview.
        yield from self.dependencies

    def file(self,raw,context=None):
        if not raw:raise ValueError('宿主缺少网格路径')
        rel,full=game_resource_path(raw)
        keys=([Path(context).parent/rel] if context and not full else [])+[Path(rel)]
        for root in [self.source,*self.dependencies]:
            for key in keys:
                path=(root/key).resolve()
                if path.is_relative_to(root) and path.is_file():
                    self.used[str(path)]=stamp(path)
                    return dict(path=str(path),relative=key.as_posix())
        if not full and '/' not in rel and rel.lower().endswith(('.dds','.tga')):
            # Shared track materials often live next to tanks, not the vehicle mesh.
            # PreviewGraph checks identical content and rejects conflicting basenames.
            return super().file(raw,context)
        raise ValueError('找不到宿主文件 '+rel)

