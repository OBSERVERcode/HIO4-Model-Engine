"""Build the editable model plugin, without touching a game installation."""
from pathlib import Path
import argparse
import hashlib
import subprocess
import shutil
import tempfile

root=Path(__file__).resolve().parent
vendor=root/'vendor/minhook-1.3.4'
flags=['g++','-std=c++20','-Wall','-Wextra','-Werror','-O2','-static','-Wl,--no-insert-timestamp']
reference='d429c08bfecd8bd7a6f5e666013ac36a68f8a41f12138a34dbe4938522aa69eb'


f5_reference='fc08174807c6a41f9ab9605643c312a7bc1201e2ef392bf253f09b9e3524a0ae'

def build(target,*,f5=False):
    with tempfile.TemporaryDirectory(prefix='h4-build-') as tmp:
        folder=Path(tmp)
        for source in root.iterdir():
            if source.suffix in ('.h','.hpp','.inc','.cpp'):
                shutil.copyfile(source,folder/source.name)
        if f5:
            for source in (root/'F5').iterdir():
                if source.suffix in ('.cpp','.inc'):shutil.copyfile(source,folder/source.name)
        def run(*args):subprocess.run(args,check=True,cwd=folder)
        run(*flags,'-include','test_trace.hpp','test_flow.cpp','-o',folder/'test_flow.exe')
        run(folder/'test_flow.exe')
        run(*flags,'test_multi.cpp','-lz','-o',folder/'test_multi.exe')
        if f5:run(folder/'test_multi.exe')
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
    if f5 and sha!=f5_reference:raise SystemExit('Unexpected F5 build digest')
    if not f5 and sha!=reference:print('Different compiler or modified sources. The HIO4 Model Plugin installer only accepts the original DLL.')


if __name__=='__main__':
    if not __debug__:raise SystemExit('Enable assertions for the tests.')
    parser=argparse.ArgumentParser()
    parser.add_argument('--f5',action='store_true',help='Build and test scoped equipment filters')
    args=parser.parse_args()
    build(root/'build'/('F5' if args.f5 else ''),f5=args.f5)
