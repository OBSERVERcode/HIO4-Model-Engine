"""Run from engine project root, passing game, UTT and USA_AB metadata directories."""
import shutil,hashlib
import csv,sys,re,json,collections,sqlite3
from pathlib import Path
from collections import defaultdict,Counter
import argparse
parser=argparse.ArgumentParser(description='Build the 0.9.24 B patch from the manager or an equipment.txt input')
for name in ('game','utt','metadata'):parser.add_argument(name,type=Path)
parser.add_argument('--input',type=Path)
parser.add_argument('--output',type=Path,default=Path('tests/UTT_USA_B024'))
parser.add_argument('--workshop-id')
parser.add_argument('--prefix')
parser.add_argument('--names',type=Path)
args=parser.parse_args()
wid=args.workshop_id
prefix=args.prefix or 'UTT_USA'
if not re.fullmatch('[A-Z][A-Z0-9_]{0,15}',prefix):raise ValueError('invalid prefix')
stems=json.loads(args.names.read_text('utf8')) if args.names else {}
if not all(isinstance(s,str) and re.fullmatch('[A-Za-z0-9_]{1,63}',s) for s in stems.values()):
 raise ValueError('invalid model name')

if wid and not re.fullmatch('h4_[0-9a-f]{16}',wid):raise ValueError('invalid project ID')
if not __debug__:raise SystemExit('Run without -O')
G,U,ab=args.game,args.utt,args.metadata
root=Path(__file__).resolve().parents[1]
data=root/'data'
sys.path.insert(0,str(root/'kernel'))
if args.input:
 sys.path.insert(0,str(root.resolve().parent/'tools'))
else:
 db=data/((data/'current.txt').read_text('utf-8-sig').strip() if (data/'current.txt').exists() else 'project.sqlite')
 from hio4_core import load
 from plugin_export import export
 with sqlite3.connect(db.resolve().as_uri()+'?mode=ro',uri=True) as c:s=load(c)
ref=list(csv.DictReader((ab/'美国全装备核对.csv').open(encoding='utf-8-sig')))
roster={r['装备ID']:r for r in ref}
read=lambda f:f.read_text('utf-8-sig',errors='replace')

ents={}
for base in (G,U):
 for f in sorted((base/'gfx').rglob('*.asset')):
  if base==G and (U/f.relative_to(G)).exists():continue
  for name in re.findall(r'(?m)^\s*name\s*=\s*"?([\w.-]+_entity)\b',re.sub(r'#.*','',read(f))):ents[name]=f.relative_to(base)
gfx={}
for base in (G,U):
 for f in sorted((base/'interface').rglob('*.gfx')):
  if base==G and (U/f.relative_to(G)).exists():continue
  for n,t in re.findall(r'(?i)\bname\s*=\s*"?([.\w-]+)"?\s*texturefile\s*=\s*"([^"]+)"',re.sub(r'#.*','',read(f))):
   gfx[n.lower()]=t.replace('\\','/')

out=args.output.resolve()
name='H4_UTT_USA_B024'
if out.exists() and any(out.iterdir()):raise FileExistsError(out)
def save(path,text,bom=False):
 path.parent.mkdir(parents=True,exist_ok=True)
 path.write_text(text.rstrip()+'\n','utf-8-sig' if bom else 'utf8')
def render(name,groups):
 d=out/name
 gui=Path('interface/equipmentupgradedesignerwindow.gui')
 (d/gui.parent).mkdir(parents=True)
 if not wid:shutil.copyfile(Path('HIO4_Dual_Probe/v019/dist/HIO4_Dual_UTT')/gui,d/gui)
 save(d/'hio4/buttons.ini','[default]\nmodel = on\nvariant = on')
 save(d/'hio4/model_filter.ini','mode=all\nsource=patch_or_stock\nicons=follow')
 settings=['follow.* = on','protect.* = off']
 for k in groups:
  ui=orig[source(k)]['设计器']
  if ui.get('覆盖原版型号名') is False:settings.append(k+' = off')
  if not ui['选模换名']:settings.append('follow.'+k+' = off')
  if ui['保护输入']:settings.append('protect.'+k+' = on')
 save(d/'hio4/designer_names.ini','\n'.join(settings))
 from utt_stages import compile_stages, native_production_title
 stages,details,research_gfx=compile_stages(groups,orig,source,roster,gfx,(U,G))
 if stages:save(d/'hio4'/('stages_p0.tsv' if wid else 'stages.tsv'),'\n'.join(stages))
 if research_gfx:save(d/'interface/zzzz_h4mm_research.gfx',research_gfx)
 save(out/'stage_resources.json',json.dumps(details,ensure_ascii=False,indent=2))
 result.update(stages=len(stages),production_icons=sum(v['生产图标']!='宿主' for v in details.values()))
 registry=[]
 desc=f'name="HIO4 | UTT USA B 0.9.24"\nversion="0.9.24"\ntags = {{ "Graphics" }}\nsupported_version="1.20.*"\ndependencies = {{ "Ultimate Tech Tree: New Horizons 3.0" }}'
 if wid:desc=desc.replace('0.9.24','0.9.27')
 save(d/'descriptor.mod',desc)
 save(out/(name+'.mod'),desc+f'\npath="{d.as_posix()}"')
 assets=defaultdict(list);db=['USA = {'];langs={'simp_chinese':[],'english':[]}
 for lang,lines in langs.items():
  zh=lang=='simp_chinese'
  if not wid:lines.extend([f' H4_MM_USA_24:0 "H4_MM_ACTIVE"',' H4_UI_DEFAULT_ICON:0 "'+('默认图标' if zh else 'Default icon')+'"',' H4_UI_DEFAULT_ICON_TIP:0 "'+('恢复研究完成时的图标与名称，保留模型。' if zh else 'Reset the research icon and name, keeping the model.')+'"'])
 for k,rows in groups.items():
  for lang,lines in langs.items():
   title=rows[0][3 if lang=='simp_chinese' else 4]
   for prefix in ['H4_DESIGN_','H4_PROD_','H4_BASE_']:
    label=title
    if prefix=='H4_BASE_':
     if details.get(k,{}).get('类型')=='空底盘' or native_production_title(roster[k]['族'],k):continue
     field=orig.get(k,{}).get('生产',{}).get('名称')
     if isinstance(field,dict):label='$'+field['键']+'$' if '键' in field else field['简中' if lang=='simp_chinese' else '英文']
    lines.append(' '+prefix+'USA_'+k+':0 '+json.dumps(label,ensure_ascii=False))
  db.append('    '+k+' = {');icons=[]
  for key,m,i,zh,en,w,iw in rows:
   ent='H4M_'+key+'_entity'
   registry.append('\t'.join([k,roster[k]['族'],roster[k]['派生自'] or k,ent,i,w.replace('.',''),iw.replace('.',''),str(int(orig[source(k)]['设计器']['选模换图']))]))
   assets[ents[m].parent].append('entity = { clone = "'+m+'" name = "'+ent+'" }')
   db.append('        pool = { weight = '+w+(' models_weight = 12000000' if key==rows[0][0] else '')+' models = { '+ent+' } }')
   icons.append('        pool = { weight = '+w+' icons_weight = '+iw+' icons = { '+i+' } }')
   for lang,label in zip(langs,[zh,en]):
    for pre in ('','H4_PICK_'):langs[lang].append(' '+pre+key+':0 '+json.dumps(label,ensure_ascii=False))
  db.extend(icons+['    }'])
 if wid:
  cards='\n'.join(registry)
  stamp='H4X_'+hashlib.sha256(cards.encode()).hexdigest()[:20]
  save(d/'hio4/p0.tsv',cards)
  save(d/'hio4/owners.tsv',stamp+'\nUSA\tp0')
  models={'H4M_'+key+'_entity':entity for rows in groups.values() for key,entity,*_ in rows}
  manifest=dict(type='HIO4ModelPlugin',schema_version=1,minimum_plugin_version='0.9.27',
                id=wid,name='HIO4 | UTT USA B 0.9.27',requires_plugin=False,native_fallback=True,
                dependencies=['Ultimate Tech Tree: New Horizons 3.0'],stamp=stamp,models=models)
  save(d/'hio4/manifest.json',json.dumps(manifest,ensure_ascii=False,indent=2))
 else:save(d/'hio4/cards.tsv','\n'.join(registry))
 save(d/'gfx/interface/equipmentdesigner/graphic_db/zzzz_h4mm.txt','\n'.join(db+['}']))
 for folder,lines in assets.items():save(d/folder/'zzzz_h4mm.asset','\n'.join(lines))
 for lang,lines in langs.items():save(d/f'localisation/replace/zzzz_h4mm_l_{lang}.yml','\n'.join(['l_'+lang+':']+lines),True)

if args.input:
 from appearance import compile_input
 compiled=compile_input(args.input)['装备组']
 if not all(g['国家']=='USA' for g in compiled):raise ValueError('UTT USA 入口仅支持 USA')
 result=dict(country='USA',groups=len(compiled),cards=sum(len(g['模型']) for g in compiled),path=str(args.input))
else:
 result=export(s,'USA',out/'input',roster)
 exp=Path(result['path'])
 compiled=json.loads((exp/'compiled/appearance.json').read_text('utf8'))['装备组']
orig={g['装备']:g for g in compiled}
assert orig.keys()<=roster.keys()
from utt_stages import inherited_source
def source(k):return inherited_source(k,orig,roster)
dds={p.name.lower():p.relative_to(U).as_posix() for p in (U/'gfx/interface').rglob('*.dds')}
extra={'M109':'usa_m109_howitzer_icon.dds','F-117':'usa_f117_nighthawk.dds','F-100':'usa_f100d.dds'}
from semantic_assets import Names,clean
names=Names()
groups={}; report=[]; copies={}
for k in sorted(roster):
 z=source(k)
 if not z:continue
 g=orig[z]; rows=groups[k]=[];used=set()
 for c in sorted(g['模型'],key=lambda x:-float(x['权重'])):
  key='H4MM_USA_'+k+'_'+c['ID']
  stem=stems.get(c['ID']) or clean(c['实体'].removesuffix('_entity')) or 'Model'
  if wid:key=names.take(stem,head='H4X_'+wid[3:]+'_',tail='_'+k,budget=169)
  label=c['名称']
  zh,en=('$'+label['键']+'$',)*2 if '键' in label else (label['简中'],label['英文'])
  model=c['实体'];assert model in ents,model
  icon=c['图标'];reason='管理器'
  if icon=='原版':
   override=next((v for n,v in extra.items() if zh.startswith(n)),None)
   icon=dds[override] if override else gfx['gfx_usa_'+z.lower()+'_medium']
   reason='UTT 装备默认' if not override else 'UTT 同型补图'
  if args.input and re.fullmatch(r'gfx/interface/equipmentdesigner/mmp_auto/[0-9a-f]{24}\.dds',icon):
   f=args.input.parent/'compiled'/icon
   if wid:icon='gfx/interface/equipmentdesigner/'+prefix+'/'+stem+'.dds'
   if icon in copies and copies[icon]!=f:raise ValueError('图标标准名重复 '+icon)
   copies[icon]=f
  else:
   f=next((base/icon for base in [U,G] if (base/icon).is_file()),None)
  assert f and f.read_bytes()[:4]==b'DDS ',(zh,icon)
  if icon.lower() in used:
   icon=('gfx/interface/equipmentdesigner/'+prefix+'/'+names.take(stem,tail='_icon',budget=59)+'.dds'
         if wid else 'gfx/interface/equipmentdesigner/h4mm/'+c['ID']+'.dds')
   assert icon not in copies or copies[icon]==f
   copies[icon]=f;reason+='（同图独立卡）'
  used.add(icon.lower())
  w=c['权重'];iw=c['图标权重']
  if not all(1000<=float(v)<3000 for v in (w,iw)):raise ValueError(k+' 的显示权重超出当前适配器范围')
  if rows and float(w)>=float(rows[-1][5]):raise ValueError(k+' 的模型权重需区分')
  if not rows and g['默认'] not in ('最高权重',c['ID']):raise ValueError(k+' 的默认款需要最高权重')
  rows.append((key,model,icon,zh,en,w,iw))
  report.append([k,roster[k]['年份'],roster[k]['解锁'],z,'直接' if z==k else '继承',zh,en,w,model,icon,reason,f.name])
assert sum(x[4]=='直接' for x in report)==result['cards']
render(name,groups)
from short_names import write_short_names
short_file=(args.input if args.input else exp/'equipment.txt').with_name('short_names.json')
full_file=short_file.with_name('full_names.json')
if full_file.is_file():
 from utt_stages import native_production_title,protect_base_keys
 bases={eq for eq,r in roster.items() if r['派生自'] in ('',eq) and native_production_title(r['族'],eq)}
 write_short_names(out/name,protect_base_keys(json.loads(full_file.read_text('utf-8-sig')),bases),'full')
if short_file.is_file():
 write_short_names(out/name,json.loads(short_file.read_text('utf-8-sig')))
for path,f in copies.items():
 dst=out/name/path;dst.parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(f,dst)
if wid:
 for f in (out/name).rglob('zzzz_h4mm*'):
  if f.is_file():f.rename(f.with_name(f.name.replace('zzzz_h4mm','zzzz_'+prefix)))
with (out/'usa_model_audit.csv').open('w',encoding='utf-8-sig',newline='') as fp:
 cw=csv.writer(fp);cw.writerow('装备 年代 解锁 来源 部署 简中 英文 权重 实体 图标 图标来源 源文件'.split());cw.writerows(report)
result.update(total_groups=len(groups),total_cards=len(report),icon_aliases=len(copies))
save(out/'manifest.json',json.dumps(result,ensure_ascii=False,indent=2))
print(result)
print('unmapped bases',set(roster[k]['派生自'] for k in groups)-groups.keys())

