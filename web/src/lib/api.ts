/** Typed client for the VaaniKavach REST API. */
import type { Signed } from './handshake';

export class ApiError extends Error {
  constructor(public status: number, message: string) {
    super(message);
  }
}

export type Tier = 'low' | 'medium' | 'high';

export interface Decision {
  audio_risk: number;
  risk: number;
  tier: Tier;
  action: string;
  pre_transaction_warning: boolean;
  reasons: string[];
}

export interface WindowScore {
  index: number;
  start_s: number;
  end_s: number;
  speech_ratio: number;
  scored: boolean;
  spectral: number | null;
  prosody: number | null;
  risk: number | null;
  smoothed_risk: number | null;
}

export interface Keywords {
  available: boolean;
  categories: Record<string, string[]>;
  language?: string;
  transcript?: string;
  error?: string;
  reason?: string;
  ms?: number;
}

export interface SpeakerMatch {
  contact: string;
  similarity: number;
  match: boolean;
  paired?: boolean;
}

export interface Suggestion {
  contact: string;
  contact_id: string;
  peer_device_id: string;
  origin: 'unknown_number' | 'contact_number' | 'voice_note';
  triggered_by: string;
}

export interface DemoHandshake {
  verdict: string;
  reason: string;
  contact: string;
  elapsed_ms: number;
  triggered_by?: string;
  simulated?: boolean;
  transcript: Array<Record<string, string>>;
}

export interface Analysis {
  summary: {
    duration_s: number;
    windows: number;
    scored_windows: number;
    audio_risk: number | null;
    peak_risk: number | null;
    per_window_ms: Record<string, number>;
    total_ms: number;
  };
  windows: WindowScore[];
  keywords: Keywords;
  speaker_matches: SpeakerMatch[];
  handshake: DemoHandshake | null;
  handshake_suggestion: Suggestion | null;
  decision: Decision;
  thresholds: { medium: number; high: number };
  number: string;
}

export interface Contact {
  id: string;
  name: string;
  has_voiceprint: boolean;
  peer_device_id: string | null;
  paired: boolean;
  created_at: string;
  demo_device?: { state: string; human: string; public_key: string } | null;
}

export interface Peer {
  device_id: string;
  owner_name: string;
  public_key: string;
  safety_number: string;
  paired_at?: string;
}

export interface Info {
  version: string;
  window_s: number;
  hop_s: number;
  sample_rate: number;
  channels: string[];
  keyword_spotting: boolean;
  demo: boolean;
  registration_needs_code: boolean;
  max_upload_mb: number;
  max_audio_seconds: number;
}

export interface Sample {
  file: string;
  title: string;
  truth: string;
  enrol: boolean;
  description: string;
  source: string;
}

export interface EventRow {
  id: number;
  time: string;
  kind: string;
  [key: string]: unknown;
}

export type Policy = Record<string, number | string>;
export type Credentials = { token: string } | { apiKey: string } | null;

export class Api {
  constructor(private creds: Credentials = null) {}

  private headers(): Record<string, string> {
    if (!this.creds) return {};
    return 'token' in this.creds ? { Authorization: `Bearer ${this.creds.token}` } : { 'X-API-Key': this.creds.apiKey };
  }

  private async request<T>(method: string, path: string, body?: unknown): Promise<T> {
    const init: RequestInit = { method, headers: this.headers(), cache: 'no-store' };
    if (body instanceof FormData) init.body = body;
    else if (body !== undefined) {
      init.body = JSON.stringify(body);
      init.headers = { ...init.headers, 'Content-Type': 'application/json' };
    }
    let res: Response;
    try {
      res = await fetch(path, init);
    } catch {
      throw new ApiError(0, 'cannot reach the server: check the internet connection');
    }
    if (!res.ok) {
      let detail = res.statusText;
      try {
        const j = await res.json();
        detail = typeof j.detail === 'string' ? j.detail : JSON.stringify(j.detail);
      } catch {
        /* not JSON */
      }
      throw new ApiError(res.status, detail);
    }
    return (res.headers.get('content-type') ?? '').includes('json') ? ((await res.json()) as T) : ((await res.text()) as T);
  }

  // public
  info = () => this.request<Info>('GET', '/v1/info');
  samples = () => this.request<Sample[]>('GET', '/v1/samples');
  ready = () => this.request<Record<string, boolean>>('GET', '/v1/ready');

  // anyone signed in
  whoami = () => this.request<{ kind: string; id: string; name: string; role: string }>('GET', '/v1/whoami');
  analyze(fields: Record<string, string | Blob | undefined>): Promise<Analysis> {
    const fd = new FormData();
    for (const [k, v] of Object.entries(fields)) {
      if (v === undefined) continue;
      if (v instanceof Blob) fd.append(k, v, 'audio');
      else fd.append(k, v);
    }
    return this.request<Analysis>('POST', '/v1/analyze', fd);
  }
  decide = (evidence: Record<string, unknown>) => this.request<Decision>('POST', '/v1/decide', evidence);
  contacts = () => this.request<Contact[]>('GET', '/v1/contacts');
  enrol(fields: { name: string; consent: boolean; file?: Blob; sample?: string; contact_id?: string }) {
    const fd = new FormData();
    fd.append('name', fields.name);
    fd.append('consent', String(fields.consent));
    if (fields.file) fd.append('file', fields.file, 'audio');
    if (fields.sample) fd.append('sample', fields.sample);
    if (fields.contact_id) fd.append('contact_id', fields.contact_id);
    return this.request<Contact & { enrolled_from_s: number; genuine_recording_risk: number | null }>('POST', '/v1/contacts', fd);
  }
  deleteContact = (id: string) => this.request<{ deleted: string }>('DELETE', `/v1/contacts/${id}`);
  policy = () => this.request<Policy>('GET', '/v1/policy');
  setPolicy = (p: Policy) => this.request<Policy>('PUT', '/v1/policy', p);
  events = (limit = 100) => this.request<EventRow[]>('GET', `/v1/events?limit=${limit}`);
  eraseEvents = () => this.request<{ deleted: number }>('DELETE', '/v1/events');
  model = () => this.request<Record<string, unknown>>('GET', '/v1/model');

  // devices
  register = (owner_name: string, public_key: string, registration_code?: string) =>
    this.request<{ device_id: string; token: string; owner_name: string }>('POST', '/v1/devices/register', {
      owner_name,
      public_key,
      registration_code: registration_code || null,
    });
  me = () => this.request<{ device_id: string; owner_name: string; public_key: string; peers: Peer[] }>('GET', '/v1/devices/me');
  deleteMe = () => this.request<{ deleted: boolean }>('DELETE', '/v1/devices/me');
  invite = () => this.request<{ code: string; expires_in_s: number }>('POST', '/v1/pairing/invite');
  accept = (code: string) => this.request<{ peer: Peer }>('POST', '/v1/pairing/accept', { code });
  pairings = () => this.request<Peer[]>('GET', '/v1/pairings');
  unpair = (peerId: string) => this.request<{ unpaired: string }>('DELETE', `/v1/pairings/${peerId}`);
  ask = (q: Signed) => this.request<{ nonce: string; relayed: boolean }>('POST', '/v1/handshake/query', q);
  answer = (a: Signed) => this.request<{ nonce: string; server_verdict: string }>('POST', '/v1/handshake/answer', a);
  inbox = () => this.request<Array<Signed & { from_name: string }>>('GET', '/v1/handshake/inbox');
  status = (nonce: string) => this.request<{ reply: Signed | null; expired: boolean }>('GET', `/v1/handshake/${nonce}`);

  // console
  keys = () => this.request<Array<{ id: string; prefix: string; label: string; role: string; created_at: string; revoked: boolean }>>('GET', '/v1/admin/keys');
  createKey = (label: string, role: string) => this.request<{ id: string; api_key: string }>('POST', '/v1/admin/keys', { label, role });
  revokeKey = (id: string) => this.request<{ revoked: string }>('DELETE', `/v1/admin/keys/${id}`);
  demoDevice = (contactId: string, upd: { state?: string; human?: string }) =>
    this.request<{ state: string; human: string }>('POST', `/v1/demo/devices/${contactId}`, upd);
  demoHandshake = (contact_id: string, origin: string, tamper: string | null) =>
    this.request<DemoHandshake>('POST', '/v1/demo/handshake', { contact_id, origin, tamper });
  metrics = () => this.request<string>('GET', '/metrics');
}

export function wsUrl(path: string): string {
  return `${location.protocol === 'https:' ? 'wss' : 'ws'}://${location.host}${path}`;
}
