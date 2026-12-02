/** Live scoring over the /v1/stream WebSocket: send 16 kHz mono audio, receive one event per window. */
import type { Credentials, Decision, SpeakerMatch, Suggestion } from './api';
import { wsUrl } from './api';
import { toPcm16 } from './audio';

export interface StreamWindow {
  start_s: number;
  speech_ratio: number;
  scored: boolean;
  risk?: number;
  smoothed_risk?: number;
  decision?: Decision;
}

export interface StreamFinal {
  decision: Decision;
  keywords: Record<string, string[]>;
  speaker_matches: SpeakerMatch[];
  scored_windows: number;
  handshake_suggestion: Suggestion | null;
  thresholds: { medium: number; high: number };
}

export interface StreamHandlers {
  onWindow?: (w: StreamWindow) => void;
  onKeywords?: (categories: Record<string, string[]>) => void;
  onFinal?: (f: StreamFinal) => void;
  onError?: (message: string) => void;
}

export class RiskStream {
  private ws: WebSocket;
  private queue: ArrayBuffer[] = [];
  private isReady = false;
  private finished = false;
  private wantStop = false;

  constructor(creds: NonNullable<Credentials>, options: { number: string; use_asr: boolean; language?: string }, private h: StreamHandlers) {
    this.ws = new WebSocket(wsUrl('/v1/stream'));
    this.ws.binaryType = 'arraybuffer';
    this.ws.onopen = () => this.ws.send(JSON.stringify('token' in creds ? { type: 'auth', token: creds.token } : { type: 'auth', api_key: creds.apiKey }));
    this.ws.onmessage = (ev) => {
      const m = JSON.parse(ev.data as string);
      if (m.type === 'ready') {
        this.isReady = true;
        this.ws.send(JSON.stringify({ type: 'start', ...options }));
        for (const b of this.queue) this.ws.send(b);
        this.queue = [];
        if (this.wantStop) this.ws.send(JSON.stringify({ type: 'stop' }));
      } else if (m.type === 'window') this.h.onWindow?.(m);
      else if (m.type === 'keywords') this.h.onKeywords?.(m.categories);
      else if (m.type === 'final') {
        this.finished = true;
        this.h.onFinal?.(m);
      } else if (m.type === 'error') {
        this.finished = true;
        this.h.onError?.(m.detail);
      }
    };
    this.ws.onerror = () => this.fail('the live connection failed');
    this.ws.onclose = () => this.fail('the live connection closed early');
  }

  private fail(message: string): void {
    if (!this.finished) {
      this.finished = true;
      this.h.onError?.(message);
    }
  }

  send(block: Float32Array): void {
    const pcm = toPcm16(block);
    const buf = pcm.buffer.slice(pcm.byteOffset, pcm.byteOffset + pcm.byteLength) as ArrayBuffer;
    if (this.isReady) this.ws.send(buf);
    else this.queue.push(buf);
  }

  /** No more audio: the server sends the final decision and closes. */
  stop(): void {
    this.wantStop = true;
    if (this.isReady && this.ws.readyState === WebSocket.OPEN) this.ws.send(JSON.stringify({ type: 'stop' }));
  }

  close(): void {
    this.finished = true;
    this.ws.close();
  }
}
