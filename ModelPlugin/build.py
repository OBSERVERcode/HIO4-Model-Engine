"""Build the editable model plugin, without touching a game installation."""
from pathlib import Path
import hashlib
import subprocess
import shutil
import tempfile

root=Path(__file__).resolve().parent
vendor=root/'vendor/minhook-1.3.4'
flags=['g++','-std=c++20','-Wall','-Wextra','-Werror','-O2','-static','-Wl,--no-insert-timestamp']
reference='8a89d25b36b70f51c1a9c67342879b4ea736697bf2fb74b6daf3eab453a475a6'


def build(target):
    with tempfile.TemporaryDirectory(prefix='h4-build-') as tmp:
        folder=Path(tmp)
        for source in root.iterdir():
            if source.suffix in ('.h','.hpp','.inc','.cpp'):
                shutil.copyfile(source,folder/source.name)
        def run(*args):subprocess.run(args,check=True,cwd=folder)
        run(*flags,'-include','test_trace.hpp','test_flow.cpp','-o',folder/'test_flow.exe')
        run(folder/'test_flow.exe')
        run(*flags,'test_multi.cpp','-lz','-o',folder/'test_multi.exe')
        objects=[]
        for name in ('buffer','hook','trampoline','hde/hde64'):
            obj=Path(name).name+'.o'
            run('gcc','-O2','-c',vendor/'src'/(name+'.c'),'-o',obj)
            objects.append(obj)
        run(*flags,'-shared','-s','-I'+str(vendor/'include'),'selector.cpp',*objects,
            '-lbcrypt','-lshell32','-lz','-o','hio4_names.dll')
        target.mkdir(parents=True,exist_ok=True)
        for name in ('test_multi.exe','hio4_names.dll'):
            (target/('hio4_model_plugin.dll' if name=='hio4_names.dll' else name)).write_bytes((folder/name).read_bytes())
    sha=hashlib.sha256((target/'hio4_model_plugin.dll').read_bytes()).hexdigest()
    print(target/'hio4_model_plugin.dll',sha)
    if sha!=reference:print('Different compiler or modified sources. The HIO4 Model Plugin installer only accepts the original DLL.')


if __name__=='__main__':
    if not __debug__:raise SystemExit('Enable assertions for the tests.')
    build(root/'build')
