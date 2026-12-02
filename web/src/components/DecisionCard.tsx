import type { ReactNode } from 'react';

import type { Decision, Keywords, Tier } from '../lib/api';
import type { Key, T } from '../i18n';
import { Icon } from './Icon';

const TIER_ICON: Record<Tier, string> = { low: 'check', medium: 'alert', high: 'stop' };
const TIER_KEY: Record<Tier, Key> = { low: 'risk_low', medium: 'risk_medium', high: 'risk_high' };
const KW_KEY: Record<string, Key> = { money: 'kw_money', otp: 'kw_otp', urgency: 'kw_urgency', secrecy: 'kw_secrecy', authority: 'kw_authority' };

/** The verdict: tier in words with an icon, the score, the reasons and the recommended action. */
export function DecisionCard({ decision, keywords, t, children }: { decision: Decision; keywords?: Keywords | Record<string, string[]>; t: T; children?: ReactNode }) {
  const cats = keywords ? ('categories' in keywords ? (keywords as Keywords).categories : (keywords as Record<string, string[]>)) : {};
  const unavailable = keywords && 'available' in keywords && (keywords as Keywords).available === false && ((keywords as Keywords).error || (keywords as Keywords).reason);
  return (
    <section className={`decision tier-${decision.tier}`} aria-live="polite" data-tier={decision.tier}>
      <header>
        <span className="badge-icon"><Icon name={TIER_ICON[decision.tier]} size={28} /></span>
        <div>
          <h2>{t(TIER_KEY[decision.tier])}</h2>
          <p className="score">{t('risk_score', { n: Math.round(decision.risk) })}</p>
        </div>
      </header>
      <div className="meter" role="presentation"><i style={{ width: `${Math.max(2, Math.min(100, decision.risk))}%` }} /></div>
      {children}
      <h3>{t('what_to_do')}</h3>
      <p className="action">{decision.action}</p>
      {Object.keys(cats).length > 0 && (
        <>
          <h3>{t('kw_title')}</h3>
          <p className="chips">{Object.keys(cats).map((c) => <span className="chip" key={c}>{KW_KEY[c] ? t(KW_KEY[c]) : c}</span>)}</p>
        </>
      )}
      {unavailable && <p className="muted">{t('kw_unavailable')}</p>}
      {decision.reasons.length > 0 && (
        <details>
          <summary>{t('why')}</summary>
          <ul>{decision.reasons.map((r, i) => <li key={i}>{r}</li>)}</ul>
        </details>
      )}
    </section>
  );
}
