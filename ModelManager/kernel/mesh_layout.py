"""Plan a complete standalone export. No physical path survives from an earlier build."""
from collections import defaultdict
from hashlib import sha256
from pathlib import Path
import json
import re

from hio4_asset_resources import mesh_images
from hio4_source_graph import file_stamp, patch_textures
from hio4_source_scan import fields, scalar
from independent_assets import digest
from semantic_assets import Names, clean


def model_number(stem):
    return re.match(r'^([A-Z]+)([0-9]+)_',stem)


def ranking(model,stem):
    match=model_number(stem)
    return (not model.get('is_base'),int(match[2]) if match else float('inf'),
            stem.casefold(),model['model_uid'])


def mesh_label(stem,country):
    number=model_number(stem)
    if not number:return stem
    # Author names can themselves contain underscores.
    slug=re.split('_'+re.escape(country)+r'_[A-Za-z0-9]+_',stem,maxsplit=1)
    return number[0]+slug[1] if len(slug)==2 else stem


def replacements(original,current,slots,definitions):
    """Only synthesize unambiguous per-shape channel overrides on plain declarations."""
    changes=defaultdict(dict)
    seen=set()
    for (prev_slot,prev_ch,prev_hash),(slot,ch,value) in zip(original,current,strict=True):
        if (prev_slot,prev_ch)!=(slot,ch):return None
        if prev_hash==value:continue
        if not slot or not ch or slots.count(slot)!=1 or (slot,ch) in seen:return None
        if not re.fullmatch(r'[a-zA-Z0-9_.: -]+',slot[0]):return None
        changes[slot][ch]=value
        seen.add((slot,ch))
    if changes:
        if len({(s,c) for s,c,_ in current})!=len(current):return None
        if not definitions or any(fields(body,'meshsettings') or scalar(body,'clone')
                                  or any(scalar(body,ch) for ch in ('texture_normal','texture_diffuse','texture_specular'))
                                  for body in definitions):
            return None
    return changes


class MeshPlan:
    def __init__(self,raw,graph,state,semantic,images,paths,limit,trace):
        self.layout=layout=semantic.layout
        self.semantic=semantic
        self.limit=limit
        self.raw=raw
        self.aliases={}
        self.changes={}
        self.hashes={}
        self.channels=defaultdict(set)
        self.sources={temp.lower():old for row in trace.get('source_variants',[]) for old,temp in row['files'].items()}
        self.ranks={m['model_uid']:ranking(m,semantic.stems[m['model_uid']]) for m in state['models']}
        self.primary={}
        declarations=defaultdict(list)
        for (kind,_),items in graph.index.items():
            if kind!='pdxmesh':continue
            for item in items:
                if item['layer']!=len(graph.roots)-1:continue
                body=item['node']['value']
                if token:=scalar(body,'file'):
                    declarations[graph.file(token,item['relative'])['relative'].lower()].append(body)

        folders={}
        names=defaultdict(Names)
        groups=defaultdict(list)
        for rel in images:
            key=rel.lower()
            users=layout.direct.get(key) or layout.files.get(key)
            if users:
                if len({layout.positions[u]['country'] for u in layout.files[key]})!=1:
                    raise ValueError('网格未按来源国隔离 '+rel)
                self.primary[key]=min(users,key=self.ranks.get)
        for rel in sorted(images,key=self.order):
            key=rel.lower()
            uid=self.primary.get(key)
            if uid is None:continue
            pos=layout.positions[uid]
            stem=semantic.stems[uid]
            parent='/'.join([pos['country'],*pos['levels']])
            root='gfx/models/units/'+layout.domain+'/'
            if uid not in folders:
                room=min(63,limit-len(root+parent)-2-30)
                label=names[parent].take(stem,budget=room)
                folders[uid]=parent+'/'+label

            # Compare every non-texture byte, including UVs, skeletons and animations.
            # Temporary private source names differ even for identical donor files.
            data=(raw/rel).read_bytes()
            tokens,slots=mesh_images(*file_stamp(str(raw/rel)))
            normalized=patch_textures(data,{t:'image.dds' for t in images[rel]}) if images[rel] else data
            by_hash={}
            channels=[]
            for slot,ch,t in tokens:
                if t not in images[rel]:break
                source=images[rel][t]
                if ch:self.channels[key,source.lower()].add(ch)
                value=self.image_key(source)
                by_hash[value]=source.lower()
                channels.append((slot,ch,value))
            comparable=len(channels)==len(tokens) and set(images[rel])=={t for _,_,t in tokens}
            candidates=groups[pos['country'],sha256(normalized).digest()] if comparable else []
            for owner,base in candidates:
                changes=replacements(base,channels,slots,declarations[key])
                if changes is None:continue
                self.aliases[rel]=owner
                paths[rel]=paths[owner]
                layout.mesh_dirs[key]=layout.mesh_dirs[owner.lower()]
                layout.mesh_owners[key]=self.primary[owner.lower()]
                if changes:
                    self.changes[key]={slot:{ch:by_hash[v] for ch,v in row.items()} for slot,row in changes.items()}
                break
            else:
                candidates.append((rel,channels))
                layout.mesh_dirs[key]=folders[uid]
                layout.mesh_owners[key]=uid
                directory=root+folders[uid]
                name=semantic.files[directory.lower()].take(mesh_label(stem,pos['country']),tail='.mesh',
                                                           budget=min(63,limit-len(directory)-1))
                paths[rel]=directory+'/'+name

    def order(self,rel):
        key=rel.lower()
        return (key not in self.layout.direct,self.ranks.get(self.primary.get(key),(True,float('inf'),'','')),key)

    def image_key(self,rel):
        if rel not in self.hashes:self.hashes[rel]=(Path(rel).suffix.lower(),digest(self.raw/rel))
        return self.hashes[rel]

    def material(self,rel,directory,mesh):
        users=self.layout.files[rel.lower()] & self.layout.files[mesh]
        uid=self.primary.get(mesh)
        if users and uid not in users:
            uid=min(users,key=self.ranks.get)
        stem=self.semantic.stems.get(uid,'')
        number=model_number(stem)
        if not number:
            return self.semantic.file(rel,directory,material=True,limit=self.limit)
        src=Path(self.sources.get(rel.lower(),rel))
        parts=clean(src.stem).lower().split('_')
        channels={'diffuse':'d','diff':'d','normal':'n','norm':'n','specular':'s','spec':'s','d':'d','s':'s','n':'n'}
        channel=channels.get(parts[-1])
        if channel:parts.pop()
        uses=self.channels[mesh,rel.lower()]
        if len(uses)==1:
            channel=next(iter(uses)).removeprefix('texture_')[0]
        # Keep donor part and livery words, stripping machine identifiers.
        if parts and re.fullmatch(r'[a-z]+[0-9]+',parts[0]):parts.pop(0)
        words=[v for v in parts if v and len(v)<=12 and not re.search(r'[a-f0-9]{10}',v)
               and v!='mmp' and not v.startswith('mmp_source')]
        tail=('_'+channel if channel else '')+src.suffix.lower()
        budget=min(63,self.limit-len(directory)-1)
        while words and len(number[0]+'_'.join(words)+tail)+3>budget:words.pop(0)
        label=number[0].rstrip('_')+('_'+'_'.join(words) if words else '')
        return self.semantic.material_names.take(label,tail=tail,budget=budget)

    def overrides(self,rel,local_images):
        result=[]
        for (shape,index),row in self.changes.get(rel.lower(),{}).items():
            values=' '.join(ch+' = '+json.dumps(Path(local_images[rel.lower(),texture]).name)
                            for ch,texture in sorted(row.items()))
            result.append('meshsettings = { name = '+json.dumps(shape)+' index = '+str(index)+' '+values+' }')
        return '\n'.join(result)
