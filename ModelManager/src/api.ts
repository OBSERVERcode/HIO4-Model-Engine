import {createContext,useContext,useCallback} from 'react';
export const ProjectId=createContext('');
export const ProjectActive=createContext(true);
export function useProjectId(){return useContext(ProjectId);}
export function useProjectBridge(){
  const id=useProjectId();
  return useCallback(<T=any>(action:string,data:Row={})=>bridge<T>(action,data,id),[id]);
}
import {localizeMessage,t} from './i18n';
export type Row = Record<string, any>;
export type State = {
  project: Row;
  models: Row[];
  families: Row[];
  countries: Row[];
  appearances: Row[];
  sources: Row[];
  routes: Row[];
  deployments: Row[];
  resources: Row[];
  attachments: Row[];
  icons: Row[];
};
export type Snapshot = {
  asset_prefix?: string | null;
  history?: {undo:number|null;redo:number|null};
  state: State;
  numbers: Record<string, string>;
  chassis_preview?: Record<string,Row>;
  visual_preview?: Record<string, string[]>;
  errors: string[];
  country_names: Record<string, string>;
  model_labels?: Record<string,{display:string;standard:string;pool_name:boolean}>;
  country_flags?: Record<string, string>;
  builds: Row[];
};

export async function bridge<T = any>(action: string, data: Row = {}, project=''): Promise<T> {
  const response = await fetch('/api/bridge'+(project?'?project='+encodeURIComponent(project):''), {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ action, ...data }),
  });
  const result = await response.json();
  if (!result.ok) throw new Error(localizeMessage(result.error || t('请求失败 ({0})',response.status)));
  return result.result as T;
}

export async function upload(file: File): Promise<string> {
  const response = await fetch('/api/upload', { method: 'POST', body: file });
  const result = await response.json();
  if (!result.ok) throw new Error(localizeMessage(result.error || '上传失败'));
  return result.path;
}

export async function openProject(file: File): Promise<Snapshot> {
  const response = await fetch(/\.sql$/i.test(file.name)?'/api/open?format=sql':'/api/open', { method: 'POST', body: file });
  const result = await response.json();
  if (!result.ok) throw new Error(localizeMessage(result.error || '打开项目失败'));
  return result.result;
}

export function clone<T>(value: T): T { return structuredClone(value); }

export function uid(): string { return crypto.randomUUID(); }
