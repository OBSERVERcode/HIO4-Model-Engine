import {savePreference} from './preferences';
import {t} from './i18n';
import {createContext,useContext,useState} from 'react';
import {Button,Field,Input,webDarkTheme,webLightTheme,type Theme} from '@fluentui/react-components';
import {Checkmark16Regular} from '@fluentui/react-icons';
import Select from './SearchSelect';
export const colorLabels={page:'页面背景',surface:'面板／侧栏',raised:'标题／输入背景',hover:'悬停背景',text:'主要文字',muted:'次要文字',border:'分隔线',scrollbar:'滚动条',accent:'强调／主按钮',onAccent:'主按钮文字',selection:'选中背景',selectionText:'选中文字',success:'成功状态',danger:'错误状态',warning:'警告状态',category:'装备系列标题背景',role:'定位标题背景',family:'家族标题背景',indicator:'层级选中竖条'};
type Key=keyof typeof colorLabels;type Palette=Record<Key,string>;type Scheme='light'|'dark';
const gpt:Record<Scheme,Palette>={
 light:{page:'#ffffff',surface:'#f9f9f9',raised:'#f0f0f0',hover:'#e8e8e8',text:'#0d0d0d',muted:'#5d5d5d',border:'#dedede',scrollbar:'#a8a8a8',accent:'#0d0d0d',onAccent:'#ffffff',selection:'#e8e8e8',selectionText:'#0d0d0d',success:'#15803d',danger:'#b91c1c',warning:'#975a16',category:'#efefef',role:'#f5f5f5',family:'#ffffff',indicator:'#5d5d5d'},
 dark:{page:'#16171a',surface:'#0d0e0f',raised:'#2b2c2d',hover:'#262729',text:'#f3f3f3',muted:'#b4b6ba',border:'#212223',scrollbar:'#565757',accent:'#f3f3f3',onAccent:'#16171a',selection:'#303133',selectionText:'#ffffff',success:'#75d79a',danger:'#ff9393',warning:'#f0c36a',category:'#252628',role:'#1d1e20',family:'#16171a',indicator:'#b4b6ba'}
};
// Version 17 used Fluent UI components with these custom palette overrides.
const classic:Record<Scheme,Palette>={
 light:{...gpt.light,scrollbar:'#999999',category:'#e9eef4',role:'#f3f6fa'},
 dark:{...gpt.dark,page:'#212121',surface:'#171717',raised:'#2f2f2f',hover:'#383838',text:'#ececec',muted:'#b4b4b4',border:'#424242',scrollbar:'#737373',accent:'#ececec',onAccent:'#171717',selection:'#383838',category:'#303841',role:'#262d35',family:'#212121',indicator:'#b4b4b4'}
};
const presets={gpt,classic};
type Preset=keyof typeof presets;
const storageKeys={classic:'hio4-colors',gpt:'hio4-colors-gpt'};
type Settings=Record<Scheme,Partial<Palette>>;
function readColors(preset:Preset):Settings{try{const raw=JSON.parse(localStorage.getItem(storageKeys[preset])||'{}');return Object.fromEntries(['light','dark'].map(s=>[s,Object.fromEntries(Object.entries(raw[s]||{}).filter(([k,v])=>k in colorLabels&&/^#[0-9a-f]{6}$/i.test(String(v))))])) as Settings;}catch{return {light:{},dark:{}};}}
export function paletteTheme(dark:boolean,p:Palette):Theme{
 const theme={...(dark?webDarkTheme:webLightTheme)};
 Object.assign(theme,{colorNeutralBackground1:p.page,colorNeutralBackground2:p.surface,colorNeutralBackground3:p.raised,colorNeutralBackground4:p.raised,colorNeutralBackground5:p.surface,colorNeutralBackground6:p.surface,colorNeutralForeground1:p.text,colorNeutralForeground2:p.muted,colorNeutralForeground3:p.muted,colorNeutralForeground4:p.muted,colorNeutralStroke1:p.border,colorNeutralStroke2:p.border,colorNeutralStrokeAccessible:p.scrollbar,colorNeutralStrokeAccessibleHover:p.scrollbar,colorNeutralStrokeAccessiblePressed:p.scrollbar,colorNeutralForegroundOnBrand:p.onAccent,colorStrokeFocus2:p.accent});
 for(const suffix of ['', 'Hover','Pressed','Selected'])Object.assign(theme,{['colorBrandBackground'+suffix]:p.accent,['colorBrandBackground2'+suffix]:p.selection,['colorBrandForeground1'+suffix]:p.selectionText,['colorBrandForeground2'+suffix]:p.selectionText,['colorBrandStroke1'+suffix]:p.accent});
 Object.assign(theme,{colorNeutralForeground1Hover:p.text,colorNeutralForeground1Pressed:p.text,colorNeutralForeground2Hover:p.text,colorNeutralForeground2Pressed:p.text,colorNeutralForeground2BrandHover:p.selectionText,colorNeutralForeground2BrandPressed:p.selectionText,colorNeutralStroke1Hover:p.scrollbar,colorNeutralStroke1Pressed:p.scrollbar,colorSubtleBackgroundHover:p.hover,colorSubtleBackgroundPressed:p.selection,colorTransparentBackgroundHover:p.hover,colorTransparentBackgroundPressed:p.selection,colorCompoundBrandBackground:p.accent,colorCompoundBrandBackgroundHover:p.accent,colorCompoundBrandBackgroundPressed:p.accent,colorCompoundBrandForeground1:p.selectionText,colorCompoundBrandForeground1Hover:p.selectionText,colorCompoundBrandForeground1Pressed:p.selectionText,colorCompoundBrandStroke:p.accent,colorCompoundBrandStrokeHover:p.accent,colorCompoundBrandStrokePressed:p.accent});
 for(const key of [1,2,3] as const){theme[`colorNeutralBackground${key}Hover`]=p.hover;theme[`colorNeutralBackground${key}Pressed`]=p.selection;theme[`colorNeutralBackground${key}Selected`]=p.selection;}
 for(const [family,color] of [['Green',p.success],['Red',p.danger],['Yellow',p.warning]] as const){for(const key of [1,2,3])Object.assign(theme,{[`colorPalette${family}Foreground${key}`]:color,[`colorPalette${family}Background${key}`]:p.raised,[`colorPalette${family}Border${key}`]:color});}
 return theme;
}

function initialPreset():Preset {
 const stored=localStorage.getItem('hio4-palette');
 if(stored==='gpt'||stored==='classic')return stored;
 // Keep a customized pre-preset installation visually unchanged on upgrade.
 const previous=readColors('classic');
 return Object.keys(previous.dark).length||Object.keys(previous.light).length?'classic':'gpt';
}

export function useColors(dark:boolean){
 const [preset,select]=useState(initialPreset);
 const [settings,update]=useState(()=>readColors(preset));
 const scheme=dark?'dark':'light';
 const palette={...presets[preset][scheme],...settings[scheme]};
 function setPreset(next:Preset){
   if(next===preset)return;
   savePreference('hio4-palette',next);
   select(next);
   update(readColors(next));
 }
 function setSettings(value:Settings){
   savePreference(storageKeys[preset],JSON.stringify(value));
   update(value);
 }
 return {preset,setPreset,settings,setSettings,palette,dark};
}
export const ColorContext=createContext<ReturnType<typeof useColors>|null>(null);
function label(key:Preset){return key==='gpt'?'GPT':t('经典（Fluent UI）');}

export function PalettePicker(){
 const {preset,setPreset,dark}=useContext(ColorContext)!;
 return <div className="palette-picker" role="group" aria-label={t("配色风格")}>
   <span>{t("配色风格")}</span>
   <div className="palette-options">
     {(['gpt','classic'] as const).map(key=>{
       const swatch=presets[key][dark?'dark':'light'];
       return <Button key={key} data-preset={key} appearance="subtle" aria-pressed={preset===key} onClick={()=>setPreset(key)}>
         <span className="palette-swatch" aria-hidden="true">
           {[swatch.surface,swatch.page,swatch.category,swatch.scrollbar].map((color,i)=><i key={i} style={{backgroundColor:color}}/>)}
         </span>
         {label(key)}<Checkmark16Regular aria-hidden="true" style={{visibility:preset===key?'visible':'hidden'}}/>
       </Button>;
     })}
   </div>
 </div>;
}

export function ColorSettings(){
 const {preset,settings,dark,setSettings}=useContext(ColorContext)!;
 const [scheme,setScheme]=useState<Scheme>(dark?'dark':'light');
 const palette={...presets[preset][scheme],...settings[scheme]};
 function change(key:Key,value:string){
   if(/^#[0-9a-f]{6}$/i.test(value))setSettings({...settings,[scheme]:{...settings[scheme],[key]:value}});
 }
 return <div className="card">
   <div className="cardhead">
     <strong>{t("界面颜色")} · {label(preset)}</strong>
     <Button onClick={()=>setSettings({...settings,[scheme]:{}})}>{t("恢复本模式默认颜色")}</Button>
   </div>
   <p>{t("每种风格的浅色和深色配置独立保存。修改后立即应用到所有页面。")}</p>
   <Field label={t("配置颜色模式")}>
     <Select value={scheme} onChange={e=>setScheme(e.target.value as Scheme)}>
       <option value="light">{t("浅色")}</option><option value="dark">{t("深色")}</option>
     </Select>
   </Field>
   <div className="color-settings">
     {(Object.keys(colorLabels) as Key[]).map(key=><Field key={key} label={t(colorLabels[key])}>
       <div className="color-setting">
         <input type="color" aria-label={t("{0}颜色",t(colorLabels[key]))} value={palette[key]} onChange={e=>change(key,e.target.value)}/>
         <Input key={preset+scheme+key+palette[key]} aria-label={t("{0}色值",t(colorLabels[key]))} defaultValue={palette[key]} onBlur={e=>{
           if(/^#[0-9a-f]{6}$/i.test(e.target.value))change(key,e.target.value);
           else e.target.value=palette[key];
         }}/>
       </div>
     </Field>)}
   </div>
 </div>;
}
