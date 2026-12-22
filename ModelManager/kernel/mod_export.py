"""Shared delivery contract for the 027 cross-country and UTT compilers."""
from pathlib import Path
from hashlib import sha256
from tempfile import TemporaryDirectory
import json
import re
import shutil

ROOT=Path(__file__).resolve().parents[2]
PLUGIN='98a696251a5811950fb916c37fbfe1e5e53db2630bd09d5fed292d7859d2b46a'
LOADER='8a450eee6cc76a43848689f18a22abfdfccc53d0bd2f5aa7cfe6e2122e1784f0'


def matches(path,digest):
    return path.is_file() and sha256(path.read_bytes()).hexdigest()==digest


def installer_files():
    manager=ROOT/'ModelManager/kernel'
    accelerator=ROOT.parent/'HOI4-Perf-Accelerator-main'
    loader=accelerator/'release/version.dll'
    dlls=sorted((ROOT/'local/Manual027').glob('*/hio4_names.dll'),reverse=True)
    plugin=next((p for p in dlls if matches(p,PLUGIN)),None)
    if not plugin or not matches(loader,LOADER):
        raise ValueError('未找到校验通过的通用 027 插件或原版加载器。可取消附带工具，单独导出 Mod。')
    files={'hio4_names.dll':plugin,'version.dll':loader,'ModelPlugin.ps1':manager/'ModelPlugin.ps1',
           'HOI4-Perf-Accelerator-LICENSE.txt':accelerator/'LICENSE',
           'MinHook-LICENSE.txt':ROOT/'HIO4_Dual_Probe/v019/plugin/vendor/minhook-1.3.4/LICENSE.txt'}
    for name in ('安装模型插件.cmd','卸载模型插件.cmd'):files[name]=ROOT/name
    for name,path in files.items():
        if not path.is_file():raise ValueError('缺少通用安装工具文件 '+name)
    return files


def delivery(stage,mod,options):
    """Only the mod directory is uploaded. Keep launchers and author notes outside it."""
    from plugin_export import quoted
    desc=mod/'descriptor.mod'
    text=desc.read_text('utf8').rstrip()
    meta=mod/'hio4/manifest.json'
    enhanced=meta.is_file()
    dependencies=re.findall(r'"([^"]+)"',next(iter(re.findall(r'dependencies\s*=\s*\{([^}]*)\}',text)), ''))
    if options:
        for field in ('name','version'):
            line=field+'='+quoted(options[field])
            expr='(?m)^'+field+r'\s*=.*$'
            text=re.sub(expr,lambda _:line,text) if re.search(expr,text) else text+'\n'+line
        if enhanced:
            record=json.loads(meta.read_text('utf8'))
            record['name']=options['name']
            dependencies=record['dependencies']
            meta.write_text(json.dumps(record,ensure_ascii=False,indent=2),'utf8')
        if options['cover']:
            name='thumbnail.'+options['extension']
            (mod/name).write_bytes(options['cover'])
            text+='\npicture='+quoted(name)
        desc.write_text(text+'\n','utf8')
        note=options['name']+'  '+options['version']+'\n作者 '+options['author']+'\n\n'+options['intro']
        (stage/'作品说明.txt').write_text(note,'utf-8-sig')
        if options['instructions']:
            message=('仅上传 mod/'+mod.name+' 目录。手动安装请复制 mod 内的作品目录及同名 .mod 到用户文档中的 HOI4 mod 目录，在启动器启用。\n'
                     '宿主及资源依赖 '+('、'.join(dependencies) or '无额外 Mod')+'\n'
                     '保留宿主、所需 DLC 与资源，按加载顺序启用作品。\n')
            if enhanced:
                message+=('国家池可独立使用。额外联动需要通用 0.9.27 插件，所有作品共用一次安装。退出游戏后运行安装模型插件.cmd。\n'
                          '卸载会恢复本次升级前的旧插件，如有旧版，恢复后仍有插件。卸载前不要删除工具目录。\n')
            (stage/'安装说明.txt').write_text(message,'utf-8-sig')
        if enhanced and options['installer']:
            tools=stage/'通用模型插件'
            tools.mkdir()
            for name,src in installer_files().items():
                if name.endswith('.cmd'):
                    # Only the legacy single-work tool may select the old reader.
                    cmd=src.read_text('ascii').replace(' -Action ', ' -LegacyPayload -Action ')
                    (tools/name).write_text(cmd,'ascii')
                else:shutil.copyfile(src,tools/name)
            if not matches(tools/'version.dll',LOADER) or not matches(tools/'hio4_names.dll',PLUGIN):
                raise ValueError('通用插件复制校验失败')
    mod.with_suffix('.mod').write_text(text+'\npath='+quoted('mod/'+mod.name)+'\n','utf8')


def export_mod(state,folder,opts,preview=False,*,_input=False,_review=None):
    from plugin_export import export_utt,quoted
    from cross_export import export_cross
    from independent_assets import protect
    if not isinstance(opts,dict):raise ValueError('导出选项无效')
    scope=opts.get('scope')
    if scope not in ('project','shared','stage'):raise ValueError('请选择导出范围')
    if opts.get('mode') not in ('enhanced','native'):raise ValueError('请选择导出方式')
    for key in ('standalone','installer','instructions'):
        if type(opts.get(key)) is not bool:raise ValueError('无效的导出开关 '+key)
    if (scope!='project' and opts['standalone']) or (opts['mode']=='native' and (opts['installer'] or scope=='stage')):
        raise ValueError('所选范围、安装工具与导出方式不兼容')
    options=dict(opts)
    for key,size in [('name',128),('version',32),('author',128),('intro',5000)]:
        value=opts.get(key,'')
        if not isinstance(value,str) or '\0' in value or len(value)>size:raise ValueError('请检查作品信息 '+key)
        value=value.strip()
        if key in ('name','version'):
            if not value or re.match(r'^(?:[A-Za-z]:[\\/]|[\\/])',value):
                raise ValueError('作品名称和版本不能为空或使用本地路径')
            quoted(value)
        options[key]=value
    if opts.get('cover'):
        image=Path(opts['cover'])
        if not image.is_absolute() or not image.is_file() or image.stat().st_size>8*1024*1024:
            raise ValueError('封面应为不超过 8 MB 的本地 PNG 或 JPEG')
        data=image.read_bytes()
        if data.startswith(b'\x89PNG\r\n\x1a\n'):options['extension']='png'
        elif data.startswith(b'\xff\xd8\xff'):options['extension']='jpg'
        else:raise ValueError('封面需要 PNG 或 JPEG')
        options['cover']=data
    else:options['cover']=None
    if opts.get('folder'):
        folder=Path(opts['folder'])
        if not folder.is_absolute() or not folder.is_dir():raise ValueError('请选择已有的输出文件夹')
    protect(state,folder)
    if not _input and options['mode']=='enhanced' and state['project'].get('plugin_controls',{}).get('multi027'):
        from export_027f import publish
        Path(folder).mkdir(parents=True,exist_ok=True)
        return publish(state,Path(folder),options,preview)
    if not _input and state['project'].get('plugin_controls',{}).get('b2f') and options['mode']=='enhanced':
        from export_026b2f import publish
        return publish(state,Path(folder),options,preview)
    if scope=='stage':
        if preview:
            with TemporaryDirectory() as scratch:
                result=export_utt(state,'USA',Path(scratch),workshop=True,options=options)
                result.pop('path')
                result['patch'].pop('directory')
        else:result=export_utt(state,'USA',folder,workshop=True,options=options)
        result['dependencies']=result['patch']['dependencies']
        enhanced=True
    else:
        result=export_cross(state,folder,standalone=opts['standalone'],all_active=scope=='project',
                            preview_only=preview,options=options,review=_review,_intermediate=_input)
        enhanced=bool(result['managed'] or result.get('inherited_only'))
        if preview and enhanced and opts['installer']:installer_files()
    return dict(result,preview=preview,enhanced=enhanced,installer=enhanced and opts['installer'],scope=scope)
