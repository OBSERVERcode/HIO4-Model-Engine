"""Check virtual paths and global declarations separately, before publication."""
from contextlib import contextmanager
from contextvars import ContextVar
import json
from pathlib import Path
import re

from hio4_source_graph import iter_source_files, read_declarations
from hio4_source_scan import fields, parse, scalar
from independent_assets import digest
from local_mod import mod_folder


_isolated=ContextVar('isolated_playset',default=False)


@contextmanager
def isolated_playset():
    # Joint checks supply freshly compiled peers instead of installed copies.
    marker=_isolated.set(True)
    try:yield
    finally:_isolated.reset(marker)


def enabled_folders(key):
    """Read the active local playset if present. Never edit or infer an order."""
    if _isolated.get():return [],[]
    parent = mod_folder().parent
    selected = parent/'dlc_load.json'
    if not selected.is_file():
        return [],[]
    peers,notes = [],[]
    try:
        items = json.loads(selected.read_text('utf-8-sig'))['enabled_mods']
    except (ValueError,KeyError,OSError,TypeError):
        return [],['启用清单不可读，未核对其他启用作品']
    for name in items:
        if not isinstance(name,str) or not re.fullmatch(r'mod[/\\][^/\\:]+\.mod',name,re.I):
            continue
        desc = parent/name
        if desc.stem.casefold()==key.casefold():
            continue
        try:
            path = scalar(parse(desc.read_text('utf-8-sig')),'path')
            if path:
                root = (parent/path).resolve()
                if root.is_dir():
                    from local_mod import payload_name
                    if root.parent.name=='mod' and payload_name(root.parent.parent,key)==root.name:
                        continue
                    peers.append(root)
                    continue
        except (ValueError,OSError):
            pass
        notes.append('未核对压缩或不可读的启用作品 '+desc.name)
    return list(dict.fromkeys(peers)),notes


def key_for(kind,name):
    return (kind,(name.encode()[:63] if kind=='animation' else name.encode()).lower())


def check_peers(mod,graph,inputs,peers,*,labels=(),materials=()):
    """Order-independent risk check, also usable with explicitly supplied roots."""
    targets = {p.relative_to(mod).as_posix().casefold() for top in ('gfx','interface','sound','localisation')
               for p in iter_source_files(mod/top,mod)}
    external = {k.casefold():v['sha256'] for k,v in inputs.items()}
    textures = {}
    for rel in sorted(materials):
        key=Path(rel).name.casefold()
        if textures.setdefault(key,rel)!=rel:
            raise ValueError('不同目录的材质文件同名 '+textures[key]+' / '+rel)
    protected = targets|external.keys()
    owned = {}
    for (kind,name),rows in graph.index.items():
        for row in rows:
            if row['layer']!=len(graph.roots)-1:
                continue
            key = key_for(kind,name)
            if key in owned:
                raise ValueError('作品内全局变量重复 '+name)
            owned[key] = name
    prefixes = {name.split('_')[0].encode().lower() for name in owned.values()}
    labels = {v.casefold() for v in labels}
    for peer in peers:
        if not peer.is_dir():
            raise ValueError('无法核对跨作品资源 '+str(peer))
        desc = peer/'descriptor.mod'
        if desc.is_file():
            masks = fields(parse(desc.read_text('utf-8-sig')),'replace_path')
            for mask in masks:
                prefix = mask.casefold().replace('\\','/').strip('/')+'/'
                hit = next((p for p in protected if p.startswith(prefix)),None)
                if hit:
                    raise ValueError('跨 Mod 目录屏蔽 '+peer.name+' · '+mask+' → '+hit)
        for top in ('gfx','interface','sound','localisation'):
            for path in iter_source_files(peer/top,peer):
                rel = path.relative_to(peer).as_posix().casefold()
                material = textures.get(path.name.casefold())
                if material and digest(mod/material)!=digest(path):
                    raise ValueError('跨 Mod 材质同名且内容不同 '+peer.name+' · '+rel+' / '+material)
                if (rel=='interface/equipmentupgradedesignerwindow.gui' and rel in targets
                        and digest(mod/rel)==digest(path)):
                    # 027F ships the same game-mandated control in each work.
                    continue
                if rel in targets or (rel in external and digest(path)!=external[rel]):
                    raise ValueError('跨 Mod 文件路径冲突 '+peer.name+' · '+rel)
                if labels and rel.endswith('.yml'):
                    tokens = re.findall(r'^\s+([\w.-]+):',path.read_text('utf-8-sig',errors='replace'),re.M)
                    overlap = labels.intersection(k.casefold() for k in tokens)
                    if overlap:
                        raise ValueError('跨 Mod 本地化键冲突 '+peer.name+' · '+min(overlap))
                if not rel.endswith(('.asset','.gfx','.sfx')):
                    continue
                data = path.read_bytes().lower()
                if not any(prefix in data for prefix in prefixes):
                    continue
                for kind,name,node in read_declarations(path)[0]:
                    if key_for(kind,name) in owned:
                        raise ValueError('跨 Mod 全局变量冲突 '+name+' · '+str(path))
    return len(peers)
