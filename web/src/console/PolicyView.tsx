import { useEffect, useState } from 'react';

import { ApiError, type Policy } from '../lib/api';
import type { ConsoleCtx } from './ConsoleApp';

const HELP: Record<string, string> = {
  medium: 'Risk at or above this is “medium”.',
  high: 'Risk at or above this is “high”.',
  money: 'Points added when money or a transfer is mentioned.',
  otp: 'Points added when an OTP, PIN or CVV is asked for.',
  urgency: 'Points added for urgency or threats.',
  secrecy: 'Points added for “do not tell anyone”.',
  authority: 'Points added for police, bank or official claims.',
  voice_match_unknown_number: 'Points added when a caller on an unknown number sounds like a protected contact.',
  unverified_floor: 'Lowest risk while the contact’s phone is idle and the contact has not confirmed.',
};

export function PolicyView({ api }: ConsoleCtx) {
  const [policy, setPolicy] = useState<Policy | null>(null);
  const [saved, setSaved] = useState(false);
  const [error, setError] = useState('');

  useEffect(() => {
    void api.policy().then(setPolicy).catch((e: ApiError) => setError(e.message));
  }, [api]);

  async function save(e: React.FormEvent) {
    e.preventDefault();
    setError('');
    setSaved(false);
    try {
      setPolicy(await api.setPolicy(policy!));
      setSaved(true);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : String(err));
    }
  }

  if (!policy) return <p className="muted">{error || 'Loading…'}</p>;
  return (
    <div className="stack">
      <h1>Policy</h1>
      <p className="muted">Thresholds and weights for this tenant, on the 0–100 risk scale. They apply to the REST, WebSocket and gRPC interfaces. Lower thresholds catch more fraud and raise more false alarms; the measured trade-off is under “Model evaluation”.</p>
      <form className="panel grid" onSubmit={save}>
        <label>Mode
          <select value={String(policy.mode)} onChange={(e) => setPolicy({ ...policy, mode: e.target.value })}>
            <option value="enterprise">enterprise (advice for an agent or supervisor)</option>
            <option value="consumer">consumer (advice for the person on the call)</option>
          </select>
        </label>
        {Object.keys(policy).filter((k) => k !== 'mode').map((k) => (
          <label key={k}>{k.replace(/_/g, ' ')}
            <input type="number" min={0} max={100} step={1} value={Number(policy[k])} onChange={(e) => setPolicy({ ...policy, [k]: Number(e.target.value) })} data-testid={`policy-${k}`} />
            <span className="muted small">{HELP[k] ?? ''}</span>
          </label>
        ))}
        <div className="row"><button className="primary" data-testid="policy-save">Save</button>{saved && <span className="notice good" role="status">Saved.</span>}</div>
        {error && <p className="notice bad" role="alert">{error}</p>}
      </form>
    </div>
  );
}
