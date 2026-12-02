import { useCallback, useEffect, useMemo, useRef, useState } from 'react';

import { Icon } from '../components/Icon';
import { useT } from '../i18n';
import { Api, ApiError, type Contact } from '../lib/api';
import * as hs from '../lib/handshake';
import { type Identity, loadIdentity, pinnedKeys, saveIdentity, wipeDevice } from '../lib/identity';
import { DeviceLink, type LinkEvent } from '../lib/live';
import { Check } from './Check';
import { Onboarding } from './Onboarding';
import { People } from './People';
import { Prompt, type Incoming } from './Prompt';
import { Settings } from './Settings';
import { ASK_WAIT_S, type AskProgress, type Session, SessionContext } from './session';

type Tab = 'check' | 'people' | 'settings';

export function FamilyApp() {
  const t = useT();
  const [identity, setIdentity] = useState<Identity | null | undefined>(undefined);
  const [tab, setTab] = useState<Tab>('check');
  const [online, setOnline] = useState(false);
  const [contacts, setContacts] = useState<Contact[]>([]);
  const [keyChanged, setKeyChanged] = useState<Set<string>>(new Set());
  const [incoming, setIncoming] = useState<Incoming[]>([]);
  const [justPaired, setJustPaired] = useState<string | null>(null);
  const idRef = useRef<Identity | null>(null);
  const waiters = useRef(new Map<string, (reply: hs.Signed) => void>());
  const seen = useRef(new Set<string>());

  useEffect(() => {
    void loadIdentity().then((id) => {
      idRef.current = id;
      setIdentity(id);
    });
  }, []);

  const api = useMemo(() => new Api(identity ? { token: identity.token } : null), [identity?.token]);

  const store = useCallback(async (id: Identity) => {
    idRef.current = id;
    setIdentity({ ...id });
    await saveIdentity(id);
  }, []);

  const signOut = useCallback(() => {
    void wipeDevice().then(() => location.reload());
  }, []);

  const refresh = useCallback(async () => {
    const id = idRef.current;
    if (!id) return;
    try {
      const [list, peers] = await Promise.all([api.contacts(), api.pairings()]);
      setContacts(list);
      // Pin keys of pairings this phone has not seen yet; never replace a pinned key.
      const changed = new Set<string>();
      let dirty = false;
      for (const p of peers) {
        const pinned = id.peers[p.device_id];
        if (!pinned) {
          id.peers[p.device_id] = { device_id: p.device_id, owner_name: p.owner_name, public_key: p.public_key, verified: false, paired_at: p.paired_at ?? new Date().toISOString() };
          dirty = true;
        } else if (pinned.public_key !== p.public_key) changed.add(p.device_id);
      }
      for (const key of Object.keys(id.peers)) {
        if (!peers.some((p) => p.device_id === key)) {
          delete id.peers[key];                    // the other person removed the pairing
          dirty = true;
        }
      }
      setKeyChanged(changed);
      if (dirty) await store(id);
    } catch (e) {
      if (e instanceof ApiError && e.status === 401) signOut();      // this device was deleted on the server
    }
  }, [api, store, signOut]);

  // ---- incoming questions -------------------------------------------------------------------
  const onQuery = useCallback(async (m: hs.Signed & { from_name: string }) => {
    const id = idRef.current;
    if (!id) return;
    const q = await hs.checkQuery(m, id.device_id, pinnedKeys(id));
    if (!q || seen.current.has(q.nonce)) return;              // not from a paired device, stale, or already shown
    seen.current.add(q.nonce);
    const name = id.peers[q.from]?.owner_name ?? m.from_name;
    setIncoming((list) => [...list, { query: q, fromName: name }]);
    // The phone answers at once that the question arrived; the owner's tap follows.
    try {
      await api.answer(await hs.sign(id.keys.privateKey, hs.makeAttestation(q, 'unavailable', 'none')));
    } catch {
      /* the tap will still be sent */
    }
    if (document.visibilityState !== 'visible' && 'Notification' in window && Notification.permission === 'granted') {
      const reg = await navigator.serviceWorker?.getRegistration();
      void reg?.showNotification('VaaniKavach', { body: t('prompt_title', { name }), tag: q.nonce, requireInteraction: true });
    }
  }, [api, t]);

  const onEvent = useCallback((e: LinkEvent) => {
    if (e.type === 'status') setOnline(e.online);
    else if (e.type === 'handshake.query') void onQuery(e);
    else if (e.type === 'handshake.answer') {
      try {
        waiters.current.get(JSON.parse(e.payload).nonce)?.({ payload: e.payload, signature: e.signature });
      } catch {
        /* junk from the relay */
      }
    } else if (e.type === 'pairing') {
      void refresh().then(() => setJustPaired(e.peer.device_id));
    }
  }, [onQuery, refresh]);

  const eventRef = useRef(onEvent);
  eventRef.current = onEvent;

  useEffect(() => {
    if (!identity) return;
    const link = new DeviceLink(identity.token, api, (e) => eventRef.current(e));
    link.start();
    void refresh();
    void api.inbox().then((list) => list.forEach((m) => void eventRef.current({ type: 'handshake.query', ...m }))).catch(() => {});
    return () => link.stop();
  }, [identity?.token, api]);                                   // eslint-disable-line react-hooks/exhaustive-deps

  // ---- asking a paired phone ----------------------------------------------------------------
  const ask = useCallback<Session['ask']>(async (peerId, origin, onProgress: (p: AskProgress) => void, onLate) => {
    const id = idRef.current!;
    const q = hs.makeQuery(id.device_id, peerId, origin);
    onProgress({ stage: 'sending', seconds: 0 });
    await api.ask(await hs.sign(id.keys.privateKey, q));
    const t0 = Date.now();
    let latest: hs.Checked = { verdict: 'inconclusive', reason: hs.judge(q, null)[1], final: false };
    let delivered = false;
    return await new Promise<hs.Checked>((resolve) => {
      let waiting = true;                                           // false once the promise has resolved
      const stopWaiting = () => {
        if (!waiting) return;
        waiting = false;
        clearInterval(timer);
        resolve(latest);
        if (latest.final) waiters.current.delete(q.nonce);
        else setTimeout(() => waiters.current.delete(q.nonce), Math.max(0, q.ts + hs.MAX_AGE_S * 1000 - Date.now()));   // a late tap still counts
      };
      const onReply = async (reply: hs.Signed) => {
        const checked = await hs.checkReply(q, reply, id.peers[peerId]?.public_key);   // against the key pinned on THIS phone
        if (!waiting) {
          if (checked.final && checked.verdict !== 'invalid' && waiters.current.delete(q.nonce)) onLate?.(checked);
          return;
        }
        latest = checked;
        delivered = true;
        if (checked.final) stopWaiting();
      };
      waiters.current.set(q.nonce, (r) => void onReply(r));
      const timer = setInterval(() => {
        const s = Math.round((Date.now() - t0) / 1000);
        onProgress({ stage: delivered ? 'delivered' : 'waiting', seconds: s });
        if (s >= ASK_WAIT_S) return stopWaiting();
        if (s % 2 === 0) {
          void api.status(q.nonce).then((st) => (st.reply ? onReply(st.reply) : undefined)).catch(() => {});   // fallback when the live link is down
        }
      }, 1000);
    });
  }, [api]);

  if (identity === undefined) return <div className="center muted">{t('loading')}</div>;
  if (identity === null) return <Onboarding onReady={(id) => void store(id)} />;

  const session: Session = {
    identity, api, online, contacts, keyChanged, refresh, ask, signOut,
    async pin(peer) {
      const id = idRef.current!;
      const existing = id.peers[peer.device_id];
      if (existing) return existing;
      id.peers[peer.device_id] = { ...peer, verified: false, paired_at: new Date().toISOString() };
      await store(id);
      return id.peers[peer.device_id];
    },
    async setVerified(deviceId) {
      const id = idRef.current!;
      if (id.peers[deviceId]) {
        id.peers[deviceId].verified = true;
        await store(id);
      }
    },
    async forget(deviceId) {
      const id = idRef.current!;
      delete id.peers[deviceId];
      await store(id);
    },
  };

  return (
    <SessionContext.Provider value={session}>
      <div className="phone">
        <header className="topbar">
          <span className="brand"><Icon name="shield" size={22} /> VaaniKavach</span>
          <span className={`link ${online ? 'on' : 'off'}`} data-testid="link-status"><i />{online ? t('connected') : t('offline')}</span>
        </header>
        <main>
          {tab === 'check' && <Check goPeople={() => setTab('people')} />}
          {tab === 'people' && <People openPeer={justPaired} clearOpen={() => setJustPaired(null)} />}
          {tab === 'settings' && <Settings />}
        </main>
        <nav className="tabs" aria-label="Sections">
          {(['check', 'people', 'settings'] as Tab[]).map((id) => (
            <button key={id} className={tab === id ? 'on' : ''} aria-current={tab === id ? 'page' : undefined} onClick={() => setTab(id)} data-testid={`tab-${id}`}>
              <Icon name={id === 'check' ? 'wave' : id} />
              {t(`tab_${id}`)}
            </button>
          ))}
        </nav>
        {incoming.length > 0 && (
          <Prompt item={incoming[0]} onDone={() => setIncoming((list) => list.slice(1))} />
        )}
      </div>
    </SessionContext.Provider>
  );
}
