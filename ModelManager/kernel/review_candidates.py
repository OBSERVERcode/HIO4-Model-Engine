"""Bounded, optional review hints. Run after grouping, never as identity or export rules."""
from collections import defaultdict
from pathlib import PurePosixPath
import re

from original_routes import translated

LIMIT = 6
LANGS = ('english', 'simp_chinese')
FALLBACK = {'生产', '科研', '装备族', '特殊项目'}
GENERIC = set('gfx geo md md4 utt unit units model models frame icon icons designer generic default small large medium '
              'heavy light advanced basic modern main battle tank armor armour armored air plane fighter bomber infantry '
              'artillery equipment chassis vehicle motorized mechanized cavalry sprite alt version type level tech '
              'rifle weapon mesh entity diffuse normal texture original vanilla new old improved support ussr '
              'fascism democratic communism neutrality bfb desert snow winter brigade army soidler soldier riflemen '
              'left right long idle car armoured mg aa apc ifv mbt airframe destroyer bicycle western european '
              'helicopter scout recon transport jet naval advanced early late mid division plane ww2 dlc sup'.split())


def stem(raw):
    return PurePosixPath((raw or '').replace('\\', '/')).stem


def variable(raw, country):
    """Retain model spelling, including numeric suffixes. Drop registration boilerplate."""
    parts = re.split(r'[_\s]+', raw or '')
    parts = [p for p in parts if p and p.lower() not in GENERIC and p.upper()!=country
             and not re.fullmatch(r'(?:fighter|bomber|infantry|tank|armor|motorized|alt)\d+',p,re.I)]
    if not parts or len(parts)>6:return ''
    text = ' '.join(parts)
    if not re.search(r'[A-Za-z\u3400-\u9fff]', text) or len(text)>72:return ''
    if re.fullmatch(r'[A-Z]{3}( \d+)+',text) or re.fullmatch(r'[a-z]{3}(19|20)\d\d',text,re.I):return ''
    if len(parts[0])<=2 and not re.search(r'\d|[\u3400-\u9fff]',text):return ''
    return text


def codes(raw):
    # Full tokens only. T-34 and T34 match, M4 does not match M4A1.
    for match in re.finditer(r'(?<![a-z0-9])([a-z]{1,6})[-_ ]?(\d{1,4}[a-z0-9]*)(?![a-z0-9])',raw.lower()):
        prefix, suffix = match.groups()
        if prefix not in GENERIC and prefix not in ('md','gfx','alt','ver','lvl','dlc','tier','mod','mk','v'):
            yield prefix + suffix


def compatible(path, role, token):
    """Filter weak filename hits only. Never throw away an explicit registration."""
    key=path.lower()
    if not key.startswith(('gfx/interface/equipmentdesigner/','gfx/interface/equipment/','gfx/interface/technologies/')):return False
    if re.search(r'(^|[_/])(normal|diffuse|specular|spec|specularmap|mask|normalmap|albedo|modules?)([_.\/]|$)',key):return False
    air=any(word in role for word in ('plane','fighter','bomber','aircraft','helicopter','airframe'))
    armor=role in ('mbt','ifv','apc','armored_car','spg') or 'tank' in role
    if not air and re.search(r'/(air|aircraft|planes)/|/airplane_',key):return False
    if not armor and '/tanks/' in key and role in ('rifle','infantry','machine_gun','small_arms'):return False
    if air and re.search(r'/(land|tanks|armor|infantry)/',key):return False
    if armor:
        if re.search(r'/(infantry|artillery|weapons|armoured_car)/|_\d+mm_',key):return False
        if role.endswith('_tank') and role.split('_')[0] in ('heavy','medium','light'):
            weight=re.search(r'/(medium|heavy|light)_\d+/',key)
            if weight and not role.startswith(weight[1]):return False
    if len(token)<=2:
        return bool(armor and '/tanks/' in key and role in ('light_tank','medium_tank','heavy_tank')
                    and '/'+role.split('_')[0]+'_' in key)
    return True


def build(rows, names, choices, lookup, graph):
    by_code = defaultdict(set)
    # Mounted donors may have a useful DDS without an equipment registration.
    # Index names cheaply, and validate the file only on a matching token.
    for key, info in graph.files.items():
        if key.endswith('.dds') and key.startswith(('gfx/interface/equipmentdesigner/','gfx/interface/equipment/','gfx/interface/technologies/')):
            for token in codes(stem(key)):by_code[token].add(info['relative'])
    for path, meta in choices.items():
        for clue in (stem(path), *meta.get('aliases',())):
            for token in codes(clue):by_code[token].add(path)
    for row in rows:
        row['review_candidates'] = suggest(row, names, choices, lookup, by_code)


def suggest(row, names, choices, lookup, by_code):
    icons, labels, variables = {}, {}, {}
    country = (row.get('registration_group',{}).get('country') or row.get('classification',{}).get('country'))
    role = row.get('registration_group',{}).get('role') or row.get('classification',{}).get('role') or ''
    primary = row.get('plugin_card') or row.get('relation') or {}
    default = primary.get('icon_path')

    def icon(path, rank, reason, evidence, owner):
        if not path or path not in choices:return
        if path in icons and icons[path]['rank']<=rank:return
        icons[path]=dict(icon_path=path,rank=rank,reason=reason,entity=owner,
                         key=evidence.get('icon') or evidence.get('key') or '',
                         file=evidence.get('file',''),line=evidence.get('line',0),
                         fallback=reason in FALLBACK or '/technologies/' in path.lower() or 'generic_' in path.lower(),
                         dependency=choices[path].get('dependency',False))

    def label(lang, value, key, rank, owner, reason, site):
        if not value or not key or key.endswith('_short') or '$' in value or '\n' in value:return
        idx=(lang,value)
        if idx in labels and labels[idx]['rank']<=rank:return
        labels[idx]=dict(lang=lang,value=value,key=key,rank=rank,entity=owner,reason=reason,
                         file=site.get('file',''),line=site.get('line',0))

    hints=set()
    for source in (row,*row.get('aliases',())):
        owner=source['entity']
        alias=source is not row
        tag=source.get('classification',{}).get('country')
        if alias and tag and country and tag!=country:continue
        rel=source.get('relation') or {}
        if card:=source.get('plugin_card'):
            icon(card.get('icon_path'),0,'插件登记',card,owner)
        for opt in rel.get('options',()):
            stage=opt.get('stage','登记')
            icon(opt.get('icon_path'),(6 if stage in FALLBACK else 2)+int(alias),stage,opt,owner)
        for route in source.get('original_routes',()):
            scope=route.get('scope')
            if scope and country and scope not in (country,'default','generic','GEN'):continue
            idx=route.get('index')
            members=source.get('memberships',())
            site=members[idx] if isinstance(idx,int) and 0<=idx<len(members) else {}
            pool=site.get('pool') or {}
            paired=pool.get('paired')
            icon(route.get('dds'),1 if paired else 3,'同池单组' if paired else '原登记线索',
                 {**site,'icon':route.get('icon')},owner)
            # A shared pool is evidence for review, never a positional pairing.
            if not paired and owner in pool.get('models',()) and len(pool.get('icons',()))<=LIMIT:
                for token in pool.get('icons',()):
                    candidate=lookup(token)
                    if candidate:icon(candidate['icon_path'],3,'同池候选',dict(site,icon=token),owner)
            for lang,field in zip(LANGS,('en','zh')):
                entry=route.get(field) or {}
                level=entry.get('level')
                label(lang,entry.get('value'),entry.get('key'),1 if level=='型号' else 4 if level=='预设' else 5,
                      owner,'型号本地化' if level=='型号' else '预设' if level=='预设' else '装备本地化',
                      (entry.get('chain') or [site])[0])
        keys=[owner,owner.removesuffix('_entity'),source.get('pdxmesh') or '',stem(source.get('mesh_file'))]
        keys.append(keys[2].removesuffix('_mesh'))
        if not alias:
            prefix=owner.split('_',1)[0]
            tag_hint=prefix if re.fullmatch('[A-Z][A-Z0-9]{2}',prefix) else country
            for raw in (keys[3],keys[4],keys[1]):
                text=variable(raw,tag_hint if raw==keys[1] else country)
                if text and text.upper() not in (country,tag_hint):
                    variables.setdefault(text.casefold(),dict(value=text,key=raw,reason='变量名线索'))
                hints.update(codes(raw))
        # Large folded pools retain per-site evidence above. Avoid generating
        # thousands of labels from numbered aliases with no localisation.
        for key in dict.fromkeys(k for k in keys if k):
            for lang in LANGS:
                table=names.get(lang,{})
                if key not in table or key in getattr(table,'conflicts',()):continue
                entry=translated(table,key)
                if entry:label(lang,entry['value'],key,int(alias),owner,'型号本地化',(entry['chain'] or [{}])[0])
        for item in rel.get('labels',()):
            lang,key=item['lang'],item['key']
            table=names.get(lang,{})
            if key in getattr(table,'conflicts',()):continue
            entry=translated(table,key) if key in table else None
            if entry:label(lang,entry['value'],key,5,owner,'本地化键',(entry['chain'] or [{}])[0])
            elif key not in table:label(lang,item['value'],key,6,owner,'预设',{})
    for x in labels.values():
        if x['rank']<=1:hints.update(codes(x['value']))
    for token in sorted(hints):
        matches=by_code.get(token,())
        # Highly reused keys are not meaningful per-model evidence.
        if len(matches)>24:continue
        for path in sorted(matches):
            if not compatible(path,role,token):continue
            if path not in choices and not lookup(path):continue
            parts=re.split(r'[/_]',path.upper())
            icon(path,4 if country in parts else 5,'型号编号线索',dict(key=token),row['entity'])
    if default and default not in icons:
        icon(default,5,primary.get('stage','原登记线索'),primary,row['entity'])
    ordered=sorted(icons.values(),key=lambda x:(x['rank'],x['dependency'],x['icon_path']))
    selected=ordered[:LIMIT]
    if default in icons and icons[default] not in selected:selected[-1]=icons[default]
    names_out=sorted(labels.values(),key=lambda x:(x['rank'],x['entity']!=row['entity'],x['key']))
    limited=[x for lang in LANGS for x in [v for v in names_out if v['lang']==lang][:3]]
    return dict(icons=selected,labels=sorted(limited,key=lambda x:x['rank']),
                variables=list(variables.values())[:2])
