import { useEffect, useState } from 'react';

import { ApiError, type Contact, type DemoHandshake, type Sample } from '../lib/api';
import { HandshakeTrace } from './Analyse';
import type { ConsoleCtx } from './ConsoleApp';

const STATES = ['idle', 'in_call_with_you', 'in_call_other', 'unavailable', 'offline'];
const HUMANS = [['none', 'does not answer the prompt'], ['its_me', 'taps: it is me'], ['not_me', 'taps: this is NOT me']];
const TAMPER = [['', 'none (honest relay)'], ['forge', 'forge: reply signed with the attacker’s key'], ['flip', 'flip: edit the reply after signing'], ['replay', 'replay: reuse an old “it is me”']];

export function Contacts({ api, info }: ConsoleCtx) {
  const [contacts, setContacts] = useState<Contact[]>([]);
  const [samples, setSamples] = useState<Sample[]>([]);
  const [name, setName] = useState('');
  const [sample, setSample] = useState('');
  const [file, setFile] = useState<File | null>(null);
  const [consent, setConsent] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');
  const [origin, setOrigin] = useState('unknown_number');
  const [tamper, setTamper] = useState('');
  const [result, setResult] = useState<DemoHandshake | null>(null);

  const load = () => api.contacts().then(setContacts).catch((e: ApiError) => setError(e.message));
  useEffect(() => {
    void load();
    void api.samples().then((s) => {
      const enrol = s.filter((x) => x.enrol);
      setSamples(enrol);
      setSample(enrol[0]?.file ?? '');
    });
  }, [api]);                                                     // eslint-disable-line react-hooks/exhaustive-deps

  async function enrol(e: React.FormEvent) {
    e.preventDefault();
    setBusy(true);
    setError('');
    try {
      await api.enrol({ name, consent, file: file ?? undefined, sample: file ? undefined : sample });
      setName('');
      setConsent(false);
      await load();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : String(err));
    } finally {
      setBusy(false);
    }
  }

  async function setPhone(c: Contact, upd: { state?: string; human?: string }) {
    await api.demoDevice(c.id, upd).catch((e: ApiError) => setError(e.message));
    await load();
  }

  async function verify(c: Contact) {
    setError('');
    try {
      setResult(await api.demoHandshake(c.id, origin, tamper || null));
      await load();
    } catch (e) {
      setError(e instanceof ApiError ? e.message : String(e));
    }
  }

  return (
    <div className="stack">
      <h1>Contacts and caller check</h1>
      <p className="muted">Protected contacts are the people whose voice a fraudster might clone. Their voiceprints are stored encrypted; the recordings are discarded.
        {info.demo ? ' Each contact here has a simulated phone so that the caller check can be tried at a desk. Real phones pair with each other in the family app.' : ''}</p>
      {error && <p className="notice bad" role="alert">{error}</p>}

      <form className="panel grid" onSubmit={enrol}>
        <h2>Enrol a contact</h2>
        <label>Name<input value={name} onChange={(e) => setName(e.target.value)} maxLength={80} required data-testid="contact-name" /></label>
        <label>Genuine recording: bundled sample
          <select value={file ? '' : sample} onChange={(e) => { setSample(e.target.value); setFile(null); }}>
            {file && <option value="">(uploaded file)</option>}
            {samples.map((s) => <option key={s.file} value={s.file}>{s.title}</option>)}
          </select>
        </label>
        <label>Or upload a recording<input type="file" accept="audio/*" onChange={(e) => setFile(e.target.files?.[0] ?? null)} /></label>
        <label className="checkline"><input type="checkbox" checked={consent} onChange={(e) => setConsent(e.target.checked)} data-testid="contact-consent" />
          <span>This person has agreed to have a voiceprint of their voice stored.</span></label>
        <div className="row"><button className="primary" disabled={busy || !consent || !name.trim()} data-testid="contact-enrol">{busy ? 'Enrolling…' : 'Enrol'}</button></div>
      </form>

      {info.demo && contacts.length > 0 && (
        <div className="panel grid">
          <h2>Caller check settings</h2>
          <label>Situation
            <select value={origin} onChange={(e) => setOrigin(e.target.value)}>
              <option value="unknown_number">call from an unknown number that sounds like the contact</option>
              <option value="contact_number">call that shows the contact’s number</option>
              <option value="voice_note">voice note that sounds like the contact</option>
            </select>
          </label>
          <label>Attack on the relay
            <select value={tamper} onChange={(e) => setTamper(e.target.value)} data-testid="tamper">
              {TAMPER.map(([v, l]) => <option key={v} value={v}>{l}</option>)}
            </select>
          </label>
        </div>
      )}

      <table className="data wide">
        <thead><tr><th>Contact</th><th>Voiceprint</th>{info.demo && <><th>Simulated phone is</th><th>Its owner</th><th /></>}<th /></tr></thead>
        <tbody>
          {contacts.map((c) => (
            <tr key={c.id} data-testid={`contact-${c.name}`}>
              <td><strong>{c.name}</strong></td>
              <td>{c.has_voiceprint ? 'stored (encrypted)' : 'none'}</td>
              {info.demo && (
                <>
                  <td><select value={c.demo_device?.state ?? 'idle'} onChange={(e) => void setPhone(c, { state: e.target.value })} aria-label={`${c.name}: phone state`} data-testid="phone-state">
                    {STATES.map((s) => <option key={s} value={s}>{s.replace(/_/g, ' ')}</option>)}</select></td>
                  <td><select value={c.demo_device?.human ?? 'none'} onChange={(e) => void setPhone(c, { human: e.target.value })} aria-label={`${c.name}: owner's answer`} data-testid="phone-human">
                    {HUMANS.map(([v, l]) => <option key={v} value={v}>{l}</option>)}</select></td>
                  <td><button className="primary" onClick={() => void verify(c)} data-testid="verify">Check caller</button></td>
                </>
              )}
              <td><button className="danger" onClick={() => void api.deleteContact(c.id).then(load)}>Delete</button></td>
            </tr>
          ))}
          {contacts.length === 0 && <tr><td colSpan={6} className="muted">No contacts yet.</td></tr>}
        </tbody>
      </table>
      {result && <HandshakeTrace h={result} />}
    </div>
  );
}
