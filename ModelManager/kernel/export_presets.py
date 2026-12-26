"""Host-specific export presets, separate from the project and its save history."""
from contextlib import closing
import json
import sqlite3
import uuid
from hio4_host_profiles import host
from plugin_controls import compile_controls
from titles_027f3 import formats
from hio4_symbols import check_name_format,upgrade_name_templates
from tier_inheritance import validate_preferences


def sanitize(value, key):
    form=value['form']
    controls=dict(value['controls'])
    options=value['options']
    titles=options['titles']
    # Never capture descriptor fields, folders, IDs, manual pools or foreign hosts.
    form={k:form[k] for k in ('mode','scope','standalone','installer','instructions')}
    if (form['mode'] not in ('enhanced','native') or form['scope'] not in ('shared','project','stage')
        or any(type(form[k])!=bool for k in ('standalone','installer','instructions'))):
        raise ValueError('预设导出方式无效')
    if form['scope']!='project' and form['standalone'] or form['scope']=='stage' and form['mode']=='native':
        raise ValueError('预设的范围与导出方式不兼容')
    if 'filter_groups' in controls:
        controls['filter_groups']={key:controls['filter_groups'].get(key,{})}
    compile_controls({'plugin_controls':controls})
    titles={k:titles.get(k,{}) for k in ('interface_name_formats','interface_name_follow')}
    formats(titles)
    settings={k:options[k] for k in ('format','formatCards','preferences','rules')}
    check_name_format(settings['format'])
    validate_preferences({'tier_preferences':{key:settings['preferences']}})
    if type(settings['formatCards'])!=bool or not isinstance(settings['rules'],list):
        raise ValueError('预设名称或继承设置无效')
    allowed={'role','tag','history','fill','start','fill_selected'}
    settings['rules']=[{k:v for k,v in rule.items() if k in allowed} for rule in settings['rules']]
    result=dict(name_template_version=2,form=form,controls=controls,options=dict(settings,titles=titles))
    if 'icons' in value:
        icons=value['icons']
        if not isinstance(icons,dict) or set(icons)!={'flags','renderAll'} or any(type(v)!=bool for v in icons.values()):
            raise ValueError('图标预设需要国旗与重渲染开关')
        result['icons']=icons
    return result


def read_preset(data):
    value=json.loads(data)
    if value.pop('name_template_version',1)<2:
        options=value['options']
        model={'name_format':options['format']}
        upgrade_name_templates(dict(options['titles'],model_import=model))
        options['format']=model['name_format']
    return value


def manage(project,request,folder):
    key=host(project)
    action=request.get('operation','list')
    name=request.get('name','').strip()
    if action!='list' and (not name or len(name)>64 or not name.isprintable()):
        raise ValueError('请填写 1 至 64 字的预设名称')
    file=folder/'export_presets.sqlite'
    if action=='list' and not file.exists():return []
    with closing(sqlite3.connect(file)) as db, db:
        db.execute('CREATE TABLE IF NOT EXISTS presets (host TEXT, name TEXT, token TEXT, data TEXT, PRIMARY KEY(host,name))')
        if action!='list':
            db.execute('BEGIN IMMEDIATE')
            row=db.execute('SELECT token FROM presets WHERE host=? AND name=?',(key,name)).fetchone()
            if (row[0] if row else '')!=request.get('token',''):
                raise ValueError('预设已变化，请刷新后再操作')
            if action=='delete':
                db.execute('DELETE FROM presets WHERE host=? AND name=?',(key,name))
            elif action=='save':
                data=json.dumps(sanitize(request['value'],key),ensure_ascii=False)
                db.execute('INSERT OR REPLACE INTO presets VALUES(?,?,?,?)',(key,name,uuid.uuid4().hex,data))
            else:raise ValueError('未知预设操作')
        return [dict(name=n,token=t,value=read_preset(data)) for n,t,data in db.execute(
            'SELECT name,token,data FROM presets WHERE host=? ORDER BY name',(key,))]
