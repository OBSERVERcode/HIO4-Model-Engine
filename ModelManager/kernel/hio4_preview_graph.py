"""Static preview only: lazy visual dependencies and validated JSON caches.
Never used by export or full dependency validation. Only named clips are indexed.
"""
from contextvars import ContextVar
import hashlib
import json
import os
import tempfile
from pathlib import Path
from hio4_source_graph import SourceGraph, game_resource_path, read_declarations
from hio4_source_scan import scalar

CACHE = Path(os.environ.get('HIO4_STUDIO_DATA',str(Path(__file__).resolve().parents[1]/'data')))/'preview_cache_v1'

cache_enabled=ContextVar('preview_cache_enabled',default=True)

def stamp(path):
    try:
        s=Path(path).stat();return [s.st_mtime_ns,s.st_size]
    except OSError:return None

def cache_path(kind,key):
    return CACHE/(kind+'_'+hashlib.sha256(key.encode()).hexdigest()+'.json')

def read_cache(path):
    if not cache_enabled.get():return None
    try:return json.loads(path.read_text('utf-8'))
    except (OSError,ValueError):return None

def write_cache(path,value):
    if not cache_enabled.get():return
    # Atomic writes also allow overlapping preview requests.
    temp=None
    try:
        CACHE.mkdir(parents=True,exist_ok=True)
        with tempfile.NamedTemporaryFile(mode='w',encoding='utf-8',dir=CACHE,delete=False) as f:
            temp=f.name;json.dump(value,f,separators=(',',':'))
        os.replace(temp,path)
    except OSError:pass
    finally:
        if temp and os.path.exists(temp):os.unlink(temp)

def valid(stamps):
    return all(stamp(p)==s for p,s in stamps.items())

class PreviewGraph(SourceGraph):
    def __init__(self,source,dependencies=()):
        self.source=Path(source).resolve()
        self.dependencies=[Path(p).resolve() for p in dependencies if Path(p).resolve()!=self.source]
        self.index={};self.files={};self.cache={};self.definition_cache={};self.resolution_notes=[]
        self.watched={};self.used={};self.loaded=set();self.fallback_loaded=False
        self._load(self.source,100000)

    def _load(self,root,rank):
        if str(root) in self.loaded:return
        if not root.is_dir():raise ValueError('Missing source directory: '+str(root))
        self.loaded.add(str(root))
        path=cache_path('index','clips-v4:'+str(root));saved=read_cache(path)
        if not saved or not valid(saved['stamps']):
            stamps={str(root):stamp(root)};records=[]
            # Only visual declaration files. No animation/particle dependency traversal.
            directory=root if root.name.lower()=='gfx' else root/'gfx'
            if directory.is_dir():
                for folder,dirs,files in os.walk(directory,followlinks=False):
                    dirs[:]=[d for d in dirs if not Path(folder,d).is_symlink()]
                    stamps[folder]=stamp(folder)
                    for name in files:
                        p=Path(folder,name)
                        if p.suffix.lower() not in ('.asset','.gfx'):continue
                        if not p.resolve().is_relative_to(root):continue
                        stamps[str(p)]=stamp(p)
                        # Use the importer's complete, balanced declarations.
                        declarations,_=read_declarations(p)
                        relative=('gfx/' if root.name.lower()=='gfx' else '')+p.relative_to(root).as_posix()
                        for kind,symbol,node in declarations:
                            if kind in ('entity','pdxmesh','animation'):
                                records.append(dict(path=str(p),relative=relative,kind=kind,name=symbol,node=node))
            saved=dict(stamps=stamps,records=records);write_cache(path,saved)
        self.watched.update(saved['stamps'])
        for record in saved['records']:
            r=dict(record,layer=rank)
            self.index.setdefault((r['kind'],r['name']),[]).append(r)

    def fallback_roots(self):
        for root in reversed(self.dependencies):
            yield root
            for container in ('integrated_dlc','dlc'):
                parent=root/container
                self.watched[str(parent)]=stamp(parent)
                if parent.is_dir():
                    for package in sorted(parent.iterdir()):
                        self.watched[str(package)]=stamp(package)
                        if (package/'gfx').is_dir():yield package

    def mesh_alias_candidates(self, name):
        candidates = []
        for (kind, _), records in self.index.items():
            if kind != 'pdxmesh':
                continue
            highest = max(record['layer'] for record in records)
            candidates.extend(record for record in records if record['layer'] == highest
                              and Path((scalar(record['node']['value'], 'file') or '').replace('\\', '/')).stem == name)
        return candidates

    def definition(self,kind,name):
        if kind not in ('entity','pdxmesh','animation'):raise ValueError('Not a static visual dependency: '+kind)
        try:return super().definition(kind,name)
        except ValueError as exc:
            if not str(exc).startswith('Missing definition:') or self.fallback_loaded:raise
        # Source declarations always override dependency declarations.
        for i,root in enumerate(self.fallback_roots()):self._load(root,1000-i)
        self.fallback_loaded=True
        self.definition_cache.clear()
        return super().definition(kind,name)

    def file(self,raw,context=None):
        if not raw:raise ValueError('Missing mesh file declaration')
        raw, root_relative = game_resource_path(raw)
        if root_relative:
            context = None
        keys=([str(Path(context).parent/raw).replace('\\','/')] if context else [])+[raw]
        def locate(root):
            for key in keys:
                relative=key[4:] if root.name.lower()=='gfx' and key.lower().startswith('gfx/') else key
                p=root/relative
                self.used[str(p)]=stamp(p)
                if p.is_file() and p.resolve().is_relative_to(root):return dict(path=str(p),relative=key)
            return None
        found=locate(self.source)
        if found:return found
        # Short texture references may be elsewhere in the imported package.
        def basename(root):
            if '/' in raw or not raw.lower().endswith(('.dds','.tga')):return None
            directory=root if root.name.lower()=='gfx' else root/'gfx'
            candidates=[]
            for folder,dirs,files in os.walk(directory,followlinks=False):
                dirs[:]=[d for d in dirs if not Path(folder,d).is_symlink()]
                self.watched[folder]=stamp(folder)
                for name in files:
                    if name.lower()==raw.lower():
                        p=Path(folder,name)
                        if p.resolve().is_relative_to(root):candidates.append(p)
            if not candidates:return None
            from resource_evidence import model_textures
            prefix='gfx/' if root.name.lower()=='gfx' else ''
            candidates=[v['path'] for v in model_textures(
                [dict(path=p,relative=prefix+p.relative_to(root).as_posix()) for p in candidates],context)]
            if len({hashlib.sha256(p.read_bytes()).hexdigest() for p in candidates})>1:raise ValueError('Ambiguous texture basename: '+raw)
            for p in candidates:self.used[str(p)]=stamp(p)
            p=candidates[0];return dict(path=str(p),relative=('gfx/' if root.name.lower()=='gfx' else '')+p.relative_to(root).as_posix())
        found=basename(self.source)
        if found:return found
        roots=list(self.fallback_roots())
        for root in roots:
            found=locate(root)
            if found:return found
        for root in roots:
            found=basename(root)
            if found:return found
        raise ValueError('Missing file: '+raw+' (context '+str(context)+')')
