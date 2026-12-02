/** Microphone capture as 16 kHz mono PCM, WAV encoding, and small audio helpers. */

export const SAMPLE_RATE = 16000;

export function toPcm16(x: Float32Array): Int16Array {
  const out = new Int16Array(x.length);
  for (let i = 0; i < x.length; i++) {
    const v = Math.max(-1, Math.min(1, x[i]));
    out[i] = v < 0 ? v * 0x8000 : v * 0x7fff;
  }
  return out;
}

export function encodeWav(x: Float32Array, sampleRate = SAMPLE_RATE): Blob {
  const pcm = toPcm16(x);
  const buf = new ArrayBuffer(44 + pcm.length * 2);
  const v = new DataView(buf);
  const text = (o: number, s: string) => [...s].forEach((c, i) => v.setUint8(o + i, c.charCodeAt(0)));
  text(0, 'RIFF');
  v.setUint32(4, 36 + pcm.length * 2, true);
  text(8, 'WAVE');
  text(12, 'fmt ');
  v.setUint32(16, 16, true);
  v.setUint16(20, 1, true);
  v.setUint16(22, 1, true);
  v.setUint32(24, sampleRate, true);
  v.setUint32(28, sampleRate * 2, true);
  v.setUint16(32, 2, true);
  v.setUint16(34, 16, true);
  text(36, 'data');
  v.setUint32(40, pcm.length * 2, true);
  new Int16Array(buf, 44).set(pcm);
  return new Blob([buf], { type: 'audio/wav' });
}

/** Linear-interpolation resampler that keeps its position between chunks. */
export class Resampler {
  /** position of the next output sample in the coming chunk; -1 is the last sample of the previous chunk */
  private pos = 0;
  private last = 0;
  constructor(private from: number, private to: number = SAMPLE_RATE) {}

  push(chunk: Float32Array): Float32Array {
    if (this.from === this.to || chunk.length === 0) return chunk;
    const step = this.from / this.to;
    const out: number[] = [];
    let p = this.pos;
    while (p < chunk.length - 1) {
      const i = Math.floor(p);
      const a = i < 0 ? this.last : chunk[i];
      const b = chunk[i + 1];
      out.push(a + (b - a) * (p - i));
      p += step;
    }
    this.pos = p - chunk.length;
    this.last = chunk[chunk.length - 1];
    return Float32Array.from(out);
  }
}

export interface Capture {
  /** stop recording and release the microphone; resolves with everything recorded (16 kHz mono) */
  stop(): Promise<Float32Array>;
  /** seconds recorded so far */
  seconds(): number;
}

/**
 * Record from the microphone. `onChunk` receives 16 kHz mono blocks as they arrive (for live scoring),
 * `onLevel` a 0..1 loudness for the meter.
 *
 * Echo cancellation and noise suppression are switched off on purpose: the usual use is a phone call
 * on loudspeaker next to this device, and those filters remove exactly that sound.
 */
export async function startCapture(onChunk?: (pcm: Float32Array) => void, onLevel?: (level: number) => void): Promise<Capture> {
  if (!navigator.mediaDevices?.getUserMedia) throw new Error('this browser cannot record audio (HTTPS is required)');
  const stream = await navigator.mediaDevices.getUserMedia({
    audio: { channelCount: 1, echoCancellation: false, noiseSuppression: false, autoGainControl: false },
  });
  let ctx: AudioContext;
  try {
    ctx = new AudioContext({ sampleRate: SAMPLE_RATE });
  } catch {
    ctx = new AudioContext();
  }
  await ctx.audioWorklet.addModule('/pcm-worklet.js');
  const source = ctx.createMediaStreamSource(stream);
  const node = new AudioWorkletNode(ctx, 'pcm-tap');
  const resampler = new Resampler(ctx.sampleRate);
  const chunks: Float32Array[] = [];
  let total = 0;
  node.port.onmessage = (e: MessageEvent<Float32Array>) => {
    const block = resampler.push(e.data);
    if (!block.length) return;
    chunks.push(block);
    total += block.length;
    onChunk?.(block);
    if (onLevel) {
      let s = 0;
      for (const v of block) s += v * v;
      onLevel(Math.min(1, Math.sqrt(s / block.length) * 6));
    }
  };
  source.connect(node);
  node.connect(ctx.destination); // the worklet outputs silence; this keeps the graph running
  return {
    seconds: () => total / SAMPLE_RATE,
    async stop() {
      node.port.onmessage = null;
      source.disconnect();
      node.disconnect();
      stream.getTracks().forEach((t) => t.stop());
      await ctx.close();
      const out = new Float32Array(total);
      let o = 0;
      for (const c of chunks) {
        out.set(c, o);
        o += c.length;
      }
      return out;
    },
  };
}

/** Decode any audio file the browser understands to 16 kHz mono (used to replay a file as a live stream). */
export async function decodeToMono16k(blob: Blob): Promise<Float32Array> {
  const ctx = new OfflineAudioContext(1, 1, SAMPLE_RATE);
  const buf = await ctx.decodeAudioData(await blob.arrayBuffer());
  const off = new OfflineAudioContext(1, Math.ceil(buf.duration * SAMPLE_RATE), SAMPLE_RATE);
  const src = off.createBufferSource();
  src.buffer = buf;
  src.connect(off.destination);
  src.start();
  return (await off.startRendering()).getChannelData(0);
}
