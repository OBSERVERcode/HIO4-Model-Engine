import {sortMiddles} from './Numbering';
import {orderCategories} from './classificationOrder';
import {hostId} from './hostCatalog';
import {gamePositions} from './gamePositions';
import {catalogue} from './catalog';
import standard from '../shared/position_categories.json';
import {realityRolesFor} from './realityRoles';
import {clone,type State,type Row,uid} from './api';
export type PositionMode='game'|'reality';
export function positionCatalogue(state:State,mode:PositionMode,includeEmpty=false):Row[]{
 if(mode==='game'){
 const groups=catalogue(state.project);
 if(includeEmpty)return groups;
 const rows=gamePositions(state),extra:Row[]=state.project.classification_catalog||[];
 return groups.map(c=>({...c,children:c.children.filter((m:Row)=>rows.some(r=>r.major_class===c.code&&r.subrange===m.key)).map((m:Row)=>c.code==='V'&&m.key==='apc'?{...m,code:'MECH',name:'机械化装备'}:m)})).filter((c:Row)=>c.children.length);
 }
 const known:Row[]=standard,result:Row[]=known.filter(c=>'TVIAHS'.includes(c.code)).map(c=>({...c,children:[]}));
 const roles:Row[]=realityRolesFor(state);
 for(const r of roles){const code=r.major||'CUSTOM';let major=result.find(c=>c.code===code);if(!major){major={code,name:known.find(c=>c.code===code)?.name||'自定义大类',branch:r.branch||'unassigned',children:[]};result.push(major);}const name=r.group||'自定义';if(!major.children.some((m:Row)=>m.key===name)){const exact=roles.find(x=>x.major===r.major&&x.name===name);major.children.push({key:name,name,sourceKey:r.subrange,code:known.find(c=>c.code===code)?.children.find((m:Row)=>m.key===r.subrange)?.code||exact?.code||r.code||'CUSTOM'});}}
 for(const extra of state.project.reality_classification_catalog||[]){const existing=result.find(c=>c.code===extra.code);if(existing){if(extra.name)existing.name=extra.name;if(extra.branch)existing.branch=extra.branch;for(const child of extra.children||[]){const found=existing.children.find((m:Row)=>m.key===child.key);if(found)Object.assign(found,child);else existing.children.push(child);}}else result.push(clone(extra));}
 for(const c of result)c.children=sortMiddles(c.children.filter((m:Row)=>!state.project.deleted_middle_keys?.includes('reality/'+c.code+'/'+m.key)),state.project,c.code,'reality');
 for(const c of result)if(state.project.major_labels?.[c.code])c.name=state.project.major_labels[c.code]==='固定翼飞机'?'飞机':state.project.major_labels[c.code];
 if(includeEmpty){for(const c of known){let target=result.find(x=>x.code===c.code);if(!target){target={...c,children:[]};result.push(target);}for(const m of c.children)if(!target.children.some((x:Row)=>x.key===m.name))target.children.push({...m,key:m.name,sourceKey:m.key});}return orderCategories(result,state.project);}
 return orderCategories(result.map(c=>({...c,children:c.children.filter((m:Row)=>roles.some(r=>r.major===c.code&&r.group===m.key))})).filter(c=>c.children.length),state.project);
}
export function addPositionCategory(state:State,mode:PositionMode,draft:Row):State{
 const next=clone(state),cats=positionCatalogue(state,mode,true),code=String(draft.code||'').trim(),name=String(draft.name||'').trim();
 if(!(draft.level==='major'?/^[A-Z]$/:/^[A-Z][A-Z0-9_]*$/).test(code)||!name)throw Error('请填写有效缩写和全名；大类缩写为一个英文字母');
 const parent=cats.find(c=>c.code===draft.major&&c.branch===draft.branch);
 if(draft.level==='middle'&&!parent)throw Error('请选择所属大类');
 if(draft.level==='major'?cats.some(c=>c.code===code):parent!.children.some((m:Row)=>m.code===code||m.name===name))throw Error('缩写或分类名称已存在');
 const field=mode==='game'?'classification_catalog':'reality_classification_catalog';const extra:Row[]=next.project[field] ||= [];
 if(draft.level==='major')extra.push({code,name,branch:draft.branch,children:[]});
 else{let group=extra.find(c=>c.code===draft.major);if(!group){group={code:parent!.code,name:parent!.name,branch:parent!.branch,children:[]};extra.push(group);}next.project.deleted_middle_keys=(next.project.deleted_middle_keys||[]).filter((x:string)=>x!==mode+'/'+draft.major+'/'+(mode==='game'?code:name));group.children.push({key:mode==='game'?code:name,code,name});}
 return next;
}
export function newRealityPosition(state:State,draft:Row,links:string[]):State{
 const cats=positionCatalogue(state,'reality',true),major=cats.find(c=>c.code===draft.major&&c.branch===draft.branch),middle=major?.children.find((m:Row)=>m.key===draft.middle);
 if(!middle)throw Error('请选择所属大类和中类');
 if(!/^[A-Z][A-Z0-9_]*$/.test(draft.code)||!draft.name.trim())throw Error('请填写缩写和全名');
 if(realityRolesFor(state).some(r=>r.major===draft.major&&r.group===middle.name&&r.code===draft.code))throw Error('缩写已存在');
 const next=clone(state),id='custom_'+uid();(next.project.reality_catalog ||= []).push({id,code:draft.code,name:draft.name.trim(),en:'',branch:draft.branch,major:draft.major,group:middle.name});
 const perHost=next.project.role_links||={};(perHost[hostId(next.project)]||={})[id]=[...new Set(links.filter(Boolean))];return next;
}
