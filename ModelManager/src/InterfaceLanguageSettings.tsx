import LoadingRing from './LoadingRing';
import {t as uiText} from './i18n';
import {Field, Select} from '@fluentui/react-components';
import {useState} from 'react';
import {setUiLanguage, t, useUiLanguage, type UiLanguage} from './i18n';

export default function InterfaceLanguageSettings() {
  const language = useUiLanguage();
  const [saving, setSaving] = useState(false);
  const [failed, setFailed] = useState(false);

  async function changeLanguage(next: UiLanguage) {
    setSaving(true);
    setFailed(false);
    try {
      await setUiLanguage(next);
    } catch {
      setFailed(true);
    } finally {
      setSaving(false);
    }
  }

  return <Field label={<>{t('界面语言')} {saving&&<LoadingRing/>}</>}
    validationState={failed ? 'error' : undefined}
    validationMessage={failed ? t('无法保存界面语言，请重试。') : undefined}>
    <Select value={language} disabled={saving}
      onChange={(_, data) => void changeLanguage(data.value === 'en' ? 'en' : 'zh')}>
      <option value="zh">{uiText("简体中文")}</option>
      <option value="en">English</option>
    </Select>
  </Field>;
}
