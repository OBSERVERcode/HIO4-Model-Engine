import type {Row} from './api';

export function reviewed(m:Row){
 return !!m.reality_role && (m.role_origin==='manual'||m.role_origin==='ai_review');
}
export function tentative(m:Row){
 return !!m.reality_role && !!m.classification_record?.tentative && !reviewed(m);
}
export function conflict(m:Row){
 const c=m.classification_record?.conflicts||m.source_inventory?.classification?.conflicts;
 return !!c && (!reviewed(m)||!!c.country||!!c.country_by);
}
export function needsReview(m:Row){
 return !m.reality_role||tentative(m)||conflict(m);
}
export function classificationLabel(m:Row){
 if(conflict(m))return '分类冲突';
 if(!m.reality_role)return '未分类';
 if(tentative(m))return '暂定分类';
 if(reviewed(m))return '已确认';
 if(m.classification_record?.suggested)return '自动推断';
 return '原始链路分类';
}

export const reviewFilters=[
 {key:'review',label:'全部分类待复核',matches:needsReview},
 {key:'tentative',label:'暂定分类',matches:tentative},
 {key:'conflict',label:'分类冲突',matches:conflict},
 {key:'knowledge',label:'知识库命中',matches:(m:Row)=>!!m.classification_record?.knowledge},
 {key:'unsigned',label:'未署名',matches:(m:Row)=>!m.author?.trim()}
];
