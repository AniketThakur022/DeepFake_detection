import { useEffect, useRef, useState } from 'react';

import { Icon } from '../components/Icon';
import { useT } from '../i18n';
import { ApiError, type Contact } from '../lib/api';
import { type Capture, encodeWav, startCapture } from '../lib/audio';
import { type Origin, safetyNumber } from '../lib/handshake';
import { AskPanel } from './AskPanel';
import { useSession } from './session';

type View = { name: 'list' } | { name: 'add' } | { name: 'detail'; contactId: string } | { name: 'safety'; deviceId: string };

export function People({ openPeer, clearOpen }: { openPeer: string | null; clearOpen: () => void }) {
  const t = useT();
  const s = useSession();
  const [view, setView] = useState<View>({ name: 'list' });

  useEffect(() => {
    void s.refresh();
  }, []);                                                        // eslint-disable-line react-hooks/exhaustive-deps

  useEffect(() => {
    if (openPeer) {
      setView({ name: 'safety', deviceId: openPeer });           // the other phone just accepted our code
      clearOpen();
    }
  }, [openPeer, clearOpen]);

  if (view.name === 'add') return <AddPerson back={() => setView({ name: 'list' })} paired={(deviceId) => setView({ name: 'safety', deviceId })} />;
  if (view.name === 'safety') return <Safety deviceId={view.deviceId} done={() => setView({ name: 'list' })} />;
  if (view.name === 'detail') {
    const c = s.contacts.find((x) => x.id === view.contactId);
    if (c) return <Detail contact={c} back={() => setView({ name: 'list' })} compare={(deviceId) => setView({ name: 'safety', deviceId })} />;
  }

  return (
    <div className="stack">
      <h1>{t('people_title')}</h1>
      {s.contacts.length === 0 && <p className="muted">{t('people_empty')}</p>}
      <ul className="cards">
        {s.contacts.map((c) => {
          const peer = c.peer_device_id ? s.identity.peers[c.peer_device_id] : undefined;
          return (
            <li key={c.id}>
              <button className="card" onClick={() => setView({ name: 'detail', contactId: c.id })} data-testid={`person-${c.name}`}>
                <span className="avatar" aria-hidden="true">{c.name.slice(0, 1).toUpperCase()}</span>
                <span className="grow">
                  <strong>{c.name}</strong>
                  <span className="badges">
                    {c.paired && <span className="badge good">{t('badge_paired')}</span>}
                    {c.paired && peer && !peer.verified && <span className="badge warn">{t('badge_unverified')}</span>}
                    <span className={`badge ${c.has_voiceprint ? 'good' : ''}`}>{t(c.has_voiceprint ? 'badge_voice' : 'badge_novoice')}</span>
                  </span>
                </span>
              </button>
            </li>
          );
        })}
      </ul>
      <button className="primary big" onClick={() => setView({ name: 'add' })} data-testid="add-person"><Icon name="plus" /> {t('add_person')}</button>
    </div>
  );
}

function Back({ onClick }: { onClick: () => void }) {
  const t = useT();
  return <button className="linkish back" onClick={onClick}><Icon name="back" /> {t('close')}</button>;
}

// ------------------------------------------------------------------------------------ pairing
function AddPerson({ back, paired }: { back: () => void; paired: (deviceId: string) => void }) {
  const t = useT();
  const s = useSession();
  const [mode, setMode] = useState<'choose' | 'show' | 'enter'>('choose');
  const [code, setCode] = useState('');
  const [ttl, setTtl] = useState(0);
  const [typed, setTyped] = useState('');
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');
  const known = useRef(new Set(Object.keys(s.identity.peers)));

  async function show() {
    setError('');
    try {
      const r = await s.api.invite();
      setCode(r.code);
      setTtl(r.expires_in_s);
      setMode('show');
    } catch (e) {
      setError(e instanceof ApiError ? e.message : String(e));
    }
  }

  // While the code is shown, watch for the other phone (the live link also announces it).
  useEffect(() => {
    if (mode !== 'show') return;
    const timer = setInterval(() => {
      void s.api.pairings().then(async (peers) => {
        const fresh = peers.find((p) => !known.current.has(p.device_id));
        if (fresh) {
          await s.refresh();
          paired(fresh.device_id);
        }
      }).catch(() => {});
    }, 3000);
    return () => clearInterval(timer);
  }, [mode]);                                                    // eslint-disable-line react-hooks/exhaustive-deps

  async function accept(e: React.FormEvent) {
    e.preventDefault();
    setBusy(true);
    setError('');
    try {
      const { peer } = await s.api.accept(typed.replace(/\D/g, ''));
      await s.pin(peer);                                          // pin the key this phone will trust from now on
      await s.refresh();
      paired(peer.device_id);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : String(err));
      setBusy(false);
    }
  }

  return (
    <div className="stack">
      <Back onClick={back} />
      <h1>{t('add_person')}</h1>
      {error && <p className="notice bad" role="alert">{error}</p>}
      {mode === 'choose' && (
        <>
          <button className="primary big" onClick={() => void show()} data-testid="show-code">{t('show_code')}</button>
          <button className="secondary big" onClick={() => setMode('enter')} data-testid="enter-code">{t('enter_code')}</button>
        </>
      )}
      {mode === 'show' && (
        <section className="panel center">
          <h2>{t('code_title')}</h2>
          <p className="code" data-testid="pair-code" aria-label={code.split('').join(' ')}>{code.slice(0, 4)} {code.slice(4)}</p>
          <p className="muted">{t('code_hint', { m: Math.round(ttl / 60) })}</p>
          <p role="status">{t('code_waiting')}</p>
        </section>
      )}
      {mode === 'enter' && (
        <form onSubmit={accept} className="panel">
          <label>{t('code_input')}
            <input className="code-input" value={typed} onChange={(e) => setTyped(e.target.value)} inputMode="numeric" autoComplete="one-time-code"
              pattern="[0-9 ]{8,9}" maxLength={9} required autoFocus data-testid="code-input" />
          </label>
          <button className="primary big" disabled={busy || typed.replace(/\D/g, '').length !== 8} data-testid="pair-submit">{t('pair_btn')}</button>
        </form>
      )}
    </div>
  );
}

function Safety({ deviceId, done }: { deviceId: string; done: () => void }) {
  const t = useT();
  const s = useSession();
  const peer = s.identity.peers[deviceId];
  const [number, setNumber] = useState('');

  useEffect(() => {
    if (peer) void safetyNumber(s.identity.public_key, peer.public_key).then(setNumber);   // computed here, not taken from the server
  }, [peer?.public_key]);                                        // eslint-disable-line react-hooks/exhaustive-deps

  if (!peer) return <div className="stack"><Back onClick={done} /><p className="muted">{t('loading')}</p></div>;
  const name = peer.owner_name;
  return (
    <div className="stack">
      <section className="panel center">
        <p className="notice good"><Icon name="check" /> {t('paired_with', { name })}</p>
        <h2>{t('safety_title')}</h2>
        <p className="code" data-testid="safety-number">{number}</p>
        <p className="muted">{t('safety_hint', { name })}</p>
        <button className="primary big" data-testid="safety-match" onClick={() => void s.setVerified(deviceId).then(done)}>{t('safety_match')}</button>
        <button className="secondary" onClick={done}>{t('safety_later')}</button>
      </section>
    </div>
  );
}

// ------------------------------------------------------------------------------------ one person
function Detail({ contact, back, compare }: { contact: Contact; back: () => void; compare: (deviceId: string) => void }) {
  const t = useT();
  const s = useSession();
  const name = contact.name;
  const peer = contact.peer_device_id ? s.identity.peers[contact.peer_device_id] : undefined;
  const [consent, setConsent] = useState(false);
  const [recording, setRecording] = useState(false);
  const [seconds, setSeconds] = useState(0);
  const [busy, setBusy] = useState(false);
  const [note, setNote] = useState('');
  const [error, setError] = useState('');
  const [origin, setOrigin] = useState<Origin>('unknown_number');
  const capture = useRef<Capture | null>(null);
  const fileInput = useRef<HTMLInputElement>(null);

  useEffect(() => () => void capture.current?.stop(), []);
  useEffect(() => {
    if (!recording) return;
    const timer = setInterval(() => setSeconds(capture.current?.seconds() ?? 0), 250);
    return () => clearInterval(timer);
  }, [recording]);

  async function save(blob: Blob) {
    setBusy(true);
    setError('');
    setNote('');
    try {
      const r = await s.api.enrol({ name, consent, file: blob, contact_id: contact.id });
      setNote(t('voice_saved', { s: Math.round(r.enrolled_from_s) }));
      await s.refresh();
    } catch (e) {
      setError(e instanceof ApiError ? e.message : String(e));
    } finally {
      setBusy(false);
    }
  }

  async function toggleRecord() {
    if (!recording) {
      try {
        capture.current = await startCapture();
        setSeconds(0);
        setRecording(true);
      } catch (e) {
        setError(e instanceof Error ? e.message : String(e));
      }
      return;
    }
    const cap = capture.current;
    capture.current = null;
    setRecording(false);
    if (cap) await save(encodeWav(await cap.stop()));
  }

  async function remove() {
    if (!confirm(t('remove_confirm', { name }))) return;
    try {
      if (contact.peer_device_id) {
        await s.api.unpair(contact.peer_device_id).catch(() => {});
        await s.forget(contact.peer_device_id);
      }
      await s.api.deleteContact(contact.id);
      await s.refresh();
      back();
    } catch (e) {
      setError(e instanceof ApiError ? e.message : String(e));
    }
  }

  return (
    <div className="stack">
      <Back onClick={back} />
      <h1>{name}</h1>
      <p className="badges">
        {contact.paired && <span className="badge good">{t('badge_paired')}</span>}
        {peer && !peer.verified && <button className="badge warn" onClick={() => compare(peer.device_id)} data-testid="compare">{t('badge_unverified')} · {t('compare_number')}</button>}
        <span className={`badge ${contact.has_voiceprint ? 'good' : ''}`}>{t(contact.has_voiceprint ? 'badge_voice' : 'badge_novoice')}</span>
      </p>
      {error && <p className="notice bad" role="alert">{error}</p>}

      {contact.peer_device_id && (
        <section className="panel">
          <h2>{t('ask_now')}</h2>
          <label>{t('situation')}
            <select value={origin} onChange={(e) => setOrigin(e.target.value as Origin)} data-testid="situation">
              <option value="unknown_number">{t('sit_unknown', { name })}</option>
              <option value="contact_number">{t('sit_number', { name })}</option>
              <option value="voice_note">{t('sit_note', { name })}</option>
            </select>
          </label>
          <AskPanel key={origin} suggestion={{ contact: name, peer_device_id: contact.peer_device_id, origin }} />
        </section>
      )}

      <section className="panel">
        <h2>{t('add_voice', { name })}</h2>
        <p className="muted">{t('add_voice_hint', { name })}</p>
        <label className="checkline">
          <input type="checkbox" checked={consent} onChange={(e) => setConsent(e.target.checked)} data-testid="consent" />
          <span>{t('consent', { name })}</span>
        </label>
        {note && <p className="notice good" role="status" data-testid="voice-saved">{note}</p>}
        <button className={`primary big ${recording ? 'bad' : ''}`} disabled={!consent || busy} onClick={() => void toggleRecord()} data-testid="record-sample">
          <Icon name="mic" /> {recording ? `${t('stop_sample')} (${Math.floor(seconds)} s)` : t('record_sample', { name })}
        </button>
        <button className="secondary big" disabled={!consent || busy || recording} onClick={() => fileInput.current?.click()}><Icon name="file" /> {t('choose_file')}</button>
        <input ref={fileInput} type="file" accept="audio/*,.wav,.mp3,.m4a,.ogg,.opus,.aac,.amr,.flac,.webm" hidden data-testid="sample-input"
          onChange={(e) => {
            const f = e.target.files?.[0];
            e.target.value = '';
            if (f) void save(f);
          }} />
        {busy && <p role="status">{t('analysing')}</p>}
      </section>

      <button className="danger" onClick={() => void remove()} data-testid="remove-person"><Icon name="trash" /> {t('remove_person')}</button>
    </div>
  );
}
