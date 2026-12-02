import { useEffect, useState } from 'react';

import { Icon } from '../components/Icon';
import { useT } from '../i18n';
import * as hs from '../lib/handshake';
import { useSession } from './session';

export interface Incoming {
  query: hs.Query;
  fromName: string;
}

/** "Is this you?" — shown on the phone of the person whose voice (or number) is being used. */
export function Prompt({ item, onDone }: { item: Incoming; onDone: () => void }) {
  const t = useT();
  const { identity, api } = useSession();
  const [state, setState] = useState<'ask' | 'sending' | 'yes' | 'no' | 'expired' | 'error'>('ask');
  const name = item.fromName;
  const q = item.query;

  useEffect(() => {
    setState('ask');
    const left = q.ts + hs.MAX_AGE_S * 1000 - Date.now();
    const timer = setTimeout(() => setState((s) => (s === 'ask' ? 'expired' : s)), Math.max(0, left));
    return () => clearTimeout(timer);
  }, [q.nonce, q.ts]);

  async function reply(human: 'its_me' | 'not_me') {
    setState('sending');
    try {
      await api.answer(await hs.sign(identity.keys.privateKey, hs.makeAttestation(q, 'unavailable', human)));
      setState(human === 'its_me' ? 'yes' : 'no');
      setTimeout(onDone, 2500);
    } catch {
      setState('error');
    }
  }

  const text = q.origin === 'contact_number' ? t('prompt_number', { name }) : q.origin === 'voice_note' ? t('prompt_note', { name }) : t('prompt_unknown', { name });
  return (
    <div className="overlay" role="alertdialog" aria-modal="true" aria-labelledby="prompt-title" data-testid="prompt">
      <div className="sheet">
        <div className="hero small"><Icon name="question" size={40} /></div>
        <h2 id="prompt-title">{t('prompt_title', { name })}</h2>
        {state === 'ask' || state === 'sending' ? (
          <>
            <p className="lead">{text}</p>
            <button className="primary big good" disabled={state === 'sending'} onClick={() => void reply('its_me')} data-testid="prompt-yes">{t('prompt_yes')}</button>
            <button className="primary big bad" disabled={state === 'sending'} onClick={() => void reply('not_me')} data-testid="prompt-no">{t('prompt_no')}</button>
          </>
        ) : (
          <>
            <p className="lead" data-testid="prompt-result">
              {state === 'yes' ? t('prompt_sent_yes', { name }) : state === 'no' ? t('prompt_sent_no', { name }) : state === 'expired' ? t('prompt_expired') : t('error_generic', { msg: '' })}
            </p>
            <button className="secondary" onClick={onDone}>{t('close')}</button>
          </>
        )}
      </div>
    </div>
  );
}
