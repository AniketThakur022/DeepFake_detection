/** Fraud-team console: sign in with an API key, analyse audio, watch events, tune policy, manage keys. */
import { useEffect, useMemo, useState } from 'react';

import { Icon } from '../components/Icon';
import { Api, ApiError, type Info } from '../lib/api';
import { Analyse } from './Analyse';
import { Contacts } from './Contacts';
import { Events } from './Events';
import { Keys } from './Keys';
import { Live } from './Live';
import { Model } from './Model';
import { PolicyView } from './PolicyView';

const TABS = [
  ['analyse', 'Analyse a recording'],
  ['live', 'Live stream'],
  ['contacts', 'Contacts and caller check'],
  ['events', 'Events'],
  ['policy', 'Policy'],
  ['keys', 'API keys'],
  ['model', 'Model evaluation'],
] as const;
type Tab = (typeof TABS)[number][0];

export interface ConsoleCtx {
  api: Api;
  apiKey: string;
  info: Info;
  role: string;
}

export function ConsoleApp() {
  const [apiKey, setApiKey] = useState(() => sessionStorage.getItem('vk.apiKey') ?? '');   // kept for this browser tab only
  const [typed, setTyped] = useState('');
  const [who, setWho] = useState<{ name: string; role: string } | null>(null);
  const [info, setInfo] = useState<Info | null>(null);
  const [error, setError] = useState('');
  const [tab, setTab] = useState<Tab>('analyse');
  const api = useMemo(() => new Api(apiKey ? { apiKey } : null), [apiKey]);

  useEffect(() => {
    void new Api().info().then(setInfo).catch(() => setError('cannot reach the server'));
  }, []);

  useEffect(() => {
    if (!apiKey) return;
    api.whoami().then((w) => {
      if (w.kind !== 'tenant') throw new ApiError(403, 'this is not an API key');
      setWho(w);
      setError('');
    }).catch((e: ApiError) => {
      sessionStorage.removeItem('vk.apiKey');
      setApiKey('');
      setError(e.status === 401 ? 'That API key was not accepted.' : e.message);
    });
  }, [api, apiKey]);

  function signIn(e: React.FormEvent) {
    e.preventDefault();
    sessionStorage.setItem('vk.apiKey', typed.trim());
    setApiKey(typed.trim());
    setTyped('');
  }

  function signOut() {
    sessionStorage.removeItem('vk.apiKey');
    setApiKey('');
    setWho(null);
  }

  if (!who || !info) {
    return (
      <div className="console login">
        <form onSubmit={signIn} className="panel">
          <h1><Icon name="shield" size={26} /> VaaniKavach console</h1>
          <p className="muted">For fraud and contact-centre teams. Sign in with an API key issued by your administrator.</p>
          <label>API key
            <input type="password" value={typed} onChange={(e) => setTyped(e.target.value)} autoComplete="off" required data-testid="api-key" />
          </label>
          {error && <p className="notice bad" role="alert">{error}</p>}
          <button className="primary big" data-testid="sign-in">Sign in</button>
          <p className="muted small">The key is kept in this browser tab only and is sent only to this server. <a href="#/">Family app</a></p>
        </form>
      </div>
    );
  }

  const ctx: ConsoleCtx = { api, apiKey, info, role: who.role };
  return (
    <div className="console">
      <aside>
        <p className="brand"><Icon name="shield" size={22} /> VaaniKavach</p>
        <nav aria-label="Console sections">
          {TABS.filter(([id]) => id !== 'keys' || who.role === 'admin').map(([id, label]) => (
            <button key={id} className={tab === id ? 'on' : ''} aria-current={tab === id ? 'page' : undefined} onClick={() => setTab(id)} data-testid={`nav-${id}`}>{label}</button>
          ))}
        </nav>
        <p className="muted small">Tenant: {who.name} · {who.role} key<br />Server {info.version}</p>
        <button className="secondary" onClick={signOut}>Sign out</button>
      </aside>
      <main>
        {tab === 'analyse' && <Analyse {...ctx} />}
        {tab === 'live' && <Live {...ctx} />}
        {tab === 'contacts' && <Contacts {...ctx} />}
        {tab === 'events' && <Events {...ctx} />}
        {tab === 'policy' && <PolicyView {...ctx} />}
        {tab === 'keys' && <Keys {...ctx} />}
        {tab === 'model' && <Model {...ctx} />}
      </main>
    </div>
  );
}
