"""Offline compiler for HIO4 appearance input v1. Python 3.10+."""
from pathlib import Path
from decimal import Decimal
import argparse,csv,json,re,sys

class Block(dict):
    def __init__(self,loc):
        super().__init__()
        self.loc=loc
        self.at={}
        self.sequence=[]

def check(ok,where,msg):
    if not ok: raise ValueError(f'{where}  {msg}')

def parse(file):
    text=file.read_text('utf-8-sig')
    tokens=[]
    for n,line in enumerate(text.splitlines(),1):
        pos=0
        while pos<len(line):
            loc=f'{file.name}:{n}'
            m=re.compile(r'\s+|#[^\n]*|[{}=]|"(?:\\.|[^"\\])*"|[^#"\s{}=]+').match(line,pos)
            check(m,loc,'引号未闭合')
            pos=m.end()
            t=m[0]
            if not t.isspace() and not t.startswith('#'):tokens.append((t,loc,m.start()))
    it=iter(tokens)
    def pool_value(key,loc):
        # Preserve adjacent trigger tokens (>=, !=, etc.) and repeated predicates.
        values=[]
        depth=1
        previous=None
        for t,where,pos in it:
            if t=='{':depth+=1
            if t=='}':depth-=1
            if not depth:
                if key in ('限制','limit'):
                    return ' '.join(values)
                return values
            if key in ('限制','limit'):
                if previous==(where,pos):
                    values[-1]+=t
                else:values.append(t)
                previous=(where,pos+len(t))
            else:
                check(t not in ('{','}','='),where,key+' 需要平铺列表')
                values.append(t.strip('"'))
        check(False,loc,'缺少 }')
    def read(start,top=False,pool=False):
        out=Block(start)
        for k,loc,_ in it:
            if k=='}':
                check(not top,loc,'多余的 }')
                return out
            check(k not in ('{','=') and next(it,('',loc))[0]=='=',loc,k+' 后需要 =')
            v=next(it,('',loc))[0]
            check(v not in ('','}','='),loc,k+' 缺值')
            if v=='{':
                v=pool_value(k,loc) if pool else read(loc,pool=k if top and k in ('国家组','跨国','原生池') else False)
            else:
                check(not pool or k not in ('限制','limit'),loc,'限制需要触发器块')
                v=v.strip('"')
            if top and k in ('型号','装备','国家组','跨国','原生池'):
                check(isinstance(v,Block),loc,k+' 需要 {}')
                k+=str(len(out))
            if pool=='原生池':
                out.sequence.append((k,v))
                if k in out and out.get('保留重复')=='是' and k in ('weight','models_weight','icons_weight','models','icons'):
                    continue
            check(k not in out,loc,'重复字段 '+k)
            out[k]=v
            out.at[k]=loc
        check(top,start,'缺少 }')
        return out
    return read(file.name,True)

def fields(b,allowed,aliases=None):
    check(isinstance(b,Block),getattr(b,'loc',str(b)),'需要字段块')
    out=Block(b.loc)
    for k,v in b.items():
        key=(aliases or {}).get(k,k)
        check(key in allowed.split(),b.at[k],'未知字段 '+k)
        check(key not in out,b.at[k],'重复字段 '+key)
        out[key]=v
        out.at[key]=b.at[k]
    return out

def ident(value,loc):
    check(isinstance(value,str) and re.fullmatch('[A-Za-z0-9_]+',value),loc,'ID 缺失或无效 '+str(value))
    return value

def title(v,loc):
    if isinstance(v,str):
        check(bool(v.strip()),loc,'名称不能为空')
        return {'简中':v,'英文':v}
    d=fields(v,'简中 英文 键')
    if set(d)=={'键'}:return {'键':ident(d['键'],loc)}
    check(set(d)=={'简中','英文'} and all(isinstance(x,str) and x.strip() for x in d.values()),loc,'名称需要简中、英文，或单独的键')
    return dict(d)

def weight(v,loc):
    check(isinstance(v,str) and re.fullmatch(r'\d{1,6}(\.\d{1,2})?',v),loc,'权重请填非负数，最多两位小数')
    return format(Decimal(v),'.2f')

def yes(v,loc):
    check(v in ('是','否'),loc,'开关填是或否')
    return v=='是'

def compile_input(file, *, allow_cross=False):
    folder=file.parent
    sources=[file]+[f for group in ['models','targets'] for f in sorted((folder/group).rglob('*.txt'))]
    models,targets={},[]
    pools=[]
    project=Block(file.name)
    def register(key,b):
        ident(key,b.loc)
        check(key not in models,b.loc,'重复型号 '+key)
        d=fields(b,'ID 继承 名称 名称键 实体 图标 权重 图标权重 外观衍生 来源国')
        models[key]=d
        child=d.pop('外观衍生',None)
        if child is not None:
            check(isinstance(child,Block) and '继承' not in child,d.loc,'外观衍生不能另设父项')
            child['继承']=key
            child.at['继承']=child.loc
            register(child.get('ID'),child)
    for f in sources:
        tree=parse(f)
        for k,b in tree.items():
            loc=tree.at[k]
            if k in ('项目','国家','命名空间'):
                check(f==file,loc,'项目设置只写在入口文件')
                if k=='项目': pairs=fields(b,'国家 命名空间')
                else:pairs={k:b}
                for a,v in pairs.items():
                    check(a not in project,loc,'重复项目字段 '+a)
                    project[a]=ident(v,loc)
            elif k.startswith('型号') and k[2:].isdigit():
                register(b.get('ID'),b)
            elif m:=re.fullmatch(r'(国家组|跨国|原生池)\d+',k):
                check(allow_cross,loc,'跨国工程请使用 tools/appearance.py 或 allow_cross=True')
                pools.append((m[1],b))
            else:
                check(isinstance(b,Block),loc,'装备需要 {}')
                if not (k.startswith('装备') and k[2:].isdigit()):
                    check('ID' not in b,loc,'装备 ID 已由块名给出')
                    b['ID']=k
                    b.at['ID']=loc
                targets.append(b)
    ns=project.get('命名空间','HIO4')
    def resolve(key,trail=()):
        check(key in models,models[trail[-1]].loc if trail else file,'未定义型号 '+key)
        d=models[key]
        check(key not in trail,d.loc,'循环继承 '+str(trail+(key,)))
        base=resolve(ident(d['继承'],d.loc),trail+(key,)) if '继承' in d else {}
        return merge(base,d)
    def merge(base,d):
        out=dict(base)
        check(not ('名称' in d and '名称键' in d),d.loc,'名称与名称键重复')
        if '名称键' in d:out['名称']={'键':ident(d['名称键'],d.loc)}
        if '名称' in d:out['名称']=title(d['名称'],d.loc)
        for k in ('实体','权重','图标','图标权重','来源国'):
            if k in d:out[k]=d[k]
        return out
    library={k:resolve(k) for k in models}
    if pools:
        from cross_language import compile_pools
        check(not targets,file,'跨国工程与旧版装备阶段请拆分到不同工程')
        check('命名空间' not in project,file,'跨国登记使用固定 H4X 命名空间')
        return compile_pools(pools,library,project.get('国家'),fields,weight)
    for d in models.values():
        check('来源国' not in d,d.loc,'来源国仅用于跨国型号')
    groups={}
    for raw in targets:
        g=fields(raw,'ID 国家 定位 年代 解锁 候选 科技 生产 设计器 默认 屏蔽',
            {'模型':'候选','科技解锁的生产':'生产','解锁生产':'生产','设计器内':'设计器'})
        country=ident(g.get('国家',project.get('国家')),g.loc)
        check(re.fullmatch('[A-Z0-9]{3}',country),g.loc,'国家需要三位大写代码')
        equip=ident(g.get('ID'),g.loc)
        key=country+'/'+equip
        check(key not in groups,g.loc,'重复目标 '+key+'，细分定位请使用独立装备 ID')
        check(g.get('解锁','沿用宿主')=='沿用宿主',g.loc,'当前仅支持沿用宿主解锁')
        check(isinstance(g.get('定位',''),str),g.loc,'定位应为文字')
        cards=g.get('候选')
        check(isinstance(cards,Block) and cards,g.loc,'缺少模型')
        year=g.get('年代')
        if year is not None:check(isinstance(year,str) and re.fullmatch('[0-9]{4}',year),g.loc,'年代须四位年份')
        design=fields(g.get('设计器',Block(g.loc)),'默认 名称 图标 模型 装备匹配 选模换图 选模换名 保护输入 无匹配图标 覆盖原版型号名',
          {'默认选中':'默认','选模换图标':'选模换图','选模换名称':'选模换名','保护手输':'保护输入'})
        check(not ('默认' in g and '默认' in design),g.loc,'默认重复指定')
        default=g.get('默认',design.get('默认','最高权重'))
        check(isinstance(default,str) and (default in cards or default in ('最高权重','原版')),design.loc,'默认不在本组 '+str(default))
        result=[]
        for idx,mid in enumerate(sorted(cards)):
            loc=cards.at[mid]
            ident(mid,loc)
            check(mid not in ('原版','最高权重'),loc,'保留名称')
            b=cards[mid]
            if isinstance(b,str):
                value=weight(b,loc)
                b=Block(loc)
                b['权重']=value
                b.at['权重']=loc
            d=fields(b,'引用 实体 图标 名称 名称键 权重 图标权重 图标名称 模型名称')
            ref=ident(d.get('引用',mid),loc)
            check(ref in library or ('实体' in d and '引用' not in d),loc,'未知型号 '+ref)
            r=merge(library.get(ref,{}),d)
            for field in ('图标名称','模型名称'):
                if field in d:r[field]=title(d[field],d.at[field])
            ident(r.get('实体'),loc)
            check('名称' in r,loc,mid+' 缺名称或名称键')
            icon=r.get('图标','原版')
            check(isinstance(icon,str) and (icon=='原版' or re.fullmatch(r'GFX_\w+|gfx/[\w./-]+\.dds',icon)) and '..' not in icon,loc,'图标需要 GFX 键、gfx/...dds 或原版')
            r['图标']=icon
            if '权重' not in r:
                check(year is not None,loc,mid+' 未指定权重，请补年代或权重')
                check(idx<99,loc,'超出自动权重范围，请显式填写')
                rank=99 if mid==default else (98 if default in cards else 99)-idx
                r['权重']=f'{int(year)//10*10}.{rank:02d}'
            r['权重']=weight(r['权重'],loc)
            r['图标权重']=weight(r.get('图标权重',r['权重']),loc)
            r['ID']=mid
            r['键']=f'{ns}_{country}_{equip}_{mid}'
            for field,suffix in [('图标名称','_ICON'),('模型名称','_MODEL')]:
                if field in r:r[field+'键']=r[field].get('键',r['键']+suffix)
            result.append(r)
        result.sort(key=lambda x:(-Decimal(x['权重']),x['ID']))
        if default=='最高权重':
            check(len(result)==1 or result[0]['权重']!=result[1]['权重'],g.loc,'最高权重并列，请指定默认或区分权重')
        def choice(v,loc):
            if isinstance(v,Block):
                d=fields(v,'预览 选中')
                check(len(d)==1 and isinstance(next(iter(d.values())),str),loc,'预览与选中二选一')
                return {k:choice(value,loc) for k,value in d.items()}
            check(v in cards or v in ('原版','最高权重'),loc,'卡号不在本装备 '+v)
            return v
        def stage(b):
            out={}
            for k,v in b.items():
                if k in ('名称','副标题','描述'):out[k]=v if v in ('原版','自动') else title(v,b.at[k])
                elif k in ('图标','模型') and v=='跟随科研' and b is prod_fields:out[k]=v
                elif k=='图标' and isinstance(v,str) and v not in cards and re.fullmatch(r'GFX_\w+|gfx/[\w./-]+\.dds',v):
                    check('..' not in v,b.at[k],'非法图标路径')
                    out[k]=v
                elif k in ('图标','模型','装备匹配','无匹配图标'):out[k]=choice(v,b.at[k])
                elif k=='类型':
                    check(v=='空底盘',b.at[k],'仅支持空底盘')
                    out[k]=v
                elif k!='默认':out[k]=yes(v,b.at[k])
            return out
        block={'国家':country,'装备':equip,'定位':g.get('定位',''),'默认':default,'模型':result}
        prod_fields=fields(g.get('生产',Block(g.loc)),'名称 图标 模型 类型 副标题')
        for k,settings in [('科技',fields(g.get('科技',Block(g.loc)),'名称 图标 模型 描述')),('生产',prod_fields)]:
            block[k]={'名称':'原版','图标':'原版','模型':'原版',**stage(settings)}
        # Omission and explicit inheritance have identical semantics in B.
        missing=[name for name in ('图标','模型') if prod_fields.get(name,'跟随科研')=='跟随科研']
        if missing:
            block['生产']['跟随科研']=missing
            for name in missing:block['生产'][name]=block['科技'][name]
        block['设计器']={'选模换图':True,'选模换名':True,'保护输入':True,**stage(design)}
        block['屏蔽']=g.get('屏蔽','不变')
        check(block['屏蔽'] in ('不变','导入时','全部','关闭'),g.loc,'未知屏蔽方式')
        groups[key]=block
    check(groups,file,'没有装备')
    keys=[c['键'].lower() for g in groups.values() for c in g['模型']]
    check(len(keys)==len(set(keys)),file,'展开后的本地化键冲突')
    return {'版本':1,'命名空间':ns,'装备组':[groups[k] for k in sorted(groups)]}

def export(data,out):
    if '跨国' in data:
        from cross_language import export_pools
        return export_pools(data,out)
    text=json.dumps(data,ensure_ascii=False,indent=2,sort_keys=True)+'\n'
    out.mkdir(parents=True,exist_ok=False)
    (out/'appearance.json').write_text(text,'utf8')
    with (out/'cards.csv').open('w',encoding='utf-8-sig',newline='') as f:
        writer=csv.writer(f)
        writer.writerow(['国家','装备','定位','型号','实体','图标','权重','图标权重','默认目标','本地化键','简中','英文'])
        for g in data['装备组']:
            for c in g['模型']:
                n=c['名称']
                writer.writerow([g['国家'],g['装备'],g['定位'],c['ID'],c['实体'],c['图标'],c['权重'],c['图标权重'],g['默认'],n.get('键',c['键']),n.get('简中',''),n.get('英文','')])
    for lang,key in [('simp_chinese','简中'),('english','英文')]:
        lines=['l_'+lang+':']
        for g in data['装备组']:
            for c in g['模型']:
                for field in ('图标名称','模型名称'):
                    if field in c and key in c[field]:
                        lines.append(' '+c[field+'键']+':0 '+json.dumps(c[field][key],ensure_ascii=False))
                if key in c['名称']:
                    lines.append(' '+c['键']+':0 '+json.dumps(c['名称'][key],ensure_ascii=False))
        (out/f'appearance_l_{lang}.yml').write_text('\n'.join(lines)+'\n','utf-8-sig')

if __name__=='__main__':
    ap=argparse.ArgumentParser()
    ap.add_argument('file',type=Path)
    ap.add_argument('--out',type=Path)
    args=ap.parse_args()
    try:
        data=compile_input(args.file,allow_cross=True)
        if args.out:export(data,args.out)
        if '跨国' in data:
            print('语法通过，联动分配',len(data['跨国']['deployments']),'原生池',len(data['原生池']))
        else:
            print('语法通过，装备组',len(data['装备组']),'模型',sum(len(g['模型']) for g in data['装备组']))
    except (ValueError,OSError) as e:sys.exit('输入未完成 '+str(e))

