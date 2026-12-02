/**
 * Pehchaan Handshake, protocol v2 (browser side, WebCrypto Ed25519).
 *
 * This mirrors server/vaanikavach/handshake.py. The two implementations are checked against
 * each other with shared test vectors (web/tests/handshake.test.ts).
 *
 * A message is { payload: "<JSON text>", signature: "<base64 Ed25519 signature>" }. The
 * signature covers the payload text exactly as sent, so nobody re-serialises JSON to verify.
 *
 * The relay server is not trusted: this device pins each paired device's public key and
 * checks every reply against it.
 */

export const PROTOCOL_VERSION = 2;
export const MAX_AGE_S = 120;

export type Origin = 'contact_number' | 'unknown_number' | 'voice_note';
export type Human = 'none' | 'its_me' | 'not_me';
export type DeviceState = 'idle' | 'in_call_with_you' | 'in_call_other' | 'unavailable';
export type Verdict = 'denied' | 'not_this_device' | 'confirmed' | 'inconclusive' | 'invalid';

export interface Signed {
  payload: string;
  signature: string;
}

export interface Query {
  v: number;
  kind: 'query';
  from: string;
  to: string;
  nonce: string;
  ts: number;
  origin: Origin;
}

export interface Attestation {
  v: number;
  kind: 'attestation';
  from: string;
  to: string;
  nonce: string;
  ts: number;
  device_state: DeviceState;
  human: Human;
}

const ORIGINS: Origin[] = ['contact_number', 'unknown_number', 'voice_note'];
const HUMANS: Human[] = ['none', 'its_me', 'not_me'];
const STATES: DeviceState[] = ['idle', 'in_call_with_you', 'in_call_other', 'unavailable'];
const ED = { name: 'Ed25519' } as const;

// ------------------------------------------------------------------------------------ bytes
export function b64(bytes: ArrayBuffer | Uint8Array): string {
  const u = bytes instanceof Uint8Array ? bytes : new Uint8Array(bytes);
  let s = '';
  for (const x of u) s += String.fromCharCode(x);
  return btoa(s);
}

export function unb64(text: string): Uint8Array<ArrayBuffer> {
  const s = atob(text);
  const u = new Uint8Array(s.length);
  for (let i = 0; i < s.length; i++) u[i] = s.charCodeAt(i);
  return u;
}

const utf8 = (s: string) => new TextEncoder().encode(s);

// ------------------------------------------------------------------------------------ keys
/** True when this browser can do Ed25519 in WebCrypto (needs HTTPS or localhost). */
export async function ed25519Supported(): Promise<boolean> {
  try {
    if (!globalThis.crypto?.subtle) return false;
    await crypto.subtle.generateKey(ED, false, ['sign', 'verify']);
    return true;
  } catch {
    return false;
  }
}

/** A new device key. The private key is non-extractable: scripts can use it but not read it. */
export async function generateKeyPair(): Promise<CryptoKeyPair> {
  return (await crypto.subtle.generateKey(ED, false, ['sign', 'verify'])) as CryptoKeyPair;
}

export async function publicKeyB64(key: CryptoKey): Promise<string> {
  return b64(await crypto.subtle.exportKey('raw', key));
}

export function validPublicKey(text: string): boolean {
  try {
    return unb64(text).length === 32;
  } catch {
    return false;
  }
}

// ------------------------------------------------------------------------------------ sign / verify
export async function sign(privateKey: CryptoKey, body: Query | Attestation): Promise<Signed> {
  const payload = JSON.stringify(body);
  return { payload, signature: b64(await crypto.subtle.sign(ED, privateKey, utf8(payload))) };
}

export async function verify(publicKey: string, payload: string, signature: string): Promise<boolean> {
  try {
    const key = await crypto.subtle.importKey('raw', unb64(publicKey), ED, false, ['verify']);
    return await crypto.subtle.verify(ED, key, unb64(signature), utf8(payload));
  } catch {
    return false;
  }
}

/** Six digits both people compare when pairing. A server that swapped a key would change them. */
export async function safetyNumber(publicKeyA: string, publicKeyB: string): Promise<string> {
  const a = unb64(publicKeyA);
  const b = unb64(publicKeyB);
  let cmp = 0;
  for (let i = 0; i < Math.min(a.length, b.length) && cmp === 0; i++) cmp = a[i] - b[i];
  const [first, second] = cmp <= 0 ? [a, b] : [b, a];
  const prefix = utf8('vaanikavach-pairing-v2');
  const data = new Uint8Array(prefix.length + first.length + second.length);
  data.set(prefix);
  data.set(first, prefix.length);
  data.set(second, prefix.length + first.length);
  const digest = new Uint8Array(await crypto.subtle.digest('SHA-256', data));
  let n = 0n;
  for (let i = 0; i < 8; i++) n = (n << 8n) | BigInt(digest[i]);
  const six = (n % 1_000_000n).toString().padStart(6, '0');
  return `${six.slice(0, 3)} ${six.slice(3)}`;
}

// ------------------------------------------------------------------------------------ parsing
export function parse(payload: string, kind: 'query'): Query;
export function parse(payload: string, kind: 'attestation'): Attestation;
export function parse(payload: string, kind: 'query' | 'attestation'): Query | Attestation {
  let body: Record<string, unknown>;
  try {
    body = JSON.parse(payload);
  } catch {
    throw new Error('payload is not JSON');
  }
  if (typeof body !== 'object' || body === null || Array.isArray(body) || body.v !== PROTOCOL_VERSION || body.kind !== kind) {
    throw new Error(`not a protocol v${PROTOCOL_VERSION} ${kind}`);
  }
  const want = kind === 'query' ? ['v', 'kind', 'from', 'to', 'nonce', 'ts', 'origin'] : ['v', 'kind', 'from', 'to', 'nonce', 'ts', 'device_state', 'human'];
  const have = Object.keys(body);
  if (have.length !== want.length || !want.every((k) => k in body)) throw new Error('unexpected or missing fields');
  for (const k of ['from', 'to', 'nonce']) {
    const v = body[k];
    if (typeof v !== 'string' || v.length === 0 || v.length > 64) throw new Error('bad id or nonce');
  }
  if (typeof body.ts !== 'number' || !Number.isInteger(body.ts)) throw new Error('ts must be integer milliseconds');
  if (kind === 'query') {
    if (!ORIGINS.includes(body.origin as Origin)) throw new Error('unknown enum value');
  } else if (!STATES.includes(body.device_state as DeviceState) || !HUMANS.includes(body.human as Human)) {
    throw new Error('unknown enum value');
  }
  return body as unknown as Query | Attestation;
}

export function fresh(ts: number, at: number = Date.now(), maxAgeS: number = MAX_AGE_S): boolean {
  return Math.abs(at - ts) <= maxAgeS * 1000;
}

// ------------------------------------------------------------------------------------ verdict
/** Verdict from a question and its (already verified) answer. Pure logic, same table as the server. */
export function judge(query: Query, reply: Attestation | null): [Verdict, string] {
  if (reply === null) return ['inconclusive', "no reply from the contact's phone (offline, or app not open)"];
  if (reply.from !== query.to || reply.to !== query.from || reply.nonce !== query.nonce) {
    return ['invalid', 'reply does not belong to this question'];
  }
  const { device_state: state, human } = reply;
  if (human === 'not_me') return ['denied', 'the contact tapped: this is not me'];
  if (human === 'its_me') return ['confirmed', 'the contact tapped: it is me'];
  if (query.origin === 'voice_note') return ['inconclusive', 'the contact has not answered yet whether they sent this voice note'];
  if (query.origin === 'contact_number') {
    if (state === 'in_call_with_you') return ['confirmed', "the contact's phone is on a call with this phone"];
    if (state === 'idle') return ['denied', "the contact's number is shown as calling, but their phone is idle"];
    return ['inconclusive', "the contact's phone cannot confirm the call and the contact did not answer"];
  }
  if (state === 'idle') {
    return ['not_this_device', "the contact's own phone is switched on and idle, and the contact has not confirmed: treat the caller as unverified"];
  }
  return ['inconclusive', 'the contact has not answered the prompt yet'];
}

// ------------------------------------------------------------------------------------ building messages
export function newNonce(): string {
  const u = crypto.getRandomValues(new Uint8Array(16));
  return Array.from(u, (x) => x.toString(16).padStart(2, '0')).join('');
}

export function makeQuery(from: string, to: string, origin: Origin, at: number = Date.now()): Query {
  return { v: PROTOCOL_VERSION, kind: 'query', from, to, nonce: newNonce(), ts: at, origin };
}

export function makeAttestation(query: Query, deviceState: DeviceState, human: Human, at: number = Date.now()): Attestation {
  return { v: PROTOCOL_VERSION, kind: 'attestation', from: query.to, to: query.from, nonce: query.nonce, ts: at, device_state: deviceState, human };
}

// ------------------------------------------------------------------------------------ full checks
export interface Checked {
  verdict: Verdict;
  reason: string;
  /** true once the owner has tapped (no better answer can follow) or the reply is not genuine */
  final: boolean;
}

/**
 * Verifier side: check a reply against the key pinned for that contact, then judge it.
 * `query` must be a question this device asked and is still waiting on.
 */
export async function checkReply(query: Query, reply: Signed, pinnedKey: string | undefined, at: number = Date.now()): Promise<Checked> {
  let r: Attestation;
  try {
    r = parse(reply.payload, 'attestation');
  } catch (e) {
    return { verdict: 'invalid', reason: `malformed reply: ${(e as Error).message}`, final: true };
  }
  if (!pinnedKey || r.from !== query.to || !(await verify(pinnedKey, reply.payload, reply.signature))) {
    return { verdict: 'invalid', reason: 'signature check failed: reply was not produced by the paired phone', final: true };
  }
  if (r.nonce !== query.nonce) {
    return { verdict: 'invalid', reason: 'nonce mismatch: reply belongs to a different question (possible replay)', final: true };
  }
  if (!fresh(r.ts, at)) return { verdict: 'invalid', reason: 'stale reply: timestamp outside the freshness window', final: true };
  const [verdict, reason] = judge(query, r);
  return { verdict, reason, final: r.human !== 'none' || verdict === 'invalid' };
}

/**
 * Contact side: is this question genuine, from a device this one paired with, addressed to
 * this device, and fresh? Strangers get no answer at all (they cannot probe presence).
 */
export async function checkQuery(question: Signed, myDeviceId: string, pinnedKeys: Record<string, string>, at: number = Date.now()): Promise<Query | null> {
  let q: Query;
  try {
    q = parse(question.payload, 'query');
  } catch {
    return null;
  }
  const key = pinnedKeys[q.from];
  if (q.to !== myDeviceId || !key || !(await verify(key, question.payload, question.signature))) return null;
  if (!fresh(q.ts, at)) return null;
  return q;
}
