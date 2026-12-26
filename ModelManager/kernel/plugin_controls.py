"""Serialize only settings accepted by the current legacy and workshop profile readers."""
import re

CROSS_FILTER = 'mode=imported\nsource=managed\nicons=follow'
MODE = ('all','imported','off')
SOURCE = ('patch_or_stock','managed','base','dlc','both')
ICONS = ('follow','keep')


def compile_controls(project):
    raw = project.get('plugin_controls', {})
    if not isinstance(raw,dict) or raw.keys() - {'variant','model','overrides','filter024','hide_host','hide_official','b2f','multi027','provide_defaults','filter_scope','division_merge','utt_extended_only','filter_groups','filter_enabled','buttons_enabled'}:
        raise ValueError('插件设置字段无效')
    def flag(value):
        if type(value) is not bool:
            raise ValueError('按钮开关须为布尔值')
        return 'on' if value else 'off'
    for switch in ('hide_host','hide_official','b2f','multi027','provide_defaults','division_merge'):flag(raw.get(switch,True))
    flag(raw.get('utt_extended_only',True))
    flag(raw.get('filter_enabled',True))
    flag(raw.get('buttons_enabled',True))
    groups=raw.get('filter_groups',{})
    if not isinstance(groups,dict) or any(not isinstance(v,dict) or
            any(not isinstance(k,str) or not re.fullmatch(r'[^/\s]+/[^/\s]+',k) or type(b) is not bool
                for k,b in v.items()) for v in groups.values()):
        raise ValueError('II 级分类屏蔽设置无效')
    if raw.get('filter_scope','imported') not in ('all','imported'):
        raise ValueError('无效的模型过滤范围')
    lines = ['[default]']
    for key in ('model','variant'):
        lines.append(key+' = '+flag(raw.get(key,True)))
    used = set()
    entries = raw.get('overrides',[])
    if not isinstance(entries,list):
        raise ValueError('插件按钮例外应为列表')
    for item in entries:
        if not isinstance(item,dict) or item.keys()-{'scope','id','variant','model'}:
            raise ValueError('插件按钮例外字段无效')
        if not raw.get('buttons_enabled',True):
            continue
        scope, ident = item.get('scope'), item.get('id')
        if scope not in ('equipment','family') or not isinstance(ident,str) or not re.fullmatch('[A-Za-z0-9_]{1,220}',ident):
            raise ValueError('按钮例外需要有效的装备或装备族 ID')
        section=scope+'.'+ident
        if section in used:
            raise ValueError('按钮例外重复 '+section)
        used.add(section)
        lines.append('['+section+']')
        if not ('variant' in item or 'model' in item):
            raise ValueError('按钮例外需要至少一个开关 '+section)
        for key in ('variant','model'):
            if key in item:
                lines.append(key+' = '+flag(item[key]))
    if not raw.get('buttons_enabled',True):
        lines=['[default]','model = off','variant = off']
    cfg=raw.get('filter024',{})
    if not isinstance(cfg,dict) or cfg.keys()-{'mode','source','icons'}:
        raise ValueError('024 过滤选项无效')
    filters=[]
    for key,choices in [('mode',MODE),('source',SOURCE),('icons',ICONS)]:
        value=cfg.get(key,choices[0])
        if value not in choices:
            raise ValueError('024 过滤值无效 '+key)
        if key=='mode' and not raw.get('filter_enabled',True):value='off'
        filters.append(key+'='+value)
    return {'buttons':'\n'.join(lines),'filter024':'\n'.join(filters),'filter026':CROSS_FILTER}


def source_table(project):
    """Only declared host entities, never the entire non-official model pool."""
    from native_fields import roots
    from hio4_source_scan import parse,walk,scalar
    from hio4_source_graph import recover_asset_declarations
    controls=project.get('plugin_controls',{})
    if not controls.get('filter_enabled',True):return '0\t0\n',[]
    flags=[str(int(controls.get(key,True))) for key in ('hide_host','hide_official')]
    names=set()
    warnings=[]
    kind=(project.get('model_import') or {}).get('host_kind','vanilla')
    if kind!='vanilla':
        host=next((path for key,path in roots(project) if key!='原版'),None)
        if not host:
            warnings.append('未连接科技宿主，无法识别宿主自定义模型。请重新连接后再导出以应用宿主过滤。')
        else:
            skipped=0
            for path in (host/'gfx').rglob('*.asset'):
                try:text=path.read_text('utf-8-sig',errors='replace')
                except OSError:
                    skipped+=1
                    continue
                if 'entity' not in text.lower():continue
                try:nodes=parse(text)
                except (ValueError,RecursionError):
                    nodes=recover_asset_declarations(text)
                    skipped+=1
                for node in walk(nodes):
                    if (node['key'] or '').lower()!='entity' or not isinstance(node['value'],list):continue
                    name=scalar(node['value'],'name')
                    if name and len(name.encode())<=512 and not re.search(r'[\0\t\r\n]',name):names.add(name)
            if skipped:warnings.append(f'宿主有 {skipped} 份实体文件无法完整读取，仅过滤可识别的模型。')
    table='\t'.join(flags)+'\n'+''.join(name+'\n' for name in sorted(names))
    if len(names)>60000 or len(table.encode())>4194304:raise ValueError('宿主模型来源表超出读取器限制')
    return table,warnings


def write_sources(mod,table):
    folder=mod/'hio4'
    (folder/'sources.tsv').write_text(table,'utf8',newline='\n')
    (folder/'model_filter.ini').write_text(CROSS_FILTER.replace('source=managed','source=selective')+'\n','utf8',newline='\n')
