import { useContext, useEffect, useState } from 'react';

import { Icon } from '../components/Icon';
import { I18n, type Key, LANGS, type T, useT } from '../i18n';
import type { EventRow } from '../lib/api';
import { useSession } from './session';

const KIND: Record<string, Key> = {
  analysis: 'hist_analysis', stream: 'hist_stream', handshake_asked: 'hist_asked', handshake_result: 'hist_result',
  handshake_answered: 'hist_answered', contact_enrolled: 'hist_enrolled',
};
const TIER: Record<string, Key> = { low: 'risk_low', medium: 'risk_medium', high: 'risk_high' };
const ANSWER: Record<string, Key> = {
  confirmed: 'ans_confirmed', denied: 'ans_denied', inconclusive: 'ans_unverified', not_this_device: 'ans_unverified', invalid: 'ans_invalid',
  its_me: 'ans_its_me', not_me: 'ans_not_me',
};

/** One history line in the user's language; events with nothing to tell the user are skipped. */
function describe(e: EventRow, t: T): string | null {
  if (!KIND[e.kind]) return null;
  const parts = [t(KIND[e.kind])];
  if (typeof e.tier === 'string' && TIER[e.tier]) parts.push(`${t(TIER[e.tier])} (${Math.round(Number(e.risk))})`);
  const answer = typeof e.handshake === 'string' ? e.handshake : typeof e.answer === 'string' ? e.answer : null;
  if (answer && ANSWER[answer]) parts.push(t(ANSWER[answer]));
  return parts.join(' · ');
}

export function Settings() {
  const t = useT();
  const { lang, setLang } = useContext(I18n);
  const s = useSession();
  const [events, setEvents] = useState<EventRow[]>([]);
  const [perm, setPerm] = useState<string>('Notification' in window ? Notification.permission : 'unsupported');
  const [busy, setBusy] = useState(false);

  const load = () => void s.api.events(30).then(setEvents).catch(() => {});
  useEffect(load, []);                                           // eslint-disable-line react-hooks/exhaustive-deps

  async function removeEverything() {
    if (!confirm(t('delete_confirm'))) return;
    setBusy(true);
    try {
      await s.api.deleteMe();
    } finally {
      s.signOut();                                                // clears this device and reloads
    }
  }

  return (
    <div className="stack">
      <h1>{t('settings_title')}</h1>

      <section className="panel">
        <h2>{t('language')}</h2>
        <p className="segmented">
          {LANGS.map((l) => (
            <button key={l.id} className={lang === l.id ? 'on' : ''} onClick={() => setLang(l.id)} lang={l.id} data-testid={`lang-${l.id}`}>{l.label}</button>
          ))}
        </p>
      </section>

      <section className="panel">
        <h2>{t('this_phone')}</h2>
        <p><strong>{s.identity.owner_name}</strong></p>
        <p className="muted small mono">{s.identity.device_id}</p>
      </section>

      <section className="panel">
        <h2>{t('alerts')}</h2>
        <p className="muted">{t('alerts_hint')}</p>
        {perm === 'default' && <button className="secondary" onClick={() => void Notification.requestPermission().then(setPerm)}>{t('alerts_allow')}</button>}
        {perm === 'granted' && <p className="notice good">{t('alerts_on')}</p>}
        {perm === 'denied' && <p className="notice warn">{t('alerts_blocked')}</p>}
      </section>

      <section className="panel">
        <h2>{t('history')}</h2>
        {events.length === 0 ? <p className="muted">{t('history_empty')}</p> : (
          <>
            <ul className="history">
              {events.map((e) => {
                const line = describe(e, t);
                return line && (
                  <li key={e.id}>
                    <span className="muted small">{new Date(e.time).toLocaleString(lang === 'hi' ? 'hi-IN' : 'en-IN', { dateStyle: 'medium', timeStyle: 'short' })}</span>
                    <span>{line}</span>
                  </li>
                );
              })}
            </ul>
            <button className="secondary" onClick={() => void s.api.eraseEvents().then(load)}>{t('history_clear')}</button>
          </>
        )}
      </section>

      <section className="panel">
        <h2>{t('delete_title')}</h2>
        <p className="muted">{t('delete_body')}</p>
        <button className="danger" disabled={busy} onClick={() => void removeEverything()} data-testid="delete-everything"><Icon name="trash" /> {t('delete_btn')}</button>
      </section>

      <p className="muted small">{t('about')}</p>
      <p className="muted small"><a href="#/console">{t('console_link')}</a></p>
    </div>
  );
}
