/**
 * This device's identity, kept in IndexedDB on the device:
 *   - an Ed25519 key pair whose private key is non-extractable (scripts can sign with it, not read it)
 *   - the device id and token issued by the server
 *   - the public keys pinned for each paired device
 * Nothing here is ever sent anywhere except the public key and the token (to our own server).
 */
import { generateKeyPair, publicKeyB64 } from './handshake';

export interface PinnedPeer {
  device_id: string;
  owner_name: string;
  public_key: string;
  /** the user confirmed the safety number with the other person */
  verified: boolean;
  paired_at: string;
}

export interface Identity {
  device_id: string;
  token: string;
  owner_name: string;
  public_key: string;
  keys: CryptoKeyPair;
  peers: Record<string, PinnedPeer>;
}

const DB = 'vaanikavach';
const STORE = 'kv';

function open(): Promise<IDBDatabase> {
  return new Promise((resolve, reject) => {
    const req = indexedDB.open(DB, 1);
    req.onupgradeneeded = () => req.result.createObjectStore(STORE);
    req.onsuccess = () => resolve(req.result);
    req.onerror = () => reject(req.error);
  });
}

async function tx<T>(mode: IDBTransactionMode, run: (s: IDBObjectStore) => IDBRequest<T>): Promise<T> {
  const db = await open();
  try {
    return await new Promise<T>((resolve, reject) => {
      const req = run(db.transaction(STORE, mode).objectStore(STORE));
      req.onsuccess = () => resolve(req.result);
      req.onerror = () => reject(req.error);
    });
  } finally {
    db.close();
  }
}

export const kvGet = <T>(key: string) => tx<T | undefined>('readonly', (s) => s.get(key));
export const kvSet = (key: string, value: unknown) => tx('readwrite', (s) => s.put(value, key));
export const kvDelete = (key: string) => tx('readwrite', (s) => s.delete(key));

export async function loadIdentity(): Promise<Identity | null> {
  return (await kvGet<Identity>('identity')) ?? null;
}

export async function saveIdentity(id: Identity): Promise<void> {
  await kvSet('identity', id);
}

/** Make a key pair; the caller registers the public key and then stores the identity. */
export async function newKeys(): Promise<{ keys: CryptoKeyPair; public_key: string }> {
  const keys = await generateKeyPair();
  return { keys, public_key: await publicKeyB64(keys.publicKey) };
}

export function pinnedKeys(id: Identity): Record<string, string> {
  return Object.fromEntries(Object.values(id.peers).map((p) => [p.device_id, p.public_key]));
}

/** Remove everything this app stored on the device. */
export async function wipeDevice(): Promise<void> {
  await new Promise<void>((resolve) => {
    const req = indexedDB.deleteDatabase(DB);
    req.onsuccess = req.onerror = req.onblocked = () => resolve();
  });
  try {
    localStorage.clear();
    sessionStorage.clear();
  } catch {
    /* storage may be unavailable */
  }
}
