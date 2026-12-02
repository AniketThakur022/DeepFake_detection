/**
 * Risk per 2-second analysis window, as columns against the two tier thresholds.
 *
 * The tier is read from position (column height against the threshold lines); the fill repeats it
 * with the status colours, and the legend, tooltips and the table view carry it in words.
 */
import { useState } from 'react';

import type { Tier } from '../lib/api';

export interface Bar {
  start_s: number;
  scored: boolean;
  risk: number | null;
  smoothed_risk?: number | null;
}

const TIER_LABEL: Record<Tier, string> = { low: 'low', medium: 'medium', high: 'high' };

export function tierOf(risk: number, t: { medium: number; high: number }): Tier {
  return risk >= t.high ? 'high' : risk >= t.medium ? 'medium' : 'low';
}

export function RiskChart({ bars, thresholds, windowS = 2 }: { bars: Bar[]; thresholds: { medium: number; high: number }; windowS?: number }) {
  const [hover, setHover] = useState<number | null>(null);
  if (!bars.length) return null;
  const W = 640, H = 200, L = 34, R = 76, T = 12, B = 26;
  const plotW = W - L - R, plotH = H - T - B;
  const slot = plotW / Math.max(bars.length, 8);
  const bw = Math.min(24, Math.max(3, slot - 2));          // column no thicker than 24px, 2px of surface between columns
  const y = (v: number) => T + plotH * (1 - v / 100);
  const x = (i: number) => L + slot * i + (slot - bw) / 2;
  const every = Math.max(1, Math.ceil(bars.length / 8));
  const h = hover !== null ? bars[hover] : null;
  return (
    <figure className="chart">
      <figcaption>
        Risk per {windowS}-second window
        <span className="legend">
          {(['low', 'medium', 'high'] as Tier[]).map((t) => (
            <span key={t}><i className={`swatch tier-${t}`} />{TIER_LABEL[t]}</span>
          ))}
        </span>
      </figcaption>
      <div className="chart-box">
        <svg viewBox={`0 0 ${W} ${H}`} role="img" aria-label={`Risk for ${bars.length} windows; thresholds ${thresholds.medium} and ${thresholds.high}`}>
          {[0, 50, 100].map((v) => (
            <g key={v}>
              <line className="grid" x1={L} x2={L + plotW} y1={y(v)} y2={y(v)} />
              <text className="tick" x={L - 6} y={y(v) + 4} textAnchor="end">{v}</text>
            </g>
          ))}
          {(['medium', 'high'] as const).map((k) => (
            <g key={k}>
              <line className="threshold" x1={L} x2={L + plotW} y1={y(thresholds[k])} y2={y(thresholds[k])} />
              <text className="tick" x={L + plotW + 6} y={y(thresholds[k]) + 4}>{k} {Math.round(thresholds[k])}</text>
            </g>
          ))}
          {bars.map((b, i) => {
            const risk = b.scored && b.risk !== null ? b.risk : null;
            const top = risk === null ? y(0) - 2 : Math.min(y(risk), y(0) - 2);
            const height = y(0) - top;
            const r = Math.min(4, bw / 2, height);
            const d = `M${x(i)},${y(0)} V${top + r} Q${x(i)},${top} ${x(i) + r},${top} H${x(i) + bw - r} Q${x(i) + bw},${top} ${x(i) + bw},${top + r} V${y(0)} Z`;
            const label = risk === null ? `${b.start_s.toFixed(0)}–${(b.start_s + windowS).toFixed(0)} s: no speech, not scored`
              : `${b.start_s.toFixed(0)}–${(b.start_s + windowS).toFixed(0)} s: risk ${risk.toFixed(0)}, ${tierOf(risk, thresholds)}`;
            return (
              <g key={i} tabIndex={0} role="listitem" aria-label={label} onPointerEnter={() => setHover(i)} onPointerLeave={() => setHover(null)}
                onFocus={() => setHover(i)} onBlur={() => setHover(null)}>
                <rect className="hit" x={L + slot * i} y={T} width={slot} height={plotH} />
                <path d={d} className={`bar ${risk === null ? 'unscored' : `tier-${tierOf(risk, thresholds)}`} ${hover === i ? 'on' : ''}`} />
                {i % every === 0 && <text className="tick" x={x(i) + bw / 2} y={H - 8} textAnchor="middle">{b.start_s.toFixed(0)} s</text>}
              </g>
            );
          })}
          <line className="axis" x1={L} x2={L + plotW} y1={y(0)} y2={y(0)} />
        </svg>
        {h && hover !== null && (
          <div className="tip" style={{ left: `${((x(hover) + bw / 2) / W) * 100}%` }}>
            <strong>{h.scored && h.risk !== null ? h.risk.toFixed(0) : '–'}</strong>
            <span>{h.scored && h.risk !== null ? `${tierOf(h.risk, thresholds)} risk` : 'no speech'}</span>
            <span>{h.start_s.toFixed(0)}–{(h.start_s + windowS).toFixed(0)} s</span>
          </div>
        )}
      </div>
      <details>
        <summary>Show as a table</summary>
        <table className="data">
          <thead><tr><th>Window</th><th>Risk</th><th>Tier</th><th>Smoothed</th></tr></thead>
          <tbody>
            {bars.map((b, i) => (
              <tr key={i}>
                <td>{b.start_s.toFixed(0)}–{(b.start_s + windowS).toFixed(0)} s</td>
                <td>{b.scored && b.risk !== null ? b.risk.toFixed(1) : 'no speech'}</td>
                <td>{b.scored && b.risk !== null ? tierOf(b.risk, thresholds) : ''}</td>
                <td>{b.smoothed_risk != null ? b.smoothed_risk.toFixed(1) : ''}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </details>
    </figure>
  );
}
