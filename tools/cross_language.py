"""B v1 cross-country front end. Leave the archived 026 runtime and JSON exporter intact."""
from decimal import Decimal
from hashlib import sha256
import json
from pathlib import Path
import re
import runpy

V26 = runpy.run_path(str(Path(__file__).resolve().parents[1]/'HIO4_Dual_Probe/v026/export_cross.py'))
DB = 'gfx/interface/equipmentdesigner/graphic_db/zzzz_h4_cross.txt'
FILTERS = {'意识形态':'ideologies', '图形文化':'cultures', '子单位':'sub_units'}
ALIASES = {v:k for k,v in FILTERS.items()} | {'limit':'限制','models':'模型','icons':'图标','weight':'权重'}
TARGET = '装备 国家 国家组 排除 作用域 权重 意识形态 图形文化 子单位 限制 '


def require(ok, msg):
    if not ok:
        raise ValueError(msg)


def many(value, pattern=V26['KEY'], *, empty=False, ordered=False):
    items = value if isinstance(value,list) else [value]
    require(items or empty, '分配名单或资源列表不能为空')
    result = [V26['token'](item, pattern) for item in items]
    require(ordered or len(set(result))==len(result), '列表成员重复')
    return result


def roots(row, groups, *, native=False):
    if 'scope' in row:
        require(not row.keys() & {'groups','countries','exclude'}, '作用域不能与国家、国家组或排除混用')
        require(row['scope'] in V26['CONTINENTS'] | {'default'} or
                native and re.fullmatch(r'FACTION_[A-Z][A-Z0-9]{2}',row['scope']), '未知原生作用域')
        return [row['scope']]
    countries = set(row.get('countries',[]))
    for group in row.get('groups',[]):
        require(group in groups, '未定义国家组 '+group)
        countries.update(groups[group])
    excluded = set(row.get('exclude',[]))
    require(excluded <= countries, '排除国家超出名单')
    require(countries-excluded, '没有接收国')
    return sorted(countries-excluded)


def native_value(key,value,loc):
    if key in ('models','icons'):
        items=many(value,r"[\w.+'-]+|gfx/[\w./+() '-]+\.(?i:dds|png|tga)",ordered=True,empty=True)
        require(all('..' not in item for item in items),loc+' 非法资源名')
        return items
    require(isinstance(value,str) and re.fullmatch(r'-?\d+(\.\d+)?',value),loc+' 无效原生权重')
    return value


def pool_clause(key,value):
    if isinstance(value,list):
        items=[json.dumps(s,ensure_ascii=False) if ' ' in s else s for s in value]
        value='{ '+' '.join(items)+' }'
    elif key=='limit':
        value='{ '+value+' }'
    return key+' = '+value


def compile_pools(blocks, library, origin, fields, weight):
    groups, models, deployments, native = {}, {}, [], []
    data = {'models':models, 'groups':groups, 'deployments':deployments}
    result = {'版本':1, '跨国':data, '原生池':native}
    tag = V26['TAG']
    for kind,b in blocks:
        if kind != '国家组':
            continue
        d = fields(b,'ID 国家')
        key = V26['token'](d.get('ID'))
        require(key not in groups, b.loc+' 重复国家组 '+key)
        groups[key] = many(d.get('国家'),tag)
    for kind,b in blocks:
        if kind == '国家组':
            continue
        managed = kind == '跨国'
        d = fields(b,TARGET+('型号 图标权重 选模换图 选模换名 保护输入 覆盖原版型号名 国家优先' if managed else '模型 图标 模型权重 图标权重 占位 保留重复'),
                   ALIASES|{'models_weight':'模型权重','icons_weight':'图标权重'})
        row = {}
        for key,field in [('国家','countries'),('国家组','groups'),('排除','exclude')]:
            if key in d:
                row[field] = many(d[key], V26['KEY'] if key=='国家组' else tag)
        if '作用域' in d:
            row['scope'] = V26['token'](d['作用域'])
        roots(row,groups,native=not managed)
        for key,field in FILTERS.items():
            if key in d:
                allowed = many(d[key],empty=True,ordered=not managed)
                if allowed or not managed:
                    row[field] = allowed
        if '限制' in d:
            row['limit'] = d['限制']
        if managed:
            mid = V26['token'](d.get('型号'))
            require(mid in library, b.loc+' 未定义型号 '+mid)
            model = library[mid]
            title = model.get('名称',{})
            if '键' in title:
                row['name_key']=V26['token'](title['键'],r'[A-Za-z0-9_]{1,160}')
                title={'简中':title['键'],'英文':title['键']}
            require('简中' in title and '英文' in title, b.loc+' 跨国联动需要显示名')
            models[mid] = dict(origin=model.get('来源国',origin),entity=model.get('实体'),
                               icon=model.get('图标'),zh=title['简中'],en=title['英文'])
            row['model'] = mid
            row['priority'] = int(100*Decimal(weight(d.get('权重',model.get('权重')),b.loc)))
            iw=d.get('图标权重',model.get('图标权重'))
            if iw is not None:
                row['icon_priority']=int(100*Decimal(weight(iw,b.loc)))
                require(100000<=row['icon_priority']<=299999,b.loc+' 图标权重须为 1000.00 至 2999.99')
            for label,key in [('选模换图','link'),('选模换名','follow'),('保护输入','protect'),
                              ('覆盖原版型号名','override_name'),('国家优先','country_first')]:
                if label in d:
                    require(d[label] in ('是','否'),b.loc+' 开关填是或否')
                    row[key]=d[label]=='是'
        else:
            labels={'模型':'models','图标':'icons','权重':'weight','模型权重':'models_weight','图标权重':'icons_weight'}
            for label,key in labels.items():
                if label in d:row[key]=native_value(key,d[label],b.loc)
            if '保留重复' in d:
                require(d['保留重复']=='是',b.loc+' 保留重复须填是')
                names={v:k for k,v in (ALIASES|{'models_weight':'模型权重','icons_weight':'图标权重'}).items()}
                order=[]
                for k,v in b.sequence:
                    key=names.get(k,k)
                    if key in labels.values():
                        order.append((key,native_value(key,v,b.loc)))
                    elif key in (*FILTERS.values(),'limit'):
                        order.append((key,row[key]))
                row['sequence']=order
            occupied=bool(row.get('models') or row.get('icons') or any(
                k in ('models','icons') and v for k,v in row.get('sequence',[])))
            require(d.get('占位')==('是' if not occupied else None),b.loc+' 仅无资源的原生池须显式声明占位 = 是')
        for eq in many(d.get('装备')):
            (deployments if managed else native).append(dict(row,equipment=eq))
    require(deployments or native,'缺少跨国分配或原生池')
    require(not library or deployments,'只有原生池时请直接引用已有资源')
    # Profiles are per receiving country. Scopes may reach any country.
    owners={}
    for d in deployments:
        owners.setdefault(d['equipment'],set()).update(['*'] if 'scope' in d else roots(d,groups))
    overlap=set()
    for d in native:
        tags=owners.get(d['equipment'])
        if tags and ('scope' in d or '*' in tags or tags.intersection(roots(d,groups,native=True))):
            overlap.add(d['equipment'])
    require(not overlap,'同装备混用可能被插件过滤，请统一使用原生池或联动分配 '+str(sorted(overlap)))
    render(result)  # Validate the actual 026 registry even for a check-only invocation.
    return result


def graphic_db(data, native, pool_transform=None):
    """Keep original pool order and icon order. The game performs native matching."""
    db = {}
    pools=[(row.get('scope',owner),row) for owner,row in assignments(data)]
    if pool_transform:
        pools=list(pool_transform(data,pools))
    pools.extend((owner,row) for row in native for owner in roots(row,data['groups'],native=True))
    for scope,row in pools:
        eq = row['equipment']
        parts = []
        if 'model' in row:
            mid = row['model']
            m = data['models'][mid]
            alias = f'H4M_H4X_{m["origin"]}_{mid}_{eq}_entity'
            parts.append('weight = '+format(Decimal(row['priority'])/100,'.2f'))
            if 'icon_priority' in row:
                parts.append('icons_weight = '+format(Decimal(row['icon_priority'])/100,'.2f'))
            row = dict(row,models=[alias])
            if m['icon']:
                row['icons']=[m['icon']]
        else:
            for field in ('weight','models_weight','icons_weight'):
                if field in row:parts.append(field+' = '+row[field])
        if 'limit' in row:
            parts.append('limit = { '+row['limit']+' }')
        for field in (*V26['FILTERS'],'models','icons'):
            if field in row:
                parts.append(pool_clause(field,row[field]))
        if 'sequence' in row:
            parts=[pool_clause(k,v) for k,v in row['sequence']]
        db.setdefault(scope,{}).setdefault(eq,[]).append('        pool = { '+' '.join(parts)+' }')
    lines = []
    for scope,entries in db.items():
        lines.append(scope+' = {')
        for eq,rows in entries.items():
            lines.extend(['    '+eq+' = {', *rows, '    }'])
        lines.append('}')
    return '\n'.join(lines)


def assignments(data):
    # Only managed equipment opts into strict fallback. Native pools stay untouched.
    direct=set()
    for row in data['deployments']:
        if 'scope' not in row:
            for tag in roots(row,data['groups']):
                if tag in row.get('countries',[]):direct.add((tag,row['equipment'],row['model']))
    for row in data['deployments']:
        if 'scope' in row:
            yield '*',row
            continue
        for tag in roots(row,data['groups']):
            if row.get('country_first') and tag not in row.get('countries',[]) and (tag,row['equipment'],row['model']) in direct:
                continue
            yield tag,row


def registry(data, profile_compiler=None):
    # Each native pool is independent. The plugin sees one selectable card per alias
    # even if several continents or conditional pools can return that card.
    cards,policies,keys,seen={},{},{},set()
    strict={r['equipment'] for r in data['deployments'] if r.get('country_first')}
    for row in data['deployments']:
        eq,mid=row['equipment'],row['model']
        alias='H4M_H4X_'+data['models'][mid]['origin']+'_'+mid+'_'+eq+'_entity'
        require(len(alias)<=180,'联动实体名超过插件长度限制 '+alias)
        policy=row.get('follow',True),row.get('protect',False),row.get('override_name',True)
        require(policies.setdefault(eq,policy)==policy,eq+' 的选模换名、保护输入和覆盖原版型号名须在各国一致')
        if 'name_key' in row:keys[alias[4:-7]]=row['name_key']
        signature=json.dumps(row,sort_keys=True)
        require(signature not in seen,'完全重复的跨国分配 '+eq)
        seen.add(signature)
    for owner,row in assignments(data):
        eq,mid=row['equipment'],row['model']
        alias='H4M_H4X_'+data['models'][mid]['origin']+'_'+mid+'_'+eq+'_entity'
        spec=(mid,eq,row['priority'],row.get('icon_priority',row['priority']),row.get('link',True))
        require(cards.setdefault((owner,alias),spec)==spec,owner+' 同一联动卡的权重或换图设置冲突 '+eq)
    plain=[]
    # v026 automatically appends * to every profile. With country-first rules
    # build the inherited profiles explicitly and isolate * during compilation.
    owners={owner for owner,_ in cards if owner!='*'}
    fallback=None
    if strict and owners and any(owner=='*' for owner,_ in cards):
        from itertools import product
        alphabet='ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789'
        fallback=next((a+b+c for a,b,c in product(alphabet[:26],alphabet,alphabet) if a+b+c not in owners),None)
        require(fallback,'国家表无可用的临时作用域')
        assigned={(owner,spec[1]) for (owner,_),spec in cards.items()}
        for (owner,alias),spec in list(cards.items()):
            if owner!='*':continue
            for tag in owners:
                if spec[1] in strict and (tag,spec[1]) in assigned:continue
                require(cards.setdefault((tag,alias),spec)==spec,tag+' 的继承联动卡冲突 '+alias)
    for (owner,alias),spec in cards.items():
        if not fallback and owner!='*' and ('*',alias) in cards:
            require(cards['*',alias]==spec,owner+' 与大洲或全球的同一联动卡设置冲突 '+alias)
            continue
        mid,eq,w,_,_=spec
        target={'countries':[owner]} if owner!='*' else ({'countries':[fallback]} if fallback else {'scope':'default'})
        plain.append(dict(target,model=mid,equipment=eq,priority=w))
    files=(profile_compiler or V26['compile_rules'])(dict(data,deployments=plain))
    # Re-share profiles after adding the optional manager columns, since owners
    # with identical six-column profiles can have different icon preferences.
    stamp,*index=files['hio4/owners.tsv'].splitlines()
    profiles={}
    owners=[stamp]
    for record in index:
        owner,key=record.split('\t')
        if owner==fallback:owner='*'
        lines=[]
        for line in files['hio4/'+key+'.tsv'].splitlines():
            alias=line.split('\t')[3]
            _,_,w,iw,link=cards.get((owner,alias)) or cards['*',alias]
            if w!=iw or not link:line+=f'\t{iw}\t{int(link)}'
            lines.append(line)
        owners.append(owner+'\t'+profiles.setdefault('\n'.join(lines),'p'+str(len(profiles))))
    files['hio4/owners.tsv']='\n'.join(owners)
    for content,key in profiles.items():files['hio4/'+key+'.tsv']=content
    for eq,(follow,protect,override) in sorted(policies.items()):
        if not override:files['hio4/designer_names.ini']+='\n'+eq+' = off'
        if not follow:files['hio4/designer_names.ini']+='\nfollow.'+eq+' = off'
        if protect:files['hio4/designer_names.ini']+='\nprotect.'+eq+' = on'
    if keys:
        for name,content in files.items():
            if name.endswith('.yml'):
                def replace(match):
                    key=keys.get(match[2])
                    return match[1]+'"$'+key+'$"' if key else match[0]
                files[name]=re.sub(r'^( (?:H4_PICK_)?(H4X_\w+):0 )".*"$',replace,content,flags=re.M)
    return files


def render(plan, *, profile_compiler=None, pool_transform=None):
    data, native = plan['跨国'], plan['原生池']
    if not data['deployments']:
        return {DB:graphic_db(data,native),
                'descriptor.mod':'name="HIO4 | Native pools"\ntags={ "Graphics" }\nsupported_version="1.20.*"'}
    # The plugin consumes visible aliases only. Never evaluate a trigger here.
    extra={'limit','link','follow','protect','override_name','icon_priority','name_key','country_first'}
    rows=data['deployments']
    simple=profile_compiler is None and pool_transform is None and not any(extra.intersection(row) for row in rows)
    owners={}
    for row in rows:
        prior=owners.setdefault((row['equipment'],row['model']),set())
        current={'*'} if 'scope' in row else set(roots(row,data['groups']))
        if prior and ('*' in prior|current or prior & current):
            simple=False
            break
        prior.update(current)
    files=V26['compile_rules'](data) if simple else registry(data,profile_compiler)
    if native or not simple:
        files[DB] = graphic_db(data,native,pool_transform)
        old = files['hio4/owners.tsv'].splitlines()[0]
        stamp = 'H4X_'+sha256(json.dumps(plan,sort_keys=True).encode()).hexdigest()[:20]
        for name in files:
            if name=='hio4/owners.tsv' or name.endswith('.yml'):
                files[name] = files[name].replace(old,stamp,1)
    return files


def export_pools(plan, dest):
    files = render(plan)
    dest = dest.resolve()
    managed = bool(plan['跨国']['deployments'])
    patch = dest/'mod'/('H4_Cross_026' if managed else 'H4_Native')
    dest.mkdir(parents=True,exist_ok=False)
    for rel,text in files.items():
        path = patch/rel
        path.parent.mkdir(parents=True,exist_ok=True)
        path.write_text(text+'\n','utf8',newline='\n')
    patch.with_suffix('.mod').write_text(files['descriptor.mod']+f'\npath="{patch.as_posix()}"\n','utf8')
    if managed:
        pointer = dest/'plugins/HIO4Names/cross_26.txt'
        pointer.parent.mkdir(parents=True)
        pointer.write_text((patch/'hio4').as_posix()+'\n','utf8')
    (dest/'appearance.json').write_text(json.dumps(plan,ensure_ascii=False,indent=2)+'\n','utf8')
