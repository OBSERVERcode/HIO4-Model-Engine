import {useEffect,useMemo,useState} from 'react';
import {Button,Dialog,DialogSurface,DialogBody,DialogContent,DialogTitle,DialogActions,Input,Select,Spinner} from '@fluentui/react-components';
import {BookOpen20Regular,FolderOpen20Regular,SaveCopy20Regular,Search20Regular} from '@fluentui/react-icons';
import {bridge,type Row} from './api';
import {t,uiLanguage,localizeMessage} from './i18n';

type Library={official:Row[];meshes:Row[];baseline_error?:boolean;designations:Record<string,Row>;classifications:Row[];roles:Row[];appearances:Record<string,Row>;resources:Record<string,Row>};
const groups=['designations','classifications','roles','appearances','resources','official','meshes'] as const;
type Group=typeof groups[number];
const limit=40;

function KnowledgeView({close}:{close:()=>void}){
 const [data,setData]=useState<Library>();
 const [group,setGroup]=useState<Group>('designations');
 const [query,search]=useState('');
 const [page,setPage]=useState(0);
 const [error,fail]=useState('');
 const [saved,setSaved]=useState('');
 const [sheet,setSheet]=useState('');
 useEffect(()=>()=>{if(sheet)URL.revokeObjectURL(sheet);},[sheet]);
 const [busy,setBusy]=useState(false);
 const en=uiLanguage()==='en';
 const labels={designations:t('型号与服役年'),classifications:t('分类依据'),roles:t('现实定位'),appearances:t('外观复核'),resources:t('资源复核'),official:t('官方外观（本机）'),meshes:t('官方网格（本机）')};
 useEffect(()=>{
   let live=true;
   bridge<Library>('knowledge_library').then(x=>{if(live)setData(x);}).catch(e=>{if(live)fail(String(e.message||e));});
   return ()=>{live=false;};
 },[]);
 const rows=useMemo(()=>{
   if(!data)return [];
   const roles=new Map(data.roles.map(r=>[r.id,en?r.en:r.name]));
   return Object.entries<Row>(data[group]).map(([key,r])=>{
     const role=roles.get(r.role)||r.role;
     let title=key,subtitle='',note='';
     if(group==='designations'){
       title=[key,r.short!==key&&r.short].filter(Boolean).join(' · ');
       subtitle=[r.country,r.year,r.status].filter(Boolean).join(' · ');
       note=[r.full,r.parent,r.year_kind,r.year_basis,r.year_status].filter(Boolean).join(' · ');
     }else if(group==='classifications'){
       const fact=r.evidence[0];
       title=fact.designation;subtitle=[fact.country,role].join(' · ');note=fact.reason;
     }else if(group==='roles'){
       title=[r.name,r.en].join(' · ');subtitle=[r.code,r.id].join(' · ');note=r.note;
     }else if(group==='appearances'){
       title=r.mesh;subtitle=[r.country,role].filter(Boolean).join(' · ');note=r.reason;
     }else if(group==='official'||group==='meshes'){
       title=r.entity||r.paths[0];subtitle=r.installation;note=r.paths.join(' · ');
     }else{subtitle=r.target;note=r.selected?.join(' · ');}
     const raw=JSON.stringify(Array.isArray(data[group])?r:{key,...r},null,2);
     return {key,title,subtitle,note,raw,text:[title,subtitle,note,raw].join(' ').toLowerCase()};
   });
 },[data,group,en]);
 const terms=query.toLowerCase().trim().split(/\s+/);
 const matches=rows.filter(r=>terms.every(term=>r.text.includes(term)));
 const pages=Math.max(1,Math.ceil(matches.length/limit));
 async function copy(){
   setBusy(true);fail('');setSaved('');setSheet('');
   try{
     if(window.projectFiles){
       const path=await window.projectFiles.saveKnowledge();
       if(path)setSaved([path,path.slice(0,-5)+'.xlsx'].join(' · '));
       return;
     }
     const {library,xlsx}=await bridge<{library:Library;xlsx:string}>('knowledge_export');
     const bytes=Uint8Array.from(atob(xlsx),c=>c.charCodeAt(0));
     const book=URL.createObjectURL(new Blob([bytes],{type:'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet'}));
     setSheet(book);
     const url=URL.createObjectURL(new Blob([JSON.stringify(library,null,2)],{type:'application/json'}));
     const a=document.createElement('a');a.href=url;a.download='knowledge.json';a.click();
     a.href=book;a.download='knowledge.xlsx';a.click();
     setTimeout(()=>URL.revokeObjectURL(url),30000);
   }catch(e){fail(String((e as Error).message||e));}finally{setBusy(false);}
 }
 return <Dialog open onOpenChange={(_,d)=>{if(!d.open&&!busy)close();}}>
   <DialogSurface data-knowledge-view className="knowledge-view"><DialogBody>
     <DialogTitle>{t('内核知识库')} · {t('只读')}</DialogTitle>
     <DialogContent>
       <div className="knowledge-bar">
         <Select aria-label={t('资料类别')} value={group} onChange={(_,d)=>{setGroup(d.value as Group);setPage(0);}}>
           {groups.map(g=><option key={g} value={g}>{labels[g]}{data?' · '+Object.keys(data[g]).length:''}</option>)}
         </Select>
         <Input type="search" aria-label={t('搜索知识库')} contentBefore={<Search20Regular/>} placeholder={t('搜索型号、国家、年份或依据')} value={query} onChange={(_,d)=>{search(d.value);setPage(0);}}/>
       </div>
       <div className="knowledge-results" key={JSON.stringify([group,page,query])}>
         {!data&&!error&&<Spinner/>}
         {data&&!matches.length&&<p>{!rows.length&&(group==='official'||group==='meshes')?
           data.baseline_error?t('官方索引读取失败，请检查本机缓存'):t('请先指定游戏目录，扫描一次新增外观'):t('当前类别没有匹配记录')}</p>}
         {matches.slice(page*limit,(page+1)*limit).map(r=><details key={r.key}>
           <summary><strong>{r.title}</strong>　{r.subtitle}<small>{r.note}</small></summary>
           <pre>{r.raw}</pre>
         </details>)}
       </div>
       <div className="knowledge-bar">
         <span>{t('匹配 {0} 条',matches.length)} · {page+1} / {pages}</span>
         <Button size="small" disabled={!page} onClick={()=>setPage(page-1)}>{t('上一页')}</Button>
         <Button size="small" disabled={page+1>=pages} onClick={()=>setPage(page+1)}>{t('下一页')}</Button>
       </div>
       <small>{t('展开查看原始依据。另存为会生成全部类别的 JSON 和全部型号的 Excel，副本不会写回内核。')}</small>
       {sheet&&<a href={sheet} download="knowledge.xlsx">{t('如浏览器拦截第二个文件，点击下载 Excel')}</a>}
       {saved&&<div className="knowledge-path" role="status">{saved}</div>}
       {error&&<div role="alert">{localizeMessage(error)}</div>}
     </DialogContent>
     <DialogActions>
       {window.projectFiles&&<Button icon={<FolderOpen20Regular/>} onClick={()=>void window.projectFiles!.knowledge().catch(e=>fail(String(e.message||e)))}>{t('打开知识库文件夹')}</Button>}
       <Button disabled={busy||!data} icon={busy?<Spinner size="extra-tiny"/>:<SaveCopy20Regular/>} onClick={()=>void copy()}>{t('另存为…')}</Button>
       <Button disabled={busy} appearance="primary" onClick={close}>{t('关闭')}</Button>
     </DialogActions>
   </DialogBody></DialogSurface>
 </Dialog>;
}

export default function Knowledge({disabled}:{disabled:boolean}){
 const [open,setOpen]=useState(false);
 return <><Button size="small" appearance="subtle" disabled={disabled} icon={<BookOpen20Regular/>} title={t('内核知识库')} aria-label={t('内核知识库')} onClick={()=>setOpen(true)}/>
   {open&&<KnowledgeView close={()=>setOpen(false)}/>}</>;
}
