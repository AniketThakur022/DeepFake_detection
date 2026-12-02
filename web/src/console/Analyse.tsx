import { useEffect, useState } from 'react';

import { DecisionCard } from '../components/DecisionCard';
import { RiskChart } from '../components/RiskChart';
import { makeT } from '../i18n';
import { type Analysis, ApiError, type Contact, type Sample } from '../lib/api';
import type { ConsoleCtx } from './ConsoleApp';

const t = makeT('en');

export function Stat({ label, value, unit }: { label: string; value: string | number | null | undefined; unit?: string }) {
  return (
    <div className="stat">
      <span className="label">{label}</span>
      <span className="value">{value === null || value === undefined ? '–' : value}{unit && value != null ? <small> {unit}</small> : null}</span>
    </div>
  );
}

export function HandshakeTrace({ h }: { h: NonNullable<Analysis['handshake']> }) {
  return (
    <section className="panel" data-testid="handshake-result">
      <h3>Caller check (simulated phone)</h3>
      <p className={`notice ${h.verdict === 'confirmed' ? 'good' : h.verdict === 'denied' || h.verdict === 'invalid' ? 'bad' : 'warn'}`}>
        <strong data-testid="handshake-verdict">{h.verdict.replace(/_/g, ' ')}</strong>: {h.reason}
      </p>
      <p className="muted small">{h.triggered_by ? `Triggered by: ${h.triggered_by}. ` : ''}Contact: {h.contact}. Round trip {h.elapsed_ms} ms in process (no network).</p>
      <details>
        <summary>Signed messages</summary>
        <ol className="trace">
          {h.transcript.map((m, i) => (
            <li key={i}><strong>{m.step}</strong> {m.direction ?? ''} {m.note ? <em>({m.note})</em> : null}
              {m.payload && <pre>{m.payload}</pre>}
            </li>
          ))}
        </ol>
      </details>
    </section>
  );
}

export function Analyse({ api, info }: ConsoleCtx) {
  const [samples, setSamples] = useState<Sample[]>([]);
  const [contacts, setContacts] = useState<Contact[]>([]);
  const [sample, setSample] = useState('');
  const [file, setFile] = useState<File | null>(null);
  const [channel, setChannel] = useState('as_is');
  const [number, setNumber] = useState('unknown');
  const [language, setLanguage] = useState('');
  const [useAsr, setUseAsr] = useState(true);
  const [transcript, setTranscript] = useState(false);
  const [simulate, setSimulate] = useState(true);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');
  const [res, setRes] = useState<Analysis | null>(null);

  useEffect(() => {
    void api.samples().then((s) => {
      setSamples(s);
      setSample(s.find((x) => x.truth.startsWith('synthetic'))?.file ?? s[0]?.file ?? '');
    });
    void api.contacts().then(setContacts).catch(() => {});
  }, [api]);

  async function run(e: React.FormEvent) {
    e.preventDefault();
    setBusy(true);
    setError('');
    try {
      setRes(await api.analyze({
        file: file ?? undefined, sample: file ? undefined : sample, channel, number, language: language || undefined,
        use_asr: String(useAsr), transcript: String(transcript), simulate_handshake: String(simulate && info.demo),
      }));
    } catch (err) {
      setError(err instanceof ApiError ? err.message : String(err));
    } finally {
      setBusy(false);
    }
  }

  const meta = samples.find((s) => s.file === sample);
  return (
    <div className="stack">
      <h1>Analyse a recording</h1>
      <form className="panel grid" onSubmit={run}>
        <label>Bundled sample
          <select value={file ? '' : sample} onChange={(e) => { setSample(e.target.value); setFile(null); }} data-testid="sample">
            {file && <option value="">(uploaded file)</option>}
            {samples.map((s) => <option key={s.file} value={s.file}>{s.title}</option>)}
          </select>
        </label>
        <label>Or upload audio (max {info.max_upload_mb} MB, {info.max_audio_seconds} s)
          <input type="file" accept="audio/*,.wav,.mp3,.m4a,.ogg,.opus,.amr,.flac" onChange={(e) => setFile(e.target.files?.[0] ?? null)} data-testid="upload" />
        </label>
        <label>Telephone channel to simulate
          <select value={channel} onChange={(e) => setChannel(e.target.value)} data-testid="channel">
            {info.channels.map((c) => <option key={c} value={c}>{c === 'as_is' ? 'none (audio as it is)' : c}</option>)}
          </select>
        </label>
        <label>Caller number
          <select value={number} onChange={(e) => setNumber(e.target.value)} data-testid="number">
            <option value="unknown">unknown number</option>
            <option value="known">known number</option>
            {contacts.map((c) => <option key={c.id} value={`contact:${c.name}`}>shows {c.name}’s number</option>)}
          </select>
        </label>
        <label>Language of the speech
          <select value={language} onChange={(e) => setLanguage(e.target.value)}>
            <option value="">detect</option><option value="hi">Hindi</option><option value="mr">Marathi</option><option value="en">English</option>
          </select>
        </label>
        <fieldset>
          <label className="checkline"><input type="checkbox" checked={useAsr} onChange={(e) => setUseAsr(e.target.checked)} disabled={!info.keyword_spotting} /><span>Keyword spotting</span></label>
          <label className="checkline"><input type="checkbox" checked={transcript} onChange={(e) => setTranscript(e.target.checked)} disabled={!useAsr} /><span>Return the transcript (not stored)</span></label>
          {info.demo && <label className="checkline"><input type="checkbox" checked={simulate} onChange={(e) => setSimulate(e.target.checked)} /><span>Check the caller with the contact’s simulated phone</span></label>}
        </fieldset>
        <div className="row">
          <button className="primary" disabled={busy || (!file && !sample)} data-testid="analyse">{busy ? 'Analysing…' : 'Analyse'}</button>
          {!file && sample && <audio controls preload="none" src={`/samples/${sample}`} />}
        </div>
        {!file && meta && <p className="muted small">Ground truth: {meta.truth}. {meta.description}. Source: {meta.source}.</p>}
      </form>
      {error && <p className="notice bad" role="alert">{error}</p>}
      {res && (
        <div className="two-col">
          <div className="stack">
            <DecisionCard decision={res.decision} keywords={res.keywords} t={t} />
            {res.handshake && <HandshakeTrace h={res.handshake} />}
          </div>
          <div className="stack">
            <div className="stats">
              <Stat label="Audio risk (mean)" value={res.summary.audio_risk} />
              <Stat label="Peak window" value={res.summary.peak_risk} />
              <Stat label="Duration" value={res.summary.duration_s} unit="s" />
              <Stat label="Windows scored" value={`${res.summary.scored_windows} / ${res.summary.windows}`} />
              <Stat label="Compute per window" value={Math.round(Object.values(res.summary.per_window_ms).reduce((a, b) => a + b, 0))} unit="ms" />
            </div>
            <RiskChart bars={res.windows} thresholds={res.thresholds} windowS={info.window_s} />
            <section className="panel">
              <h3>Keywords</h3>
              {!res.keywords.available ? <p className="muted">Not available{res.keywords.error ? `: ${res.keywords.error}` : res.keywords.reason ? `: ${res.keywords.reason}` : ' (switched off for this request)'}.</p>
                : Object.keys(res.keywords.categories).length === 0 ? <p className="muted">None found (language: {res.keywords.language}).</p> : (
                  <table className="data"><tbody>
                    {Object.entries(res.keywords.categories).map(([c, words]) => <tr key={c}><th>{c}</th><td lang={res.keywords.language}>{words.join(', ')}</td></tr>)}
                  </tbody></table>
                )}
              {res.keywords.transcript !== undefined && <p className="transcript" lang={res.keywords.language}><strong>Transcript:</strong> {res.keywords.transcript || '(empty)'}</p>}
            </section>
            {res.speaker_matches.length > 0 && (
              <section className="panel">
                <h3>Voice match against protected contacts</h3>
                <table className="data">
                  <thead><tr><th>Contact</th><th>Similarity</th><th>Match</th></tr></thead>
                  <tbody>{res.speaker_matches.map((m) => <tr key={m.contact}><td>{m.contact}</td><td>{m.similarity.toFixed(3)}</td><td>{m.match ? 'yes' : 'no'}</td></tr>)}</tbody>
                </table>
              </section>
            )}
          </div>
        </div>
      )}
    </div>
  );
}
