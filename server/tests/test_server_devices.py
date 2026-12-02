"""Real devices: registration, pairing with a one-time code, and the handshake relay.

The two "phones" are instances of the reference client (vaanikavach.handshake.Device); they hold
their own private keys, and the server only relays what they sign.
"""
import datetime as dt
import json

from conftest import speechlike
from test_server_auth import register, upload
from vaanikavach import handshake as hs
from vaanikavach.handshake import DeviceState, Human, Origin, SignedMessage, Verdict


def pair(client, a, tok_a, b, tok_b):
    """a invites, b accepts. Each side pins the other's key from what the server returned."""
    code = client.post("/v1/pairing/invite", headers=tok_a).json()["code"]
    r = client.post("/v1/pairing/accept", headers=tok_b, json={"code": code})
    assert r.status_code == 200, r.text
    peer_of_b = r.json()["peer"]
    peer_of_a = next(p for p in client.get("/v1/pairings", headers=tok_a).json() if p["device_id"] == b.device_id)
    a.peers[b.device_id] = peer_of_a["public_key"]
    b.peers[a.device_id] = peer_of_b["public_key"]
    return peer_of_a, peer_of_b


def two_paired(client):
    asha, tok_a = register(client, "Asha")
    maa, tok_m = register(client, "Maa")
    pair(client, asha, tok_a, maa, tok_m)
    return asha, tok_a, maa, tok_m


def test_pairing_with_code_and_safety_number(client):
    asha, tok_a = register(client, "Asha")
    maa, tok_m = register(client, "Maa")
    inv = client.post("/v1/pairing/invite", headers=tok_a).json()
    assert len(inv["code"]) == 8 and inv["code"].isdigit() and inv["expires_in_s"] == 600
    assert client.post("/v1/pairing/accept", headers=tok_m, json={"code": "00000000" if inv["code"] != "00000000" else "11111111"}).status_code == 404
    assert client.post("/v1/pairing/accept", headers=tok_a, json={"code": inv["code"]}).status_code == 422      # not with yourself
    r = client.post("/v1/pairing/accept", headers=tok_m, json={"code": inv["code"]}).json()["peer"]
    assert r["device_id"] == asha.device_id and r["owner_name"] == "Asha" and r["public_key"] == asha.public_key_b64()
    assert client.post("/v1/pairing/accept", headers=tok_m, json={"code": inv["code"]}).status_code == 404      # one use only
    mine = client.get("/v1/pairings", headers=tok_a).json()
    assert [p["owner_name"] for p in mine] == ["Maa"] and mine[0]["public_key"] == maa.public_key_b64()
    # both sides see the same safety number, and it is the one the keys themselves give
    assert mine[0]["safety_number"] == r["safety_number"] == hs.safety_number(asha.public_key_b64(), maa.public_key_b64())
    # each side got a contact entry for the other (no voiceprint yet)
    c = client.get("/v1/contacts", headers=tok_a).json()
    assert [(x["name"], x["paired"], x["has_voiceprint"]) for x in c] == [("Maa", True, False)]
    assert client.get("/v1/contacts", headers=tok_m).json()[0]["name"] == "Asha"
    assert client.get("/v1/devices/me", headers=tok_m).json()["peers"][0]["device_id"] == asha.device_id


def test_expired_pairing_code(client):
    from vaanikavach import db

    asha, tok_a = register(client, "Asha")
    _, tok_m = register(client, "Maa")
    code = client.post("/v1/pairing/invite", headers=tok_a).json()["code"]
    with db.session() as s:
        s.get(db.PairInvite, code).expires_at = db.now() - dt.timedelta(seconds=1)
        s.commit()
    assert client.post("/v1/pairing/accept", headers=tok_m, json={"code": code}).status_code == 404


def test_pairing_code_guessing_is_rate_limited(client):
    _, tok = register(client, "Mallory")
    codes = [client.post("/v1/pairing/accept", headers=tok, json={"code": f"{i:08d}"}).status_code for i in range(12)]
    assert codes[:10] == [404] * 10 and codes[10:] == [429, 429]


def test_handshake_relay_by_polling(client):
    asha, tok_a, maa, tok_m = two_paired(client)
    q = asha.make_query(maa.device_id, Origin.UNKNOWN_NUMBER)
    r = client.post("/v1/handshake/query", headers=tok_a, json=q.to_json())
    assert r.status_code == 200 and r.json() == {"nonce": q.body["nonce"], "relayed": True}

    inbox = client.get("/v1/handshake/inbox", headers=tok_m).json()
    assert len(inbox) == 1 and inbox[0]["from_name"] == "Asha" and inbox[0]["payload"] == q.payload
    assert client.get("/v1/handshake/inbox", headers=tok_a).json() == []

    # Maa's phone answers at once with its state, before Maa has tapped anything
    got = SignedMessage(inbox[0]["payload"], inbox[0]["signature"])
    maa.state = DeviceState.IDLE
    a1 = maa.answer(got)
    r = client.post("/v1/handshake/answer", headers=tok_m, json=a1.to_json()).json()
    assert r["server_verdict"] == "not_this_device"
    st = client.get(f"/v1/handshake/{q.body['nonce']}", headers=tok_a).json()
    assert asha.judge(q, SignedMessage(**st["reply"]))[0] is Verdict.NOT_THIS_DEVICE
    assert len(client.get("/v1/handshake/inbox", headers=tok_m).json()) == 1          # still waiting for the tap

    # then Maa taps "this is not me"
    a2 = maa.sign({**a1.body, "ts": hs.now_ms(), "human": "not_me"})
    assert client.post("/v1/handshake/answer", headers=tok_m, json=a2.to_json()).json()["server_verdict"] == "denied"
    st = client.get(f"/v1/handshake/{q.body['nonce']}", headers=tok_a).json()
    assert st["server_verdict"] == "denied" and not st["expired"]
    assert asha.judge(q, SignedMessage(**st["reply"]))[0] is Verdict.DENIED            # verified on Asha's own device
    assert client.get("/v1/handshake/inbox", headers=tok_m).json() == []
    # a final answer cannot be changed afterwards
    a3 = maa.sign({**a1.body, "ts": hs.now_ms(), "human": "its_me"})
    assert client.post("/v1/handshake/answer", headers=tok_m, json=a3.to_json()).status_code == 409
    # both sides have a feature-only event trail
    kinds_a = [e["kind"] for e in client.get("/v1/events", headers=tok_a).json()]
    assert kinds_a.count("handshake_result") == 1 and "handshake_asked" in kinds_a     # one line per final answer
    assert [e["answer"] for e in client.get("/v1/events", headers=tok_m).json()] == ["not_me"]


def test_handshake_relay_live(client):
    """Both phones hold a live connection: the question and the answer are pushed."""
    asha, tok_a, maa, tok_m = two_paired(client)
    t_a, t_m = tok_a["Authorization"].split()[1], tok_m["Authorization"].split()[1]
    with client.websocket_connect("/v1/devices/ws") as ws_a, client.websocket_connect("/v1/devices/ws") as ws_m:
        ws_a.send_json({"type": "auth", "token": t_a})
        ws_m.send_json({"type": "auth", "token": t_m})
        assert ws_a.receive_json() == {"type": "ready", "device_id": asha.device_id}
        assert ws_m.receive_json() == {"type": "ready", "device_id": maa.device_id}

        q = asha.make_query(maa.device_id, Origin.CONTACT_NUMBER)
        client.post("/v1/handshake/query", headers=tok_a, json=q.to_json())
        pushed = ws_m.receive_json()
        assert pushed["type"] == "handshake.query" and pushed["from_name"] == "Asha"

        maa.state, maa.human = DeviceState.UNAVAILABLE, Human.ITS_ME          # a web app cannot see call state; Maa taps
        ans = maa.answer(SignedMessage(pushed["payload"], pushed["signature"]))
        assert ans is not None
        client.post("/v1/handshake/answer", headers=tok_m, json=ans.to_json())
        back = ws_a.receive_json()
        assert back["type"] == "handshake.answer"
        assert asha.judge(q, SignedMessage(back["payload"], back["signature"]))[0] is Verdict.CONFIRMED


def test_pending_question_is_delivered_when_the_phone_connects(client):
    asha, tok_a, maa, tok_m = two_paired(client)
    q = asha.make_query(maa.device_id, Origin.VOICE_NOTE)
    client.post("/v1/handshake/query", headers=tok_a, json=q.to_json())
    with client.websocket_connect("/v1/devices/ws") as ws:
        ws.send_json({"type": "auth", "token": tok_m["Authorization"].split()[1]})
        assert ws.receive_json()["type"] == "ready"
        assert ws.receive_json()["payload"] == q.payload


def test_pairing_is_announced_live(client):
    asha, tok_a = register(client, "Asha")
    maa, tok_m = register(client, "Maa")
    code = client.post("/v1/pairing/invite", headers=tok_a).json()["code"]
    with client.websocket_connect("/v1/devices/ws") as ws:
        ws.send_json({"type": "auth", "token": tok_a["Authorization"].split()[1]})
        ws.receive_json()
        client.post("/v1/pairing/accept", headers=tok_m, json={"code": code})
        ev = ws.receive_json()
        assert ev["type"] == "pairing" and ev["peer"]["device_id"] == maa.device_id and ev["peer"]["public_key"] == maa.public_key_b64()


def test_device_ws_rejects_bad_credentials(client, admin):
    from conftest import ADMIN_KEY

    for first in ({"type": "auth", "token": "nope"}, {"type": "auth", "api_key": ADMIN_KEY}, {"type": "hello"}):
        with client.websocket_connect("/v1/devices/ws") as ws:
            ws.send_json(first)
            assert ws.receive_json()["type"] == "error"


def test_relay_refuses_what_it_should(client):
    asha, tok_a, maa, tok_m = two_paired(client)
    eve, tok_e = register(client, "Eve")
    post = lambda tok, m, path="query": client.post(f"/v1/handshake/{path}", headers=tok, json=m.to_json())  # noqa: E731

    assert post(tok_e, eve.make_query(maa.device_id)).status_code == 403                 # strangers cannot probe presence
    assert post(tok_e, asha.make_query(maa.device_id)).status_code == 403                # nor send as someone else
    forged = SignedMessage(asha.make_query(maa.device_id).payload, eve.sign({"x": 1}).signature)
    assert post(tok_a, forged).status_code == 422                                        # signature must match the registered key
    assert post(tok_a, asha.make_query(maa.device_id, at_ms=hs.now_ms() - 10 * 60 * 1000)).status_code == 422   # stale
    assert post(tok_a, SignedMessage("not json", "AAAA")).status_code == 422
    assert post(tok_a, asha.sign({"v": 1, "kind": "query"})).status_code == 422          # old protocol version

    q = asha.make_query(maa.device_id)
    assert post(tok_a, q).status_code == 200
    assert post(tok_a, q).status_code == 409                                             # a nonce is used once
    # only the phone that was asked can answer, and only with its own key
    good = maa.answer(q)
    fake = eve.sign(good.body)
    assert post(tok_e, fake, "answer").status_code == 404
    assert post(tok_m, fake, "answer").status_code == 422
    assert post(tok_m, SignedMessage(good.payload.replace('"none"', '"its_me"'), good.signature), "answer").status_code == 422
    assert client.get(f"/v1/handshake/{q.body['nonce']}", headers=tok_e).status_code == 404   # others cannot read the result
    assert client.get(f"/v1/handshake/{q.body['nonce']}", headers=tok_a).json()["reply"] is None
    assert post(tok_m, good, "answer").status_code == 200


def test_even_a_lying_server_cannot_fake_a_confirmation(client):
    """The verifier checks the reply against the key it pinned at pairing, not against anything the server says."""
    asha, tok_a, maa, tok_m = two_paired(client)
    q = asha.make_query(maa.device_id)
    client.post("/v1/handshake/query", headers=tok_a, json=q.to_json())
    honest = maa.answer(q)
    eve = hs.Device(maa.device_id, "Maa")                                               # the "server" signs with its own key
    forged = eve.sign({**honest.body, "human": "its_me"})
    assert asha.judge(q, forged)[0] is Verdict.INVALID
    edited = SignedMessage(honest.payload.replace('"none"', '"its_me"'), honest.signature)
    assert asha.judge(q, edited)[0] is Verdict.INVALID
    assert asha.judge(q, honest)[0] is Verdict.NOT_THIS_DEVICE


def test_expired_question_cannot_be_answered(client):
    from vaanikavach import db

    asha, tok_a, maa, tok_m = two_paired(client)
    q = asha.make_query(maa.device_id)
    client.post("/v1/handshake/query", headers=tok_a, json=q.to_json())
    with db.session() as s:
        s.get(db.HandshakeMessage, q.body["nonce"]).created_at = db.now() - dt.timedelta(seconds=hs.MAX_AGE_S + 5)
        s.commit()
    assert client.get("/v1/handshake/inbox", headers=tok_m).json() == []
    assert client.post("/v1/handshake/answer", headers=tok_m, json=maa.answer(q).to_json()).status_code == 410
    assert client.get(f"/v1/handshake/{q.body['nonce']}", headers=tok_a).json()["expired"] is True


def test_analysis_suggests_asking_the_paired_phone(client):
    asha, tok_a, maa, tok_m = two_paired(client)
    cid = client.get("/v1/contacts", headers=tok_a).json()[0]["id"]
    voice = speechlike(140, 4.0, seed=1)
    # Asha adds Maa's voice to the paired contact (with consent)
    r = client.post("/v1/contacts", headers=tok_a, files=upload(voice), data={"name": "Maa", "consent": "true", "contact_id": cid})
    assert r.status_code == 200 and r.json()["id"] == cid and r.json()["paired"] and r.json()["has_voiceprint"]
    assert len(client.get("/v1/contacts", headers=tok_a).json()) == 1
    # someone else cannot attach a voiceprint to Asha's contact
    assert client.post("/v1/contacts", headers=tok_m, files=upload(voice), data={"name": "x", "consent": "true", "contact_id": cid}).status_code == 404

    r = client.post("/v1/analyze", headers=tok_a, files=upload(speechlike(140, 4.0, seed=2)), data={"use_asr": "false"}).json()
    sug = r["handshake_suggestion"]
    assert sug == {"contact": "Maa", "contact_id": cid, "peer_device_id": maa.device_id, "origin": "unknown_number",
                   "triggered_by": "voice match on an unknown number"}
    assert r["handshake"] is None and r["speaker_matches"][0]["paired"] is True
    # caller ID shows Maa's number: ask her phone whether it is really on this call
    r = client.post("/v1/analyze", headers=tok_a, files=upload(speechlike(300, 4.0)), data={"use_asr": "false", "number": "contact:Maa"}).json()
    assert r["handshake_suggestion"]["origin"] == "contact_number"
    # a stranger's voice from an unknown number: nobody to ask
    r = client.post("/v1/analyze", headers=tok_a, files=upload(speechlike(300, 4.0)), data={"use_asr": "false"}).json()
    assert r["handshake_suggestion"] is None


def test_unpair(client):
    asha, tok_a, maa, tok_m = two_paired(client)
    assert client.delete(f"/v1/pairings/{maa.device_id}", headers=tok_a).status_code == 200
    assert client.get("/v1/pairings", headers=tok_m).json() == []
    assert client.get("/v1/contacts", headers=tok_m).json()[0]["paired"] is False
    assert client.post("/v1/handshake/query", headers=tok_a, json=asha.make_query(maa.device_id).to_json()).status_code == 403
    assert client.delete(f"/v1/pairings/{maa.device_id}", headers=tok_a).status_code == 404


def test_delete_my_data_erases_everything(client):
    from sqlalchemy import func, select

    from vaanikavach import db

    asha, tok_a, maa, tok_m = two_paired(client)
    cid = client.get("/v1/contacts", headers=tok_a).json()[0]["id"]
    client.post("/v1/contacts", headers=tok_a, files=upload(speechlike()), data={"name": "Maa", "consent": "true", "contact_id": cid})
    client.post("/v1/analyze", headers=tok_a, files=upload(speechlike()), data={"use_asr": "false"})
    client.put("/v1/policy", headers=tok_a, json={"high": 80})
    q = asha.make_query(maa.device_id)
    client.post("/v1/handshake/query", headers=tok_a, json=q.to_json())
    client.post("/v1/pairing/invite", headers=tok_a)

    assert client.delete("/v1/devices/me", headers=tok_a).json() == {"deleted": True}
    assert client.get("/v1/devices/me", headers=tok_a).status_code == 401                # the token no longer works
    with db.session() as s:
        count = lambda model, *where: s.execute(select(func.count()).select_from(model).where(*where)).scalar()  # noqa: E731
        assert count(db.Device) == 1 and count(db.Pairing) == 0 and count(db.HandshakeMessage) == 0 and count(db.PairInvite) == 0
        assert count(db.Contact) == 0 and count(db.PolicyRow) == 0
        assert count(db.Event, db.Event.owner_id == asha.device_id) == 0
    assert client.get("/v1/pairings", headers=tok_m).json() == [] and client.get("/v1/contacts", headers=tok_m).json() == []


def test_live_stream_suggests_the_paired_phone(client):
    from test_server_analysis import _stream

    asha, tok_a, maa, tok_m = two_paired(client)
    cid = client.get("/v1/contacts", headers=tok_a).json()[0]["id"]
    client.post("/v1/contacts", headers=tok_a, files=upload(speechlike(140, 4.0, seed=1)), data={"name": "Maa", "consent": "true", "contact_id": cid})
    ev = _stream(client, {"type": "auth", "token": tok_a["Authorization"].split()[1]}, seconds=5.0, start={"use_asr": False})
    final = ev[-1]
    assert final["type"] == "final" and final["speaker_matches"][0]["match"] and final["speaker_matches"][0]["paired"]
    assert final["handshake_suggestion"]["peer_device_id"] == maa.device_id and final["handshake_suggestion"]["origin"] == "unknown_number"
    assert final["thresholds"] == {"medium": 40.0, "high": 70.0}
    ev = _stream(client, {"type": "auth", "token": tok_a["Authorization"].split()[1]}, seconds=5.0, start={"use_asr": False, "number": "known"})
    assert ev[-1]["handshake_suggestion"] is None
