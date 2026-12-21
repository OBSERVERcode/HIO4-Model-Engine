"""Join source inventories without selecting a preferred model or changing B output."""
from collections import Counter
from pathlib import Path
import ast
import csv
import json
import sys


def rows(folder,name):
    with (folder/(name+'.csv')).open(encoding='utf-8-sig',newline='') as f:
        yield from csv.DictReader(f)


def reason(msg):
    return msg.split(':',1)[0].split(' (context')[0][:70]


def summarize(folder):
    data=json.loads((folder/'summary.json').read_text('utf8'))
    extra=json.loads((folder/'entries.json').read_text('utf8'))
    c=Counter(data['counts'])
    blocked=Counter()
    issues=Counter()
    paths={r['sprite']:r['path'] for r in rows(folder,'sprites') if r['path']}
    files={r['path'].lower():r['path'] for r in rows(folder,'files')}
    found={}
    with (folder/'source_icons.csv').open('w',encoding='utf-8-sig',newline='') as f:
        w=csv.writer(f)
        w.writerow(['token','source','designer_issue'])
        for r in rows(folder,'icons'):
            key=r['token']
            path=r['path'] or paths.get(key) or files.get(key.lower())
            if path:
                found[key]=path
                c['png']+=path.lower().endswith('.png')
            else:issues[reason(r['issue'])]+=1
            w.writerow([key,path,r['issue']])
    c['source_icons']=len(found)
    for r in rows(folder,'models'):
        if r['local']=='True' and r['status']!='resolved':
            messages=ast.literal_eval(r['issues'])
            blocked[messages[0] if messages else 'unknown']+=1
    c['blocked']=sum(blocked.values())
    c['missing_icon']=sum(issues.values())
    exact=Counter()
    for r in rows(folder,'entries'):
        if r['exact_entity']=='True':exact[r['kind']]+=1
    for r in rows(folder,'routes'):
        if r['icon']:
            c['specified']+=1
            if r['icon'] in found:
                c['source_pairs']+=1
                c['hints']+=r['evidence']=='同权候选'
        c['loc_flags']+=r['conflicts'] not in ('','[]')
    for lang in ('en','zh'):
        c[lang]=c[lang+'_装备']+c[lang+'_型号']+c[lang+'_预设']
        assert c[lang]+c[lang+'_缺失或未解']==c['routes']
    assert c['resolved']+c['blocked']==c['visited']==c['entities']
    assert c['source_icons']+c['missing_icon']==c['tokens']
    assert c['dds']+sum(data['reasons'].values())==c['routes']
    assert c['dds']<=c['source_pairs']<=c['specified']<=c['routes']
    for name,n,d in [('实体依赖','resolved','entities'),('精灵定位','sprite_files','sprites'),
                     ('源图定位','source_icons','tokens'),('指定图定位','source_pairs','specified'),
                     ('有装备路径','with_route','entities'),('英文','en','routes'),('简中','zh','routes')]:
        c[name+'率']=f"{c[n]/c[d]:.2%}" if c[d] else '—'
    result=dict(counts=c,entries=extra['entries'],exact=exact,entry_errors=extra['errors'],
                blocked=dict(blocked.most_common()),icons=issues,**{k:v for k,v in data.items() if k!='counts'})
    (folder/'coverage.json').write_text(json.dumps(result,ensure_ascii=False,indent=2),'utf8')
    return result


def report(target,sources=None):
    sources=sources or ['原版','UTT','KR','千禧黎明']
    results=[summarize(target/s) for s in sources]
    with (target/'coverage.csv').open('w',encoding='utf-8-sig',newline='') as f:
        w=csv.writer(f)
        w.writerow(['统计组','指标',*sources])
        for section in ('counts','entries','exact','kinds','reasons','icons','errors','blocked'):
            for k in dict.fromkeys(k for r in results for k in r[section]):
                w.writerow([section,k,*(r[section].get(k,0) for r in results)])
        w.writerow(['errors','entry_errors',*(r['entry_errors'] for r in results)])


if __name__=='__main__':
    report(Path(sys.argv[1]),sys.argv[2:])
