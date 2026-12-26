"""Read-only project diagnostics. Use each import's own ordered source graph."""
from collections import defaultdict, Counter
from functools import lru_cache
from pathlib import Path
import os

from hio4_source_graph import SourceGraph, game_resource_path, declaration_signature
from project_recovery import digest


def key(path):
    return (path or '').replace('\\','/').casefold()


class Resources:
    def __init__(self,state):
        self.sources={s['source_uid']:s for s in state.get('sources',[])}
        self.by_id={}
        self.registered=defaultdict(list)
        self.hash=lru_cache(None)(digest)
        for r in state.get('resources',[]):
            if r.get('deleted'):continue
            self.by_id[r['resource_uid']]=r
            self.registered[key(r.get('relative_path'))].append(r)

    def managed_icon(self,r):
        uid=r.get('source_uid')
        source=self.sources.get(uid,{})
        if source.get('kind')!='physical' or source.get('usage')!='icon':return None
        library=Path(os.environ.get('HIO4_MANAGER_DATA') or Path(__file__).resolve().parent.parent/'data').resolve()/'library'
        root=library/uid
        path=root/r['relative_path']
        if (not uid or root.parent!=library or root.resolve()!=root or
            Path(source['root_path']).resolve()!=root or not path.is_relative_to(root) or
            path.resolve()!=path or path.suffix.lower()!='.dds' or not r.get('sha256')):
            raise ValueError('托管 DDS 登记路径无效，请重新导入')
        return path

    def icon_issue(self,icon,uid=None):
        rows=self.registered.get(key(icon),[])
        if uid:
            r=self.by_id.get(uid)
            if not r or r not in rows:return '绑定的 DDS 登记已失效'
            rows=[r]
        paths=set()
        try:
            for r in rows:
                managed=self.managed_icon(r)
                if managed:
                    if not managed.is_file():return '未找到托管 DDS，请重新导入'
                    if self.hash(managed)!=r['sha256']:return '托管 DDS 内容已变化，请重新导入'
                    paths.add(managed)
                elif r.get('original_path') and Path(r['original_path']).is_absolute():
                    paths.add(Path(r['original_path']))
            if any(not p.is_file() for p in paths):return '未找到已登记的 DDS 文件'
            if len(paths)>1 and len({self.hash(p) for p in paths})>1:return '同路径 DDS 内容冲突，未指定资源'
        except ValueError as exc:return str(exc)
        except OSError:return '已登记的 DDS 文件不可读'
        return ''


class AuditGraph(SourceGraph):
    def effective_view(self,kind,name,stack=()):
        records=self.index.get((kind,name),[])
        try:
            result=super().effective_view(kind,name,stack)
        except ValueError as exc:
            if len(records)>1 and 'Ambiguous' in str(exc):
                self.note('conflict',kind+' '+name,' | '.join(str(d['layer'])+' '+d['path'] for d in records))
            raise
        if len(records)>1:
            different=len({declaration_signature(d['node']['value']) for d in records})>1
            self.note('override' if different else 'same',kind+' '+name,
                      ' → '.join(str(d['layer'])+' '+d['path'] for d in sorted(records,key=lambda d:d['layer'])))
        self.trace(result['relative'])
        return result

    def trace(self,relative):
        for old,reason in self.overrides.get(relative.lower(),[]):
            current=self.files.get(relative.lower())
            if current:
                # A DLC can appear both as installed fallback and as an explicit source.
                if Path(old['path'])==Path(current['path']):continue
                equal=self.hash(Path(old['path']))==self.hash(Path(current['path']))
                self.note('same' if equal else 'override',relative,
                          f"{reason} · {old['layer']} {old['path']} → {current['layer']} {current['path']}")
            else:
                self.note('masked',relative,reason+' · '+old['path'])

    def file(self,raw,context=None):
        try:info=super().file(raw,context)
        except ValueError as exc:
            if str(exc).startswith('Missing file:'):
                safe,_=game_resource_path(raw)
                self.trace(safe)
                if context:self.trace((Path(context).parent/safe).as_posix())
                if safe.lower().endswith(('.dds','.tga','.png')):
                    self.note('texture',safe,str(context or ''))
                    return dict(path=safe,relative=safe)
            raise
        self.trace(info['relative'])
        return info


def inspect(state, used=None, cards=()):
    result=[]
    seen=set()
    groups=defaultdict(list)
    resources=Resources(state)
    icons=defaultdict(list)
    failures={}
    selected=defaultdict(set)
    for card in cards:
        selected[card.get('model_uid') or card['uid']].add((card.get('icon_resource_uid'),card['icon']))
    for i in state.get('icons',[]):
        if i.get('enabled',True) and not i.get('deleted'):icons[i.get('model_uid')].append(i)

    def add(m,kind,path,detail):
        uid=m.get('model_uid','')
        token=(uid,kind,path,detail)
        if token in seen:return
        seen.add(token)
        result.append(dict(uid=uid,name=m.get('name_zh') or m.get('name_en') or m.get('source_entity') or uid,
                           kind=kind,path=path,detail=detail))

    total=0
    for m in state['models']:
        uid=m['model_uid']
        if m.get('deleted') or (used is not None and uid not in used):continue
        total+=1
        recipe=m.get('source_recipe') or {}
        if not recipe.get('source_path') or not recipe.get('entity'):
            add(m,'unknown',m.get('source_entity',''),'未登记完整的实体来源链')
        else:
            roots=(*recipe.get('dependency_roots',[]),recipe['source_path'])
            groups[roots].append(m)
        if used is not None:continue
        for i in icons[uid]:
            rel=i.get('relative_path','')
            rid=i.get('resource_uid')
            issue=resources.icon_issue(rel,rid)
            r=resources.by_id.get(rid,{})
            original=r.get('original_path','')
            if issue:add(m,'icon',rel,issue+' · '+original)
            elif resources.managed_icon(r):continue
            elif not original or not Path(original).is_absolute():add(m,'unknown',rel,'仅虚拟引用，未核对文件')
            elif r.get('sha256'):
                try:
                    if resources.hash(Path(original))!=r['sha256']:add(m,'changed',rel,original)
                except OSError as exc:add(m,'icon',rel,str(exc))
    if used is None:
        for rel,records in resources.registered.items():
            try:
                paths={resources.managed_icon(r) or Path(r.get('original_path','')) for r in records}
                paths={p for p in paths if p.is_absolute()}
            except (ValueError,OSError) as exc:
                add({},'icon',rel,str(exc))
                continue
            if len(paths)<2:continue
            try:
                existing=[p for p in sorted(paths) if p.is_file()]
                if len(existing)>1:
                    same=len({resources.hash(p) for p in existing})==1
                    add({},'same' if same else 'conflict',rel,'项目登记，顺序未指定 · '+' | '.join(map(str,existing)))
            except OSError as exc:add({},'unknown',rel,str(exc))
    data=os.getenv('HIO4_MANAGER_DATA')
    cache=Path(data)/'cache'/'project-declarations.sqlite' if data else None
    for roots,models in groups.items():
        missing=[(n,p) for n,p in enumerate(roots) if not p or not Path(p).is_absolute() or not Path(p).is_dir()]
        if missing:
            for m in models:
                for n,p in missing:add(m,'source' if n==len(roots)-1 else 'dependency',p or '',f'层 {n}')
            continue
        try:
            graph=AuditGraph(roots[-1],roots[:-1],asset_mode=True,index_path=cache,track_overrides=True)
        except (ValueError,OSError,RecursionError) as exc:
            for m in models:add(m,'blocked',roots[-1],str(exc))
            continue
        graph.hash=resources.hash
        for m in models:
            graph.note=lambda kind,path,detail:add(m,kind,path,detail)
            recipe=m['source_recipe']
            entry=dict(recipe,entity=m.get('source_entity') or recipe['entity'])
            if m.get('source_mesh_override'):entry['mesh']=m['source_mesh_override']
            try:
                info=graph.resolve(entry,include_declarations=False,reference_only=True)
                for error in info['unresolved']:add(m,'blocked',entry['entity'],error+' · '+' → '.join(roots))
                for rid,rel in selected[m['model_uid']]:
                    record=resources.by_id.get(rid,{})
                    if resources.managed_icon(record):continue
                    bound=record.get('original_path')
                    chosen=graph.files.get(key(rel))
                    if not bound or not Path(bound).is_file():continue
                    if chosen:
                        try:
                            graph.check_content_collision(chosen)
                            if Path(bound)!=Path(chosen['path']) and resources.hash(Path(bound))!=resources.hash(Path(chosen['path'])):
                                failures[m['model_uid'],rid,rel]='绑定的 DDS 被其他来源覆盖'
                        except (OSError,ValueError):failures[m['model_uid'],rid,rel]='生效的 DDS 文件冲突或不可读'
                    elif key(rel) in graph.overrides:
                        failures[m['model_uid'],rid,rel]='绑定的 DDS 被 replace_path 屏蔽'
                if used is None:
                    for i in icons[m['model_uid']]:
                        rel=i.get('relative_path','')
                        rel=key(rel)
                        if resources.managed_icon(resources.by_id.get(i.get('resource_uid'),{})):continue
                        graph.trace(rel)
                        chosen=graph.files.get(rel)
                        if chosen:
                            try:graph.check_content_collision(chosen)
                            except ValueError as exc:add(m,'conflict',rel,str(exc))
                        bound=resources.by_id.get(i.get('resource_uid'),{}).get('original_path')
                        if chosen and bound and Path(bound).is_file() and Path(bound)!=Path(chosen['path']):
                            if resources.hash(Path(bound))!=resources.hash(Path(chosen['path'])):
                                add(m,'conflict',rel,bound+' → '+chosen['path'])
            except (OSError,ValueError,RecursionError) as exc:add(m,'blocked',entry['entity'],str(exc))
        del graph
    if used is not None:return result,failures
    return dict(total=total,counts=dict(Counter(row['kind'] for row in result)),rows=result)


def export_checks(state,audit,*,preview_issues=None):
    used={row.get('model_uid') or row['uid'] for row in audit if row.get('export_mode')!='icons'}
    rows,failures=inspect(state,used,[r for r in audit if r.get('icon_resource_uid')])
    errors=[r for r in rows if r['kind'] in ('source','dependency','blocked')]
    if errors:
        row=errors[0]
        message=f"{len(errors)} 项模型依赖异常，请运行资源诊断。{row['name']} · {row['path']} · {row['detail']}"
        if preview_issues is None:raise ValueError(message)
        preview_issues.append(message)
    labels={'texture':'缺少材质贴图','override':'同名覆盖','unknown':'来源未核实','masked':'目录被屏蔽'}
    counts=Counter(row['kind'] for row in rows)
    warnings=[f"资源诊断 · {labels[kind]} {count} 项，请核对来源" for kind,count in counts.items() if kind in labels]
    return warnings,failures
