import Notices from './Notices';
import {DisclosureContext,NativeDisclosureSync} from './DisclosureSettings';
import {CountryLanguageContext} from './CountryLanguage';
import {ColorContext,useColors,paletteTheme} from './theme';
import React from 'react';
import { createRoot } from 'react-dom/client';
import { FluentProvider } from '@fluentui/react-components';
import App from './ProjectTabs';
import {initializeUiLanguage, useUiLanguage} from './i18n';
import './style.css';
import './library.css';
import './preview.css';
import './hierarchy.css';
import './refinement.css';
import './interaction.css';
import './assets.css';
import './scrollbars.css';
import {applyScrollbarPalette} from './scrollbars';
import './dialogs.css';
import './workspace.css';
import './exportSettings.css';

declare global { interface Window { desktopTheme?: { setColors: (background:string,foreground:string) => void } } }

function Root() {
 const [single,setSingle]=React.useState(localStorage.getItem('hio4-single-expand')!=='false');
  const uiLanguage = useUiLanguage();
  const [countryLanguage, setCountryLanguage] = React.useState<'zh'|'en'|null>(() => {
    const saved = localStorage.getItem('hio4-country-language');
    return saved === 'en' || saved === 'zh' ? saved : null;
  });
  const language = countryLanguage ?? uiLanguage;
  const [mode, setMode] = React.useState(localStorage.getItem('hio4-theme') || 'system');
  const [systemDark, setSystemDark] = React.useState(matchMedia('(prefers-color-scheme: dark)').matches);
  React.useEffect(() => {
    const mq = matchMedia('(prefers-color-scheme: dark)');
    const update = () => setSystemDark(mq.matches);
    mq.addEventListener('change', update);
    return () => mq.removeEventListener('change', update);
  }, []);
  const dark = mode === 'dark' || (mode === 'system' && systemDark);
  const colors=useColors(dark);
  const {palette}=colors;
  React.useLayoutEffect(() => {
    applyScrollbarPalette(palette.scrollbar,dark);
  }, [dark,palette.scrollbar]);
  React.useEffect(() => {
    window.desktopTheme?.setColors(palette.page,palette.text);
    document.documentElement.style.colorScheme = dark ? 'dark' : 'light';
  }, [dark,palette.page,palette.text]);
  return <DisclosureContext.Provider value={{single,setSingle:value=>{localStorage.setItem('hio4-single-expand',String(value));setSingle(value);}}}><NativeDisclosureSync/><CountryLanguageContext.Provider value={{language,setLanguage:v=>{localStorage.setItem('hio4-country-language',v);setCountryLanguage(v);}}}><ColorContext.Provider value={colors}><FluentProvider applyStylesToPortals={false} theme={paletteTheme(dark,palette)} className="provider" style={{colorScheme: dark ? 'dark' : 'light','--hierarchy-category':palette.category,'--hierarchy-role':palette.role,'--hierarchy-family':palette.family,'--hierarchy-indicator':palette.indicator} as React.CSSProperties}>
    <Notices/><App mode={mode} onMode={value => { localStorage.setItem('hio4-theme', value); setMode(value); }} />
  </FluentProvider></ColorContext.Provider></CountryLanguageContext.Provider></DisclosureContext.Provider>;
}

void initializeUiLanguage().finally(() => {
  createRoot(document.getElementById('root')!).render(<Root />);
});
