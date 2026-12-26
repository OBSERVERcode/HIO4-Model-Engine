import {useSyncExternalStore} from 'react';
import diagnostics from './diagnostics.en.json';
import english from './i18n.en.json';

export type UiLanguage = 'zh' | 'en';

declare global {
  interface Window {
    desktopLanguage?: {
      load: () => Promise<UiLanguage | null>;
      save: (language: UiLanguage) => Promise<void>;
    };
  }
}

const STORAGE_KEY = 'hio4-ui-language';
const messages: Readonly<Record<string, string>> = {...diagnostics,...english};
const fragments = Object.entries(diagnostics).sort(([a],[b]) => b.length-a.length);
const subscribers = new Set<() => void>();
let language: UiLanguage = 'en';

export function uiName(row?: {name_en?: string; name_zh?: string}) {
  return (language === 'en' ? row?.name_en || row?.name_zh : row?.name_zh || row?.name_en) || '';
}

function subscribe(onChange: () => void) {
  subscribers.add(onChange);
  return () => { subscribers.delete(onChange); };
}

export function uiLanguage(): UiLanguage {
  return language;
}

export function useUiLanguage(): UiLanguage {
  return useSyncExternalStore(subscribe, () => language);
}

function applyLanguage(next: UiLanguage) {
  document.documentElement.lang = next === 'en' ? 'en' : 'zh-CN';
  if (language === next) return;
  language = next;
  subscribers.forEach(notify => notify());
}

export async function initializeUiLanguage() {
  const browserLanguage: UiLanguage = localStorage.getItem(STORAGE_KEY) === 'zh' ? 'zh' : 'en';
  const saved = await window.desktopLanguage?.load().catch(() => null);
  applyLanguage(saved ?? browserLanguage);
}

export async function setUiLanguage(next: UiLanguage) {
  await window.desktopLanguage?.save(next);
  localStorage.setItem(STORAGE_KEY, next);
  applyLanguage(next);
}

function interpolate(message: string, values: unknown[]) {
  return message.replace(/\{(\d+)\}/g, (placeholder, index) =>
    Number(index) < values.length ? String(values[Number(index)] ?? '') : placeholder);
}

export function translate(message: string, target: UiLanguage):string {
  return target === 'en' && Object.hasOwn(messages, message) ? messages[message] : message;
}

export function t(message: string, ...values: unknown[]): string {
  const localized = translate(message, language);
  return values.length ? interpolate(localized, values) : localized;
}

const escapePattern = (text: string) => text.replace(/[.*+?^${}()|[\]\\]/g, '\\$&');
const templates = Object.keys(messages).filter(key => /\{\d+\}/.test(key)).map(key => {
  const parts = key.split(/\{(\d+)\}/);
  const pattern = new RegExp('^' + parts.map((part, i) => i % 2 ? '(.*?)' : escapePattern(part)).join('') + '$', 's');
  return {key, pattern, indices: parts.filter((_, i) => i % 2).map(Number)};
});
const prefixes = Object.keys(messages).filter(key => /[：:]\s*$/.test(key)).sort((a,b) => b.length - a.length);

/** Localize known UI messages while keeping unknown backend diagnostics and paths verbatim. */
export function localizeMessage(message: string): string {
  if (language !== 'en' || !/[\u3400-\u9fff]/.test(message)) return message;
  if (Object.hasOwn(messages, message)) return messages[message];
  if (message.startsWith('Error: ')) return 'Error: ' + localizeMessage(message.slice(7));
  for (const {key, pattern, indices} of templates) {
    const match = message.match(pattern);
    if (!match) continue;
    const values: string[] = [];
    indices.forEach((index, i) => { values[index] = match[i + 1]; });
    return t(key, ...values);
  }
  const prefix = prefixes.find(key => message.startsWith(key.trimEnd()));
  if (prefix) return t(prefix).trimEnd() + ' ' + message.slice(prefix.trimEnd().length).trimStart();
  // Some kernel errors include a file path or model ID between translated fragments.
  for (const [source, translated] of fragments) {
    if (message.includes(source)) message = message.replaceAll(source, () => translated);
  }
  return message;
}
