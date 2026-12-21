"""Build the Windows x64 release candidate from an existing frontend build.
Usage: python -B package_windows.py <new directory> <stock CPython home>
"""
from pathlib import Path
import hashlib,json,shutil,sys,zipfile

root=Path(__file__).resolve().parent


def embed_pro_icon(executable,icon):
    """Replace Electron's English (US) icon group 1 in the staged executable."""
    import ctypes as c
    import struct
    from ctypes import wintypes as w
    data=icon.read_bytes()
    reserved,kind,count=struct.unpack_from('<HHH',data)
    if reserved or kind!=1 or not count:raise ValueError('Invalid Pro icon')
    api=c.WinDLL('kernel32',use_last_error=True)
    begin=api.BeginUpdateResourceW
    begin.argtypes=[w.LPCWSTR,w.BOOL]
    begin.restype=w.HANDLE
    update=api.UpdateResourceW
    update.argtypes=[w.HANDLE,c.c_void_p,c.c_void_p,w.WORD,c.c_void_p,w.DWORD]
    end=api.EndUpdateResourceW
    end.argtypes=[w.HANDLE,w.BOOL]
    handle=begin(str(executable),False)
    if not handle:raise c.WinError(c.get_last_error())
    def put(resource,index,content):
        if not update(handle,resource,index,1033,content,len(content)):
            raise c.WinError(c.get_last_error())
    try:
        group=data[:6]
        for index in range(1,count+1):
            pos=6+(index-1)*16
            size,offset=struct.unpack_from('<II',data,pos+8)
            if not size or offset+size>len(data):raise ValueError('Invalid icon entry')
            put(3,index,data[offset:offset+size])
            group+=data[pos:pos+12]+struct.pack('<H',index)
        put(14,1,group)
    except BaseException:
        end(handle,True)
        raise
    if not end(handle,False):raise c.WinError(c.get_last_error())


# These paths are relative to resources, not the Electron app directory.
ENGINE_INPUTS=('tools/appearance.py','tools/cross_language.py','HIO4_Dual_Probe/v026/export_cross.py',
               'HIO4_Dual_Probe/v019/plugin/stock_models.inc','tests/UTT_USA_AB/USA_AB/美国全装备核对.csv')
APP_TYPES={'dist':{'.html','.js','.css','.svg','.png','.ico','.woff','.woff2','.webp'},
           'desktop':{'.mjs','.cjs'},'server':{'.mjs','.cjs'},
           'kernel':{'.py','.json'},'shared':{'.json'}}
FALLBACK_NOTICES={
    '@fluentui/react-icons':('2.0.347','fluentui-system-icons.LICENSE.txt',
                            '69bc45dc42b9acb96a69823adbc6ae538374e3c0bde169b855b32c48eaaef52f'),
    **{name:('8.6.0','embla-carousel.LICENSE.txt',
             '992490064b90ec94c302fe5f29dcc14cb44145857064e46f9ffe6c8f511c1093')
       for name in ('embla-carousel','embla-carousel-autoplay','embla-carousel-fade')}
}


def application_inputs():
    """The read-only audit and the eventual release must use the same file list."""
    for folder,allowed in APP_TYPES.items():
        for p in sorted((root/folder).rglob('*')):
            rel=p.relative_to(root)
            if p.resolve()!=p:
                raise ValueError('Linked application input: '+str(rel))
            if p.is_dir() or '__pycache__' in rel.parts or p.name in (
                    '.development-inputs','prepare_027.py','ModelPlugin.ps1'):
                continue
            if p.suffix.lower() not in allowed or any(part.startswith('.') for part in rel.parts):
                raise ValueError('Unexpected application input: '+str(rel))
            yield rel,p
    for rel in ('src/countryNames.json','public/model-manager-pro.ico'):
        yield Path(rel),root/rel


def dependency_notices():
    packages=json.loads((root/'package-lock.json').read_text('utf8'))['packages']
    for key,entry in packages.items():
        if not key or entry.get('dev'):continue
        folder=root/key
        if not folder.resolve().is_relative_to(root/'node_modules'):
            raise ValueError('Invalid dependency path '+key)
        meta=json.loads((folder/'package.json').read_text('utf8'))
        if meta['version']!=entry['version']:
            raise ValueError('Dependency version mismatch: '+key)
        notices=[p for p in sorted(folder.iterdir()) if p.is_file() and
                 p.name.lower().startswith(('license','notice','copying'))]
        if not any(p.name.lower().startswith(('license','copying')) for p in notices):
            spec=FALLBACK_NOTICES.get(meta['name'])
            if not spec or spec[0]!=meta['version']:
                raise ValueError('Missing dependency license: '+key)
            source=root/'third_party'/spec[1]
            if hashlib.sha256(source.read_bytes()).hexdigest()!=spec[2]:
                raise ValueError('License mismatch: '+key)
            notices.append(source)
        for p in notices:
            yield Path(key.replace('node_modules/',''))/p.name,p


def stage(dest,python):
    assert (python/'python.exe').is_file() and (python/'DLLs/_sqlite3.pyd').is_file()
    assert (root/'dist/index.html').is_file()
    dest.mkdir(parents=True,exist_ok=False)
    engine=dest/'resources'
    app=engine/'app'
    runtime=app/'runtime'
    def file(src,dst):
        dst.parent.mkdir(parents=True,exist_ok=True)
        shutil.copyfile(src,dst)
    def tree(src,dst,extra=()):
        shutil.copytree(src,dst,dirs_exist_ok=True,ignore=shutil.ignore_patterns(
            '__pycache__','*.pyc','*.pyo','*.sqlite*','*.log','*.db','*.map',*extra))
    tree(root/'node_modules/electron/dist',dest,('default_app.asar',))
    (dest/'electron.exe').rename(dest/'HIO4 Model Manager Pro.exe')
    embed_pro_icon(dest/'HIO4 Model Manager Pro.exe',root/'public/model-manager-pro.ico')
    for rel,p in application_inputs():
        file(p,app/rel)
    meta=json.loads((root/'package.json').read_text('utf8'))
    (app/'package.json').write_text(json.dumps({k:meta[k] for k in ('name','version','main','type','productName')}),'utf8')
    for rel in ENGINE_INPUTS:
        file(root.parent/rel,engine/rel)
    tree(python/'Lib',runtime/'Lib',('site-packages','test','tests','idlelib','tkinter','turtledemo','ensurepip','venv'))
    tree(python/'DLLs',runtime/'DLLs',('*.pdb','*.lib','_tkinter.pyd','tcl*.dll','tk*.dll'))
    for p in [python/'LICENSE.txt',python/'python.exe',*python.glob('*.dll')]:
        file(p,runtime/p.name)
    # Disable environment, registry and site package lookups.
    (runtime/'python._pth').write_text('Lib\nDLLs\n.\n../kernel\n../../tools\n','ascii')
    for rel,p in dependency_notices():
        file(p,dest/'ThirdParty'/rel)
    file(root/'发布说明.md',dest/'使用说明.md')
    for p in dest.rglob('*'):
        if p.is_file() and (p.suffix.lower() in ('.mesh','.dds','.asset','.sqlite','.db','.log') or
                             p.name in ('current.txt','project-tabs.json','.env')):
            raise ValueError('Unexpected private or game asset: '+str(p))
    print('Staged',dest,flush=True)


def archive(dest):
    path=dest.parent/(dest.name+'.zip')
    with zipfile.ZipFile(path,'x',zipfile.ZIP_DEFLATED,compresslevel=5) as z:
        for p in sorted(dest.rglob('*')):
            if p.is_file():z.write(p,p.relative_to(dest.parent))
    with zipfile.ZipFile(path) as z:
        if z.testzip():raise ValueError('Archive CRC failure')
    with path.open('rb') as f:digest=hashlib.file_digest(f,'sha256').hexdigest()
    path.with_suffix('.sha256').write_text(digest+'  '+path.name+'\n','ascii')
    print(path,path.stat().st_size,digest)


if __name__=='__main__':
    dest=Path(sys.argv[1]).resolve()
    if sys.argv[2]=='--archive':archive(dest)
    else:stage(dest,Path(sys.argv[2]).resolve())
