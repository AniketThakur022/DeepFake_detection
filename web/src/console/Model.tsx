/** The measured evaluation bundled with the detector (server/models/metrics.json), shown as it is. */
import { useEffect, useState } from 'react';

import { Stat } from './Analyse';
import type { ConsoleCtx } from './ConsoleApp';

type Metric = { eer_pct: number; miss_pct_at_1pct_false_alarm: number; n_bona: number; n_spoof: number };
type Dict<T> = Record<string, T>;

export function Model({ api }: ConsoleCtx) {
  const [m, setM] = useState<Dict<unknown> | null>(null);
  const [error, setError] = useState('');

  useEffect(() => {
    void api.model().then(setM).catch((e: Error) => setError(e.message));
  }, [api]);

  if (!m) return <p className="muted">{error || 'Loading…'}</p>;
  const test = (m.test ?? {}) as Dict<Dict<Dict<Metric>>>;
  const codecs = (m.test_phone_per_codec_pooled ?? {}) as Dict<Metric>;
  const alarms = (m.genuine_false_alarms ?? {}) as Dict<{ n: number; false_alarm_pct_at_40: number; false_alarm_pct_at_70: number }>;
  const cov = (m.speaker_branch_clean_enrolment_phone_call ?? {}) as Dict<number>;
  const edge = (m.edge_benchmark ?? {}) as { latency_ms_per_2s_window?: Dict<number>; size_mb?: Dict<number>; machine?: Dict<string | number>; agreement_on_test_windows?: Dict<number> };
  const counts = (m.counts ?? {}) as Dict<Dict<number>>;
  const meta = (m.meta ?? {}) as Dict<string>;
  return (
    <div className="stack">
      <h1>Model evaluation</h1>
      <p className="notice warn">{meta.note ?? ''} The detector is a small model trained on bootstrap data ({counts.train?.windows} training windows). Figures are per 2-second window. EER is the error rate at the threshold where misses and false alarms are equal; lower is better.</p>

      <section className="panel">
        <h2>Detection error on held-out test sets (fused score)</h2>
        <table className="data wide">
          <thead><tr><th>Test set</th><th>EER, clean audio</th><th>EER, phone codecs</th><th>Misses at 1% false alarms, phone</th><th>Genuine / synthetic windows</th></tr></thead>
          <tbody>
            {Object.entries(test).map(([name, t]) => (
              <tr key={name}><td>{name}</td><td>{t.clean?.fusion?.eer_pct}%</td><td>{t.phone?.fusion?.eer_pct}%</td><td>{t.phone?.fusion?.miss_pct_at_1pct_false_alarm}%</td>
                <td>{t.clean?.fusion?.n_bona} / {t.clean?.fusion?.n_spoof}</td></tr>
            ))}
          </tbody>
        </table>
      </section>

      <div className="two-col">
        <section className="panel">
          <h2>By telephone codec (all test sets pooled)</h2>
          <table className="data">
            <thead><tr><th>Codec</th><th>EER</th><th>Misses at 1% false alarms</th></tr></thead>
            <tbody>{Object.entries(codecs).map(([c, v]) => <tr key={c}><td>{c}</td><td>{v.eer_pct}%</td><td>{v.miss_pct_at_1pct_false_alarm}%</td></tr>)}</tbody>
          </table>
        </section>
        <section className="panel">
          <h2>False alarms on genuine speech</h2>
          <table className="data">
            <thead><tr><th>Group</th><th>Windows</th><th>At threshold 40</th><th>At threshold 70</th></tr></thead>
            <tbody>{Object.entries(alarms).map(([g, v]) => <tr key={g}><td>{g.replace(/_/g, ' ')}</td><td>{v.n}</td><td>{v.false_alarm_pct_at_40}%</td><td>{v.false_alarm_pct_at_70}%</td></tr>)}</tbody>
          </table>
        </section>
      </div>

      <section className="panel">
        <h2>Two layers on cloned voices (enrolled from clean audio, heard over phone codecs)</h2>
        <div className="stats">
          <Stat label="Detector flags the clone" value={cov.detector_medium_or_higher_pct} unit="%" />
          <Stat label="Voice match fires" value={cov.voice_match_fires_on_clones_pct} unit="%" />
          <Stat label="Either layer" value={cov.either_layer_pct} unit="%" />
          <Stat label="Missed by both" value={cov.missed_by_both_pct} unit="%" />
          <Stat label="Another genuine speaker matches a contact" value={cov.other_genuine_speaker_matches_a_contact_pct} unit="%" />
        </div>
        <p className="muted small">{cov.clone_trials} clone trials, {cov.enrolled_speakers} enrolled speakers (ASVspoof 2019 LA evaluation set), voice-match threshold {cov.threshold_cosine}.</p>
      </section>

      {edge.latency_ms_per_2s_window && (
        <section className="panel">
          <h2>Speed of the spectral encoder</h2>
          <table className="data">
            <thead><tr><th>Runtime</th><th>Milliseconds per 2-second window</th></tr></thead>
            <tbody>{Object.entries(edge.latency_ms_per_2s_window).map(([k, v]) => <tr key={k}><td>{k.replace(/_/g, ' ')}</td><td>{v}</td></tr>)}</tbody>
          </table>
          <p className="muted small">Measured on {String(edge.machine?.model_name ?? 'the build machine')} ({String(edge.machine?.cores ?? '?')} cores). Model size: {edge.size_mb?.fp32} MB (32-bit), {edge.size_mb?.int8} MB (8-bit).
            The 8-bit model changed {edge.agreement_on_test_windows?.decisions_changed_pct_at_0}% of decisions on {edge.agreement_on_test_windows?.n} test windows.</p>
        </section>
      )}
      <p className="muted small">Evaluation created {meta.created}. Full tables: server/models/eval_report.md in the repository.</p>
    </div>
  );
}
