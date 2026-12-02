/** Live connection of this device to the relay, with reconnect and a polling fallback. */
import type { Api, Peer } from './api';
import { wsUrl } from './api';
import type { Signed } from './handshake';

export type LinkEvent =
  | ({ type: 'handshake.query'; from_name: string } & Signed)
  | ({ type: 'handshake.answer' } & Signed)
  | { type: 'pairing'; peer: Peer }
  | { type: 'status'; online: boolean };

export class DeviceLink {
  private ws: WebSocket | null = null;
  private stopped = false;
  private attempts = 0;
  private timer: ReturnType<typeof setTimeout> | undefined;
  private poller: ReturnType<typeof setInterval> | undefined;
  online = false;

  constructor(private token: string, private api: Api, private emit: (e: LinkEvent) => void) {}

  start(): void {
    this.connect();
    // fallback while the socket is down, and a safety net when it is up
    this.poller = setInterval(() => void this.pollInbox(), 5000);
    document.addEventListener('visibilitychange', this.onVisible);
    window.addEventListener('online', this.onVisible);
  }

  stop(): void {
    this.stopped = true;
    clearTimeout(this.timer);
    clearInterval(this.poller);
    document.removeEventListener('visibilitychange', this.onVisible);
    window.removeEventListener('online', this.onVisible);
    this.ws?.close();
  }

  private onVisible = (): void => {
    if (document.visibilityState === 'visible' && !this.online && !this.stopped) {
      clearTimeout(this.timer);
      this.connect();
    }
  };

  private setOnline(v: boolean): void {
    if (this.online !== v) {
      this.online = v;
      this.emit({ type: 'status', online: v });
    }
  }

  private connect(): void {
    if (this.stopped) return;
    this.ws?.close();
    const ws = new WebSocket(wsUrl('/v1/devices/ws'));
    this.ws = ws;
    ws.onopen = () => ws.send(JSON.stringify({ type: 'auth', token: this.token })); // credentials never go in the URL
    ws.onmessage = (ev) => {
      let m: { type: string } & Record<string, unknown>;
      try {
        m = JSON.parse(ev.data as string);
      } catch {
        return;
      }
      if (m.type === 'ready') {
        this.attempts = 0;
        this.setOnline(true);
      } else if (m.type === 'handshake.query' || m.type === 'handshake.answer' || m.type === 'pairing') {
        this.emit(m as unknown as LinkEvent);
      }
    };
    ws.onclose = () => {
      if (this.ws !== ws) return;
      this.setOnline(false);
      if (this.stopped) return;
      this.attempts += 1;
      this.timer = setTimeout(() => this.connect(), Math.min(30000, 1000 * 2 ** Math.min(this.attempts, 5)));
    };
    ws.onerror = () => ws.close();
  }

  private async pollInbox(): Promise<void> {
    if (this.online || this.stopped || document.visibilityState !== 'visible') return;
    try {
      for (const m of await this.api.inbox()) this.emit({ type: 'handshake.query', ...m });
    } catch {
      /* offline: try again on the next tick */
    }
  }
}
