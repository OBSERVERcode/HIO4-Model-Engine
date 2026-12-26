"""Compile saved projects in an isolated directory. No registration or export history."""
from contextlib import closing
from pathlib import Path
from tempfile import TemporaryDirectory

from hio4_core import load
from hio4_host_profiles import host
from independent_assets import retained
from local_mod import identity
from project_library import listing,read_only,resolve_source,token


def prepare(states):
    ids=set()
    options=[]
    expected=None
    for state in states:
        p=state['project']
        pref=p.get('export_settings') or {}
        label=p['name']
        if (p.get('project_kind')=='batch' or not p.get('plugin_controls',{}).get('multi027')
                or pref.get('mode','enhanced')!='enhanced'):
            raise ValueError(label+' 请先启用多作品增强导出并保存')
        key=identity(p)
        if key in ids:raise ValueError(label+' 作品 ID 重复，同一作品的不同副本不能联合加载 '+key)
        ids.add(key)
        target=host(p),retained(p)
        if expected and target!=expected:raise ValueError(label+' 游戏目录或宿主依赖与首个项目不一致')
        expected=target
        # Never trust a project's output directory or internal compiler flags.
        options.append(dict(name=pref.get('name',p.get('mod_name') or label),
                            version=pref.get('version',p.get('mod_version') or '1.0'),
                            standalone=pref.get('standalone',p.get('model_import',{}).get('package_mode')=='standalone'),
                            mode='enhanced',scope='project',installer=False,instructions=False))
    return options


def compile_joint(states,data=None):
    from asset_conflicts import isolated_playset
    from interface_config import role_data
    from mod_export import export_mod
    from joint_review import read_work,compare
    configs=prepare(states)
    technologies={}
    works=[]
    with TemporaryDirectory(prefix='joint-') as tmp,isolated_playset():
        for i,(state,opts) in enumerate(zip(states,configs,strict=True)):
            try:
                _,tiers,_=role_data(state)
                technologies.update({eq:t.get('technology','') for eq,t in tiers.items()})
                # The dry run must see the current successful build count
                # without committing a build or consuming a history number.
                args={'registry_data':data} if data is not None else {}
                result=export_mod(state,Path(tmp)/str(i),opts,**args)
                works.append(read_work(result))
            except (ValueError,OSError) as exc:
                raise ValueError(state['project']['name']+' · '+str(exc)) from exc
        return compare(works,technologies)


def dispatch(data,path,q):
    excluded=set(q['excluded'])
    if q.get('list'):
        rows=listing(data,excluded,templates=True)
        current=token(data,path)
        rows['items']=[r for r in rows['items'] if r['key']!=current]
        return rows
    keys=q.get('keys')
    if (not isinstance(keys,list) or len(keys)<2 or any(not isinstance(k,str) for k in keys)
            or keys.count('@')!=1 or len(set(keys))!=len(keys)):
        raise ValueError('请选择当前项目和至少一个不同的已保存项目')
    states=[]
    stamps=[]
    for key in keys:
        if key=='@':
            base,source=data,path
            key=token(base,source)
            current=True
        else:
            base,source=resolve_source(data,excluded,key)
            current=False
        with closing(read_only(source)) as db:
            state=load(db)
        if current and q.get('revision')!=state['project']['revision']:
            raise ValueError('当前项目修订已变化，请刷新后重新检查')
        states.append(state)
        stamps.append((base,source,key))
    result=compile_joint(states,data)
    if any(token(base,source)!=key for base,source,key in stamps):
        raise ValueError('联合检查期间项目已变化，请刷新项目列表后重试')
    return result
