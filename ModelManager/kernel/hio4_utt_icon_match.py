"""Trace UTT's unpatched graphic database, technology tiers and production sprites."""
from collections import defaultdict
from functools import lru_cache
from pathlib import Path
from uuid import uuid4
import hashlib,re
from hio4_defaults import production_key


def trace(state, root, evidence=None):
    root=Path(root).resolve()
    if evidence is None:
        evidence={}
        read_catalog(state,evidence)
    roles=evidence['roles']
    assets=evidence['assets']
    defs=evidence['definitions']
    @lru_cache(None)
    def entity(key):
        visited=set()
        while key in assets and assets[key][0]:
            if key in visited:return None
            visited.add(key)
            key=assets[key][0]
        return key

    @lru_cache(None)
    def sprite(key):
        choices={}
        for raw,file,line in defs.get(key.lower(),[]):
            if not raw.lower().startswith('gfx/') or not raw.lower().endswith('.dds'):continue
            f=(root/raw).resolve()
            if not f.is_relative_to(root) or not f.is_file():continue
            with f.open('rb') as stream:
                if stream.read(4)!=b'DDS ':continue
            choices[raw.lower()]=(raw,file,line)
        if len(choices)==1:return next(iter(choices.values()))
        return ('','','')

    links=defaultdict(set)
    pool=defaultdict(set)
    pool_keys=defaultdict(set)
    for tag,h,models,icons,weight,units,file,line in evidence['pools']:
        if h not in roles:continue
        for model in models:
            if entity(model):links[tag,entity(model)].add(h)
        for token in icons:
            path=sprite(token)[0] if token.lower().startswith('gfx_') else token
            if not path:continue
            if token.lower().startswith('gfx_') and not units and not models:
                pool_keys[tag,h].add(token)
            for model in models or ['']:
                pool[tag,h].add((entity(model),path.lower()))
    def alias(tag,h):
        _,_,sp,_,_,_,level=roles[h]
        k=f'{tag}_{sp}_{level}_entity'
        return entity(k) if k in assets else None

    existing=defaultdict(list)
    for i in state['icons']:existing[i['model_uid']].append(i['relative_path'])
    def norm(text):return re.sub('[^a-z0-9]','',text.lower())
    def agrees(m,path):
        # Only corroborate a registered sprite, never search the DDS directory.
        stem=re.sub(r'_icon(?:_[a-f0-9]+_r\d+)?$','',Path(path).stem.lower())
        parts=stem.split('_')
        names={norm(m.get('name_en','')),norm(m['registration_record'].get('型号','')),
               norm(m['registration_record'].get('署名表原名',''))}
        return any(len(n)>=3 and n in names for start in (0,1)
                   for end in range(start+1,len(parts)+1)
                   if (n:=norm(''.join(parts[start:end]))))
    def tier_image(path):
        return bool(re.fullmatch(r'gfx/interface/technologies/(?:[a-z0-9]{3}/)+(?:[a-z0-9_]+/)*[a-z_]+[0-9]+[a-z]*\.dds',path,re.I))
    rows=[]
    for m in state['models']:
        r=m.get('registration_record') or {}
        if m.get('deleted') or not r or m.get('author')!='UTT':continue
        tag=m.get('recipient_tag')
        e=entity(m.get('source_entity'))
        h=r.get('具体装备')
        uid=m['model_uid']
        row=dict(uid=uid,tag=tag,model=m['name_en'],source=e,assigned=h,existing=' | '.join(existing[uid]))
        rows.append(row)
        if h not in roles or not e or tag=='GEN':
            row.update(status='无具体科技链');continue
        role=roles[h][1]
        # Check each original numbered equipment before considering the remapped tier.
        hosts=[item for item in links[tag,e] if roles[item][1]==role]
        hosts.extend(k for k in roles if roles[k][1]==role and alias(tag,k)==e)
        hosts=sorted(set(hosts),key=lambda k:(k!=h,roles[k][3],k))
        row['originals']=' | '.join(hosts)
        candidates=[]
        for item in hosts or [h]:
            base,_,sp,year,tf,te,vl=roles[item]
            primary=alias(tag,item)
            registered=item in links[tag,e] or item in links['default',e]
            direct=primary==e
            keys=[production_key(tag,item),production_key(tag,te),production_key(tag,base)]
            variant=evidence.get('variants',{}).get(item)
            derived=[production_key(tag,variant)] if variant and production_key(tag,variant) not in keys else []
            extra=derived+sorted(pool_keys[tag,item]-set(keys+derived))
            keys+=extra
            paths=[sprite(k)[0] for k in keys]
            info=dict(host=item,technology=te,year=year,alias=primary,production=paths[0],tech_icon=paths[1],base_icon=paths[2],pool_icons=' | '.join(paths[3:]))
            if 'host' not in row:row.update(info)
            if not (registered or direct):continue
            for index,key in enumerate(keys):
                path,file,line=sprite(key)
                if not path:continue
                paired=(e,path.lower()) in pool[tag,item]
                matched=agrees(m,path)
                # Generic tier artwork can be shared only when the original
                # visual alias resolves to this exact entity for this role.
                tier_art=tier_image(path)
                pool_match=('',path.lower()) in pool[tag,item]
                if paired:rank=5
                elif matched and (direct or item==h) and (index==0 or not any(owner and owner!=e and image==path.lower() for owner,image in pool[tag,item])):rank=4
                elif direct and tier_art and (index==0 or pool_match or item==base):
                    if any(owner and owner!=e and image==path.lower() for owner,image in pool[tag,item]):continue
                    rank=3
                else:continue
                reason=('派生设计' if key in derived else '原底盘池' if index>=3 else ['生产','科技','母型'][index])+{5:'键 · 原池明确绑定',4:'键 · 原登记同名',3:'键 · 原视觉实体一致'}[rank]
                candidates.append(((rank,item==h,-([0,2,3][index] if index<3 else 1),-year),dict(info,reason=reason,key=key,file=file,line=line,path=path)))
        if candidates:
            score,top=max(candidates,key=lambda v:v[0])
            if len({v['path'].lower() for k,v in candidates if k==score})==1:
                row.update(top)
        row['status']='保留原绑定' if row['existing'] else ('可补齐' if row.get('path') else '待核实')
    # UTT often reuses a national model in another country's numbered pool.
    # Require the exact same entity and a single specific sprite, never a generic tech drawing.
    specific=defaultdict(dict)
    for row in rows:
        if row.get('path') and not tier_image(row['path']) and row['source'] and row.get('reason','').endswith(('同名','明确绑定')):
            specific[row['source']][row['path'].lower()]=row
    for row in rows:
        if row['status'] not in ('待核实','可补齐') or not row.get('originals') or (row.get('path') and not tier_image(row['path'])):continue
        matches=specific[row['source']]
        if len(matches)==1:
            donor=next(iter(matches.values()))
            if donor['technology']!=row['technology'] and donor['host']!=row['host']:continue
            row.update({k:donor[k] for k in ('path','key','file','line')})
            row.update(reason='同一原实体 · 原生产或科技绑定',reference=donor['tag']+' '+donor['host'],status='可补齐')
    return rows


def fill(state,root,rows):
    root=Path(root).resolve()
    models={m['model_uid']:m for m in state['models']}
    src=next(x for x in state['sources'] if '3413890094' in x['name'])
    source=src['source_uid']
    resources={r['relative_path'].lower():r for r in state['resources'] if r['source_uid']==source}
    used={i['model_uid'] for i in state['icons'] if i.get('model_uid')}
    count=0
    for row in rows:
        uid=row['uid']
        if uid in used or row['status']!='可补齐':continue
        m=models[uid]
        r=m['registration_record']
        path=row['path']
        file=(root/path).resolve()
        if not file.is_relative_to(root) or not file.is_file():continue
        data=file.read_bytes()
        if not data.startswith(b'DDS '):continue
        sha=hashlib.sha256(data).hexdigest()
        resource=resources.get(path.lower())
        if resource and resource['sha256']!=sha:
            row['status']='已有资源内容变化';continue
        if not resource:
            resource=dict(resource_uid=str(uuid4()),source_uid=source,
                          relative_path=path,original_path=str(src['root_path']).rstrip('/\\')+'/'+path,
                          file_type='texture',usage='icon',size=len(data),sha256=sha)
            resources[path.lower()]=resource
            state['resources'].append(resource)
        path=resource['relative_path']
        main=r.get('类别')=='高段默认'
        state['icons'].append(dict(icon_uid=str(uuid4()),
            family_uid=m['family_uid'],model_uid=uid,source_uid=source,resource_uid=resource['resource_uid'],
            game_tag=row['tag'],archetype=r['定位'],equipment=row['assigned'],service_year=int(r['科技年']),
            enabled=True,auto_binding=True,add_to_pool=True,default_for_chassis=False,relative_path=path,
            origin=dict(file=row['file'],line=row['line'],icon=row['key'],equipment=row['host'],technology=row['technology']),
            icons_weight='1' if main else '0.001',weight='10000' if main else '101'))
        r.update(设计器图标=path,原底盘图标来源=row.get('reference') or row['host'],图标依据=row['reason'],原图标键=row['key'],原图标出处=f"{row['file']}#{row['line']}")
        used.add(uid)
        count+=1
    return count




# Native MTG hull sprites and their non-MTG counterparts share these textures.
SHIP_SPRITES={
    'ship_hull_super_carrier_entity': ('ship_hull_carrier','GFX_ship_hull_carrier_modern_medium'),
    'ship_hull_modern_super_battleship_entity': ('ship_hull_heavy','GFX_ship_hull_heavy_modern_medium'),
}

def bind_game_ships(state,game):
    if not game:return 0
    root=Path(game).resolve()
    gfx=root/'interface/Technologies.gfx'
    if not gfx.is_file():return 0
    text=gfx.read_text('utf-8-sig',errors='replace')
    existing={i.get('model_uid') for i in state['icons']}
    added=0
    for m in state['models']:
        uid=m['model_uid']
        reg=m.get('registration_record') or {}
        entity=m.get('source_entity')
        if uid in existing or m.get('deleted') or entity not in SHIP_SPRITES:continue
        hull,key=SHIP_SPRITES[entity]
        if reg.get('类别')!='海军通用池' or reg.get('船体族')!=hull:continue
        rel='gfx/interface/technologies/'+entity.removesuffix('_entity')+'.dds'
        match=re.search(r'(?im)^\s*name\s*=\s*"'+re.escape(key)+r'"[^\n]*\n\s*texturefile\s*=\s*"'+re.escape(rel)+'"',text)
        file=(root/rel).resolve()
        if not match or not file.is_relative_to(root) or not file.is_file():continue
        data=file.read_bytes()
        if not data.startswith(b'DDS '):continue
        source=m['source_uid']
        digest=hashlib.sha256(data).hexdigest()
        resource=next((r for r in state['resources'] if r['source_uid']==source and r['relative_path']==rel),None)
        if resource and resource['sha256']!=digest:continue
        if not resource:
            portable=next(s for s in state['sources'] if s['source_uid']==source)['root_path']=='@game'
            resource=dict(resource_uid=str(uuid4()),source_uid=source,relative_path=rel,usage='icon',
                file_type='texture',size=len(data),sha256=digest,original_path='@game/'+rel if portable else str(file))
            state['resources'].append(resource)
        line=text.count('\n',0,match.start())+1
        state['icons'].append(dict(icon_uid=str(uuid4()),model_uid=uid,family_uid=m['family_uid'],
            source_uid=source,resource_uid=resource['resource_uid'],relative_path=rel,game_tag='GEN',
            archetype=hull,equipment=hull+'_modern',enabled=True,add_to_pool=True,default_for_chassis=False,
            auto_binding=True,weight=reg['weight'],icons_weight='0.001',
            origin=dict(file='interface/Technologies.gfx',line=line,icon=key)))
        reg.update(设计器图标=rel,图标依据='原版现代舰体',原图标键=key,原图标出处=f'interface/Technologies.gfx#{line}')
        added+=1
    return added


def shared_ship_icon(state,hull,entities):
    if not (state['project'].get('model_import') or {}).get('add_icons',True):return ''
    models={m['model_uid']:m for m in state['models'] if not m.get('deleted')}
    for icon in state['icons']:
        m=models.get(icon.get('model_uid'),{})
        entity=m.get('source_entity')
        if entity not in entities or entity not in SHIP_SPRITES or SHIP_SPRITES[entity][0]!=hull:continue
        if not icon.get('enabled',True) or not icon.get('add_to_pool',True):continue
        path='gfx/interface/technologies/'+entity.removesuffix('_entity')+'.dds'
        if icon.get('relative_path')==path:return path
    return ''

import json

def read_catalog(state,evidence):
    pr=state['project']
    G=Path(pr['game_root'])
    U=Path(pr['model_import']['host_path'])
    from hio4_portable import valid_utt
    from hio4_game_install import valid_game_root
    if not valid_utt(U):raise ValueError('请选择 UTT 3.0 的 Steam 目录 3413890094')
    DB=Path('gfx/interface/equipmentdesigner/graphic_db')
    majors='USA SOV GER ENG FRA ITA JAP CHI PRC'.split()
    def read(p):return p.read_bytes().decode('utf-8-sig',errors='replace')
    pat=re.compile(r'#[^\r\n]*|"(?:\\.|[^"\\])*"|([^\s{}="#<>!]+)\s*=\s*\{|[{}]')
    class Node:
     def __init__(self,k,m):self.k=k;self.a=m.start();self.i=m.end();self.cs=[]
     def sub(self,k):return next((x for x in self.cs if x.k==k),None)
     def body(self,s):return s[self.i:self.b-1]
     def src(self,s):return s[self.a:self.b]
     def text(self,s):
      i=self.i;parts=[]
      for x in self.cs:parts.append(s[i:x.a]);i=x.b
      return re.sub('#[^\n]*','', ''.join(parts)+s[i:self.b-1])
     def data(self,s):return dict(re.findall(r'([\w.-]+)\s*=\s*"?([^"\s{}#]+)',self.text(s)))
     def ls(self,s,k):
      x=self.sub(k)
      return re.findall(r'[^\s{}"]+',re.sub('#[^\n]*','',x.body(s))) if x else []
    def parse(s):
     top=[];st=[]
     for m in pat.finditer(s):
      if m[0][0] in '#"':continue
      if m[0]=='}':
       if not st:continue
       st.pop().b=m.end()
      else:
       x=Node(m[1] or '',m)
       (st[-1].cs if st else top).append(x);st.append(x)
     for x in st:x.b=len(s)
     return top
    def walk(xs):
     for x in xs:
      yield x
      yield from walk(x.cs)
    def files(folder,pat='*.txt'):return sorted((U/folder).glob(pat),key=lambda p:p.name.lower())
    eq={};tech=defaultdict(list);assets={};overrides=set();pools=[];langs={};sprites={}
    for f in files('common/units/equipment'):
     s=read(f)
     for t in parse(s):
      if t.k!='equipments':continue
      for x in t.cs:
       a=x.data(s);eq[x.k]=(f.name,a)
    special=set()
    for f in files('common/technologies'):
     s=read(f)
     for t in parse(s):
      if t.k!='technologies':continue
      for x in t.cs:
       if x.data(s).get('is_special_project_tech')=='yes':special.add((f.name,x.k))
       for k in x.ls(s,'enable_equipments'):tech[k].append((f.name,x.k,x.data(s).get('start_year','')))
    for f in files('common/units'):
     s=read(f)
     for t in parse(s):
      if t.k=='sub_units':
       for x in t.cs:
        if x.sub('need'):sprites[x.k]=(x.data(s).get('sprite',x.k),list(x.sub('need').data(s)))
    for f in files('gfx/entities','**/*.asset'):
     s=read(f)
     for x in parse(s):
      if x.k!='entity':continue
      a=x.data(s)
      # Only pure aliases may be flattened. A clone can replace mesh, states or attachments.
      if 'name' in a and a.get('clone') and (x.cs or set(a)-{'name','clone'}):
       overrides.add(a['name'])
      if 'name' in a:assets[a['name']]=(a.get('clone',''),str(f.relative_to(U)).replace('\\','/'))
    for f in files(DB):
     s=read(f)
     for tag in parse(s):
      for host in tag.cs:
       for x in host.cs:
        if x.k!='pool':continue
        a=x.data(s);pools.append((tag.k,host.k,x.ls(s,'models'),x.ls(s,'icons'),a.get('weight','1'),' '.join(x.ls(s,'sub_units')),f.name,s.count('\n',0,x.a)+1))
    if evidence is not None:
     evidence['definitions']=defaultdict(list)
    for f in files('interface','**/*.gfx'):
     s=read(f)
     if evidence is not None:
      clean=re.sub(r'#[^\r\n]*','',s)
      for block in re.finditer(r'(?is)\bspritetype\s*=\s*\{([^{}]*)\}',clean):
       fields={k.lower():v for k,v in re.findall(r'(\w+)\s*=\s*"?([^"\s{}]+)',block[1])}
       name=fields.get('name','').lower()
       if name and fields.get('texturefile') and fields.get('noofframes','1')=='1':
        evidence['definitions'][name].append((fields['texturefile'].replace('\\','/'),f.relative_to(U).as_posix(),clean.count('\n',0,block.start())+1))
    for lang in ['english','simp_chinese']:
     dic={}
     for f in files('localisation/'+lang,'**/*.yml'):
      dic.update(re.findall(r'(?m)^\s*([\w.-]+):\d*\s*"([^"]+)"',read(f)))
     langs[lang]=dic
    FAM={'modern_tank_chassis':'modern_armor','heavy_tank_chassis':'heavy_armor','light_tank_chassis':'light_armor','medium_tank_chassis':'medium_armor','para_tank_chassis':'medium_armor','wheeled_tank_chassis':'medium_armor','super_heavy_tank_chassis':'heavy_armor','amphibious_tank_chassis':'amphibious_armor','helicopter_airframe':'helicopter_fighter','helicopter_naval_airframe':'helicopter_nav_bomber','mechanized_equipment':'mechanized','amechanized_equipment':'mechanized','heavy_mechanized_equipment':'mechanized','armored_car_equipment':'armored_car','motorized_equipment':'motorized','motorized_rocket_equipment':'motorized','amphibious_mechanized_equipment':'amphibious_mechanized','transport_helicopter_equipment':'infantry','small_plane_airframe':'fighter','cv_small_plane_airframe':'cv_fighter','medium_plane_airframe':'tac_bomber','large_plane_airframe':'strat_bomber'}
    dups={}
    role_sources={}
    variants={}
    for xfile in ['x_tank_chassis.txt','x_plane_airframes.txt']:
     s=read(U/'common/units/equipment'/xfile)
     for x in parse(s)[0].cs:
      if x.sub('variant_name'):variants.update(x.sub('variant_name').data(s))
      parent=x.data(s).get('archetype')
      if parent not in FAM or x.data(s).get('only_duplicate_archetype')=='yes':continue
      matches=[(u,sp) for u,(sp,need) in sprites.items() if x.k in need and 'support' not in u]
      if matches:
       dups[x.k]=parent
       role_sources[x.k]=xfile
       FAM[x.k]=matches[0][1]
    roles={}
    for h,(f,d) in eq.items():
     family=d.get('archetype')
     if family not in FAM or family in dups or not re.fullmatch(family+r'_\d+',h):continue
     if not tech.get(h):continue
     entry=next((v for v in tech[h] if v[0] in ('NSB_armor.txt','bba_air_techs.txt')),tech[h][0])
     if not entry[2].isdigit():continue
     for role in [family]+[t for t,v in dups.items() if v==family]:
      k=h.replace(family,role,1)
      roles[k]=(h,role,FAM[role],int(entry[2]),entry[0],entry[1],d.get('visual_level',''))
    if evidence is not None:
     catalog={}
     for equipment,(base,role,sprite,year,tech_file,technology,level) in sorted(roles.items()):
      family=eq[base][1]['archetype']
      entry=catalog.setdefault(role,dict(family=family,sprite=sprite,tiers=[]))
      entry['tiers'].append(dict(year=year,technology=technology,equipment=equipment,base=base,
          parent=eq[base][1].get('parent',''),level=level,tech_file=tech_file,equipment_file=eq[base][0]))
     for row in catalog.values():row['tiers'].sort(key=lambda t:(t['year'],t['equipment']))
     if evidence is not None:evidence.update(pools=pools,assets=assets,roles=roles,variants={h:variants.get(h) or d.get('derived_variant_name') or d.get('variant_name') for h,(_,d) in eq.items()}|variants)
