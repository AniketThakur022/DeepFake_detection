import { useEffect, useState } from 'react';

import { Icon } from '../components/Icon';
import { I18n, LANGS, useT } from '../i18n';
import { Api, ApiError } from '../lib/api';
import { ed25519Supported } from '../lib/handshake';
import { type Identity, newKeys } from '../lib/identity';
import { useContext } from 'react';

export function Onboarding({ onReady }: { onReady: (id: Identity) => void }) {
  const t = useT();
  const { lang, setLang } = useContext(I18n);
  const [name, setName] = useState('');
  const [code, setCode] = useState('');
  const [needsCode, setNeedsCode] = useState(false);
  const [supported, setSupported] = useState<boolean | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');

  useEffect(() => {
    void ed25519Supported().then(setSupported);
    void new Api().info().then((i) => setNeedsCode(i.registration_needs_code)).catch(() => {});
  }, []);

  async function start(e: React.FormEvent) {
    e.preventDefault();
    setBusy(true);
    setError('');
    try {
      const { keys, public_key } = await newKeys();                 // the private key never leaves this device
      const r = await new Api().register(name.trim(), public_key, code.trim());
      onReady({ device_id: r.device_id, token: r.token, owner_name: r.owner_name, public_key, keys, peers: {} });
    } catch (err) {
      setError(err instanceof ApiError ? err.message : String(err));
      setBusy(false);
    }
  }

  return (
    <div className="phone onboarding">
      <main>
        <div className="hero"><Icon name="shield" size={56} /></div>
        <h1>VaaniKavach</h1>
        <p className="lead">{t('tagline')}</p>
        <p>{t('onb_body')}</p>
        {supported === false ? (
          <p className="notice bad" role="alert">{t('onb_unsupported')}</p>
        ) : (
          <form onSubmit={start}>
            <h2>{t('onb_title')}</h2>
            <label>{t('onb_name')}
              <input value={name} onChange={(e) => setName(e.target.value)} maxLength={80} required autoComplete="given-name" data-testid="onb-name" />
            </label>
            {needsCode && (
              <label>{t('onb_code')}
                <input value={code} onChange={(e) => setCode(e.target.value)} required autoComplete="off" data-testid="onb-code" />
              </label>
            )}
            {error && <p className="notice bad" role="alert">{t('error_generic', { msg: error })}</p>}
            <button className="primary big" disabled={busy || !name.trim() || supported === null} data-testid="onb-start">{busy ? t('loading') : t('onb_start')}</button>
            <p className="muted small">{t('onb_privacy')}</p>
          </form>
        )}
        <p className="langs">
          {LANGS.map((l) => (
            <button key={l.id} className={`linkish ${lang === l.id ? 'on' : ''}`} onClick={() => setLang(l.id)} lang={l.id}>{l.label}</button>
          ))}
        </p>
        <p className="muted small"><a href="#/console">{t('console_link')}</a></p>
      </main>
    </div>
  );
}
