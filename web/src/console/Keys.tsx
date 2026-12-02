import { useEffect, useState } from 'react';

import { ApiError } from '../lib/api';
import type { ConsoleCtx } from './ConsoleApp';

type KeyRow = Awaited<ReturnType<ConsoleCtx['api']['keys']>>[number];

export function Keys({ api }: ConsoleCtx) {
  const [rows, setRows] = useState<KeyRow[]>([]);
  const [label, setLabel] = useState('');
  const [role, setRole] = useState('service');
  const [created, setCreated] = useState('');
  const [error, setError] = useState('');

  const load = () => api.keys().then(setRows).catch((e: ApiError) => setError(e.message));
  useEffect(() => void load(), [api]);                           // eslint-disable-line react-hooks/exhaustive-deps

  async function create(e: React.FormEvent) {
    e.preventDefault();
    setError('');
    try {
      setCreated((await api.createKey(label, role)).api_key);
      setLabel('');
      await load();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : String(err));
    }
  }

  return (
    <div className="stack">
      <h1>API keys</h1>
      <p className="muted">A service key can score audio and manage contacts and policy. An admin key can also manage keys and read metrics. Only a hash of each key is stored.</p>
      <form className="panel grid" onSubmit={create}>
        <label>Label<input value={label} onChange={(e) => setLabel(e.target.value)} maxLength={120} placeholder="for example: IVR gateway" data-testid="key-label" /></label>
        <label>Role<select value={role} onChange={(e) => setRole(e.target.value)}><option value="service">service</option><option value="admin">admin</option></select></label>
        <div className="row"><button className="primary" data-testid="key-create">Create key</button></div>
        {created && <p className="notice good" role="status">New key (shown once, copy it now): <code data-testid="key-value">{created}</code></p>}
        {error && <p className="notice bad" role="alert">{error}</p>}
      </form>
      <table className="data wide">
        <thead><tr><th>Key</th><th>Label</th><th>Role</th><th>Created</th><th>Status</th><th /></tr></thead>
        <tbody>
          {rows.map((k) => (
            <tr key={k.id}>
              <td><code>{k.prefix}</code></td><td>{k.label}</td><td>{k.role}</td><td>{new Date(k.created_at).toLocaleDateString('en-IN', { dateStyle: 'medium' })}</td>
              <td>{k.revoked ? 'revoked' : 'active'}</td>
              <td>{!k.revoked && <button className="danger" onClick={() => void api.revokeKey(k.id).then(load).catch((e: ApiError) => setError(e.message))}>Revoke</button>}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
