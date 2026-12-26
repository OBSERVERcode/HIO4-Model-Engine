"""Use registered model names for public files and symbols, independent of source paths."""
from collections import defaultdict
from pathlib import Path
import re
import unicodedata

from standalone_layout import positions


def clean(value):
    raw = unicodedata.normalize('NFKD', str(value or '')).encode('ascii','ignore').decode()
    return re.sub('[^a-zA-Z0-9]+', '_', raw).strip('_')


def designation(m):
    """Keep an explicit model/variant, otherwise use the saved English designation."""
    basic = m.get('designation_code')
    variant = m.get('variant_code')
    if basic:
        parts = [clean(basic),clean(variant)]
    else:
        text = m.get('name_en') or m.get('symbol_slug') or m.get('source_entity') or ''
        text = re.sub(r'(?i)_entity$','',text)
        text = re.sub(r'(?i)\b(M1A[12])\s+Abrams\b',r'\1',text)
        text = re.sub(r'(?i)\bSEP[\s_-]*v(\d)',r'SEPv\1',text)
        text = re.sub(r'\b([A-Za-z]{1,4})-(?=\d)',r'\1',text)
        parts = [clean(text)]
    return '_'.join(x for x in parts if x) or 'Model'


def fit(value, room):
    if room < 1:
        raise ValueError('语义名称没有可用空间，请缩短作品前缀或型号代码')
    if len(value)<=room:
        return value
    # Keep designation, variant numbers and the final action word.
    words = value.split('_')
    short = '_'.join(w if any(c.isdigit() for c in w) or len(w)<=4 else
                     w[0]+re.sub('[aeiouAEIOU]','',w[1:]) for w in words)
    if len(short)<=room:
        return short
    simple = ''.join(w if any(c.isdigit() for c in w) else w[:1] for w in words)
    if len(simple)<=room:
        return simple
    raise ValueError('语义名称超长，请登记型号简称 '+value+' · '+str(room))


class Names:
    def __init__(self):
        self.used = set()

    def take(self, stem, *, head='', tail='', budget=63):
        for i in range(1,100000):
            suffix = ('' if i==1 else '_'+str(i).zfill(2))+tail
            result = head+fit(stem, budget-len(head)-len(suffix))+suffix
            if result.casefold() not in self.used:
                self.used.add(result.casefold())
                return result
        raise ValueError('重名序号耗尽 '+stem)


def allocate(state, previous=None):
    """Reserve tombstones before allocating new models, including disabled rows."""
    data = state['project'].setdefault('semantic_registry',{})
    if previous:
        data.update(previous.get('project',{}).get('semantic_registry',{}))
    pos = positions(state)
    reserved = Names()
    for value in data.values():
        if not isinstance(value,str) or not re.fullmatch('[A-Za-z0-9_]+',value) or value.lower() in reserved.used:
            raise ValueError('语义名称登记重复或无效 '+str(value))
        reserved.used.add(value.lower())
    for m in sorted(state['models'],key=lambda x:x['model_uid']):
        uid = m['model_uid']
        if uid in data:
            continue
        p = pos[uid]
        head = p['country']+'_'+p['levels'][2]+'_'
        data[uid] = reserved.take(designation(m),head=head,budget=39)
    return data


def motion(value):
    if re.fullmatch(r'(?i)(?:[0-9a-f]{24,64}|mmp_source\d+_\d+(?:_animation)?)',value):return 'motion'
    value=re.sub(r'^mmp_[0-9a-fA-F]{24}_','',value)
    token = re.sub('(?i)_(animation|anim)$','',clean(value))
    token = re.sub('(?i)^(geo|utt|vanilla)_','',token)
    return re.sub(r'(?i)(?<![A-Za-z0-9])([a-z0-9]+)(?:_\1)+(?=_|$)',r'\1',token) or 'motion'


def standard_names(state, fallback):
    """Use the same persisted technical stem and author initials as the model preview."""
    from hio4_symbols import semantic_stem
    names = Names()
    registry=state.get('_export_names',{}).get('models',{})
    names.used.update(stem.casefold() for stem in registry.values())
    result = {}
    for model in sorted(state['models'],key=lambda m:m['model_uid']):
        uid=model['model_uid']
        if uid in registry:
            result[uid]=registry[uid]
        elif model.get('technical_stem'):
            stem=clean(semantic_stem(model,'','',''))
            # Direct imports used to synthesize Model_<first twelve UID digits>.
            if stem.endswith('_Model_'+uid.replace('-','')[:12]):
                stem=stem[:-12].rstrip('_')
            if stem.endswith('_'+uid.replace('-','')):
                stem=stem[:-len(uid.replace('-',''))].rstrip('_')
            if stem:
                result[uid]=names.take(stem,budget=63)
    for uid in sorted(fallback):
        if uid not in result:
            result[uid]=names.take(fallback[uid])
    registry.update(result)
    return result


def card_stems(state,bindings):
    """Resolve compiler card IDs to standard names. Multiple variants can share a model."""
    pool=Names()
    stems=standard_names(state,{m['model_uid']:designation(m) for m in state['models']})
    result={}
    for row in sorted(bindings,key=lambda r:(r.get('uid',''),r.get('alias') or r.get('id') or '')):
        token=row.get('alias') or row.get('id')
        if token and token not in result:
            result[token]=pool.take(stems[row['uid']])
    return result


class Semantic:
    def __init__(self,state,layout,prefix):
        self.layout = layout
        self.prefix = prefix
        self.names = Names()
        # Preview/export must never reserve names in the editable caller.
        project = state['project']
        draft = dict(project,semantic_registry=dict(project.get('semantic_registry',{})))
        self.stems = standard_names(state,allocate(dict(state,project=draft)))
        self.files = defaultdict(Names)
        # Bare material tokens share a game-wide namespace, even across countries.
        self.material_names = Names()
        self.primary = defaultdict(set)
        self.actions = defaultdict(set)

    def register(self,uid,entity,mesh):
        self.primary['entity',entity].add(uid)
        if mesh:
            self.primary['pdxmesh',mesh].add(uid)

    def stem(self,ids,default):
        return self.stems[min(ids)] if ids else clean(default) or 'part'

    def symbol(self,kind,old):
        head = self.prefix+'_'
        if kind=='animation':
            ids = self.layout.symbols.get((kind,old),())
            actions = self.actions.get(old,())
            if len(ids)==1 and len(actions)==1:
                action = clean(next(iter(actions))).lower()
                stem = self.stems[next(iter(ids))]
                if action and len(head+action)+2<=37:
                    if len(head+stem+'_'+action)>37:stem=stem.split('_')[0]
                    if len(head+stem+'_'+action)<=37:
                        return self.names.take(stem,head=head,tail='_'+action,budget=37)
            return self.names.take(motion(old),head=head,budget=37)
        if kind in ('entity','pdxmesh'):
            direct = self.primary.get((kind,old))
            ids = direct or self.layout.symbols.get((kind,old))
            stem = self.stem(ids,old)
            if not direct and ids:
                role = re.sub('(?i)_(entity|mesh)$','',clean(old))
                stem += '_'+(role.split('_')[-1] or 'part')
            suffix = '_mesh' if kind=='pdxmesh' else '_entity'
            return self.names.take(stem,head=head,tail=suffix)
        return self.names.take(clean(old) or 'effect',head=head,tail='_'+kind)

    def file(self,rel,directory,*,material=False,limit=128):
        path = Path(rel)
        low = rel.lower()
        ids = self.layout.direct.get(low) or self.layout.files.get(low)
        stem = self.stem(ids,path.stem)
        if ids:
            prefix = self.layout.positions[min(ids)]['country']+'_'
            stem = stem.removeprefix(prefix)
            role = self.layout.positions[min(ids)]['levels'][2]+'_'
            stem = stem.removeprefix(role)
        ext = path.suffix.lower()
        if ext=='.anim':
            clip = motion(path.stem)
            if clip=='motion' and ids:
                stem += '_motion'
            else:
                stem = clip
        elif ext in ('.wav','.ogg'):
            stem = clean(path.stem)
        elif material:
            channel = re.search(r'(?i)(?:_|^)(diffuse|normal|specular|diff|spec|norm|[dns])(?:_\d+)?$',path.stem)
            if channel:
                ext = '_'+channel[1][0].lower()+ext
        if re.fullmatch(r'CON|PRN|AUX|NUL|COM\d|LPT\d',stem,re.I):
            stem = 'model_'+stem
        if material:
            return self.material_names.take(stem,head=self.prefix+'_',tail=ext,
                                            budget=min(63,limit-len(directory)-1))
        return self.files[directory.lower()].take(stem,tail=ext,budget=min(63,limit-len(directory)-1))
