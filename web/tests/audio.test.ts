import { describe, expect, it } from 'vitest';

import { Resampler, encodeWav, toPcm16 } from '../src/lib/audio';

describe('audio helpers', () => {
  it('resamples 48 kHz to 16 kHz without gaps between chunks', () => {
    const sine = (n: number, rate: number, offset = 0) => Float32Array.from({ length: n }, (_, i) => Math.sin((2 * Math.PI * 200 * (i + offset)) / rate));
    const r = new Resampler(48000, 16000);
    const parts = [r.push(sine(4800, 48000)), r.push(sine(4800, 48000, 4800)), r.push(sine(1234, 48000, 9600))];
    const out = Float32Array.from(parts.flatMap((p) => [...p]));
    expect(Math.abs(out.length - (4800 + 4800 + 1234) / 3)).toBeLessThanOrEqual(1);
    const want = sine(out.length, 16000);
    const worst = Math.max(...out.map((v, i) => Math.abs(v - want[i])));
    expect(worst).toBeLessThan(0.01);                                  // one continuous 200 Hz tone across chunk borders
  });

  it('resamples 44.1 kHz and passes 16 kHz through untouched', () => {
    const r = new Resampler(44100, 16000);
    const chunk = new Float32Array(4410).fill(0.5);
    const n = r.push(chunk).length + r.push(chunk).length;
    expect(Math.abs(n - 3200)).toBeLessThanOrEqual(1);
    const same = new Float32Array([0.1, 0.2]);
    expect(new Resampler(16000).push(same)).toBe(same);
  });

  it('encodes 16-bit mono WAV', async () => {
    expect([...toPcm16(new Float32Array([0, 1, -1, 2, -2]))]).toEqual([0, 32767, -32768, 32767, -32768]);
    const blob = encodeWav(new Float32Array(16000));
    const v = new DataView(await blob.arrayBuffer());
    expect(blob.size).toBe(44 + 32000);
    expect(String.fromCharCode(v.getUint8(0), v.getUint8(1), v.getUint8(2), v.getUint8(3))).toBe('RIFF');
    expect([v.getUint16(22, true), v.getUint32(24, true), v.getUint16(34, true), v.getUint32(40, true)]).toEqual([1, 16000, 16, 32000]);
  });
});
