"""Shared delivery contract for the 027 cross-country and UTT compilers."""
from pathlib import Path
from hashlib import sha256
from tempfile import TemporaryDirectory
import json
import re
import shutil

ROOT=Path(__file__).resolve().parents[2]
PLUGIN='67979e08f9712712038127f9882bbf8839673c21106efa975f97362d6a8a2c76'
LOADER='8a450eee6cc76a43848689f18a22abfdfccc53d0bd2f5aa7cfe6e2122e1784f0'


def matches(path,digest):
    return path.is_file() and sha256(path.read_bytes()).hexdigest()==digest


F3_PLUGIN='d429c08bfecd8bd7a6f5e666013ac36a68f8a41f12138a34dbe4938522aa69eb'


def installer_files(f3=False):
    manager=ROOT/'ModelManager/kernel'
    accelerator=ROOT.parent/'HOI4-Perf-Accelerator-main'
    loader=accelerator/'release/version.dll'
    dlls=sorted((ROOT/'local/Manual027').glob('*/hio4_names.dll'),reverse=True)
    plugin=next((p for p in dlls if matches(p,PLUGIN)),None)
    if f3:
        plugin=ROOT/'local/Offline027F/F3/hoi4-v1/hio4_names.dll'
        if not matches(plugin,F3_PLUGIN):raise ValueError('找不到校验通过的 F3.1 插件，可取消附带工具')
    if not plugin or not matches(loader,LOADER):
        raise ValueError('未找到校验通过的通用 027 插件或原版加载器。可取消附带工具，单独导出 Mod。')
    files={('hio4_model_plugin.dll' if f3 else 'hio4_names.dll'):plugin,'version.dll':loader,'ModelPlugin.ps1':manager/'ModelPlugin.ps1',
           'HOI4-Perf-Accelerator-LICENSE.txt':accelerator/'LICENSE',
           'MinHook-LICENSE.txt':ROOT/'HIO4_Dual_Probe/v019/plugin/vendor/minhook-1.3.4/LICENSE.txt'}
    files['install.cmd']=ROOT/'安装模型插件.cmd'
    files['uninstall.cmd']=ROOT/'卸载模型插件.cmd'
    for name,path in files.items():
        if not path.is_file():raise ValueError('缺少通用安装工具文件 '+name)
    return files


def metadata_dir(mod):
    # Use a single registry even if an older export was left alongside it.
    return mod/'hoi4' if (mod/'hoi4').exists() else mod/'hio4'


def delivery(stage,mod,options):
    """Only the mod directory is uploaded. Keep launchers and author notes outside it."""
    from plugin_export import quoted
    desc=mod/'descriptor.mod'
    text=desc.read_text('utf8').rstrip()
    # Internal 024/026 compilers retain their pointer-based layout. Only
    # workshop exports carry a manifest and use the public hoi4 directory.
    if (mod/'hio4/manifest.json').is_file():
        if (mod/'hoi4').exists():
            raise ValueError('导出中存在两套插件目录，请检查作品来源')
        (mod/'hio4').rename(mod/'hoi4')
    meta=mod/'hoi4/manifest.json'
    enhanced=meta.is_file()
    dependencies=re.findall(r'"([^"]+)"',next(iter(re.findall(r'dependencies\s*=\s*\{([^}]*)\}',text)), ''))
    f3=enhanced and json.loads(meta.read_text('utf8')).get('protocol')=='B2F1'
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
        (stage/'description.txt').write_text(note,'utf-8-sig')
        if options['instructions']:
            message=('仅上传 mod/'+mod.name+' 目录。手动安装请复制 mod 内的作品目录及同名 .mod 到用户文档中的 HOI4 mod 目录，在启动器启用。\n'
                     '宿主及资源依赖 '+('、'.join(dependencies) or '无额外 Mod')+'\n'
                     '保留宿主、所需 DLC 与资源，按加载顺序启用作品。\n')
            if enhanced:
                version='0.9.27 F3.1' if f3 else '0.9.27.1'
                message+=f'国家池可独立使用。联动需要支持 hoi4 目录的 {version} 插件。\n'
                if options['installer']:
                    message+='退出游戏后运行 model_plugin/install.cmd。卸载时会恢复原有插件，请保留工具目录。\n'
            (stage/'installation.txt').write_text(message,'utf-8-sig')
        if enhanced and options['installer']:
            tools=stage/'model_plugin'
            tools.mkdir()
            for name,src in installer_files(f3).items():
                if not f3 and name.endswith('.cmd'):
                    # Only the legacy single-work tool may select the old reader.
                    cmd=src.read_text('ascii').replace(' -Action ', ' -LegacyPayload -Action ')
                    (tools/name).write_text(cmd,'ascii')
                elif name=='ModelPlugin.ps1':
                    (tools/name).write_bytes(src.read_bytes().replace('安装模型插件.cmd'.encode(),b'install.cmd'))
                else:shutil.copyfile(src,tools/name)
            dll,digest=('hio4_model_plugin.dll',F3_PLUGIN) if f3 else ('hio4_names.dll',PLUGIN)
            if not matches(tools/'version.dll',LOADER) or not matches(tools/dll,digest):
                raise ValueError('通用插件复制校验失败')
    mod.with_suffix('.mod').write_text(text+'\npath='+quoted('mod/'+mod.name)+'\n','utf8')


def export_mod(state,folder,opts,preview=False,*,_input=False,_review=None,history_data=None,registry_data=None):
    from plugin_export import quoted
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
    if 'author' in opts:
        project=state['project']
        state=dict(state,project=dict(project,export_settings={**(project.get('export_settings') or {}),'author':options['author']}))
    image=None
    if opts.get('cover'):
        image=Path(opts['cover'])
    elif not _input:
        # Source installs keep the original in public. Portable builds ship dist.
        manager=Path(__file__).resolve().parents[1]
        image=manager/'public/model-manager-pro.png'
        if not image.is_file():
            image=manager/'dist/model-manager-pro.png'
        if not image.is_file():raise ValueError('缺少管理器默认封面，请选择本地图片')
    if image is not None:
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
    if _input:
        return _compile(state,folder,options,preview,_input,_review)
    from local_mod import identity
    from export_build import previous
    base=Path(folder).resolve()
    key=identity(state['project'])
    nested=scope=='stage'
    prior=_destination(base,key,nested) if history_data is None else None
    if nested and prior is not None:prior=prior/'UTT_USA_027'
    number,names=previous(history_data if history_data is not None else registry_data,key,prior)
    state=dict(state,_export_names=names)
    if preview:
        return _compile(state,folder,options,preview,_input,_review)
    base.mkdir(exist_ok=True,parents=True)
    with TemporaryDirectory(dir=base,prefix='.mod-build-') as tmp:
        result=_compile(state,Path(tmp),options,False,False,_review)
        if (options['mode']=='enhanced' and result.get('managed') and
                not state['project'].get('plugin_controls',{}).get('b2f')):
            result['protocol_id']=key
            result['icon_links']=check_links(Path(result['path'])/'mod'/key,result['protocol_id'])
        target=_name_delivery(state,options,result,key)
        from export_build import stamp
        stamp(target,key,result,options['version'],number+1,names)
        return _publish(state,base,Path(tmp),key,result,history_data=history_data)


def _name_delivery(state,options,result,key):
    """Legacy compilers consume private staging paths until the public delivery is ready."""
    from owned_assets import namespace
    name=result.get('asset_prefix') or namespace(dict(state['project'],export_settings=options))
    if not re.fullmatch('[A-Z][A-Z0-9_]{0,47}',name):raise ValueError('作品资源前缀无效')
    folder=Path(result.get('patch',{}).get('directory') or result['path'])
    mod=folder/'mod'/key
    target=mod.with_name(name)
    if target.exists() or target.with_suffix('.mod').exists():raise ValueError('作品目录重名 '+name)
    mod.rename(target)
    external=mod.with_suffix('.mod')
    text=external.read_text('utf8').rstrip()
    old='path="mod/'+key+'"'
    if not text.endswith(old):raise ValueError('作品描述路径无效')
    external.write_text(text[:-len(old)]+'path="mod/'+name+'"\n','utf8')
    external.rename(target.with_suffix('.mod'))
    note=folder/'installation.txt'
    if note.is_file():note.write_text(note.read_text('utf-8-sig').replace('mod/'+key,'mod/'+name),'utf-8-sig')
    result['payload_name']=name
    return folder


def check_links(mod,expected=None):
    """Read the final, relocated single-work or multi-work registry before replacing anything."""
    from joint_review import lines,read
    h=metadata_dir(mod)
    if expected is None:
        from local_mod import read_record
        marker=read_record(mod.parent.parent/'export_identity.json',{})
        if marker:
            if not isinstance(marker,dict) or marker.get('payload')!=mod.name or not re.fullmatch(
                    r'h4_[0-9a-f]{16}',str(marker.get('project'))):
                raise ValueError('导出目录与作品登记不一致')
            expected=marker['project']
    doc=read(h/'manifest.json')
    stamp,*owners=lines(h/'owners.tsv')
    header,*rules=lines(h/'selection.tsv')
    if (doc.get('protocol')!='B2F1' or doc.get('id')!=(expected or mod.name) or
        type(doc.get('provide_defaults')) is not bool or not owners or
        stamp!=[doc.get('stamp')] or not stamp[0].startswith('H4X_F_') or
        len(header)!=6 or header[:2]!=['B2F1',stamp[0]] or int(header[-1])!=len(rules)):
        raise ValueError('图标联动登记不完整，请检查插件协议和作品标识')
    for alias,parent in doc['models'].items():
        if (not alias.startswith('H4M_H4X_'+doc['id'][3:]+'_') or
            not re.fullmatch(r'[a-zA-Z0-9_]{1,173}_entity',parent)):
            raise ValueError('插件不支持的模型标识 '+alias)
    allow={tuple(row[1:4]) for row in rules if row[0]=='K'}
    count=0
    for tag,profile in owners:
        cards=lines(h/(profile+'.tsv'))
        if not cards:raise ValueError('联动表为空 '+profile)
        for card in cards:
            eq,_,_,alias,icon,_weight,*extra=card
            if (alias not in doc['models'] or len(alias)>180 or not alias.endswith('_'+eq+'_entity')
                or not ((tag,eq,alias) in allow or ('*',eq,alias) in allow)):
                raise ValueError('图标联动缺少对应模型 '+alias)
            if extra and extra[-1]=='0':continue
            if len(icon)>240 or '..' in icon or not re.fullmatch(r'gfx/[a-zA-Z0-9_./-]+\.dds',icon):
                raise ValueError('无效的联动图标 '+icon)
            count+=1
    return count


def _compile(state,folder,options,preview,_input,_review):
    from plugin_export import export_utt
    from cross_export import export_cross
    scope=options['scope']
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
        result=export_cross(state,folder,standalone=options['standalone'],all_active=scope=='project',
                            preview_only=preview,options=options,review=_review,_intermediate=_input)
        enhanced=bool(result['managed'] or result.get('inherited_only'))
        if preview and enhanced and options['installer']:installer_files(bool(result['managed']))
    return dict(result,preview=preview,enhanced=enhanced,installer=enhanced and options['installer'],scope=scope)


def _destination(base,key,nested,name=None):
    from local_mod import export_folders,output,plain
    fixed=base/(('USA_' if nested else 'Mod_')+key)
    for folder in export_folders(base,key):
        if (folder.name=='UTT_USA_027')!=nested:continue
        root=folder.parent if nested else folder
        if not root.exists() and not root.is_symlink():continue
        # Never reuse a directory solely on the strength of its name.
        info=output(folder,key) if plain(root,True) else None
        if (info
                and plain(root/'bindings.json') and plain(root/'equipment.txt')
                and {p.name for p in (folder/'mod').iterdir()}=={info['payload'],info['payload']+'.mod'}):
            return root
        if root==fixed:
            raise ValueError('无法确认导出目录属于当前项目，原文件已保留 '+str(root))
    if name:
        head='USA_' if nested else 'Mod_'
        for i in range(1,10000):
            dest=base/(head+name+('' if i==1 else f'_{i:02d}'))
            if not dest.exists() and not dest.is_symlink():return dest
        raise ValueError('作品目录重名过多 '+name)
    return fixed


def _publish(state,base,scratch,key,result,*,history_data=None,archive=None,restored=None,expected=None):
    """Replace only a complete project export. Keep rollback outside scratch."""
    from independent_assets import protect
    from local_mod import output,plain
    from contextlib import nullcontext
    from export_history import capture,current,prune,transaction
    fresh=Path(result['path']).resolve()
    nested=bool(result.get('patch',{}).get('directory'))
    suffix='UTT_USA_027' if nested else '.'
    if fresh.parent!=scratch or not output(fresh/suffix,key):
        raise ValueError('新导出的作品标识或描述文件不完整，旧版已保留')
    from local_mod import payload_name
    payload=payload_name(fresh/suffix,key)
    dest=_destination(base,key,nested,result.get('payload_name'))
    if result.get('payload_name'):
        default=base/(('USA_' if nested else 'Mod_')+payload)
        if dest!=default and plain(default,True) and plain(default/suffix/'mod'/(payload+'.mod')):
            result.setdefault('warnings',[]).append(
                '已有同名作品 '+payload+'，已分开保存。若需同时启用，请为两个作品设置不同的资源前缀。')
    pointer=fresh/'plugins/HIO4Names/cross_26.txt'
    if pointer.is_file():
        pointer.write_text((dest/'mod'/payload/'hio4').as_posix()+'\n','utf8')
    if expected is not None and dest!=expected:
        raise ValueError('回退位置已变化，请刷新')
    with (transaction(history_data,key,dest) if history_data is not None else nullcontext(archive)) as db:
        if dest.exists():
            protect(state,dest,replacing=True)
            if not plain(dest,True) or dest.resolve().parent!=base or not output(dest/suffix,key):
                raise ValueError('导出位置已变化，请重新导出')
            if db is not None and not current(db):
                capture(db,dest,key,nested,legacy=True)
        if db is not None:
            if history_data is not None and 'build_number' in result:
                from export_build import reserve
                reserve(db,history_data,key,result['build_number'],state['_export_names'])
            result['export_number']=capture(db,fresh,key,nested,restored=restored)
            prune(db)
        _replace(fresh,dest,result,db)
    result['path']=str(dest)
    if nested:result['patch']['directory']=str(dest/suffix)
    return result


def _replace(fresh,dest,result,db):
    import tempfile
    from plugin_export import finish_export
    base=dest.parent
    previous=None
    if dest.exists():
        rollback=Path(tempfile.mkdtemp(dir=base,prefix='.mod-rollback-'))
        previous=rollback/'previous'
        try:
            finish_export(dest,previous)
        except BaseException:
            rollback.rmdir()
            raise
    try:
        finish_export(fresh,dest)
        if db is not None:
            try:
                db.commit()
            except BaseException:
                finish_export(dest,fresh)
                raise
    except BaseException:
        if previous:
            try:
                finish_export(previous,dest)
            except OSError as error:
                raise RuntimeError('无法自动恢复，上一版保留在 '+str(previous)) from error
            rollback.rmdir()
        raise
    if previous:
        try:
            shutil.rmtree(previous)
            rollback.rmdir()
        except OSError:
            result.setdefault('warnings',[]).append('新版本已生效，旧版清理未完成 '+str(rollback))
