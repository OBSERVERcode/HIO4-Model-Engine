import LoadingRing from './LoadingRing';
import {useEffect, useRef, useState} from 'react';
import {Button, Checkbox, Field, Input} from '@fluentui/react-components';
import {useProjectBridge, clone, type Row, type State} from './api';
import {gamePositionName, gamePositions} from './gamePositions';
import {localizeMessage, t} from './i18n';
import {extended} from './hostCatalog';
import {HostButtons, HostSelection, importDefaults} from './ModelImportSettings';
import Select from './SearchSelect';

type Tier = {year: number; tech: string; equipment: string};
type Evidence = {field: string; symbol: string; relative: string; line: number; layer: string};
type Candidate = {id: string; year?: number; sprite?: string; evidence: Evidence};
type SkillReport = {status: string; reports?: {command: string; ok: boolean; kind?: string; dependencies?: string[]}[]};
type AiSettings = {enabled: boolean; endpoint: string; model: string; autoHost: boolean};
type AiSuggestion = {candidate_id: string | null; reason: string; uncertainty: string};
type Preview = {
  builtin?: boolean;
  profile_key: string;
  name: string;
  root: string;
  issue?: string;
  tiers: Tier[];
  evidence?: Evidence[];
  conflict?: {kind: string; candidates: Candidate[]};
  dependency_issues?: {name: string; status: string}[];
  skill?: SkillReport;
  position?: Tier & {archetype: string; parent: string; sprite: string};
};

export default function HostAdaptation({state, onSave,compact=false}: {compact?:boolean;state: State; onSave: (next: State) => Promise<void>}) {
 const bridge=useProjectBridge();
  const saved = state.project.model_import;
  const [settings, setSettings] = useState<Row>(() => ({...importDefaults, ...saved}));
  const [selection, setSelection] = useState('');
  const [year, setYear] = useState('1999');
  const [preview, setPreview] = useState<Preview>();
  const [open, setOpen] = useState(false);
  const [issue, setIssue] = useState('');
  const [pending, setPending] = useState(true);
  const [impact,setImpact]=useState<{options:Row;report:Row}>();
  const [saving, setSaving] = useState(false);
  const [ai, setAi] = useState<AiSettings>({enabled: false, endpoint: '', model: '', autoHost: false});
  const [savedAi, setSavedAi] = useState<typeof ai>();
  const [apiKey, setApiKey] = useState('');
  const [analysis, setAnalysis] = useState<AiSuggestion>();
  const [review, setReview] = useState<SkillReport>();
  const [helperIssue, setHelperIssue] = useState('');
  const [helping, setHelping] = useState(false);
  const reviewed = useRef(new Set<string>());
  const requestVersion = useRef(0);
  const positions = gamePositions({...state,project:{...state.project,model_import:settings}});
  const route = positions.find(row => row.route_uid === selection);
  const canonical = route?.archetype || 'modern_tank_chassis';
  const active = extended[saved?.host_kind]?.badge || (saved?.host_kind === 'kr' ? 'Kaiserreich (KR)' : saved?.host_kind === 'utt' ? 'UTTNH 3.0' : saved?.host_kind === 'custom' ? t('其他 Mod') : t('游戏原版'));

  useEffect(() => {
    if (!open) return;
    let current = true;
    requestVersion.current++;
    setPending(true);
    setIssue('');
    setAnalysis(undefined);
    setReview(undefined);
    setHelperIssue('');
    setHelping(false);
    const timer = window.setTimeout(() => {
      bridge<Preview>('host_preview', {options: settings, route: route || {archetype: canonical}, service_year: Number(year)})
        .then(result => { if (current) setPreview(result); })
        .catch(error => { if (current) { setPreview(undefined); setIssue(String(error)); } })
        .finally(() => { if (current) setPending(false); });
    }, 250);
    return () => { current = false; window.clearTimeout(timer); };
  }, [open, settings, selection, canonical, year, state.project.game_root]);

  useEffect(() => {
    if (!open || savedAi) return;
    void bridge<AiSettings>('asset_ai_settings').then(config => { setAi(config); setSavedAi(config); })
      .catch(error => setHelperIssue(String(error)));
  }, [open, savedAi]);

  const conflict = preview?.conflict;
  const canAnalyze = !!conflict && conflict.candidates.length >= 2 && conflict.candidates.length <= 12;

  async function consult(automatic: boolean) {
    const version = requestVersion.current;
    setHelping(true);
    setHelperIssue('');
    try {
      const result = await bridge<{suggestion: AiSuggestion; skill: SkillReport}>('host_ai_analyze', {
        options: settings, route: route || {archetype: canonical}, service_year: Number(year),
        api_key: apiKey, automatic,
      });
      if (version === requestVersion.current) {
        setAnalysis(result.suggestion);
        setReview(result.skill);
      }
    } catch (error) {
      if (version === requestVersion.current) setHelperIssue(String(error));
    } finally {
      if (version === requestVersion.current) setHelping(false);
    }
  }

  useEffect(() => {
    if (!open || pending || helping || !canAnalyze || !savedAi?.enabled || !savedAi?.autoHost) return;
    const fingerprint = JSON.stringify([preview?.profile_key, canonical, year, conflict, savedAi, !!apiKey]);
    if (reviewed.current.has(fingerprint)) return;
    reviewed.current.add(fingerprint);
    void consult(true);
  }, [open, pending, helping, canAnalyze, conflict, savedAi, apiKey, preview?.profile_key, canonical, year]);

  async function runReview() {
    const version = requestVersion.current;
    setHelping(true);
    setHelperIssue('');
    try {
      const result = await bridge<Preview>('host_review', {options: settings, route: route || {archetype: canonical}, service_year: Number(year)});
      if (version === requestVersion.current) setReview(result.skill);
    } catch (error) {
      if (version === requestVersion.current) setHelperIssue(String(error));
    } finally {
      if (version === requestVersion.current) setHelping(false);
    }
  }

  const mappings = settings.host_mappings || {};
  const profile = preview?.profile_key;
  const mapping = profile ? mappings[profile]?.[canonical] || {} : {};
  const changeMapping = (next: Row) => {
    if (!profile) return;
    const byPosition = {...mappings[profile], [canonical]: next};
    if (!next.archetype && !next.sprite && !Object.keys(next.tiers || {}).length) delete byPosition[canonical];
    setSettings({...settings, host_mappings: {...mappings, [profile]: byPosition}});
  };
  const selectCandidate = (candidate: Candidate) => {
    if (candidate.sprite) changeMapping({...mapping, sprite: candidate.sprite});
    else if (candidate.year) changeMapping({...mapping, tiers: {...mapping.tiers, [candidate.year]: candidate.id}});
  };
  const apply = async (targetSettings=settings,confirmed=false) => {
    setSaving(true);
    try {
      setIssue('');
      setImpact(undefined);
      if(!confirmed&&targetSettings.host_kind!==saved?.host_kind){
        const report=await bridge<Row>('host_switch_preview',{options:targetSettings,revision:state.project.revision});
        setImpact({options:targetSettings,report});
        return;
      }
      const next = clone(state);
      next.project.model_import = targetSettings;
      await onSave(next);
    } catch (error) {
      setIssue(String(error));
    } finally {
      setSaving(false);
    }
  };
  const dirty = !saved || Object.keys(settings).some(key => settings[key] !== saved[key]);
  const target = preview?.position;

  return <>
    <HostButtons value={settings} disabled={saving} onChange={patch=>void apply({...settings,...patch})}/>
    {impact&&<div className="card" data-switch-report>
     <strong>{active} → {impact.options.host_kind}</strong>
     {impact.report.hostLinks&&<p>{t('保留型号、现实定位和服役年份。按原宿主保存 {0} 条指定分配、{1} 组共享规则。',impact.report.hostLinks.saved,impact.report.hostLinks.groups)}
       {impact.report.hostLinks.restored?t('恢复目标宿主的指定分配。'):t('新宿主按现实定位重新匹配。请复核自定义条件、原生池和未映射项。')}</p>}
     <p>{t('路线变化或未映射 {0} 个型号，其中未映射 {1} 个，失效档位 {2} 条。',impact.report.rows.length,impact.report.unmapped,impact.report.invalid.length)}</p>
     <div style={{maxHeight:190,overflow:'auto',overflowWrap:'anywhere'}}>
      {impact.report.rows.map((r:Row)=><p key={r.uid}>{r.name} · {r.before.join(', ')||'—'} → {r.after.join(', ')||t('未映射')}</p>)}
      {impact.report.invalid.map((r:Row,i:number)=><p key={i}>{r.tag} · {r.role} · {r.uid}</p>)}
     </div>
     {!!impact.report.tiers.length&&<details><summary>{t('分国科技与装备变化 {0} 条',impact.report.tiers.length)}</summary>
      <div style={{maxHeight:180,overflow:'auto',overflowWrap:'anywhere'}}>
       {impact.report.tiers.map((r:Row,i:number)=><p key={i}>{r.tag} · {r.name} · {r.role}<br/>{r.before} → {r.after}</p>)}
      </div></details>}
     <div className="actions"><Button data-switch-confirm appearance="primary" onClick={()=>void apply(impact.options,true)}>{t('确认切换')}</Button>
      <Button onClick={()=>setImpact(undefined)}>{t('取消')}</Button></div>
    </div>}
    {!open&&issue&&<small role="alert">{issue}</small>}
    {state.models.some(m=>m.enabled&&!m.deleted&&m.host_unmapped)&&<small role="status">{t('当前宿主有 {0} 条启用记录未映射，请在现实定位中补充或切换宿主。',state.models.filter(m=>m.enabled&&!m.deleted&&m.host_unmapped).length)}</small>}
    {!compact&&<details className="card host-adaptation"  onToggle={event => setOpen(event.currentTarget.open)}>
    <summary>{t('宿主装备适配')} · {active}</summary>
    <HostSelection pathsOnly value={settings} onChange={patch => {
      setImpact(undefined);
      if ('host_kind' in patch || 'host_path' in patch) setPreview(undefined);
      setSettings({...settings, ...patch});
    }}/>
    {preview?.builtin&&<small>{t('内置游戏定位与科技链路')}</small>}
    <Field label={t('预览装备定位')}>
      <Select value={selection} onChange={event => setSelection(event.target.value)}>
        <option value="">{t('现代主战坦克')}</option>
        {positions.filter(row => row.archetype !== 'modern_tank_chassis').map(row =>
          <option key={row.route_uid} value={row.route_uid}>{gamePositionName(row)}</option>)}
      </Select>
    </Field>
    <Field label={t('预览服役年份')}>
      <Input type="number" min={1800} max={2200} value={year} onChange={(_, data) => setYear(data.value)}/>
    </Field>
    {profile && <details>
      <summary>{t('自定义此定位的宿主键')}</summary>
      <Field label={t('宿主装备族标识符')}><Input placeholder={canonical} value={mapping.archetype || ''}
        onChange={(_, data) => changeMapping({archetype: data.value, sprite: mapping.sprite})}/></Field>
      <Field label={t('宿主精灵标识符（可选）')}><Input value={mapping.sprite || ''}
        onChange={(_, data) => changeMapping({...mapping, sprite: data.value})}/></Field>
      {!!Object.keys(mapping.tiers || {}).length && <Button onClick={() => changeMapping({...mapping, tiers: {}})}>
        {t('清除手动档位选择')}
      </Button>}
    </details>}
    <div aria-live="polite">
      {pending ? <p><LoadingRing/> {t('正在读取宿主装备定义…')}</p> :
        issue || preview?.issue ? <p className="validation">{localizeMessage(issue || preview?.issue || '')}</p> :
        target && <div className="kv host-position">
          <span>{t('宿主目录')}</span><code title={preview?.name}>{preview?.root}</code>
          <span>{t('宿主装备族标识符')}</span><code>{target.archetype}</code>
          <span>{t('具体底盘')}</span><code>{target.equipment}</code>
          <span>{t('宿主精灵标识符')}</span><code>{target.sprite}</code>
          <span>{t('解锁科技')}</span><code>{target.tech ? `${target.year} · ${target.tech}` : t('没有对应科技')}</code>
        </div>}
    </div>
    {!pending && preview && <>
      {!!preview.evidence?.length && <details>
        <summary>{t('查看本地证据链')}</summary>
        <ul>{preview.evidence.map((row, index) => <li key={index}>
          <code>{row.field}</code> · <code>{row.symbol}</code> · {row.layer} · <code>{row.relative}:{row.line}</code>
        </li>)}</ul>
      </details>}
      {!!preview.dependency_issues?.length && <ul>{preview.dependency_issues.map(item =>
        <li key={item.name}>{t('宿主依赖待核对')} · {item.name} · {item.status}</li>)}</ul>}
      {conflict && <ul aria-label={t('本地候选')}>{conflict.candidates.map(candidate => <li key={candidate.id}>
        <code>{candidate.id}</code> · <code>{candidate.evidence.relative}:{candidate.evidence.line}</code>{' '}
        <Button size="small" onClick={() => selectCandidate(candidate)}>{t('选择')}</Button>
      </li>)}</ul>}
      <div className="actions spaced">
        <Button disabled={helping} onClick={() => void runReview()}>{t('用 HOI4 skill 核查')}</Button>
        {canAnalyze && savedAi?.enabled && <Button disabled={helping} onClick={() => void consult(false)}>{t('请 AI 比较候选')}</Button>}
      </div>
      {helping && <p><LoadingRing/> {t('正在核查…')}</p>}
      {review && <p>{t('本地 skill 核查')} · {t(({checked: '已完成', unavailable: '未找到本地工具', failed: '本地核查失败'})[review.status] || review.status)}
        {review.reports?.map(item => <span key={item.command}> · <code>{item.command}</code> {item.ok ? '✓' : '×'} {item.kind || ''}{item.dependencies?.length ? ` · ${item.dependencies.join(', ')}` : ''}</span>)}</p>}
      {analysis && <p>{analysis.candidate_id ? <code>{analysis.candidate_id}</code> : t('AI 无法区分候选')} · {analysis.reason} {analysis.uncertainty}</p>}
    </>}
    {helperIssue && <p className="validation" role="alert">{localizeMessage(helperIssue)}</p>}
    <details>
      <summary>{t('AI 冲突分析设置')}</summary>
      <Checkbox label={t('启用 AI 冲突分析')} checked={ai.enabled} onChange={(_, data) => setAi({...ai, enabled: data.checked === true})}/>
      <Checkbox label={t('证据仍有歧义时自动咨询 AI')} disabled={!ai.enabled} checked={ai.autoHost}
        onChange={(_, data) => setAi({...ai, autoHost: data.checked === true})}/>
      <Field label={t('OpenAI 兼容接口地址')}><Input value={ai.endpoint} onChange={(_, data) => setAi({...ai, endpoint: data.value})}/></Field>
      <Field label={t('AI 模型名称')}><Input value={ai.model} onChange={(_, data) => setAi({...ai, model: data.value})}/></Field>
      <Field label={t('API 密钥（仅本次会话）')}><Input type="password" value={apiKey} autoComplete="off" onChange={(_, data) => setApiKey(data.value)}/></Field>
      <p>{t('只发送候选标识符、相对路径和行号。采用建议后仍由本地核验。')}</p>
      <Button disabled={helping} onClick={() => void bridge<AiSettings>('asset_ai_settings', {settings: ai})
        .then(config => { setAi(config); setSavedAi(config); setHelperIssue(''); }).catch(error => setHelperIssue(String(error)))}>
        {t('保存 AI 设置')}
      </Button>
    </details>
    {!!preview?.tiers.length && !pending && <details>
      <summary>{t('查看宿主科技档位')}</summary>
      <ul>{preview.tiers.map(tier =>
        <li key={`${tier.tech}/${tier.equipment}`}>{tier.year} · <code>{tier.equipment}</code> · <code>{tier.tech}</code></li>)}</ul>
    </details>}
    <Button appearance="primary" disabled={saving || pending || !dirty || !preview || (!!preview.issue && !!(mapping.archetype || mapping.sprite))}
      onClick={() => void apply()}>{t('应用宿主适配')}</Button>
  </details>}</>;
}
