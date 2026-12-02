import { useEffect, useMemo, useState } from 'react';

import { ConsoleApp } from './console/ConsoleApp';
import { FamilyApp } from './family/FamilyApp';
import { I18n, type Lang, initialLang, makeT } from './i18n';

export function App() {
  const [hash, setHash] = useState(location.hash);
  const [lang, setLangState] = useState<Lang>(initialLang);

  useEffect(() => {
    const on = () => setHash(location.hash);
    window.addEventListener('hashchange', on);
    return () => window.removeEventListener('hashchange', on);
  }, []);

  useEffect(() => {
    document.documentElement.lang = lang;
  }, [lang]);

  const i18n = useMemo(() => ({
    lang,
    t: makeT(lang),
    setLang: (l: Lang) => {
      setLangState(l);
      try {
        localStorage.setItem('vk.lang', l);
      } catch {
        /* storage unavailable */
      }
    },
  }), [lang]);

  return <I18n.Provider value={i18n}>{hash.startsWith('#/console') ? <ConsoleApp /> : <FamilyApp />}</I18n.Provider>;
}
