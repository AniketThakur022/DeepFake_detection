import { useEffect, useRef, useState } from 'react';

import { DecisionCard } from '../components/DecisionCard';
import { Icon } from '../components/Icon';
import { type Bar, RiskChart, tierOf } from '../components/RiskChart';
import { useT } from '../i18n';
import { ApiError, type Decision, type SpeakerMatch, type Suggestion } from '../lib/api';
import { type Capture, encodeWav, startCapture } from '../lib/audio';
import type { Checked } from '../lib/handshake';
import { RiskStream } from '../lib/stream';
import { AskPanel } from './AskPanel';
import { useSession } from './session';

interface Result {
  decision: Decision;
  categories: Record<string, string[]>;
  keywordsAvailable: boolean;
  matches: SpeakerMatch[];
  suggestion: Suggestion | null;
  bars: Bar[];
  thresholds: { medium: number; high: number };
  audioRisk: number | null;
  unknownNumber: boolean;
}

const MIN_SECONDS = 3;

export function Check({ goPeople }: { goPeople: () => void }) {
  const t = useT();
  const { api, identity, contacts } = useSession();
  const [source, setSource] = useState('unknown');
  const [phase, setPhase] = useState<'idle' | 'listening' | 'checking' | 'result'>('idle');
  const [seconds, setSeconds] = useState(0);
  const [level, setLevel] = useState(0);
  const [liveRisk, setLiveRisk] = useState<number | null>(null);
  const [liveBars, setLiveBars] = useState<Bar[]>([]);
  const [result, setResult] = useState<Result | null>(null);
  const [error, setError] = useState('');
  const capture = useRef<Capture | null>(null);
  const stream = useRef<RiskStream | null>(null);
  const fileInput = useRef<HTMLInputElement>(null);
  const paired = contacts.filter((c) => c.paired);

  useEffect(() => () => {
    void capture.current?.stop();
    stream.current?.close();
  }, []);

  useEffect(() => {
    if (phase !== 'listening') return;
    const timer = setInterval(() => setSeconds(capture.current?.seconds() ?? 0), 250);
    return () => clearInterval(timer);
  }, [phase]);

  // A recording shared to the app from another app (voice note) arrives through the service worker.
  useEffect(() => {
    if (!location.hash.includes('shared=1')) return;
    history.replaceState(null, '', '#/');
    void caches.open('vk-shared').then(async (cache) => {
      const res = await cache.match('/shared-audio');
      if (!res) return;
      await cache.delete('/shared-audio');
      await checkFile(await res.blob());
    });
  }, []);                                                        // eslint-disable-line react-hooks/exhaustive-deps

  function fail(e: unknown) {
    setError(e instanceof ApiError || e instanceof Error ? e.message : String(e));
    setPhase('idle');
  }

  async function checkFile(blob: Blob) {
    setError('');
    setPhase('checking');
    try {
      const r = await api.analyze({ file: blob, number: source });
      setResult({
        decision: r.decision, categories: r.keywords.categories, keywordsAvailable: r.keywords.available, matches: r.speaker_matches,
        suggestion: r.handshake_suggestion, bars: r.windows, thresholds: r.thresholds, audioRisk: r.summary.audio_risk, unknownNumber: source === 'unknown',
      });
      setPhase('result');
    } catch (e) {
      fail(e);
    }
  }

  async function listen() {
    setError('');
    setLiveRisk(null);
    setLiveBars([]);
    setSeconds(0);
    try {
      const bars: Bar[] = [];
      let final = false;
      const s = new RiskStream({ token: identity.token }, { number: source, use_asr: true }, {
        onWindow: (w) => {
          bars.push({ start_s: w.start_s, scored: w.scored, risk: w.risk ?? null, smoothed_risk: w.smoothed_risk ?? null });
          setLiveBars([...bars]);
          if (w.smoothed_risk !== undefined) setLiveRisk(w.smoothed_risk);
        },
        onFinal: (f) => {
          final = true;
          const scored = bars.filter((b) => b.scored && b.risk !== null);
          setResult({
            decision: f.decision, categories: f.keywords, keywordsAvailable: true, matches: f.speaker_matches, suggestion: f.handshake_suggestion,
            bars, thresholds: f.thresholds, audioRisk: scored.length ? f.decision.audio_risk : null, unknownNumber: source === 'unknown',
          });
          setPhase('result');
        },
        onError: () => {
          // The live link failed: fall back to uploading what was recorded.
          if (final) return;
          stream.current = null;
          if (pending.current) void checkFile(pending.current);
        },
      });
      stream.current = s;
      capture.current = await startCapture((block) => stream.current?.send(block), setLevel);
      setPhase('listening');
    } catch (e) {
      stream.current?.close();
      stream.current = null;
      fail(e);
    }
  }

  const pending = useRef<Blob | null>(null);

  async function stop() {
    const cap = capture.current;
    capture.current = null;
    if (!cap) return;
    if (cap.seconds() < MIN_SECONDS) {
      setError(t('too_short'));
      return void (capture.current = cap);
    }
    setPhase('checking');
    const audio = await cap.stop();
    pending.current = encodeWav(audio);
    if (stream.current) stream.current.stop();                    // the final decision arrives over the live link
    else void checkFile(pending.current);
  }

  function reset() {
    stream.current?.close();
    stream.current = null;
    pending.current = null;
    setResult(null);
    setPhase('idle');
  }

  async function onVerdict(checked: Checked) {
    if (!result) return;
    const verdict = checked.verdict;
    try {
      const d = await api.decide({
        audio_risk: result.audioRisk, keywords: result.categories, unknown_number: result.unknownNumber,
        voice_match: result.matches.find((m) => m.match)?.contact ?? null, handshake_verdict: verdict,
      });
      setResult({ ...result, decision: d });
    } catch {
      /* keep the previous decision; the verdict itself is shown by the panel */
    }
  }

  if (phase === 'result' && result) {
    const top = result.matches.find((m) => m.match);
    return (
      <div className="stack">
        <DecisionCard decision={result.decision} keywords={result.keywordsAvailable ? result.categories : { available: false, categories: {}, reason: 'off' }} t={t}>
          {result.audioRisk === null && <p className="notice">{t('no_speech')}</p>}
          {top && <p className="match" data-testid="match-line"><Icon name="people" /> {t('match_line', { name: top.contact })}</p>}
        </DecisionCard>
        {result.suggestion && <AskPanel suggestion={result.suggestion} onVerdict={(c) => void onVerdict(c)} />}
        {!result.suggestion && paired.length === 0 && <p className="notice">{t('pair_first')} <button className="linkish" onClick={goPeople}>{t('tab_people')}</button></p>}
        {result.bars.length > 0 && <RiskChart bars={result.bars} thresholds={result.thresholds} />}
        <p className="muted small">{t('privacy_note')}</p>
        <button className="secondary big" onClick={reset} data-testid="check-again">{t('check_again')}</button>
      </div>
    );
  }

  return (
    <div className="stack">
      <h1>{t('check_title')}</h1>
      <p className="muted">{t('check_hint')}</p>
      <label>{t('from_label')}
        <select value={source} onChange={(e) => setSource(e.target.value)} disabled={phase !== 'idle'} data-testid="source">
          <option value="unknown">{t('from_unknown')}</option>
          {contacts.map((c) => <option key={c.id} value={`contact:${c.name}`}>{t('from_contact', { name: c.name })}</option>)}
          <option value="known">{t('from_known')}</option>
        </select>
      </label>
      {error && <p className="notice bad" role="alert">{error}</p>}
      {phase === 'idle' && (
        <>
          <button className="primary huge" onClick={() => void listen()} data-testid="listen"><Icon name="mic" size={28} /> {t('listen')}</button>
          <button className="secondary big" onClick={() => fileInput.current?.click()} data-testid="choose-file"><Icon name="file" /> {t('choose_file')}</button>
          <input ref={fileInput} type="file" accept="audio/*,.wav,.mp3,.m4a,.ogg,.opus,.aac,.amr,.flac,.webm" hidden data-testid="file-input"
            onChange={(e) => {
              const f = e.target.files?.[0];
              e.target.value = '';
              if (f) void checkFile(f);
            }} />
        </>
      )}
      {phase === 'listening' && (
        <div className="listening" aria-live="polite">
          <div className="level" role="presentation"><i style={{ transform: `scaleX(${Math.max(0.03, level)})` }} /></div>
          <p className="lead">{t('listening', { s: Math.floor(seconds) })}</p>
          {liveRisk !== null && (
            <p className={`live tier-${tierOf(liveRisk, { medium: 40, high: 70 })}`} data-testid="live-risk">
              {t('live_risk')}: <strong>{Math.round(liveRisk)}</strong>
            </p>
          )}
          {liveBars.length > 0 && <RiskChart bars={liveBars} thresholds={{ medium: 40, high: 70 }} />}
          <button className="primary huge bad" onClick={() => void stop()} data-testid="stop"><Icon name="stop" size={28} /> {t('stop')}</button>
        </div>
      )}
      {phase === 'checking' && <p className="center lead" role="status" data-testid="checking">{t('analysing')}</p>}
    </div>
  );
}
