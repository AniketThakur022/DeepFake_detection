/** What every screen of the family app needs: who we are, how to reach the server, how to ask a paired phone. */
import { createContext, useContext } from 'react';

import type { Api, Contact } from '../lib/api';
import type { Checked, Origin } from '../lib/handshake';
import type { Identity, PinnedPeer } from '../lib/identity';

export interface AskProgress {
  stage: 'sending' | 'waiting' | 'delivered';
  seconds: number;
}

export interface Session {
  identity: Identity;
  api: Api;
  online: boolean;
  contacts: Contact[];
  /** device ids whose key on the server no longer matches the key this phone pinned */
  keyChanged: Set<string>;
  refresh(): Promise<void>;
  pin(peer: { device_id: string; owner_name: string; public_key: string }): Promise<PinnedPeer>;
  setVerified(deviceId: string): Promise<void>;
  forget(deviceId: string): Promise<void>;
  /**
   * Ask a paired phone. Resolves when the owner taps, or after ASK_WAIT_S with whatever is known by then.
   * If the owner taps after that (while the question is still valid), `onLate` is called with their answer.
   */
  ask(peerDeviceId: string, origin: Origin, onProgress: (p: AskProgress) => void, onLate?: (c: Checked) => void): Promise<Checked>;
  signOut(): void;
}

export const SessionContext = createContext<Session | null>(null);

export function useSession(): Session {
  const s = useContext(SessionContext);
  if (!s) throw new Error('no session');
  return s;
}

/** How long the asking phone waits for the owner's tap before treating the caller as unverified. */
export const ASK_WAIT_S = 60;
