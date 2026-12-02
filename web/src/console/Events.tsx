import { useEffect, useState } from 'react';

import type { EventRow } from '../lib/api';
import type { ConsoleCtx } from './ConsoleApp';

const SHOWN = ['time', 'kind', 'tier', 'risk', 'audio_risk', 'keywords', 'voice_match', 'handshake', 'channel', 'seconds'];

export function Events({ api }: ConsoleCtx) {
  const [rows, setRows] = useState<EventRow[]>([]);
  const [auto, setAuto] = useState(true);

  const load = () => void api.events(200).then(setRows).catch(() => {});
  useEffect(() => {
    load();
    if (!auto) return;
    const timer = setInterval(load, 5000);
    return () => clearInterval(timer);
  }, [api, auto]);                                               // eslint-disable-line react-hooks/exhaustive-deps

  const cell = (v: unknown) => (v === null || v === undefined ? '' : Array.isArray(v) ? v.join(', ') : typeof v === 'number' ? String(Math.round(v * 10) / 10) : String(v).replace(/_/g, ' '));
  return (
    <div className="stack">
      <h1>Events</h1>
      <p className="muted">Scores, tiers, keyword categories and verdicts for this tenant. No audio and no transcripts are stored. Events are removed after the retention period set by the operator.</p>
      <div className="row">
        <label className="checkline"><input type="checkbox" checked={auto} onChange={(e) => setAuto(e.target.checked)} /><span>Refresh every 5 seconds</span></label>
        <button className="secondary" onClick={load}>Refresh</button>
        <button className="danger" onClick={() => { if (confirm('Erase all events of this tenant?')) void api.eraseEvents().then(load); }}>Erase all</button>
      </div>
      <div className="scroll">
        <table className="data wide" data-testid="events">
          <thead><tr>{SHOWN.map((k) => <th key={k}>{k.replace(/_/g, ' ')}</th>)}</tr></thead>
          <tbody>
            {rows.map((e) => (
              <tr key={e.id} className={typeof e.tier === 'string' ? `row-${e.tier}` : ''}>
                {SHOWN.map((k) => <td key={k}>{k === 'time' ? new Date(e.time).toLocaleString('en-IN', { dateStyle: 'medium', timeStyle: 'medium' }) : cell(e[k])}</td>)}
              </tr>
            ))}
            {rows.length === 0 && <tr><td colSpan={SHOWN.length} className="muted">No events yet.</td></tr>}
          </tbody>
        </table>
      </div>
    </div>
  );
}
