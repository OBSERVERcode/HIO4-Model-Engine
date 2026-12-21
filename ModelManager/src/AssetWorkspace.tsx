import {Button, Checkbox, Field, Input, Select, Spinner, Text} from '@fluentui/react-components';
import {useEffect, useRef, useState} from 'react';
import PathField from './PathField';
import {bridge} from './api';
import {localizeMessage, t} from './i18n';

type Kind = 'entity' | 'pdxmesh' | 'mesh' | 'spritetype' | 'image';
type Asset = {kind: Kind; name: string; source: string; status: 'resolved' | 'partial'; files: number; issues: number};
type Evidence = {relative: string; source: string; layer: number; line?: number; hints?: Record<string, string>};
type Candidate = Evidence & {id: string};
type Issue = {id: string; code: string; reference: string; context: string; candidates: Candidate[]};
type Detail = Pick<Asset, 'kind' | 'name' | 'source' | 'status'> & {
  issues: Issue[]; files: Evidence[]; declarations: (Evidence & {kind: string; name: string})[];
};
type Inventory = {entries: Asset[]; issues: number; parse_errors: number; cached_declarations: number;
  dependency_notes: {name: string; status: 'missing' | 'ambiguous' | 'cycle'}[]};
type Preferences = {enabled: boolean; endpoint: string; model: string};
type Suggestion = {candidate_id: string | null; reason: string; uncertainty: string; cached: boolean};
type Outcome = {path: string; entries: number; files: number; partial: number};
type Choices = Record<string, Record<string, string>>;

const kindNames: Record<Kind, string> = {
  entity: '模型实体',
  pdxmesh: '网格声明',
  mesh: '独立网格文件',
  spritetype: '设计器图标声明',
  image: '设计器图标文件',
};
const issueNames: Record<string, string> = {
  unsafe_path: '路径超出资源目录',
  file_conflict: '资源文件有多个候选',
  unreadable_file: '无法读取候选文件',
  missing_file: '缺少资源文件',
  unreadable_resource_format: '无法解析资源格式',
  symbol_conflict: '声明有多个候选',
  missing_declaration: '缺少资源声明',
  declaration_conflict: '资源声明冲突',
  reference_cycle: '资源引用循环',
  self_clone_conflict: '无法确定同名继承的父声明',
};
const blankPreferences: Preferences = {enabled: false, endpoint: '', model: ''};
const pageSize = 40;
const keyOf = (entry: Pick<Asset, 'kind' | 'name'>) => entry.kind + ':' + entry.name;
const nameOf = (kind: string) => Object.hasOwn(kindNames, kind) ? t(kindNames[kind as Kind]) : kind;

export default function AssetWorkspace({gameRoot,initialSource='',batch,section,onLocate}: {gameRoot?:string;initialSource?:string;batch?:{resources:Inventory;resource_query:Record<string,unknown>};section?:'models'|'icons';onLocate?:(value:string)=>void}) {
  const [source, setSource] = useState(initialSource);
  const previousSource=useRef(initialSource);
  const [dependencies, setDependencies] = useState<string[]>([]);
  const [useGame, setUseGame] = useState(true);
  const [output, setOutput] = useState('');
  const [local, setInventory] = useState<Inventory>();
  const inventory=batch?.resources||local;
  const [active, setActive] = useState<Asset>();
  const [detail, setDetail] = useState<Detail>();
  const [choices, setChoices] = useState<Choices>({});
  const [selection, setSelection] = useState<Set<string>>(new Set());
  const [search, setSearch] = useState('');
  const [filter, setFilter] = useState('all');
  const [page, setPage] = useState(0);
  useEffect(()=>{setFilter('all');setSearch('');setPage(0);setActive(undefined);setDetail(undefined);},[section]);
  const [busy, setBusy] = useState('');
  const [error, setError] = useState('');
  const [result, setResult] = useState<Outcome>();
  const [preferences, setPreferences] = useState<Preferences>(blankPreferences);
  const [savedPreferences, setSavedPreferences] = useState<Preferences>(blankPreferences);
  const [apiKey, setApiKey] = useState('');
  const [suggestions, setSuggestions] = useState<Record<string, Suggestion>>({});
  const detailPanel = useRef<HTMLElement>(null);

  useEffect(() => {
    bridge<Preferences>('asset_ai_settings').then(settings => {
      setPreferences(settings);
      setSavedPreferences(settings);
    }).catch(err => setError(String(err.message)));
  }, []);
  useEffect(() => {
    if (detail) detailPanel.current?.scrollIntoView({block: 'nearest'});
  }, [detail?.name]);

  const query = batch?.resource_query || {source_path: source.trim(), dependency_roots: dependencies.map(p => p.trim()).filter(Boolean),
    game_root: gameRoot || '', use_game: useGame};

  const filtered = (inventory?.entries || []).filter(entry => {
    const text = (entry.name + ' ' + entry.source).toLowerCase();
    const category = entry.kind === 'spritetype' || entry.kind === 'image' ? 'icons' : 'models';
    return (!section||section===category)&&text.includes(search.toLowerCase()) &&
      (filter === 'all' || filter === category || (filter === 'issues' && entry.status === 'partial'));
  });
  const pages = Math.max(1, Math.ceil(filtered.length / pageSize));
  const visiblePage = Math.min(page, pages - 1);
  const visible = filtered.slice(visiblePage * pageSize, (visiblePage + 1) * pageSize);

  function clearInventory() {
    setInventory(undefined);
    setActive(undefined);
    setDetail(undefined);
    setSelection(new Set());
    setChoices({});
    setSuggestions({});
    setPage(0);
    setResult(undefined);
  }

  useEffect(()=>{
    if(initialSource!==previousSource.current&&source===previousSource.current){
      clearInventory();
      setSource(initialSource);
    }
    previousSource.current=initialSource;
  },[initialSource,source]);

  async function run(label: string, task: () => Promise<void>) {
    setBusy(label);
    setError('');
    try {
      await task();
    } catch (err) {
      setError(localizeMessage(err instanceof Error ? err.message : String(err)));
    } finally {
      setBusy('');
    }
  }

  async function chooseArchive(save: (path: string) => void) {
    try {
      const paths = await window.physicalFiles?.choose('archive');
      if (paths?.[0]) {
        clearInventory();
        save(paths[0]);
      }
    } catch (err) {
      setError(localizeMessage(err instanceof Error ? err.message : String(err)));
    }
  }

  function openEntry(entry: Asset) {
    setActive(entry);
    setDetail(undefined);
    void run('解析资源链', async () => {
      setDetail(await bridge<Detail>('asset_detail', {...query, entry, choices: choices[keyOf(entry)]}));
    });
  }

  function pick(issue: Issue, candidate: Candidate) {
    if (!active) return;
    const key = keyOf(active);
    const next = {...choices[key], [issue.id]: candidate.id};
    void run('重新核验候选项', async () => {
      const checked = await bridge<Detail & {applied: string[]}>('asset_detail', {...query, entry: active, choices: next});
      if (!checked.applied.includes(issue.id)) throw new Error(t('候选证据已变化，请重新扫描。'));
      setChoices(previous => ({...previous, [key]: next}));
      setDetail(checked);
    });
  }

  function requestAnalysis(issue: Issue) {
    if (!active) return;
    void run('分析所选冲突', async () => {
      const response = await bridge<Suggestion>('asset_ai_analyze', {...query, entry: active,
        choices: choices[keyOf(active)], issue_id: issue.id, api_key: apiKey});
      setSuggestions(previous => ({...previous, [issue.id]: response}));
    });
  }

  function toggle(entry: Asset, checked: boolean) {
    setSelection(previous => {
      const next = new Set(previous);
      if (checked) next.add(keyOf(entry));
      else next.delete(keyOf(entry));
      return next;
    });
  }

  function extract() {
    const entries = inventory?.entries.filter(entry => selection.has(keyOf(entry))) || [];
    const selectedChoices = Object.fromEntries(Object.entries(choices).filter(([key]) => selection.has(key)));
    void run('提取所选资源', async () => {
      setResult(undefined);
      setResult(await bridge<Outcome>('asset_export', {...query, output_path: output.trim(), entries, choices: selectedChoices}));
    });
  }

  const configured = savedPreferences.enabled && preferences.enabled &&
    preferences.endpoint === savedPreferences.endpoint && preferences.model === savedPreferences.model;

  return <>
    {!batch&&<><div className="pagehead" data-project-busy={!!busy}><div><Text size={700} weight="semibold">{t('模型与图标提取')}</Text>
      <p>{t('从模型和设计器图标声明追踪资源，导出文件和依赖清单。')}</p></div>
      </div>
    <div className="card asset-fields" inert={!!busy}>
      <PathField label={t('来源 Mod 或 gfx 目录')} directory required value={source}
        onChange={value => {clearInventory(); setSource(value);}}/>
      <div className="actions">
        <Button disabled={!!busy || !window.physicalFiles} onClick={() => void chooseArchive(setSource)}>{t('选择 ZIP 来源')}</Button>
        <Button disabled={!!busy} onClick={() => setDependencies([...dependencies, ''])}>{t('添加依赖目录')}</Button>
        <Button disabled={!!busy || !window.physicalFiles} onClick={() => void chooseArchive(path => setDependencies([...dependencies, path]))}>{t('添加 ZIP 依赖')}</Button>
      </div>
      {dependencies.map((path, index) => <div key={index} className="asset-fields">
        <PathField directory label={t('依赖 {0}', index + 1)} value={path} onChange={value => {
          clearInventory(); setDependencies(dependencies.map((item, i) => i === index ? value : item));
        }}/>
        <Button disabled={!!busy} onClick={() => {clearInventory(); setDependencies(dependencies.filter((_item, i) => i !== index));}}>{t('移除依赖')}</Button>
      </div>)}
      <Checkbox disabled={!!busy} label={t('解析游戏本体与已安装 DLC 资源')} checked={useGame}
        onChange={(_, data) => {clearInventory(); setUseGame(data.checked === true);}}/>
      <div className="actions"><Button appearance="primary" disabled={!!busy || !source.trim()}
        onClick={() => void run('扫描模型与图标', async () => {
          clearInventory();
          setInventory(await bridge<Inventory>('asset_scan', query));
        })}>{t('扫描模型与图标')}</Button></div>
    </div>
    </>}
    {busy && <Spinner label={t(busy)}/>}
    {error && <div className="card validation" role="alert">{error}</div>}
    <details className="card">
      <summary>{t('AI 冲突分析设置')}</summary>
      <div className="asset-fields">
        <Checkbox label={t('启用 AI 冲突分析')} checked={preferences.enabled} disabled={!!busy}
          onChange={(_, data) => setPreferences({...preferences, enabled: data.checked === true})}/>
        <Field label={t('OpenAI 兼容接口地址')}><Input value={preferences.endpoint} disabled={!!busy}
          placeholder="https://api.openai.com/v1" onChange={(_, data) => setPreferences({...preferences, endpoint: data.value})}/></Field>
        <Field label={t('AI 模型名称')}><Input value={preferences.model} disabled={!!busy}
          onChange={(_, data) => setPreferences({...preferences, model: data.value})}/></Field>
        <Field label={t('API 密钥（仅本次会话）')}><Input type="password" value={apiKey} autoComplete="off" disabled={!!busy}
          onChange={(_, data) => setApiKey(data.value)}/></Field>
        <Text size={200}>{t('只在你点击分析时发送该冲突的相对路径和候选证据。建议由你选定，再由本地重新核验。')}</Text>
        <Button disabled={!!busy} onClick={() => void run('保存 AI 设置', async () => {
          const saved = await bridge<Preferences>('asset_ai_settings', {settings: preferences});
          setPreferences(saved); setSavedPreferences(saved);
        })}>{t('保存 AI 设置')}</Button>
      </div>
    </details>
    {inventory && <section className="card" data-project-busy={!!busy}>
      <div className="cardhead"><strong>{t('扫描结果')}</strong>
        {batch&&<Text size={200}>{t('选择资源后可直接提取，已选项跨选卡保留。')}</Text>}
        <Text>{t('{0} 项资源，{1} 处未解决引用',filtered.length,filtered.reduce((n,e)=>n+e.issues,0))}</Text></div>
      {inventory.parse_errors > 0 && <Text size={200}>{t('有 {0} 个声明文件包含解析诊断。', inventory.parse_errors)}</Text>}
      {inventory.dependency_notes.length > 0 && <ul>
        {inventory.dependency_notes.map(note => <li key={note.name}>{
          t(({missing:'未找到来源声明的依赖 {0}', ambiguous:'来源依赖 {0} 有多个本地目录',
            cycle:'来源依赖 {0} 出现循环'})[note.status], note.name)
        }</li>)}
      </ul>}
      <div className="actions spaced">
        <Input aria-label={t('搜索资源名称或路径')} placeholder={t('搜索资源名称或路径')} value={search}
          onChange={(_, data) => {setSearch(data.value); setPage(0);}}/>
        <Select aria-label={t('资源筛选')} value={filter} onChange={(_, data) => {setFilter(data.value); setPage(0);}}>
          <option value="all">{t('全部资源')}</option>{!batch&&<option value="models">{t('模型资源')}</option>}
          {!batch&&<option value="icons">{t('设计器图标')}</option>}<option value="issues">{t('待检查资源')}</option>
        </Select>
        <Button disabled={!!busy || !filtered.length} onClick={() => setSelection(previous => new Set([...previous, ...filtered.map(keyOf)]))}>{t('选中筛选结果')}</Button>
        <Button disabled={!!busy || !selection.size} onClick={() => setSelection(new Set())}>{t('清除选择')}</Button>
      </div>
      <div role="list" aria-label={t('扫描结果')}>
        {visible.map(entry => <div key={keyOf(entry)} role="listitem" className="resource-scan-row">
          <Checkbox aria-label={entry.name} checked={selection.has(keyOf(entry))} disabled={!!busy}
            onChange={(_, data) => toggle(entry, data.checked === true)}/>
          <div><strong>{entry.name}</strong><div><small>{nameOf(entry.kind)} · {entry.source}</small></div></div>
          <small>{entry.status === 'resolved' ? t('资源完整') : t('{0} 处待检查', entry.issues)}</small>
          <div className="actions">
            {onLocate&&entry.kind==='entity'&&<Button size="small" disabled={!!busy} onClick={()=>onLocate(entry.name)}>{t('装备型号')}</Button>}
            <Button size="small" disabled={!!busy} onClick={() => openEntry(entry)}>{t('查看资源链')}</Button>
          </div>
        </div>)}
      </div>
      <div className="actions spaced">
        <Button size="small" disabled={visiblePage === 0} onClick={() => setPage(visiblePage - 1)}>{t('上一页')}</Button>
        <Text>{t('第 {0} / {1} 页', visiblePage + 1, pages)}</Text>
        <Button size="small" disabled={visiblePage + 1 >= pages} onClick={() => setPage(visiblePage + 1)}>{t('下一页')}</Button>
      </div>
    </section>}
    {active && detail && <section className="card" ref={detailPanel}>
      <div className="cardhead"><strong>{detail.name}</strong><Text>{nameOf(detail.kind)}</Text>
        <Button onClick={() => {setActive(undefined); setDetail(undefined);}}>{t('关闭')}</Button></div>
      {(Object.keys(choices[keyOf(active)] || {}).length > 0) && <Button disabled={!!busy} onClick={() => {
        const key = keyOf(active);
        void run('解析资源链', async () => {
          const original = await bridge<Detail>('asset_detail', {...query, entry: active});
          setChoices(previous => ({...previous, [key]: {}})); setDetail(original);
        });
      }}>{t('清除候选选择')}</Button>}
      <details><summary>{t('{0} 个资源文件', detail.files.length)}</summary>
        <ul>{detail.files.map(file => <li key={file.source + file.relative}><code>{file.relative}</code> · {file.source}</li>)}</ul>
      </details>
      <details><summary>{t('{0} 个资源声明', detail.declarations.length)}</summary>
        <ul>{detail.declarations.map(item => <li key={item.relative + item.name + item.line}>
          <code>{item.kind} {item.name}</code> · {item.relative}{item.line ? ':' + item.line : ''}</li>)}</ul>
      </details>
      {detail.issues.map(issue => <section key={issue.id} className="asset-fields">
        <strong>{t(issueNames[issue.code] || issue.code)}</strong>
        <code>{issue.reference}{issue.context && ' · ' + issue.context}</code>
        {issue.candidates.map(candidate => <div key={candidate.id} className="actions">
          <code>{candidate.relative}{candidate.line ? ':' + candidate.line : ''}</code>
          <small>{candidate.source}</small>
          {candidate.hints && <small>{Object.values(candidate.hints).join(' · ')}</small>}
          <Button size="small" disabled={!!busy} onClick={() => pick(issue, candidate)}>{t('采用此候选')}</Button>
        </div>)}
        {acceptsAi(issue) && <div className="actions">
          <Button disabled={!!busy || !configured} onClick={() => requestAnalysis(issue)}>{t('分析所选冲突')}</Button>
        </div>}
        {suggestions[issue.id] && <p role="status">
          <strong>{t('AI 建议')}</strong>{' '}
          {issue.candidates.find(c => c.id === suggestions[issue.id].candidate_id)?.relative || t('证据不足，未选出候选项。')}
          <br/>{suggestions[issue.id].reason}<br/>{suggestions[issue.id].uncertainty}
        </p>}
      </section>)}
    </section>}
    {inventory && <section className="card asset-fields">
      <PathField label={t('资源提取目录')} directory value={output} onChange={setOutput}/>
      <div className="actions"><Button appearance="primary" disabled={!!busy || !selection.size || !output.trim()}
        onClick={extract}>{t('提取所选资源')} ({selection.size})</Button></div>
      {result && <div role="status"><Text>{t('已提取 {0} 项资源，共 {1} 个文件，{2} 项有待检查引用。', result.entries, result.files, result.partial)}</Text>
        <div><code>{result.path}</code></div></div>}
    </section>}
  </>;
}

function acceptsAi(issue: Issue) {
  return (issue.code === 'file_conflict' || issue.code === 'symbol_conflict') &&
    issue.candidates.length >= 2 && issue.candidates.length <= 12;
}

