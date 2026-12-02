"""Write test vectors for the handshake protocol, produced by the Python reference implementation.

The web app's TypeScript implementation must reach the same results on them
(web/tests/handshake.test.ts): signatures made here must verify there, the verdict table and
the safety number must agree, and malformed payloads must be rejected by both.

    python scripts/10_handshake_vectors.py        # rewrites web/tests/handshake_vectors.json
"""
from __future__ import annotations

import itertools
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from vaanikavach import handshake as hs  # noqa: E402

OUT = Path(__file__).resolve().parents[2] / "web" / "tests" / "handshake_vectors.json"
T0 = 1_800_000_000_000          # fixed clock (ms) so the file is reproducible apart from keys and nonces


def main() -> None:
    asha, maa, eve = hs.Device("dev-asha", "Asha"), hs.Device("dev-maa", "Maa"), hs.Device("dev-maa", "Eve")
    safety = asha.pair(maa)
    vec: dict = {"protocol": hs.PROTOCOL_VERSION, "max_age_s": hs.MAX_AGE_S, "now_ms": T0,
                 "keys": {"asha": asha.public_key_b64(), "maa": maa.public_key_b64(), "eve": eve.public_key_b64()},
                 "safety_number": safety, "judge": [], "signed": [], "malformed": []}

    # 1. the verdict table: every origin x device state x human answer
    for origin, state, human in itertools.product(hs.Origin, hs.DeviceState, hs.Human):
        if state is hs.DeviceState.OFFLINE:
            continue
        q = asha.make_query(maa.device_id, origin, at_ms=T0)
        maa.state, maa.human = state, human
        a = maa.answer(q, at_ms=T0 + 500)
        verdict, reason = hs.judge(q.body, a.body)
        vec["judge"].append({"query": q.to_json(), "reply": a.to_json(), "verdict": verdict.value, "reason": reason})
    q = asha.make_query(maa.device_id, hs.Origin.UNKNOWN_NUMBER, at_ms=T0)
    vec["no_reply"] = {"query": q.to_json(), "verdict": hs.judge(q.body, None)[0].value}

    # 2. full verifier-side checks, including attacks on the relay
    maa.state, maa.human = hs.DeviceState.IDLE, hs.Human.ITS_ME
    q = asha.make_query(maa.device_id, hs.Origin.UNKNOWN_NUMBER, at_ms=T0)
    good = maa.answer(q, at_ms=T0 + 500)
    other_q = asha.make_query(maa.device_id, hs.Origin.UNKNOWN_NUMBER, at_ms=T0)
    other = maa.answer(other_q, at_ms=T0 + 500)
    forged = eve.sign(good.body)
    edited = hs.SignedMessage(good.payload.replace('"idle"', '"in_call_with_you"'), good.signature)
    stale = maa.sign({**good.body, "ts": T0 - 10 * 60 * 1000})
    for name, reply, want in (("genuine", good, "confirmed"), ("signed by another key", forged, "invalid"),
                              ("edited after signing", edited, "invalid"), ("answer to another question", other, "invalid"),
                              ("stale", stale, "invalid")):
        vec["signed"].append({"name": name, "query": q.to_json(), "reply": reply.to_json(), "pinned_key": maa.public_key_b64(),
                              "at_ms": T0 + 1000, "verdict": want})
        v, _ = hs.Device("dev-asha", "check", peers={maa.device_id: maa.public_key_b64()}, _pending={q.body["nonce"]: q.body}).judge(
            q, reply, at_ms=T0 + 1000)
        assert v.value == want, (name, v)

    # 3. payloads both sides must refuse to parse
    base_q, base_a = q.body, good.body
    bad = [("not json", "query", "{"), ("wrong version", "query", json.dumps({**base_q, "v": 1})),
           ("wrong kind", "query", json.dumps(base_a)), ("extra field", "query", json.dumps({**base_q, "x": 1})),
           ("missing field", "query", json.dumps({k: v for k, v in base_q.items() if k != "origin"})),
           ("float ts", "query", json.dumps({**base_q, "ts": 1.5})), ("string ts", "query", json.dumps({**base_q, "ts": "1"})),
           ("empty nonce", "query", json.dumps({**base_q, "nonce": ""})), ("long id", "query", json.dumps({**base_q, "to": "x" * 65})),
           ("unknown origin", "query", json.dumps({**base_q, "origin": "sms"})),
           ("unknown human", "attestation", json.dumps({**base_a, "human": "maybe"})),
           ("offline is not sendable", "attestation", json.dumps({**base_a, "device_state": "offline"})),
           ("array", "query", "[1,2]")]
    for name, kind, payload in bad:
        try:
            hs.parse(payload, kind)
        except ValueError:
            vec["malformed"].append({"name": name, "kind": kind, "payload": payload})
        else:
            raise AssertionError(f"python accepted: {name}")

    OUT.write_text(json.dumps(vec, indent=1, ensure_ascii=False) + "\n", encoding="utf8")
    print(f"wrote {OUT}: {len(vec['judge'])} verdict rows, {len(vec['signed'])} signed cases, {len(vec['malformed'])} malformed payloads")


if __name__ == "__main__":
    main()
