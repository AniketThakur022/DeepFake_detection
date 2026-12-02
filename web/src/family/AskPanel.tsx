import { useState } from 'react';

import { Icon } from '../components/Icon';
import { useT } from '../i18n';
import { ApiError } from '../lib/api';
import type { Checked, Origin } from '../lib/handshake';
import { ASK_WAIT_S, type AskProgress, useSession } from './session';

/** "Ask their phone": runs one Pehchaan Handshake with a paired contact and shows the verified answer. */
export function AskPanel({ suggestion, onVerdict }: {
  suggestion: { contact: string; peer_device_id: string; origin: Origin };
  onVerdict?: (c: Checked) => void;
}) {
  const t = useT();
  const { ask, keyChanged } = useSession();
  const [progress, setProgress] = useState<AskProgress | null>(null);
  const [answer, setAnswer] = useState<Checked | null>(null);
  const [error, setError] = useState('');
  const name = suggestion.contact;

  async function run() {
    setError('');
    setAnswer(null);
    try {
      const settle = (checked: Checked) => {
        setAnswer(checked);
        onVerdict?.(checked);
      };
      settle(await ask(suggestion.peer_device_id, suggestion.origin, setProgress, settle));
    } catch (e) {
      setError(e instanceof ApiError || e instanceof Error ? e.message : String(e));
    } finally {
      setProgress(null);
    }
  }

  if (keyChanged.has(suggestion.peer_device_id)) return <p className="notice bad" role="alert">{t('key_changed', { name })}</p>;

  const verdictText = !answer ? '' : answer.verdict === 'confirmed' ? t('v_confirmed', { name }) : answer.verdict === 'denied' ? t('v_denied', { name })
    : answer.verdict === 'invalid' ? t('v_invalid') : t('v_unverified', { name });
  const tone = !answer ? '' : answer.verdict === 'confirmed' ? 'good' : answer.verdict === 'denied' ? 'bad' : 'warn';
  return (
    <section className="ask" data-testid="ask-panel">
      {answer && (
        <p className={`notice ${tone}`} role="alert" data-testid="ask-verdict" data-verdict={answer.verdict}>
          <Icon name={answer.verdict === 'confirmed' ? 'check' : answer.verdict === 'denied' ? 'stop' : 'alert'} /> {verdictText}
        </p>
      )}
      {error && <p className="notice bad" role="alert">{error}</p>}
      {progress ? (
        <p className="notice" role="status" data-testid="ask-progress">
          <Icon name="phone" />{' '}
          {progress.stage === 'sending' ? t('ask_sending', { name })
            : t(progress.stage === 'delivered' ? 'ask_delivered' : 'ask_waiting', { name, s: Math.max(0, ASK_WAIT_S - progress.seconds) })}
        </p>
      ) : (
        <button className={`${answer ? 'secondary' : 'primary'} big`} onClick={() => void run()} data-testid="ask-button">
          <Icon name="phone" /> {answer ? t('ask_again', { name }) : t('ask_btn', { name })}
        </button>
      )}
    </section>
  );
}
