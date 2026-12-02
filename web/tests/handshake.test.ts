/**
 * The browser implementation of the handshake must agree with the Python reference.
 * handshake_vectors.json is written by server/scripts/10_handshake_vectors.py.
 */
import { describe, expect, it } from 'vitest';

import * as hs from '../src/lib/handshake';
import vectors from './handshake_vectors.json';

describe('agreement with the Python reference', () => {
  it('uses the same protocol constants', () => {
    expect(hs.PROTOCOL_VERSION).toBe(vectors.protocol);
    expect(hs.MAX_AGE_S).toBe(vectors.max_age_s);
  });

  it('computes the same safety number, whichever side computes it', async () => {
    expect(await hs.safetyNumber(vectors.keys.asha, vectors.keys.maa)).toBe(vectors.safety_number);
    expect(await hs.safetyNumber(vectors.keys.maa, vectors.keys.asha)).toBe(vectors.safety_number);
    expect(await hs.safetyNumber(vectors.keys.asha, vectors.keys.eve)).not.toBe(vectors.safety_number);
  });

  it('verifies signatures made in Python, and reaches the same verdict for every state', async () => {
    expect(vectors.judge.length).toBe(36);
    for (const row of vectors.judge) {
      expect(await hs.verify(vectors.keys.asha, row.query.payload, row.query.signature)).toBe(true);
      expect(await hs.verify(vectors.keys.maa, row.reply.payload, row.reply.signature)).toBe(true);
      const q = hs.parse(row.query.payload, 'query');
      const [verdict, reason] = hs.judge(q, hs.parse(row.reply.payload, 'attestation'));
      expect([verdict, reason]).toEqual([row.verdict, row.reason]);
    }
    const q = hs.parse(vectors.no_reply.query.payload, 'query');
    expect(hs.judge(q, null)[0]).toBe(vectors.no_reply.verdict);
  });

  it('rejects forged, edited, replayed and stale replies exactly as Python does', async () => {
    for (const c of vectors.signed) {
      const q = hs.parse(c.query.payload, 'query');
      const r = await hs.checkReply(q, c.reply, c.pinned_key, c.at_ms);
      expect(r.verdict, c.name).toBe(c.verdict);
    }
  });

  it('refuses the same malformed payloads', () => {
    for (const m of vectors.malformed) {
      expect(() => hs.parse(m.payload, m.kind as 'query'), m.name).toThrow();
    }
  });
});

describe('browser-side protocol', () => {
  it('signs with a non-extractable key and round-trips', async () => {
    const asha = await hs.generateKeyPair();
    const maa = await hs.generateKeyPair();
    expect(asha.privateKey.extractable).toBe(false);
    const ashaPk = await hs.publicKeyB64(asha.publicKey);
    const maaPk = await hs.publicKeyB64(maa.publicKey);
    expect(hs.validPublicKey(ashaPk)).toBe(true);
    expect(hs.validPublicKey('AAAA')).toBe(false);

    const q = hs.makeQuery('a', 'm', 'unknown_number');
    const signedQ = await hs.sign(asha.privateKey, q);
    // Maa's phone accepts a question only from a paired device, addressed to it, and fresh
    expect(await hs.checkQuery(signedQ, 'm', { a: ashaPk })).toEqual(q);
    expect(await hs.checkQuery(signedQ, 'm', {})).toBeNull();
    expect(await hs.checkQuery(signedQ, 'someone-else', { a: ashaPk })).toBeNull();
    expect(await hs.checkQuery(signedQ, 'm', { a: maaPk })).toBeNull();
    expect(await hs.checkQuery(signedQ, 'm', { a: ashaPk }, Date.now() + 10 * 60 * 1000)).toBeNull();
    expect(await hs.checkQuery({ payload: signedQ.payload.replace('unknown_number', 'voice_note'), signature: signedQ.signature }, 'm', { a: ashaPk })).toBeNull();

    // the phone's automatic reply is provisional; the owner's tap is final
    const auto = await hs.sign(maa.privateKey, hs.makeAttestation(q, 'unavailable', 'none'));
    expect(await hs.checkReply(q, auto, maaPk)).toMatchObject({ verdict: 'inconclusive', final: false });
    const tap = await hs.sign(maa.privateKey, hs.makeAttestation(q, 'unavailable', 'not_me'));
    expect(await hs.checkReply(q, tap, maaPk)).toMatchObject({ verdict: 'denied', final: true });
    // a relay cannot turn it around
    const forged = await hs.sign(asha.privateKey, hs.makeAttestation(q, 'unavailable', 'its_me'));
    expect((await hs.checkReply(q, forged, maaPk)).verdict).toBe('invalid');
    expect((await hs.checkReply(q, tap, undefined)).verdict).toBe('invalid');
    const otherQ = hs.makeQuery('a', 'm', 'unknown_number');
    expect((await hs.checkReply(otherQ, tap, maaPk)).verdict).toBe('invalid');
  });

  it('makes unique 128-bit nonces', () => {
    const seen = new Set(Array.from({ length: 200 }, () => hs.newNonce()));
    expect(seen.size).toBe(200);
    expect([...seen].every((n) => /^[0-9a-f]{32}$/.test(n))).toBe(true);
  });
});
