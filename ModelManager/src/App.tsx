import {ProjectTitlePatterns,titleSettings} from './NamePattern';
import {t as uiText} from './i18n';
import {PanelHistory,useProjectHistory,type Draft,type GamePoint} from './ProjectHistory';
import {DisplayToggle} from './DisplayMode';
import ViewSwitches from './ViewSwitches';
import {activateCountry} from './CountryManager';
import {SharingPanel,applyRecipients,recipients,sourceTag} from './CountrySharing';
import {usageIndex,filterName} from './sharingFilters';
import {SlotFields,CardFields,mergedCard,issue as cardIssue,type Jump} from './GameBinding';
import GameInterface from './GameInterface';
import SidebarResize,{CloseEditorIcon} from './SidebarResize';
import {ProjectTabs,useSpace,useSaveHandler} from './ProjectTabs';
import {useProjectId} from './api';
import {PluginExport} from './PluginExport';
import ModelTechnology from './TechnologyLinks';
import {hostRoutes,modelRoutes} from './hostCatalog';
import {ModPicker} from './ModPicker';
import {localizeMessage, t, uiLanguage} from './i18n';
import {variantNames} from './variantNames';
import Preparation from './Preparation';
import FieldHelp from './FieldHelp';
import PathField from './PathField';
import DeleteModelDialog,{type DeleteTarget} from './DeleteModelDialog';
import DeleteScope from './DeleteScope';
import ListPanel from './ListPanel';
import {useNoticeState} from './Notices';
import CountryManager from './CountryManager';
import CodeName from './CodeName';
import {DisclosureSettings} from './DisclosureSettings';
import {CountryIdentity,CountryLanguageContext,CountryLanguageSettings} from './CountryLanguage';
import InterfaceLanguageSettings from './InterfaceLanguageSettings';
import AssetWorkspace from './AssetWorkspace';
import {useContext} from 'react';
import {ColorSettings,PalettePicker} from './theme';
import ClassificationOrder from './OrderSettings';
import {modelPositionResolver,viewRows,type ModelView} from './modelPosition';
import PositionLinkPanel from './PositionLinkPanel';
import RealitySettings from './RealitySettings';
import PositionCreatePanel from './PositionCreatePanel';
import {positionCatalogue} from './positionCatalog';
import { countryLabel } from './countries';
import RouteLibrary from './RouteLibrary';
import {SavedModels,SeriesEditor} from './SavedModels';
import ModelImportDialog from './ModelImportDialog';
import {HostSelection,importDefaults} from './ModelImportSettings';
import HostAdaptation from './HostAdaptation';
import AssetPreview from './AssetPreview';
import { authorFamily, slug } from './authoring';
import FamilyRoutes from './FamilyRoutes';
import { middle, smallTypes } from './classification';
import ModelHierarchy, { branchOf } from './ModelHierarchy';
import ProjectNavigation from './ProjectNavigation';
import { useEffect, useMemo, useRef, useState } from 'react';
import Select from './SearchSelect';
import {
  Badge, Button, Checkbox, Field, Input, Spinner, Text, Textarea,
  Dialog, DialogSurface, DialogBody, DialogTitle, DialogContent, DialogActions,
  Toolbar, ToolbarButton, Tooltip,
} from '@fluentui/react-components';
import {
  Add24Regular, ArrowDownload24Regular, ArrowUpload24Regular, ArrowUndo24Regular,
  Box24Regular, ChevronLeft24Regular, ChevronRight24Regular, Delete24Regular,
  Dismiss24Regular, Edit24Regular, Filter24Regular, FolderOpen24Regular,
  Play24Regular, Save24Regular, Search24Regular,
  Settings24Regular, ShieldCheckmark24Regular,
} from '@fluentui/react-icons';
import { useProjectBridge, clone, type Row, type Snapshot, type State, uid, upload } from './api';

type Page = 'game' | 'models' | 'preparation' | 'library' | 'ordering' | 'reality' | 'build' | 'settings' | 'assets';
type Editor = { kind: 'model' | 'family' | 'source' | 'route' | 'appearance' | 'settings'; row: Row; fresh?: boolean };
const classes: Record<string, string> = { T: '坦克', A: '固定翼', S: '海军', V: '车辆', I: '步兵', H: '直升机' };
const subranges: Record<string, string[]> = {
  T: ['light', 'medium', 'heavy', 'modern', 'amphibious'], A: ['carrier', 'light', 'medium', 'heavy', 'transport'],
  S: ['submarine', 'destroyer', 'cruiser', 'battleship', 'carrier'], V: ['apc', 'ifv', 'motorized', 'recon'],
  I: ['infantry', 'special', 'marine'], H: ['attack', 'transport', 'recon'],
};

function short(value: string) { return value?.slice(0, 8) || '—'; }
function fileName(path: string) { return path?.split(/[\\/]/).pop() || ''; }

function RegistrationRecord({row}:{row:Row}){
 const fields=['国家','科技年','类别','定位','现实定位','定位依据','名称依据','资产组','署名表行','署名表原名','关联方式','原编号','原文差异','具体装备','母型','视觉等级','weight','科技','隐藏科技','实际解锁项','sprite','最终源','模型实体','新别名','模型源文件','中文卡名','本地化键','设计器图标','图标依据','原图标键','原图标出处','原底盘图标来源','weight图标池','icons_weight','原生产专属图标','原科技图标候选','原登记或文件及行号','UTT原登记位置','原登记数','范围','原装备','示例'];
 return <details>
 <summary>{t('历史登记字段')} · {t(row.类别)}</summary>
 <div style={{marginTop:8,fontSize:12,lineHeight:1.55,overflowWrap:'anywhere',userSelect:'text',maxHeight:210,overflowY:'auto'}}>
 {fields.filter(key=>row[key]?.length||typeof row[key]==='number').map(key=><div key={key} style={{paddingBottom:4}}><strong>{t(key)}　</strong>{Array.isArray(row[key])?row[key].join(' / '):String(row[key]).split(' · ').map(part=>localizeMessage(part)).join(' · ')}</div>)}
 </div></details>
}
export default function App({ mode, onMode,prepare }: { prepare:boolean; mode: string; onMode: (value: string) => void }) {
 const projectId=useProjectId();
 const bridge=useProjectBridge();
  const {language}=useContext(CountryLanguageContext);
  const [snap, setSnap] = useState<Snapshot | null>(null);
  const [checkpoint,setCheckpoint]=useState<{revision:number;head?:number|null}>();
  const [removal,setRemoval]=useState<DeleteTarget>();
  const [leaveExport,setLeaveExport]=useState<Page>();
  const [closingEditor,setClosingEditor]=useState(false);
  const position=(snapshot:Snapshot)=>({revision:snapshot.state.project.revision,head:snapshot.history?.undo});
  const modified=!!(snap&&checkpoint&&snap.state.project.revision!==checkpoint.revision&&
    (snap.history===undefined||checkpoint.head===undefined||snap.history.undo!==checkpoint.head));

  const [modSource,setModSource]=useState('');
  const [page, setPage] = useState<Page>(prepare?'preparation':'models');
  const [preparedState,setPreparedState]=useState<State|null>(null);
  const [creatingPosition,setCreatingPosition]=useState(false);
  const [creatingLink,setCreatingLink]=useState(false);
  const [navFilter,setNavFilter]=useState('all');
  const [adding,setAdding]=useState(false),[seriesEdit,setSeriesEdit]=useState<Row>();
  const [physicalOpen,setPhysicalOpen]=useState(false);
  const [iconOpen,setIconOpen]=useState(false);
  const [previewResource,setPreviewResource]=useState<string>();
  const [leftOpen, setLeftOpen] = useState(true);
  const [editor, setEditor] = useState<Editor | null>(null);
  const [busy, setBusy] = useState('');
  const [error,setError]=useNoticeState('error');
  const [notice,setNotice]=useNoticeState('success');
  const [search, setSearch] = useState('');
  const [country, setCountry] = useState('all');
  const [major, setMajor] = useState('all');
  const [branch, setBranch] = useState('all');
  const [returnSlot,setReturnSlot]=useState<Jump>();
  const [jump,setJump]=useState<Jump>();
  const [selected, setSelected] = useState<string | null>(null);
  const [importPreview, setImportPreview] = useState<Row | null>(null);
  const [pendingSave, setPendingSave] = useState<{ state: State; changes: Row[]; originOverflow?: boolean } | null>(null);
  const [beforeFamily, setBeforeFamily] = useState('');
  const fileRef = useRef<HTMLInputElement>(null);
  const {request,rename,fileAction,busy:workspaceBusy,newBatch,tabs,choose}=useSpace();
  useEffect(()=>{
    const navigate=(event:Event)=>{
      if(document.getElementById('session-'+projectId)?.querySelector('[data-export-page][data-project-dirty=true],[data-export-page][data-project-busy=true]'))return;
      if(!prepare&&!editor&&!document.getElementById('session-'+projectId)?.querySelector('.gi[data-project-dirty=true]'))setPage((event as CustomEvent).detail);};
    window.addEventListener('manager-page-'+projectId,navigate);
    return ()=>window.removeEventListener('manager-page-'+projectId,navigate);
  },[projectId,prepare,editor]);
  const baseEditor=useRef<Editor|null>(null);
  const previous=baseEditor.current;
  if(!editor||editor.kind!==previous?.kind||['model_uid','family_uid','route_uid'].some(k=>editor.row[k]!==previous?.row[k]&&k===editor.kind+'_uid'))baseEditor.current=editor;
  const edited=!!editor&&JSON.stringify(editor.row)!==JSON.stringify(baseEditor.current?.row);
  useEffect(()=>{if(snap?.state.project.name)rename(projectId,snap.state.project.name);},[snap?.state.project.name,rename,projectId]);
  useEffect(() => { setPendingSave(null); }, [editor?.row]);

  async function run<T>(label: string, task: () => Promise<T>): Promise<T | undefined> {
    setBusy(label); setError(''); setNotice('');
    try { return await task(); }
    catch (e) { setError(e instanceof Error ? e.message : String(e)); }
    finally { setBusy(''); }
  }
  function exportReport(kind:'classification'|'routes'){
    return run(t('正在导出 XLSX'),async()=>{
      const result=await bridge<{path:string}>('export',{kind,language:uiLanguage()});
      setNotice(t('报表已导出到 {0}',result.path));
    });
  }
  async function refresh() {
    try {
      const loaded=await bridge<Snapshot>('load');
      setCheckpoint(old=>old??position(loaded));
      setSnap(loaded);
    }
    catch (error) {
      if (error instanceof Error && error.message.includes('项目不存在')) { setSnap(null); return; }
      throw error;
    }
  }
  useEffect(() => { if(projectId)void run('读取项目', refresh); }, []);
  useEffect(()=>{
    const reload=()=>void run('读取项目',refresh);
    window.addEventListener('project-imported-'+projectId,reload);
    return ()=>window.removeEventListener('project-imported-'+projectId,reload);
  },[projectId]);

  const state = snap?.state;
  const [modelView,setModelView]=useState<ModelView>('reality');
  const [usage,setUsage]=useState(false);
  const users=useMemo(()=>recipients(state?.deployments||[]),[state]);
  const sharing=useMemo(()=>usageIndex(state?.models||[],users),[state,users]);
  const byRule=usage&&branch.startsWith('share/');
  const useTag=usage&&country!=='all'?country:'';
  function showCountries(next:boolean){
    if(edited){setError(uiText("请先保存或取消当前修改"));return;}
    if(next===usage)return;
    setUsage(next);setBranch('all');setMajor('all');setEditor(null);setSelected(null);setSearch('');
    if(next?![...users.values()].some(rows=>rows.some(d=>d.game_tag===country)):!state?.families.some(f=>!f.deleted&&state.countries.find(c=>c.country_uid===f.country_uid)?.source_tag===country))setCountry('all');
  }
  function changeView(next:ModelView){
    if(next===modelView)return;
    setModelView(next);setMajor('all');setBranch('all');
  }
  const resolvePosition=useMemo(()=>state?modelPositionResolver(state,modelView):undefined,[state,modelView]);
  const familyMap = useMemo(() => new Map((state?.families || []).map(r => [r.family_uid, r])), [state]);
  const countryMap = useMemo(() => new Map((state?.countries || []).map(r => [r.country_uid, r])), [state]);
  const routeMap = useMemo(() => new Map((state?.routes || []).map(r => [r.route_uid, r])), [state]);
  const models = useMemo(() => (state?.models || []).flatMap(m=>viewRows(m,modelView)).filter(model => {
    const family = familyMap.get(model.family_uid);
    const position=resolvePosition?.(family,model);
    const tag = countryMap.get(family?.country_uid)?.source_tag || 'GEN';
    const uses=users.get(model.model_uid)||[];
    const deployment=uses.find(d=>d.game_tag===country);
    if(usage&&!(country==='all'?sharing.get(byRule?branch:'all')?.has(model.model_uid):deployment))return false;
    const record=model.registration_record;
    const series=family?.series_name||'';
    const hay = [deployment?.game_card?.zh,deployment?.game_card?.en,series,series.replace(/[ -]/g,''),family?.series_family_label,family?.series_family_label?.replace(/[ -]/g,''),position?.label,position?.middleLabel,family?.name_zh,family?.name_en,model.technical_stem,record?.原编号,record?.现实定位,record?.署名表原名,record?.资产组,record?.关联方式,record?.名称依据,record?.科技年,record?.定位,record?.具体装备,record?.母型,record?.科技,record?.新别名,record?.类别,record?.视觉等级,record?.sprite,record?.原装备,record?.模型实体,record?.模型源文件,record?.设计器图标,record?.范围,model.name_zh, model.name_en, snap?.numbers[model.model_uid], search.trim().length>=8?model.model_uid:undefined, tag, model.source_entity].join(' ').toLowerCase();
    return !model.deleted && !family?.deleted && (usage || country === 'all' || tag === country) && (major === 'all' || position?.major_class === major) && (byRule || branch === 'all' || (branch==='X'?!model.reality_role&&!family?.reality_role:branch==='unmapped'?!!(model.reality_role||family?.reality_role)&&!model.route_uid:position?.major_class === branch)) && (hay.includes(search.toLowerCase()) || (!!search.trim() && hay.replace(/[‐‑‒–—−-]/g,'').includes(search.toLowerCase().replace(/[‐‑‒–—−-]/g,''))));
  }).sort((a, b) => (snap?.numbers[a.model_uid] || '').localeCompare(snap?.numbers[b.model_uid] || '')), [state, snap, familyMap, countryMap, country, major, branch, search, modelView,resolvePosition,usage,users,sharing,byRule]);
  const selectedModel = state?.models.find(m => m.model_uid === selected);
  const selectedUse=selectedModel&&useTag?users.get(selectedModel.model_uid)?.find(d=>d.game_tag===useTag):undefined;
  const previewCard=selectedUse?mergedCard(selectedModel?.game_card,selectedUse.game_card):undefined;
  const importModel:Row|undefined = page==='models'&&editor?.kind==='model'&&state?.models.some(m=>m.model_uid===editor.row.model_uid)?{...editor.row,game_tag:editor.row._game_tag||countryMap.get(familyMap.get(editor.row.family_uid)?.country_uid)?.game_tag||countryMap.get(familyMap.get(editor.row.family_uid)?.country_uid)?.source_tag,archetype:state.routes.find(r=>r.route_uid===editor.row.route_uid)?.archetype,first_service_year:familyMap.get(editor.row.family_uid)?.first_service_year}:undefined;

  async function save(next: State, label: string,checkpointSave=false) {
    const result = await bridge<Snapshot>('save', { state: next, revision: state!.project.revision, label });
    if(checkpointSave)setCheckpoint(position(result));
    setSnap(result); setEditor(null); setSelected(label==='web_model'?editor?.row.model_uid||null:null);  setNotice(t(checkpointSave?"项目已保存":"已应用修改，按 Ctrl+S 保存项目。"));
    return result;
  }
  async function editorPayload(){
      if(!editor||!state)return;
      if(pendingSave)return pendingSave.state;
      const next = clone(state);
      if(editor.kind==='model'||editor.kind==='family'){
        const realityRole=editor.row.reality_role||(editor.kind==='model'?next.families.find(f=>f.family_uid===editor.row.family_uid)?.reality_role:'');
        if(realityRole){
          const available=hostRoutes(next);
          const matches=modelRoutes(next,editor.row,realityRole,available)??available.filter(r=>(r.reality_roles||[r.reality_role]).includes(realityRole));
          if(matches.length&&editor.row.route_uid&&!matches.some(r=>r.route_uid===editor.row.route_uid))throw new Error('所选游戏定位与现实定位未建立链路');
        }
      }
      if (editor.kind === 'settings') Object.assign(next.project,editor.row);
      if (editor.kind === 'model') {
        const model = { ...editor.row };
        const local=model._slotCard;
        delete model._slotCard;
        if(local&&returnSlot?.binding&&returnSlot.uid===model.model_uid){
          const why=cardIssue(local,next.icons);
          if(why)throw new Error(why);
          const configs=next.project.interface_configs??={};
          const config=configs[returnSlot.binding.key]??={};
          const cards={...config.cards};
          if(Object.values(local).some(v=>v&&v!==true))cards[model.model_uid]=local;
          else delete cards[model.model_uid];
          if(Object.keys(cards).length)config.cards=cards;
          else delete config.cards;
          if(!Object.keys(config).length)delete configs[returnSlot.binding.key];
        }
        if(model.game_card){
          const why=cardIssue(model.game_card,next.icons);
          if(why)throw new Error(why);
        }
        if(!model.is_base){
          const family=next.families.find(f=>f.family_uid===model.family_uid)!;
          const base=next.models.find(m=>m.family_uid===model.family_uid&&m.is_base&&!m.deleted)||family;
          if(!model.independent_variant_name&&!model.variant_suffix?.trim())throw new Error('请输入改型后缀');
          Object.assign(model,variantNames(model,base));
        }
        if(!model.symbol_slug)model.symbol_slug=slug(model.name_en);

        if(model._sourceChange)activateCountry(next,model._sourceChange.tag);
        applyRecipients(next,model);
        const index = next.models.findIndex(r => r.model_uid === model.model_uid);
        if (index >= 0) next.models[index] = model;
        else next.models.push(model);
      }
      if(editor.kind==='family')authorFamily(next,editor.row,!!editor.fresh);
      for (const kind of ['source', 'route', 'appearance'] as const) {
        if (editor.kind !== kind) continue;
        const collection = `${kind}s` as 'families' | 'sources' | 'routes' | 'appearances';
        const key = `${kind}_uid`;
        const index = next[collection].findIndex(r => r[key] === editor.row[key]);
        if (index >= 0) next[collection][index] = editor.row;
        else next[collection].push(editor.row);
      }
      const preview = await bridge<Row>('preview', { state: next, revision: state.project.revision });
      const promotingBase=editor.kind==='model'&&editor.row.is_base&&!state.models.find(m=>m.model_uid===editor.row.model_uid)?.is_base;
      // A new number alone is informational. Keep confirmation for renumbered existing models.
      if(editor.kind==='family'&&editor.fresh){
        const existing=new Set(state.models.map(m=>m.model_uid));
        preview.changes=preview.changes?.filter((c:Row)=>existing.has(c.uuid));
      }
      if (preview.originOverflow||(preview.changes?.length&&(!promotingBase||editor.row._sourceChange))) { setPendingSave({ state: next, changes: preview.changes,originOverflow:preview.originOverflow }); return; }
      return next;
  }
  async function commitEditor(projectSave=false){
      if(!editor||!state)return false;
      const finish=async(payload:State)=>{const result=await save(payload,`web_${editor.kind}`);
        if(projectSave){setCheckpoint(position(result));setNotice(t("项目已保存"));}
        if(editor.kind==='model'&&editor.row._sourceChange&&!usage){
          const moved=result.state.models.find(m=>m.model_uid===editor.row.model_uid);
          if(moved){
            setCountry(sourceTag(result.state,moved));setMajor('all');setBranch('all');setSearch('');
            setNavFilter('all');reveal(moved.model_uid);
          }
        }
        if(editor.kind==='family'&&editor.fresh){
        const uid=payload.models.find(m=>m.family_uid===editor.row.family_uid&&m.is_base&&!m.deleted)?.model_uid;
        const base=result.state.models.find(m=>m.model_uid===uid&&!m.deleted);
        if(base){
          setPage('models');setNavFilter('all');setReturnSlot(undefined);setUsage(false);
          setCountry(sourceTag(result.state,base));setMajor('all');setBranch('all');setSearch('');
          setSelected(base.model_uid);reveal(base.model_uid);editModel(base);
          setNotice(uiText("已创建基础型号。可随时在「物理模型 · 导入与关联」选择导入方式。"));
        }
      }};
      const next=await editorPayload();
      if(!next)return false;
      await finish(next);
      setPendingSave(null);
      return true;
  }
  async function saveEditor(){await run('保存修改',commitEditor);}
  useSaveHandler('main',async copy=>{
    if(!state||busy)throw Error(t('请等待项目读取完成'));
    const panel=document.getElementById('session-'+projectId)?.querySelector<HTMLButtonElement>('[data-panel-save]');
    if(panel){
      if(copy)throw Error(t('请先保存或取消当前面板的编辑'));
      if(!panel.disabled)panel.click();
      return false;
    }
    if(creatingLink||creatingPosition||editor?.kind==='route'||importPreview)throw Error(t('请先保存或取消当前面板的编辑'));
    if(copy){
      const next=editor?await editorPayload():undefined;
      if(editor&&!next)throw Error(t('请先确认编号变化并保存'));
      return {revision:state.project.revision,state:next};
    }
    if(editor&&(edited||pendingSave||editor.fresh)){
      if(!await commitEditor(true))return false;
    }else{
      await bridge('check_saved',{revision:state.project.revision});
      setCheckpoint(position(snap!));
    }
    return true;
  });
  async function action(name: string, args: Row = {}) {
    if (!state) return;
    await run(name, async () => {
      const result = await bridge<Snapshot>(name, { revision: state.project.revision, ...args });
      setSnap(result);
       setEditor(null); setNotice(name==='delete'?t("型号已移除。Ctrl+Z 撤销，Ctrl+S 保存项目。"):uiText("操作已完成"));
    });
  }
  async function importFile(file: File) {
    if (!state) return;
    await run('预览导入', async () => {
      const path = await upload(file);
      const result = await bridge<Row>('import_preview', { path, revision: state.project.revision });
      setImportPreview({ ...result, path, filename: file.name }); setPage('build');
    });
  }
  async function commitImport() {
    if (!state || !importPreview) return;
    await run('提交导入', async () => {
      const result = await bridge<Snapshot>('import', { path: importPreview.path, sha256: importPreview.sha256, revision: state.project.revision });
      setSnap(result); setImportPreview(null); setNotice(uiText("表格已导入"));
    });
  }
  async function previewReorder() {
    if (!state || !editor || editor.kind !== 'family') return;
    await run('预览家族排序', async () => {
      const result = await bridge<Row>('reorder_preview', { uid: editor.row.family_uid, before: beforeFamily || null, revision: state.project.revision });
      setPendingSave({ state: result.state, changes: result.changes });
      setNotice(uiText("已生成家族排序预览，确认后保存"));
    });
  }
  function updateEditor(field: string, value: unknown) { setPendingSave(null); setEditor(current => current && ({ ...current, row: { ...current.row, [field]: value } })); }
  function newModel(family: Row) {
    if(edited||pendingSave){setError(t('请先保存或取消当前编辑'));return;}
    if (!state) return;
    const siblings = state.models.filter(m=>m.family_uid===family.family_uid);
    const template = siblings.find(m=>!m.deleted) || siblings[0] || {};
    const game_tag=countryMap.get(family.country_uid)?.game_tag||'';
    const model_uid=uid();
    const _deployments=game_tag?[{game_tag,model_uid,binding_uid:uid(),enabled:true}]:[];
    setEditor({ kind:'model', fresh:true, row:{ ...clone(template), game_card:{}, tech_choices:{}, registration_links:{}, original_registrations:[], linked_names:{}, independent_variant_name:false, model_uid, _deployments, cross_rules:[], family_uid:family.family_uid, name_en:'', name_zh:'', variant_suffix:'', symbol_slug:'', enabled:false, deleted:false, numbering_member:true, is_base:false, _game_tag:game_tag } });
  }
  function askRemoval(kind:DeleteTarget['kind'],row:Row){
    if(!state||busy||removal)return;
    if(edited||pendingSave){setError(t("请先保存或取消当前编辑"));return;}
    setRemoval({kind,row,revision:state.project.revision});
  }
  function confirmRemoval(){
    setRemoval(undefined);
    if(!state||!removal||busy)return;
    if(removal.revision!==state.project.revision){setError(t("项目修订已变化，请刷新后重试"));return;}
    if(removal.kind==='family')void deleteFamily(removal.row);
    else void action('delete',{uid:removal.row.model_uid});
  }
  async function deleteFamily(family: Row) {
    if (!state) return;
    await run('删除家族', async()=>{
      const next=clone(state);
      next.families.find(f=>f.family_uid===family.family_uid)!.deleted=true;
      next.models.filter(m=>m.family_uid===family.family_uid).forEach(m=>{m.deleted=true;m.enabled=false;});
      await save(next,'soft_delete_family');
    });
  }
  function editModel(model: Row,recipient='') {
    const rows=state?.deployments.filter(d=>d.model_uid===model.model_uid&&!d.deleted)||[];
    const primary=rows.find(d=>d.game_tag===sourceTag(state!,model))||rows[0];
    setEditor({kind:'model',row:{...clone(model),_game_tag:primary?.game_tag||'',_recipient:recipient}});
  }
  function goToSource(m:Row){
    if(edited){setError(uiText("请先保存或取消国家共享修改"));return;}
    m=state!.models.find(row=>row.model_uid===m.model_uid)!;
    setUsage(false);setSelected(m.model_uid);setCountry(sourceTag(state!,m));setMajor('all');setBranch('all');setSearch('');
    setReturnSlot({uid:m.model_uid,tag:useTag,slot:''});editModel(m);
  }
  const gameTarget=(id:string):Jump=>useTag?{uid:id,tag:useTag,slot:''}:returnSlot?.uid===id?returnSlot:{uid:id,tag:'',slot:''};
  function newFamily() {
    if(edited||pendingSave){setError(t('请先保存或取消当前编辑'));return;}
    if (!state) return;
    const initial=branch==='all'||branch==='X'||branch==='unmapped'?'T':branch;
    const first=positionCatalogue(state,'reality').find(c=>c.code===initial)?.children[0];
    setEditor({ kind: 'family', fresh: true, row: { family_uid: uid(), country_uid: state.countries.find(r => r.source_tag === (country === 'all' ? 'USA' : country))?.country_uid || state.countries[0]?.country_uid, major_class: initial, subrange: first?.sourceKey || first?.key || '', name_en: '', name_zh: '', sort_mode: 'auto', numbering_member: true } });
  }

  const importing=page==='preparation';
  const [panelDraft,reportPanel]=useState<Draft>();
  const [gamePoint,reportGame]=useState<GamePoint>();
  const [restoreGame,seekGame]=useState<Row>();
  const [revealed,reveal]=useState<string|null>(null);
  useEffect(()=>{if(page!=='game'){reportGame(undefined);seekGame(undefined)}},[page]);
  const game=page==='game'?gamePoint:undefined;
  function navigate(where:Row,source:Snapshot){
    setPage(where.page);setNavFilter(where.navFilter);setModelView(where.modelView);setUsage(where.usage);
    setCountry(where.country);setMajor(where.major);setBranch(where.branch);setSearch(where.search);
    setReturnSlot(where.returnSlot);setJump(where.jump);
    const model=source.state.models.find(m=>m.model_uid===where.selected&&!m.deleted);
    setSelected(model?.model_uid||null);reveal(model?.model_uid||null);
    setPendingSave(null);
    if(where.page==='game'&&where.game){
      seekGame({...where.game});
      reportGame(old=>old&&{...old,route:where.game});
    }
    if(where.page==='models'&&model&&where.editing==='model'){
      const rows=source.state.deployments.filter(d=>d.model_uid===model.model_uid&&!d.deleted);
      const primary=rows.find(d=>d.game_tag===sourceTag(source.state,model))||rows[0];
      const restored:Editor={kind:'model',row:{...clone(model),_game_tag:primary?.game_tag||'',_recipient:where.recipient||''}};
      baseEditor.current=restored;setEditor(restored);
    }else setEditor(null);
  }
  const history=useProjectHistory({
    snapshot:snap,busy:!!busy||workspaceBusy||prepare||!!panelDraft?.busy||!!importPreview||physicalOpen||iconOpen||adding||!!seriesEdit,
    route:{page,navFilter,modelView,usage,country,major,branch,selected,search,returnSlot,jump,
      editing:editor?.kind,recipient:editor?.row._recipient,game:game?.route},
    draft:panelDraft?{...panelDraft,apply:(value:unknown)=>{
      reportPanel(old=>old&&{...old,value});panelDraft.apply(value)
    }}:game&&game.revision===state?.project.revision?
      {scope:'game',value:game.draft,dirty:!!Object.keys(game.draft).length,apply:(value:Row)=>{
        reportGame(old=>old&&{...old,draft:value});
        game.apply(value);
      }}:
      editor?{scope:editor.kind+'/'+editor.row[editor.kind+'_uid'],value:editor,dirty:edited,apply:setEditor}:undefined,
    navigate,warn:setError,
    commit:async(direction,where)=>{
      if(!state)return false;
      return !!await run(direction==='undo'?'撤销修改':'重做修改',async()=>{
        const result=await bridge<Snapshot>(direction,{revision:state.project.revision});
        setSnap(result);setEditor(null);setPendingSave(null);
        if(where)navigate(where,result);
        setNotice(direction==='undo'?'已撤销修改':'已重做修改');
        return true;
      });
    }
  });
  const exportDraft=panelDraft?.scope==='export'&&panelDraft.dirty;
  function showPage(p:Page){
    if(p==='game')setJump(selected?gameTarget(selected):undefined);
    setPage(p);setNavFilter('all');setEditor(null);setCreatingPosition(false);setCreatingLink(false);
    setLeaveExport(undefined);
  }
  return <PanelHistory.Provider value={reportPanel}><div className="shell" data-project-busy={!!busy} data-project-revision={state?.project.revision} data-saved-revision={checkpoint?.revision} data-project-modified={modified} data-project-dirty={!!(edited||pendingSave||modified)} data-has-content={!!state&&(state.models.length>0||state.project.revision>0)} onChangeCapture={e=>{
    const panel=(e.target as HTMLElement).closest('.editor')?.querySelector<HTMLElement>('[data-panel-save]');
    if(panel&&!panel.hasAttribute('data-panel-edited'))panel.dataset.panelEdited='true';
  }}>
    <div className="window-titlebar">
      <img className="title-logo" src="/model-manager-pro.png" width="24" height="24" alt="HIO4 Model Manager Pro" draggable={false}/>
      <Button className="sidebar-toggle" appearance="subtle" icon={
        <svg viewBox="0 0 18 18" aria-hidden="true">
          <rect x="1.5" y="2" width="15" height="14" rx="3"/>
          <path d="M6.5 2v14"/>
        </svg>
      } aria-label={leftOpen ? t("隐藏侧边栏") : t("显示侧边栏")} aria-expanded={leftOpen} onClick={() => setLeftOpen(!leftOpen)} />
      <Button appearance="subtle" className="quick-save" icon={
        <svg viewBox="0 0 18 18" aria-hidden="true">
          <path d="M3.5 1.5H12L16.5 6v8.5a2 2 0 0 1-2 2h-11a2 2 0 0 1-2-2v-11a2 2 0 0 1 2-2Z"/>
          <path d="M5 1.5v5h6v-5M5 16.5v-6h8v6"/>
        </svg>
      } aria-label={t('保存项目')} title={t('保存项目')+' (Ctrl+S)'} disabled={!state||!!busy||workspaceBusy} onClick={()=>void fileAction(projectId,'save')}/>{!prepare&&history.toolbar}<DisplayToggle/><ProjectTabs disabled={!!busy}/></div>
    {state&&removal&&<DeleteModelDialog target={removal} state={state} close={()=>setRemoval(undefined)} confirm={confirmRemoval}/>}
    {leaveExport&&<Dialog open onOpenChange={(_,d)=>{if(!d.open&&!workspaceBusy)setLeaveExport(undefined)}}>
     <DialogSurface className="dialog-compact" data-editor-prompt data-export-leave><DialogBody>
      <DialogTitle>{uiLanguage()==='en'?'Save the project before leaving Export Mod?':'离开导出页前保存项目？'}</DialogTitle>
      <DialogContent>{uiLanguage()==='en'?'Discard only drops unsaved export settings. Other project changes stay open.':'选择“不保存”只放弃导出页草稿，其他项目修改仍保留。'}</DialogContent>
      <DialogActions>
       <Button disabled={workspaceBusy} data-leave-save appearance="primary" onClick={async()=>{
        if(await fileAction(projectId,'save'))showPage(leaveExport);
        else setLeaveExport(undefined);
       }}>{t('保存')}</Button>
       <Button disabled={workspaceBusy} data-leave-discard onClick={()=>showPage(leaveExport)}>{t('不保存')}</Button>
       <Button disabled={workspaceBusy} data-leave-cancel onClick={()=>setLeaveExport(undefined)}>{t('取消')}</Button>
      </DialogActions>
     </DialogBody></DialogSurface>
    </Dialog>}
    {closingEditor&&<Dialog open onOpenChange={(_,d)=>{if(!d.open)setClosingEditor(false)}}>
      <DialogSurface className="dialog-compact" data-editor-prompt><DialogBody>
        <DialogTitle>{t("保存当前编辑？")}</DialogTitle>
        <DialogContent>{t("不保存将放弃此面板中尚未应用的修改。")}</DialogContent>
        <DialogActions>
          <Button appearance="primary" onClick={()=>{setClosingEditor(false);void saveEditor();}}>{t("保存")}</Button>
          <Button onClick={()=>{setClosingEditor(false);setPendingSave(null);setEditor(null);}}>{t("不保存")}</Button>
          <Button onClick={()=>setClosingEditor(false)}>{t("取消")}</Button>
        </DialogActions>
      </DialogBody></DialogSurface>
    </Dialog>}
    {state&&adding&&<SavedModels revision={state.project.revision} close={()=>setAdding(false)} done={(s,n)=>{setAdding(false);setSnap(s);setEditor(null);setSearch('');setNotice('已添加 '+n+' 个型号');}}/>}
    {state&&seriesEdit&&<SeriesEditor state={state} series={seriesEdit} close={()=>setSeriesEdit(undefined)} save={async (draft,label)=>{
      const saved=await save(draft,label);
      const current=saved.state.models.find(m=>m.model_uid===selected);
      if(current){
        setSelected(selected);reveal(selected);
        if(editor?.kind==='model'){baseEditor.current=null;editModel(current);}
      }
    }}/>}
    {state&&<ModelImportDialog snapshot={snap!} model={importModel} open={physicalOpen||iconOpen} initial={iconOpen?'icon':'scene'} iconOnly={!!(edited||pendingSave)} onBatch={folder=>newBatch(projectId,folder)} onClose={()=>{setIconOpen(false);setPhysicalOpen(false);}} revision={state.project.revision} onImported={(snapshot,report)=>{setSnap(snapshot);if(report.mode==='icon'){setNotice(`已导入装备图标。${report.warnings.join(' ')}`);return;}setPendingSave(null);setNotice(`已导入 ${report.files} 个模型文件。${report.warnings.join(' ')}`);if(editor?.kind==='model'){const saved=snapshot.state.models.find(m=>m.model_uid===editor.row.model_uid);if(saved){const refreshed={...editor,row:{...saved,_game_tag:editor.row._game_tag,_recipient:editor.row._recipient}};baseEditor.current=refreshed;setEditor(refreshed);}}}}/>}


    <div className="body">
      <ProjectNavigation sharing={sharing} usage={usage&&page==='models'} modelView={modelView} flags={snap?.country_flags} open={leftOpen} onToggle={()=>setLeftOpen(!leftOpen)} page={page} onPage={p=>{
        if(p!==page&&document.getElementById('session-'+projectId)?.querySelector('.gi[data-project-busy=true]'))return;
        if(p!==page&&document.getElementById('session-'+projectId)?.querySelector('.gi[data-project-dirty=true]')){
          setError(uiText("请先保存配置或撤销未保存的修改"));return;
        }
        if((edited||pendingSave)&&p!=='anotherBatch'){setError(uiText("请先保存或取消当前修改"));return;}
        if(p==='anotherBatch'){newBatch(projectId);return;}
        if(p==='preparation'){if(!prepare)newBatch(projectId);return;}
        if(prepare){
          const origin=tabs.items.find(i=>i.id===projectId)?.origin;
          const dest=tabs.items.find(i=>i.id===origin&&i.kind!=='batch')||tabs.items.find(i=>i.kind!=='batch');
          if(dest){
            if(p!=='models')window.dispatchEvent(new CustomEvent('manager-page-'+dest.id,{detail:p}));
            choose(dest.id);
          }else request({kind:'new',source:projectId});
          return;
        }
        if(page==='build'&&p!==page){
          if(workspaceBusy||panelDraft?.busy)return;
          if(exportDraft){setLeaveExport(p);return}
        }
        showPage(p);}} contextFilter={navFilter} onContextFilter={value=>{setNavFilter(value);setCreatingPosition(false);setCreatingLink(false);}} state={page==='preparation'?(preparedState||state):state} country={country} branch={branch} onFilter={(c,b)=>{if(edited)return;if(page==='models')setSelected(null);setCountry(c);setBranch(b);setMajor('all');}} />

      {page==='assets'&&<main className="main"><AssetWorkspace gameRoot={state?.project.game_root}/></main>}
      {page==='game'&&state&&<GameInterface reportGame={reportGame} restoreGame={restoreGame} jump={jump} openSource={target=>{
          const m=state.models.find(row=>row.model_uid===target.uid&&!row.deleted);
          if(!m)return;
          // The family owns the source. target.tag is the recipient to return to.
          const sourceTag=countryMap.get(familyMap.get(m.family_uid)?.country_uid)?.source_tag||'GEN';
          setUsage(false);setReturnSlot(target);setSelected(target.uid);setCountry(sourceTag);setMajor('all');setBranch('all');setSearch('');
          setPage('models');setNavFilter('all');editModel(m);
        }} state={state} selected={selectedModel?.model_uid||null} busy={!!busy} onSave={next=>save(next,'游戏界面配置')}/>}
      <main hidden={page==='assets'||(page==='game'&&!!state)} className={`main ${(page === 'models'||importing) && state ? 'models-page' : ''} ${state&&(page==='library'||page==='reality'||(page==='ordering'&&navFilter==='countries'))?'catalog-page':''}`}>
        
        
        {!state ? (page === 'settings' ? <section><div className="pagehead"><Text size={700} weight="semibold">{t("设置")}</Text></div><div className="card"><InterfaceLanguageSettings/></div></section> : <section className="welcome"><div className="welcome-icon"><Box24Regular /></div><Text size={700} weight="semibold">{t("开始管理模型项目")}</Text><p>{t("新建空白项目，或复制已验证的海陆空样例作为独立工作副本。")}</p><div className="actions"><Button appearance="primary" icon={<Add24Regular />} disabled={!!busy} onClick={() => request({kind:'new',source:projectId})}>{t("新建项目")}</Button><Button icon={<FolderOpen24Regular />} disabled={!!busy} onClick={() => request({kind:'open',source:projectId})}>{t("打开 SQLite 副本")}</Button></div></section>) : <>
          {page === 'models' && <>
            <div className="pagehead"><div><div className="management-heading"><Text size={700} weight="semibold">{t("模型管理")}</Text>{byRule?<span className="country-context">{filterName(branch,state.project.country_groups)}</span>:<span className="country-context"><CountryIdentity tag={country} project={state.project}/></span>}{!usage&&country!=='all'&&<DeleteScope label={t("移除当前国家")} disabled={!!busy||edited||!!pendingSave} state={state} scope={{kind:'country',id:state.countries.find(c=>c.source_tag===country)?.country_uid}} onSave={async next=>{await save(next,'移除模型国家');setCountry('all');setBranch('all');}}/>}</div><p>{state.project.utt_assignment_version===2?t('UTT 分类项目 · 等级为导入快照。可按国家、年份、型号或旧编号搜索。表格导出位于「Mod 导出」。'):state.project.registration_review==='UTT 1.1'?t('UTT 1.1 复核 · 等级和权重来自补丁快照。编辑保存在本项目，海军仅供复核。'):t("按来源、类别和家族浏览。点击具体型号在右侧编辑。")}</p></div><div className="actions">{selectedModel&&<Button data-to-match disabled={!!busy||edited} onClick={()=>{
               setJump(gameTarget(selectedModel.model_uid));
               setEditor(null);setPage('game');
            }}>{uiText("查看匹配列表")}</Button>}<ModPicker state={state} save={async next=>{await save(next,'选择 Mod');}}/><Button onClick={()=>{newBatch(projectId);}}>{t("批量导入")}</Button>{!usage&&<Button data-add-saved disabled={!!busy||edited||!!pendingSave} onClick={()=>setAdding(true)}>{uiText("添加现有项目数据")}</Button>}{!usage&&<Button icon={<Add24Regular />} onClick={newFamily}>{t("添加基础型号")}</Button>}</div></div>
            <AssetPreview state={state} model={selectedModel} countryCard={previewCard} label={selectedModel?snap?.model_labels?.[selectedModel.model_uid]:undefined}/>
            <ListPanel header={<div className="toolbar-row"><Input contentBefore={<Search24Regular />} placeholder={state.project.registration_review?t('搜索年份、定位、型号、实体或视觉等级'):t("搜索名称、编号、UUID、Entity")} value={search} onChange={(_, d) => setSearch(d.value)} className="search" />
             <ViewSwitches mode={modelView} usage={usage} position={changeView} countries={showCountries}/>
             <Text size={200}>{new Set(models.map(m=>m.model_uid)).size}{" "}{t("个单位")}</Text></div>}>
            <ModelHierarchy editSeries={series=>{if(edited||pendingSave){setNotice(uiText("请先保存当前编辑"));return;}if(search){setNotice(uiText("请先清空搜索，再编辑完整系列"));return;}setSeriesEdit(series);}} visitSource={goToSource} usage={usage} users={users} reveal={returnSlot?.uid===selected||!!selected&&revealed===selected} view={modelView} key={`${modelView}/${country}/${branch}/${usage}/${revealed||""}`} snap={snap!} models={models} selected={selected} onSelect={id=>{if(!edited&&!pendingSave)setSelected(id);}} onEdit={row=>edited||pendingSave?setError(t('请先保存或取消当前编辑')):editModel(state.models.find(m=>m.model_uid===row.model_uid)!,usage&&!byRule?(useTag||users.get(row.model_uid)?.[0]?.game_tag||''):'')} onAdd={newModel} onFamilyEdit={f=>setEditor({kind:'family',row:clone(f)})} onFamilyDelete={family=>askRemoval('family',family)} country={country} major={branch} search={search} /></ListPanel>
          </>}
          {importing&&<Preparation path={modSource} setPath={setModSource}  main={snap!} onMerged={refresh} onState={setPreparedState} countryFilter={country} majorFilter={branch}/>}
          {page==='reality'&&<RealitySettings key={state.project.model_import?.host_kind} hostControls={<HostAdaptation compact key={state.project.revision} state={state} onSave={async next=>{await save(next,t('保存宿主装备适配'));setNavFilter('all');setCreatingPosition(false);setCreatingLink(false);}}/>} onOpen={()=>setCreatingPosition(false)} creating={creatingPosition||creatingLink} onCreate={()=>{setEditor(null);setCreatingLink(false);setCreatingPosition(true);}} filter={navFilter} state={state} onSave={async next=>{await save(next,'保存现实定位');}}/>}
          {page === 'library' && <>
            <RouteLibrary onOpenMiddle={()=>{setEditor(null);setCreatingLink(false);setCreatingPosition(false);}} key={state.project.model_import?.host_kind} host={<HostAdaptation key={state.project.revision} state={state} onSave={async next=>{await save(next,t('保存宿主装备适配'));setNavFilter('all');setCreatingPosition(false);setCreatingLink(false);}}/>} onSave={async next=>{await save(next,'调整编号区间');}} onAddLink={()=>{setEditor(null);setCreatingPosition(false);setCreatingLink(true);}} state={state} filter={navFilter} onCreate={()=>{setEditor(null);setCreatingLink(false);setCreatingPosition(true);}} onEdit={r=>{setCreatingPosition(false);setCreatingLink(false);setEditor({kind:'route',row:clone(r)});}}/>
          </>}
          {page === 'ordering' && navFilter==='countries'&&<CountryManager state={state} onSave={async next=>{await save(next,'保存国家管理');setCountry('all');setBranch('all');}}/>}
          {page === 'ordering' && navFilter!=='countries'&& <ClassificationOrder state={state} onSave={async next=>{await save(next,'调整全局分类顺序');}}/>}
          {page === 'build' && <>
            <PluginExport confirmSaved={async()=>{await bridge('check_saved',{revision:state.project.revision});setCheckpoint(position(snap!))}} assetPrefix={snap?.asset_prefix} key={state.project.project_uid} state={state} disabled={!!busy||!!editor||!!importPreview} save={save}
              onOpen={uid=>{
                const model=state.models.find(m=>m.model_uid===uid&&!m.deleted);
                if(!model||edited||exportDraft)return;
                setUsage(false);setReturnSlot(undefined);setSelected(uid);setCountry(sourceTag(state,model));
                setMajor('all');setBranch('all');setSearch('');setPage('models');setNavFilter('all');editModel(model);
              }}/>
            <div className="card studio-reports">
              <div><strong>{t("分类与链路报表")}</strong>
              <p>{t("导出已保存的全部型号，含停用及未分类项。链路表中的登记字段来自导入快照。需要回导时请使用维护数据表。")}</p></div>
              <div className="actions">
                <Button data-report="classification" icon={<ArrowDownload24Regular/>} disabled={!!busy} onClick={()=>void exportReport('classification')}>{t("导出分类表")}</Button>
                <Button data-report="routes" icon={<ArrowDownload24Regular/>} disabled={!!busy} onClick={()=>void exportReport('routes')}>{t("导出链路表")}</Button>
              </div>
            </div>
            <div className="card">
              <div className="cardhead"><strong>{uiText("项目维护")}</strong><span>{snap!.errors.length ? t("{0} 项问题", snap!.errors.length) : t("通过")}</span></div>
              <Toolbar>
                <ToolbarButton icon={<ArrowUndo24Regular/>} disabled={!!busy||!history.can('undo')} onClick={()=>void history.edit('undo')}>{t("撤销上次修改")}</ToolbarButton>
                <ToolbarButton icon={<ArrowDownload24Regular/>} disabled={!!busy} onClick={()=>void run('导出维护数据表',async()=>{const r=await bridge<{path:string}>('export');setNotice(r.path)})}>{t("导出维护数据表")}</ToolbarButton>
                <ToolbarButton icon={<ArrowUpload24Regular/>} disabled={!!busy||exportDraft||!!panelDraft?.busy} onClick={()=>fileRef.current?.click()}>{t("导入 XLSX")}</ToolbarButton>
              </Toolbar>
              <input hidden type="file" accept=".xlsx" ref={fileRef} onChange={e=>{const f=e.target.files?.[0];if(f)void importFile(f);e.target.value=''}}/>
              {snap!.errors.length>0&&<ul>{snap!.errors.map((err,i)=><li key={i}>{localizeMessage(err)}</li>)}</ul>}
            </div>
            {importPreview && <div className="card"><div className="cardhead"><strong>{t("导入预览 ·")}{" "}{importPreview.filename}</strong><Button appearance="subtle" icon={<Dismiss24Regular />} onClick={() => setImportPreview(null)} /></div><pre className="report">{JSON.stringify(importPreview.report, null, 2)}</pre><Button appearance="primary" disabled={!!busy} onClick={commitImport}>{t("确认导入")}</Button></div>}
          </>}
          {page === 'settings' && <>
            <div className="pagehead"><div><Text size={700} weight="semibold">{t("设置")}</Text><p>{t("外观偏好独立保存在本机。项目配置由 Python 内核按修订保存。")}</p></div></div>
            <div className="card"><div className="cardhead"><strong>{t("外观")}</strong></div><PalettePicker/><Field label={t("颜色模式")}><Select value={mode} onChange={e => onMode(e.target.value)}><option value="system">{t("跟随系统")}</option><option value="light">{t("浅色")}</option><option value="dark">{t("深色")}</option></Select></Field></div>
            {state.project.utt_assignment_version===2&&state.project.model_import?.host_kind==='utt'&&<div className="card">
              <div className="cardhead"><strong>{t("UTT 图标匹配")}</strong>
                <Button disabled={!!busy||!!editor} onClick={()=>void run(t("匹配 UTT 图标"),async()=>{
                  const result=await bridge<{project:Snapshot;added:number}>('match_utt_icons',{revision:state.project.revision});
                  setSnap(result.project);setNotice(t('新增图标绑定')+' · '+result.added);
                })}>{t("补齐缺失图标")}</Button></div>
              <small>{t("读取原科技、各年代底盘和设计器图标池。保留现有绑定，自动保存新增匹配。")}</small>
            </div>}
            <div className="card"><InterfaceLanguageSettings/></div><div className="card"><CountryLanguageSettings/></div><DisclosureSettings/><ColorSettings/><div className="card"><div className="cardhead"><strong>{t("项目配置")}</strong><Button icon={<Edit24Regular />} onClick={() => setEditor({ kind: 'settings', row: clone(state.project) })}>{t("编辑")}</Button></div><div className="kv"><span>{t("项目名称")}</span><strong>{state.project.name}</strong><span>{t("游戏目录")}</span><code>{state.project.game_root || t("未设置")}</code><span>{uiText("插件配置目录")}</span><code>{state.project.output_dir || t("未设置")}</code><span>{t("维护数据表目录")}</span><code>{state.project.maintenance_output_dir || t("项目数据库旁的 exports 文件夹")}</code><span>{t("文件前缀")}</span><code>{state.project.file_prefix}</code><span>{t("符号前缀")}</span><code>{state.project.symbol_prefix}</code></div><div className="actions spaced"><Button icon={<Add24Regular />} disabled={!!busy} onClick={() => request({kind:'new',source:projectId})}>{t("新建项目")}</Button><Button icon={<FolderOpen24Regular />} disabled={!!busy} onClick={() => request({kind:'open',source:projectId})}>{t("打开 SQLite 副本")}</Button></div></div>
            <div className="card"><div className="cardhead"><strong>{t("数据概览")}</strong></div><div className="stats"><div><strong>{state.models.length}</strong><span>{t("模型条目")}</span></div><div><strong>{state.families.length}</strong><span>{t("家族")}</span></div><div><strong>{state.routes.length}</strong><span>{t("路线模板")}</span></div><div><strong>{state.sources.length}</strong><span>{t("资源来源")}</span></div></div><p className="muted">{t("来源和路线使用现有内核记录。新增适配器、通用资源解析等规范目标尚未实现。")}</p></div>
          </>}
        </>}
      </main>

      {importing&&<div id={'preparation-editor-host-'+projectId}/>}
      {page==='ordering'&&<div id={'ordering-editor-host-'+projectId}/>}
      {(page==='library'||page==='reality')&&<div id={'position-editor-host-'+projectId}/>}
      {editor?.kind==='route'&&state&&<PositionLinkPanel defaults={snap?.chassis_preview} key={editor.row.route_uid} state={state} initial={editor.row} onSave={async next=>{await save(next,'编辑链路');}} onClose={()=>setEditor(null)}/>}
      {creatingLink&&state&&(page==='reality'||page==='library')&&<PositionLinkPanel defaults={snap?.chassis_preview} key={page} state={state} onSave={async next=>{await save(next,'保存链路');}} onClose={()=>setCreatingLink(false)}/>}
      {creatingPosition&&state&&(page==='reality'||page==='library')&&<PositionCreatePanel key={`${page}/${navFilter}`} state={state} mode={page==='reality'?'reality':'game'} filter={navFilter} onSave={async next=>{await save(next,'新增定位');}} onClose={()=>setCreatingPosition(false)}/>}
      <div className={`editor-shell ${editor && editor.kind!=='route' ? 'is-open' : 'is-closed'}`}>{editor && editor.kind!=='route' && state && <SidebarResize editor/>}{editor && editor.kind!=='route' && state && <aside className="editor"><div className="editor-head"><div><strong>{editor.kind === 'settings' ? t("编辑项目设置") : `${t(editor.fresh ? "添加{0}" : "编辑{0}", { model: t("单位"), family: editor.fresh ? t("基础型号") : t("家族"), source: t("来源"), route: t("路线"), appearance: t("外观") }[editor.kind])}`}</strong><small>{t("修改完成后保存到项目数据库")}</small></div><Button className="editor-toggle" appearance="subtle" icon={<CloseEditorIcon/>} aria-label={t("关闭编辑")} onClick={()=>{if(edited||pendingSave)setClosingEditor(true);else setEditor(null);}} /></div><div className="editor-scroll">
        {editor.kind === 'model' && <>
          <SharingPanel key={editor.row.model_uid+'-'+editor.row._recipient} state={state} model={editor.row} changeOrigin={value=>updateEditor('_sourceChange',value)} update={rows=>updateEditor('_deployments',rows)} updateGroups={groups=>updateEditor('_countryGroups',groups)} updateRules={rows=>updateEditor('cross_rules',rows)} source={()=>goToSource(state.models.find(m=>m.model_uid===editor.row.model_uid)!)}/>
          {!editor.row._recipient&&<>
          {!editor.fresh&&<details className="gi-library" open={returnSlot?.uid===editor.row.model_uid||undefined}>
            <summary>{uiText("游戏匹配 · 模型库共享设置")}</summary>
            <small>{uiText("仅影响使用此型号且未单独覆盖的定位。留空沿用型号资料与已导入图标。")}</small>
            <CardFields shared card={editor.row.game_card||{}} model={editor.row} icons={state.icons}
                patch={v=>updateEditor('game_card',{...editor.row.game_card,...v})}/>
            <Button onClick={()=>updateEditor('game_card',{})}>{uiText("恢复型号资料")}</Button>
          </details>}
          {returnSlot?.binding&&returnSlot.uid===editor.row.model_uid&&<SlotFields jump={returnSlot}
             model={editor.row} icons={state.icons} change={v=>updateEditor('_slotCard',v)}
             card={editor.row._slotCard??state.project.interface_configs?.[returnSlot.binding.key]?.cards?.[returnSlot.uid]??{}}/>}
          {editor.row.original_registrations?.length>1&&<details><summary>{t('合并前的科技登记')} · {editor.row.original_registrations.length}</summary>
           {editor.row.original_registrations.map((entry:Row)=><div key={entry.model_uid}>{entry.record.科技年} · {entry.record.具体装备} · {entry.record.科技}</div>)}
          </details>}
          {editor.row.registration_record&&<RegistrationRecord row={editor.row.registration_record}/>}
          <FamilyRoutes state={state} row={{...familyMap.get(editor.row.family_uid),...editor.row,reality_role:editor.row.reality_role??familyMap.get(editor.row.family_uid)?.reality_role,route_uids:editor.row.route_uids||(editor.row.route_uid?[editor.row.route_uid]:[])}} onChange={patch=>{setPendingSave(null);const row={...editor.row,...patch};setEditor({...editor,row});}}/>
          </>}
          {!editor.row._recipient&&<>
          <Button className="physical-import-button" disabled={!importModel||edited||!!pendingSave} title={!importModel||edited||pendingSave?'请先保存型号修改':undefined} onClick={()=>setPhysicalOpen(true)}>{t("物理模型 · 导入与关联")}</Button>
          {importModel?.source_recipe?.scene&&<Button data-scene-export disabled={!!busy||edited} onClick={()=>run('导出模型资源',async()=>{
            const r=await bridge<Row>('scene_export',{model_uid:importModel.model_uid,revision:state.project.revision});
            setNotice('已导出模型资源 '+r.path+' · '+r.entity+'。需要绑定装备时，请使用项目补丁导出。');
          })}>{uiText("导出模型资源")}</Button>}
          <Button className="physical-import-button" disabled={!state.models.some(m=>m.model_uid===editor.row.model_uid)} onClick={()=>setIconOpen(true)}>{t("图标导入")}</Button>
          {!editor.row.is_base&&!editor.row.independent_variant_name?<><Field label={uiText("改型连接符")}><Select value={editor.row.variant_separator??' '} onChange={e=>updateEditor('variant_separator',e.target.value)}><option value=" ">{uiText("空格")}</option><option value="">{uiText("直接连接")}</option><option value="-">{uiText("连字符")}</option></Select></Field><Field label={t("英文改型后缀")}><Input contentBefore={<span className="variant-base-prefix">{state.models.find(m=>m.family_uid===editor.row.family_uid&&m.is_base&&!m.deleted)?.name_en||familyMap.get(editor.row.family_uid)?.name_en||state.models.find(m=>m.family_uid===editor.row.family_uid&&m.is_base&&!m.deleted)?.name_zh}</span>} value={editor.row.variant_suffix} onChange={(_,d)=>updateEditor('variant_suffix',d.value)}/><Text size={200}>{t("基础名称继承自家族：")}{familyMap.get(editor.row.family_uid)?.name_en}</Text></Field><Field label={t("中文改型后缀")}><Input contentBefore={<span className="variant-base-prefix">{familyMap.get(editor.row.family_uid)?.name_zh||familyMap.get(editor.row.family_uid)?.name_en}</span>} value={editor.row.variant_suffix_zh||''} onChange={(_,d)=>updateEditor('variant_suffix_zh',d.value)}/><Text size={200}>{t("留空时使用英文后缀。")}</Text></Field></>:<><Field label={<FieldHelp field="name_en"/>}><Input value={editor.row.name_en || ''} onChange={(_,d)=>updateEditor('name_en',d.value)}/></Field><Field label={<FieldHelp field="name_zh"/>}><Input value={editor.row.name_zh || ''} onChange={(_,d)=>updateEditor('name_zh',d.value)}/></Field></>}
          {(editor.row.is_base||editor.row.independent_variant_name)&&<Field label={editor.row.is_base?t("基础型号服役起始年份"):t("服役起始年份")}><Input type="number" value={editor.row.first_service_year??familyMap.get(editor.row.family_uid)?.first_service_year??''} onChange={(_,d)=>updateEditor('first_service_year',d.value?Number(d.value):null)}/><Text size={200}>{t("家族年份、名称与定位由基础型号统一维护。")}</Text></Field>}
          {editor.row.is_base&&<section className="mapped-position-list">
            <strong><span className="level-badge">IV</span> {t('型号系列')}</strong>
            <Field label={t('系列名称')}><Input value={editor.row.series_name??familyMap.get(editor.row.family_uid)?.series_name??''} placeholder="F-16" onChange={(_,d)=>setEditor({...editor,row:{...editor.row,series_name:d.value,manual_series:!!d.value.trim()}})}/></Field>
            <Field label={t('家族显示名称')}><Input value={editor.row.series_family_label??familyMap.get(editor.row.family_uid)?.series_family_label??''} placeholder={uiLanguage()==='en'?editor.row.name_en:editor.row.name_zh} onChange={(_,d)=>updateEditor('series_family_label',d.value)}/></Field>
            <Text size={200}>{t('同一国家和定位下，系列名称相同的家族会归到一起。各家族独立选择科技。')}</Text>
          </section>}
          <ModelTechnology key={editor.row.model_uid} state={state} row={editor.row} onChange={v=>updateEditor('tech_choices',v)}/>
          <details><summary>{t("技术标识（默认自动生成）")}</summary><Field label={t("稳定代码名称片段 symbol_slug（修改会影响生成名称）")}><Input value={editor.row.symbol_slug || ''} onChange={(_,d)=>updateEditor('symbol_slug',d.value)}/></Field></details>
          <div className="checks"><Checkbox label={t("基础型号")} title={t("家族内只能有一个基础型号；选择其他型号后自动替换，保存时重新计算编号。")} checked={!!editor.row.is_base} onChange={(_, d) => updateEditor('is_base', !!d.checked)} /><Checkbox label={t("纳入编号")} title={t("参与正式编号分配；取消后保留为未编号草稿。")} checked={!!editor.row.numbering_member} onChange={(_, d) => updateEditor('numbering_member', !!d.checked)} /><Checkbox label={t("启用生成")} title={t("输出到 Mod；必须同时具有正式编号、接收范围和完整定位资源链。")} checked={!!editor.row.enabled} onChange={(_, d) => updateEditor('enabled', !!d.checked)} /></div>
          {(state.project.model_import?.method === 'hybrid' || state.project.model_import?.method === 'chassis_pool' || state.project.model_import?.trigger === 'technology') &&
            <Checkbox label={t("设为对应底盘的默认模型")} checked={!!editor.row.preferred_default}
              onChange={(_, data) => updateEditor('preferred_default', !!data.checked)}/>}
          <div className="uuid">UUID · {editor.row.model_uid}</div></>}
        </>}
        {editor.kind === 'family' && <>
          <FamilyRoutes state={state} row={editor.row} onChange={patch=>setEditor({...editor,row:{...editor.row,...patch}})}/>
          <Field label={uiText("IV　系列名称")} hint={uiText("留空自动识别，也可选择已有系列")}><Input data-base-series input={{list:'base-series'}} placeholder={uiText("例如 M1 或 F-16")} value={editor.row.series_name||''} onChange={(_,d)=>setEditor({...editor,row:{...editor.row,series_name:d.value,manual_series:!!d.value.trim()}})}/></Field>
          <datalist id="base-series">{[...new Set(state.families.filter(f=>!f.deleted&&f.country_uid===editor.row.country_uid&&f.series_name).map(f=>f.series_name))].map(v=><option key={v} value={v}/>)}</datalist>
          <Field label={<FieldHelp field="name_en"/>}><Input data-base-name value={editor.row.name_en || ''} onChange={(_,d)=>updateEditor('name_en',d.value)}/></Field>
          <Field label={<FieldHelp field="name_zh"/>}><Input value={editor.row.name_zh || ''} onChange={(_,d)=>updateEditor('name_zh',d.value)}/></Field>
          {country==='all' && <Field label={t("国家")}><Select value={editor.row.country_uid} onChange={e=>updateEditor('country_uid',e.target.value)}>{state.countries.map(c=><option key={c.country_uid} value={c.country_uid}>{countryLabel(c.game_tag||c.source_tag,language,state.project)}</option>)}</Select></Field>}
          <Field label={<span>{t("基础型号服役起始年份")}{" "}<code>first_service_year</code> <span className="field-required">{t("生成必填")}</span></span>}><Input type="number" value={editor.row.first_service_year ?? ''} onChange={(_, d) => updateEditor('first_service_year', d.value ? Number(d.value) : null)} /><Text size={200}>{t("服役年份决定装备年份和权重年代，草稿可暂留空。")}</Text></Field>
          <div className="uuid">UUID · {editor.row.family_uid}</div>
        </>}
        {editor.kind === 'source' && <>
          <Field label={t("来源名称")}><Input value={editor.row.name || ''} onChange={(_, d) => updateEditor('name', d.value)} /></Field>
          <Field label={t("来源根目录")}><Input value={editor.row.root_path || ''} onChange={(_, d) => updateEditor('root_path', d.value)} /></Field>
          <Field label={t("支持游戏版本")}><Input value={editor.row.supported_version || ''} onChange={(_, d) => updateEditor('supported_version', d.value)} /></Field>
          <div className="uuid">UUID · {editor.row.source_uid}</div>
        </>}
        {editor.kind === 'appearance' && <>
          <Field label={t("外观名称")}><Input value={editor.row.name || ''} onChange={(_, d) => updateEditor('name', d.value)} /></Field>
          <div className="uuid">UUID · {editor.row.appearance_uid}</div>
        </>}
        {editor.kind === 'settings' && <>
          <Field label={t("项目名称")}><Input value={editor.row.name || ''} onChange={(_, d) => updateEditor('name', d.value)} /></Field>
          <ProjectTitlePatterns value={titleSettings(editor.row)} change={next=>{
            setPendingSave(null);
            setEditor(current=>current&&({...current,row:{...current.row,...next}}));
          }}/>
          <Field label={t("游戏根目录")}><Input value={editor.row.game_root || ''} onChange={(_, d) => updateEditor('game_root', d.value)} /></Field>
          <PathField directory label={t("维护数据表输出目录")} value={editor.row.maintenance_output_dir || ''} onChange={value=>updateEditor('maintenance_output_dir',value)}/>
          <Field label={t("文件前缀")}><Input value={editor.row.file_prefix || ''} onChange={(_, d) => updateEditor('file_prefix', d.value)} /></Field>
          <Field label={t("符号前缀")}><Input value={editor.row.symbol_prefix || ''} onChange={(_, d) => updateEditor('symbol_prefix', d.value)} /></Field>
          <small>{t("补丁和独立版按宿主与项目来源生成前缀，如 UTT_GEO。仅用英文字母、数字和下划线，以字母开头。合并去重后最多 48 个字符，输出前缀最多 16 个字符。同时加载的作品请使用不同前缀。")}</small>
          <HostSelection value={editor.row.model_import||importDefaults} onChange={patch => updateEditor('model_import', {...(editor.row.model_import||importDefaults),...patch})}/>
          <div className="uuid">{t("项目 UUID ·")}{" "}{editor.row.project_uid}</div>
        </>}
      </div>{pendingSave && <div className="number-preview"><strong>{t("编号变化预览")}</strong>{pendingSave.originOverflow&&<div>{t("目标国家的编号段已满，迁入型号将暂不分配显示编号。")}</div>}{pendingSave.changes.slice(0, 12).map(r => <div key={r.uuid}>{short(r.uuid)}：{r.before || t("无")} → {r.after || t("无")}</div>)}{pendingSave.changes.length > 12 && <small>{t("另有")}{" "}{pendingSave.changes.length - 12}{" "}{t("项变化")}</small>}</div>}<div className="editor-foot">{editor.kind==='model'&&!editor.fresh&&!editor.row._recipient&&<Button icon={<Delete24Regular />} data-clear-model disabled={!!busy} onClick={()=>askRemoval('model',editor.row)}>{t("清除型号")}</Button>}<Button onClick={() => { setEditor(null); setPendingSave(null); }}>{t("取消")}</Button><Button appearance="primary" icon={<Save24Regular />} disabled={!!busy} onClick={saveEditor}>{pendingSave ? t("确认编号变化并保存") : t("保存")}</Button></div></aside>}</div>
    </div>
  </div></PanelHistory.Provider>;
}
