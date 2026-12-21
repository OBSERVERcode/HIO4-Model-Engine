"""Source records for the interface field tree. Links always refer to local files."""
from pathlib import Path,PurePosixPath
import re
from native_fields import roots,read_nodes
from hio4_source_scan import walk

HERE=Path(__file__).resolve().parent
RULES={'appearance.py':HERE.parents[1]/'tools/appearance.py',
       **{k:HERE/k for k in ('titles_027f3.py','interface_config.py','plugin_export.py','utt_patch.py','short_names.py')}}
LABELS={'enable_equipments':'解锁装备','start_year':'科研年份','research_cost':'科研花费','leads_to_tech':'后续科技',
        'archetype':'装备族','parent':'上一档','visual_level':'视觉等级','year':'装备年份','sprite':'单位外观',
        'need':'装备需求','picture':'图片','derived_variant_name':'派生设计预填键','variant_name':'型号命名规则',
        'type':'定位类型','is_archetype':'装备族声明','name':'资源名称','texturefile':'贴图文件','model':'模型',
        'models':'模型池','icons':'图标池','weight':'权重','icons_weight':'图标权重','models_weight':'模型权重','sub_units':'适用单位'}
def record(source,path,line,code,label):
    return dict(source=source,path=path,line=line,code=code,label=label)
def block(source,path,node,title):
    def make(n,label):
        code=n['code'].strip()
        if len(code)>310:code=code.splitlines()[0]
        if n['key']=='name' and title=='科研':label='科技树分组'
        return record(source,path,n['line'],code,label)
    head=record(source,path,node['line'],node['code'].partition('{')[0]+'{',title)
    head['children']=[{**head,'label':'定义'}]+[make(n,LABELS[n['key']]) for n in walk(node['value']) if n['key'] in LABELS]
    return head

def target(project,source,rel):
    if source=='插件':
        if rel not in RULES:raise ValueError('未知规则文件')
        return RULES[rel]
    root=dict(roots(project)).get(source)
    p=PurePosixPath(rel)
    if root is None or not p.parts or p.parts[0] not in ('common','interface','localisation','gfx') or '..' in p.parts or '\\' in rel or ':' in rel:
        raise ValueError('来源目录无效')
    path=(root/rel).resolve()
    if not path.is_relative_to(root.resolve()) or path.suffix.lower() not in ('.yml','.txt','.gui','.gfx','.asset') or not path.is_file():
        raise ValueError('文件不可用，请重新读取宿主')
    return path

def view(project,q):
    path=target(project,q['source'],q['path'])
    if path.stat().st_size>32*1024*1024:raise ValueError('文件过大，无法预览')
    text=path.read_text('utf-8-sig',errors='replace').splitlines()
    line=int(q['line'])
    if not 1<=line<=len(text):raise ValueError('源文件已变化，请重新读取宿主')
    start=max(1,line-90)
    return dict(path=str(path),line=line,start=start,total=len(text),lines=text[start-1:line+90])

def controls(project):
    result={}
    files={
      'tech':('countrytechtreeview','technology_info_window',{'tech_info_title':'科技名称','tech_info_description':'科技描述'}),
      'army':('countryproductionlineview','military_equipment_info_entry',{'name':'生产设计名','general_name':'装备类型名','equipment_icon':'生产图标'}),
      'navy':('countryproductionlineview','naval_equipment_info_entry',{'name':'生产设计名','general_name':'装备类型名','equipment_icon':'生产图标'}),
      'upgrade':('equipmentupgradedesignerwindow','equipment_upgrade_designer_window',{'variant_name':'改型名称','equipment_select_model':'选择模型'}),
      'model':('equipmentdesignerview','equipment_designer_3d_model_entry',{'name':'模型名称'}),
      'icon':('equipmentdesignerview','equipment_designer_sprite_entry',{'name':'图标名称'}),
      'ship':('equipmentdesignerview','equipments',{'name':'设计名称'}),
      'special':('special_projects/simple_project_roster','project_name',{'project_name_specific':'项目专名','project_name_default':'项目默认名'})}
    for typ in ('tank','plane'):
        files[typ]=(typ+'_designer_view','equipments',{'name':'设计名称','blueprint_type_name':'蓝图标题','role_text':'装备定位'})
    for key,(stem,anchor,fields) in files.items():
        rel='interface/'+stem+'.gui'
        for src,root in roots(project):
            p=root/rel
            if not p.is_file():continue
            rows=[]
            for i,line in enumerate(p.read_text('utf-8-sig',errors='replace').splitlines(),1):
                match=re.match(r'^\s*name\s*=\s*"([^"]+)"',line)
                if not match:continue
                token=match[1]
                if token==anchor and not rows:
                    rows.append(record(src,rel,i,line.strip(),'窗口或容器'))
                elif rows and token in fields:
                    rows.append(record(src,rel,i,line.strip(),fields.pop(token)))
                    if not fields:break
            if rows:result[key]={**rows[0],'children':rows}
            break
    return result

def rules():
    groups=[]
    for file,title,labels in [
        ('plugin_export.py','插件导入',{'国家 = ':'国家与命名空间','屏蔽 = 导入时':'默认与屏蔽',' 实体 = ':'型号、图标与权重',"titles=":'卡片名称'}),
        ('titles_027f3.py','界面命名',{"t['defaults'][lang]":'定位与年份'}),
        ('interface_config.py','阶段设置',{"production['空底盘']":'空底盘',"production['模型']":'初始模型',"production['图标']":'初始图标',"designer={":'选模换名',"for flag,initial":'联动规则',"for k in {'科技'":'阶段字段',"parts.append(k+' = '+choice":'资源字段'}),
        ('appearance.py','输入解析',{'design=fields(':'设计器字段','def stage(':'阶段读取',"block['设计器']":'设计配置'}),
        ('short_names.py','名称覆盖',{'zzzz_h4mm_':'本地化文件','lines.append(':'写入键值'}),
        ('utt_patch.py','UTT 补丁',{'designer_names.ini':'命名设置','compile_stages(groups':'阶段表','H4_BASE_':'生产标题','graphic_db/':'候选池'})]:
        rows=[]
        if not RULES[file].is_file():continue
        for i,line in enumerate(RULES[file].read_text('utf-8-sig').splitlines(),1):
            for term in list(labels):
                if term in line:rows.append(record('插件',file,i,line.strip(),labels.pop(term)))
        if rows:groups.append({**rows[0],'label':title,'children':rows})
    return groups

def pools(project,q):
    tag,eq=q['tag'],q['equipment']
    if not re.fullmatch(r'[A-Za-z0-9_]+',eq):return []
    seen=set()
    out=[]
    for src,root in roots(project):
        for p in sorted((root/'gfx/interface/equipmentdesigner/graphic_db').glob('*.txt')):
            if p.name.lower() in seen:continue
            seen.add(p.name.lower())
            if eq.encode() not in p.read_bytes():continue
            for country in read_nodes(p):
                if country['key'] not in (tag,'default') or not isinstance(country['value'],list):continue
                for node in country['value']:
                    if node['key']==eq and isinstance(node['value'],list):
                        out.append(block(src,p.relative_to(root).as_posix(),node,'图标与模型 · '+country['key']))
    return out

