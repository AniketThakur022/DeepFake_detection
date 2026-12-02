import { useEffect, useRef, useState } from 'react';

import { DecisionCard } from '../components/DecisionCard';
import { type Bar, RiskChart } from '../components/RiskChart';
import { makeT } from '../i18n';
import type { Decision, Sample } from '../lib/api';
import { SAMPLE_RATE, decodeToMono16k } from '../lib/audio';
import { RiskStream, type StreamFinal } from '../lib/stream';
import type { ConsoleCtx } from './ConsoleApp';

const t = makeT('en');

/** Replays a recording as if it were a call in progress: one second of audio per second over the WebSocket. */
export function Live({ api, apiKey, info }: ConsoleCtx) {
  const [samples, setSamples] = useState<Sample[]>([]);
  const [sample, setSample] = useState('');
  const [file, setFile] = useState<File | null>(null);
  const [fast, setFast] = useState(false);
  const [running, setRunning] = useState(false);
  const [bars, setBars] = useState<Bar[]>([]);
  const [current, setCurrent] = useState<Decision | null>(null);
  const [keywords, setKeywords] = useState<Record<string, string[]>>({});
  const [final, setFinal] = useState<StreamFinal | null>(null);
  const [error, setError] = useState('');
  const stream = useRef<RiskStream | null>(null);
  const timer = useRef<ReturnType<typeof setInterval> | undefined>(undefined);

  useEffect(() => {
    void api.samples().then((s) => {
      setSamples(s);
      setSample(s.find((x) => x.truth.startsWith('synthetic'))?.file ?? s[0]?.file ?? '');
    });
    return () => {
      clearInterval(timer.current);
      stream.current?.close();
    };
  }, [api]);

  async function start() {
    setError('');
    setBars([]);
    setCurrent(null);
    setKeywords({});
    setFinal(null);
    setRunning(true);
    try {
      const blob = file ?? (await (await fetch(`/samples/${sample}`)).blob());
      const audio = await decodeToMono16k(blob);
      const collected: Bar[] = [];
      const s = new RiskStream({ apiKey }, { number: 'unknown', use_asr: info.keyword_spotting }, {
        onWindow: (w) => {
          collected.push({ start_s: w.start_s, scored: w.scored, risk: w.risk ?? null, smoothed_risk: w.smoothed_risk ?? null });
          setBars([...collected]);
          if (w.decision) setCurrent(w.decision);
        },
        onKeywords: setKeywords,
        onFinal: (f) => {
          setFinal(f);
          setCurrent(f.decision);
          setRunning(false);
        },
        onError: (m) => {
          setError(m);
          setRunning(false);
        },
      });
      stream.current = s;
      let pos = 0;
      const step = SAMPLE_RATE / 4;                                 // 250 ms blocks
      timer.current = setInterval(() => {
        for (let k = 0; k < (fast ? 16 : 1) && pos < audio.length; k++) {
          s.send(audio.subarray(pos, pos + step));
          pos += step;
        }
        if (pos >= audio.length) {
          clearInterval(timer.current);
          s.stop();
        }
      }, 250);
    } catch (e) {
      setError(e instanceof Error ? e.message : String(e));
      setRunning(false);
    }
  }

  function cancel() {
    clearInterval(timer.current);
    stream.current?.close();
    setRunning(false);
  }

  return (
    <div className="stack">
      <h1>Live stream</h1>
      <p className="muted">Replays a recording as a call in progress: the browser sends one second of 16 kHz audio per second over the WebSocket interface, and the server answers with a score for every {info.hop_s}-second step. A media gateway would use the same interface, or gRPC.</p>
      <div className="panel grid">
        <label>Bundled sample
          <select value={file ? '' : sample} onChange={(e) => { setSample(e.target.value); setFile(null); }} disabled={running}>
            {file && <option value="">(uploaded file)</option>}
            {samples.map((s) => <option key={s.file} value={s.file}>{s.title}</option>)}
          </select>
        </label>
        <label>Or upload audio
          <input type="file" accept="audio/*" onChange={(e) => setFile(e.target.files?.[0] ?? null)} disabled={running} />
        </label>
        <label className="checkline"><input type="checkbox" checked={fast} onChange={(e) => setFast(e.target.checked)} disabled={running} /><span>Send faster than real time</span></label>
        <div className="row">
          {running ? <button className="secondary" onClick={cancel}>Stop</button> : <button className="primary" onClick={() => void start()} disabled={!file && !sample} data-testid="live-start">Start stream</button>}
          {running && <span role="status">Streaming… {bars.length} windows</span>}
        </div>
      </div>
      {error && <p className="notice bad" role="alert">{error}</p>}
      {(bars.length > 0 || final) && (
        <div className="two-col">
          <div className="stack">
            {current && <DecisionCard decision={current} keywords={final ? final.keywords : keywords} t={t} />}
            {final && <p className="notice good" data-testid="live-final">Stream finished: {final.scored_windows} windows scored.</p>}
          </div>
          <RiskChart bars={bars} thresholds={final?.thresholds ?? { medium: 40, high: 70 }} windowS={info.window_s} />
        </div>
      )}
    </div>
  );
}
