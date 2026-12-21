import type {Row} from './api';
export const branchNames:Record<string,string>={land:'陆军',air:'空军',sea:'海军'};
export function branchOrder(_project?:Row):string[]{
 return ['land','air','sea'];
}
export function orderCategories(rows:Row[],project?:Row):Row[]{
 const branches=branchOrder(project),majorOrder:string[]=project?.classification_order?.majors||['I','V','T','A','H','S'];
 const rank=(value:string,list:string[])=>list.includes(value)?list.indexOf(value):list.length;
 return rows.map((row):Row=>({...row,branch:project?.major_branches?.[row.code]||row.branch})).sort((a,b)=>rank(a.branch,branches)-rank(b.branch,branches)||rank(a.code,majorOrder)-rank(b.code,majorOrder));
}

export const branchLabel=(id:string,project?:Row):string=>branchNames[id]||project?.branch_labels?.[id]||id;
