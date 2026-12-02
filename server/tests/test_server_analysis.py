"""Scoring endpoints with the stand-in detector: analysis, contacts and consent, events, live stream, demo."""
import numpy as np

from conftest import speechlike, wav_bytes
from test_server_auth import register, upload

SCAM = "आपका बेटा जेल में है, तुरंत पैसे भेजो, ओटीपी बताओ, किसी को मत बताना"


def test_analyze_genuine_and_synthetic(client, engine, admin):
    r = client.post("/v1/analyze", headers=admin, files=upload(speechlike(seconds=4.0))).json()
    assert r["summary"]["scored_windows"] == 3 and r["decision"]["tier"] == "low" and r["decision"]["audio_risk"] == 0.0
    assert r["keywords"] == {"available": True, "language": "hi", "categories": {}, "ms": r["keywords"]["ms"]}
    r = client.post("/v1/analyze", headers=admin, files=upload(speechlike(seconds=4.0, bright=0.5))).json()
    assert r["decision"]["tier"] == "high" and r["decision"]["risk"] == 100.0
    assert r["handshake"] is None and r["handshake_suggestion"] is None and r["thresholds"] == {"medium": 40.0, "high": 70.0}


def test_keywords_raise_risk_and_transcript_is_opt_in(client, engine, admin):
    engine.text = SCAM
    x = upload(speechlike(seconds=4.0))
    r = client.post("/v1/analyze", headers=admin, files=x).json()
    assert set(r["keywords"]["categories"]) == {"money", "otp", "urgency", "secrecy"} and "transcript" not in r["keywords"]
    assert r["decision"]["risk"] == 51.0 and r["decision"]["tier"] == "medium"         # 0 audio + 15 + 20 + 8 + 8
    r = client.post("/v1/analyze", headers=admin, files=x, data={"transcript": "true"}).json()
    assert r["keywords"]["transcript"] == SCAM
    r = client.post("/v1/analyze", headers=admin, files=x, data={"use_asr": "false"}).json()
    assert r["keywords"] == {"available": False, "categories": {}} and r["decision"]["risk"] == 0.0


def test_keyword_failure_is_reported_not_invented(client, engine, admin):
    def boom(wav, language):
        raise RuntimeError("recogniser not installed")

    engine.transcribe = boom
    r = client.post("/v1/analyze", headers=admin, files=upload(speechlike())).json()
    assert r["keywords"]["available"] is False and "recogniser not installed" in r["keywords"]["error"]
    assert r["keywords"]["categories"] == {}


def test_asr_can_be_disabled_by_the_server(make_client, admin):
    c = make_client(VK_ENABLE_ASR="0")
    r = c.post("/v1/analyze", headers=admin, files=upload(speechlike())).json()
    assert r["keywords"]["available"] is False and "disabled" in r["keywords"]["reason"]


def test_contact_needs_consent_and_voiceprint_is_encrypted(client, admin):
    voice = speechlike(140, 4.0, seed=1)
    assert client.post("/v1/contacts", headers=admin, files=upload(voice), data={"name": "Maa"}).status_code == 422
    assert client.post("/v1/contacts", headers=admin, files=upload(voice), data={"name": " ", "consent": "true"}).status_code == 422
    assert client.post("/v1/contacts", headers=admin, data={"name": "Maa", "consent": "true"}).status_code == 422
    r = client.post("/v1/contacts", headers=admin, files=upload(voice), data={"name": "Maa", "consent": "true"}).json()
    assert r["has_voiceprint"] and r["voiceprint_dims"] == 192 and r["paired"] is False

    from sqlalchemy import select

    from vaanikavach import db
    from vaanikavach.security import decrypt_vec

    with db.session() as s:
        row = s.execute(select(db.Contact)).scalar_one()
        assert row.consent_at is not None
        raw = np.frombuffer(row.voiceprint, dtype=np.uint8)
        vec = decrypt_vec(row.voiceprint)
        assert vec.shape == (192,) and abs(float(np.linalg.norm(vec)) - 1) < 1e-3
        assert vec.astype(np.float32).tobytes() not in bytes(raw)                     # not stored in the clear
    # enrolling the same name again updates it rather than adding a second contact
    client.post("/v1/contacts", headers=admin, files=upload(voice), data={"name": "Maa", "consent": "true"})
    assert len(client.get("/v1/contacts", headers=admin).json()) == 1


def test_contact_limit(make_client, admin):
    c = make_client(VK_MAX_CONTACTS="2")
    for i, f0 in enumerate((120, 160, 200)):
        r = c.post("/v1/contacts", headers=admin, files=upload(speechlike(f0)), data={"name": f"P{i}", "consent": "true"})
        assert r.status_code == (200 if i < 2 else 409)


def test_voice_match_on_unknown_number(client, admin):
    client.post("/v1/contacts", headers=admin, files=upload(speechlike(140, 4.0, seed=1)), data={"name": "Maa", "consent": "true"})
    client.post("/v1/contacts", headers=admin, files=upload(speechlike(220, 4.0, seed=1)), data={"name": "Papa", "consent": "true"})
    r = client.post("/v1/analyze", headers=admin, files=upload(speechlike(140, 4.0, seed=2)), data={"use_asr": "false"}).json()
    top = r["speaker_matches"][0]
    assert top["contact"] == "Maa" and top["match"] and top["paired"] is False and not r["speaker_matches"][1]["match"]
    assert r["decision"]["risk"] == 15.0 and any("Maa" in x for x in r["decision"]["reasons"])
    # same voice from a known number: no penalty
    r = client.post("/v1/analyze", headers=admin, files=upload(speechlike(140, 4.0, seed=2)),
                    data={"use_asr": "false", "number": "known"}).json()
    assert r["decision"]["risk"] == 0.0
    # a stranger matches nobody
    r = client.post("/v1/analyze", headers=admin, files=upload(speechlike(300, 4.0)), data={"use_asr": "false"}).json()
    assert not any(m["match"] for m in r["speaker_matches"])


def test_simulated_handshake_in_console_demo(client, admin):
    cid = client.post("/v1/contacts", headers=admin, files=upload(speechlike(140, 4.0, seed=1)),
                      data={"name": "Maa", "consent": "true"}).json()["id"]
    call = {"files": upload(speechlike(140, 4.0, seed=2)), "data": {"use_asr": "false", "simulate_handshake": "true"}}
    r = client.post("/v1/analyze", headers=admin, **call).json()
    assert r["handshake"]["simulated"] and r["handshake"]["verdict"] == "not_this_device" and r["decision"]["risk"] == 55.0
    client.post(f"/v1/demo/devices/{cid}", headers=admin, json={"human": "not_me"})
    r = client.post("/v1/analyze", headers=admin, **call).json()
    assert r["handshake"]["verdict"] == "denied" and r["decision"]["risk"] == 100.0 and r["decision"]["tier"] == "high"
    client.post(f"/v1/demo/devices/{cid}", headers=admin, json={"human": "its_me", "state": "in_call_other"})
    r = client.post("/v1/analyze", headers=admin, **call).json()
    assert r["handshake"]["verdict"] == "confirmed" and r["decision"]["risk"] <= 20.0
    assert client.get("/v1/contacts", headers=admin).json()[0]["demo_device"]["human"] == "its_me"
    # an attacker on the relay cannot turn "no answer" into "confirmed"
    client.post(f"/v1/demo/devices/{cid}", headers=admin, json={"human": "none", "state": "idle"})
    for tamper in ("forge", "flip", "replay"):
        r = client.post("/v1/demo/handshake", headers=admin, json={"contact_id": cid, "tamper": tamper}).json()
        assert r["verdict"] == "invalid", tamper
    assert client.post("/v1/demo/handshake", headers=admin, json={"contact_id": cid, "tamper": "magic"}).status_code == 422
    assert client.post("/v1/demo/handshake", headers=admin, json={"contact_id": "nope"}).status_code == 404


def test_demo_can_be_disabled_and_is_tenant_only(make_client, admin):
    c = make_client(VK_ENABLE_DEMO="0")
    cid = c.post("/v1/contacts", headers=admin, files=upload(speechlike(140, 4.0, seed=1)),
                 data={"name": "Maa", "consent": "true"}).json()["id"]
    assert c.post("/v1/demo/handshake", headers=admin, json={"contact_id": cid}).status_code == 404
    r = c.post("/v1/analyze", headers=admin, files=upload(speechlike(140, 4.0, seed=2)),
               data={"use_asr": "false", "simulate_handshake": "true"}).json()
    assert r["handshake"] is None
    _, tok = register(c)
    assert c.post("/v1/demo/handshake", headers=tok, json={"contact_id": cid}).status_code == 403


def test_decide_endpoint(client, admin):
    base = {"audio_risk": 30, "keywords": {"money": ["पैसे"]}, "voice_match": "Maa"}
    assert client.post("/v1/decide", headers=admin, json=base).json()["risk"] == 60.0             # 30 + 15 + 15
    assert client.post("/v1/decide", headers=admin, json={**base, "handshake_verdict": "denied"}).json()["risk"] == 100.0
    assert client.post("/v1/decide", headers=admin, json={**base, "handshake_verdict": "confirmed"}).json()["risk"] <= 20.0
    assert client.post("/v1/decide", headers=admin, json={**base, "handshake_verdict": "maybe"}).status_code == 422
    r = client.post("/v1/decide", headers=admin, json={"audio_risk": None}).json()
    assert "no window contained enough speech to score" in r["reasons"][0]


def test_events_hold_features_only_and_can_be_erased(client, engine, admin):
    engine.text = SCAM
    client.post("/v1/analyze", headers=admin, files=upload(speechlike(seconds=4.0, bright=0.5)), data={"transcript": "true"})
    ev = client.get("/v1/events", headers=admin).json()
    assert len(ev) == 1 and ev[0]["kind"] == "analysis" and ev[0]["tier"] == "high"
    assert ev[0]["keywords"] == ["money", "otp", "secrecy", "urgency"]                             # categories, not words
    assert "जेल" not in str(ev) and "transcript" not in ev[0] and "audio" not in ev[0]
    assert client.delete("/v1/events", headers=admin).json() == {"deleted": 1}
    assert client.get("/v1/events", headers=admin).json() == []


def test_samples_and_model_report(client, admin):
    names = [s["file"] for s in client.get("/v1/samples").json()]
    r = client.post("/v1/analyze", headers=admin, data={"sample": names[0], "use_asr": "false"})
    assert r.status_code == 200 and r.json()["summary"]["scored_windows"] >= 1
    assert client.post("/v1/analyze", headers=admin, data={"sample": "../../etc/passwd"}).status_code == 404
    assert client.get(f"/samples/{names[0]}").status_code == 200
    m = client.get("/v1/model", headers=admin).json()
    assert "edge_benchmark" in m and len(m) > 3


def _stream(client, first, seconds=5.0, bright=0.0, start=None):
    pcm = (speechlike(seconds=seconds, bright=bright) * 32767).astype("<i2").tobytes()
    out = []
    with client.websocket_connect("/v1/stream") as ws:
        ws.send_json(first)
        msg = ws.receive_json()
        out.append(msg)
        if msg["type"] != "ready":
            return out
        ws.send_json({"type": "start", **(start or {})})
        for i in range(0, len(pcm), 16000):                       # half-second chunks
            ws.send_bytes(pcm[i:i + 16000])
        ws.send_json({"type": "stop"})
        while out[-1]["type"] not in ("final", "error"):
            out.append(ws.receive_json())
    return out


def test_live_stream(client, engine, admin):
    from conftest import ADMIN_KEY

    engine.text = SCAM
    ev = _stream(client, {"type": "auth", "api_key": ADMIN_KEY}, bright=0.5)
    wins = [e for e in ev if e["type"] == "window"]
    assert ev[0]["type"] == "ready" and len(wins) == 4 and all(w["scored"] and w["risk"] == 100.0 for w in wins)
    assert [w["start_s"] for w in wins] == [0.0, 1.0, 2.0, 3.0]
    final = ev[-1]
    assert final["type"] == "final" and final["decision"]["tier"] == "high" and final["scored_windows"] == 4
    assert set(final["keywords"]) == {"money", "otp", "urgency", "secrecy"}
    assert client.get("/v1/events", headers=admin).json()[0]["kind"] == "stream"
    # device tokens work too; bad credentials do not
    _, tok = register(client)
    ev = _stream(client, {"type": "auth", "token": tok["Authorization"].split()[1]}, start={"use_asr": False})
    assert ev[-1]["type"] == "final" and ev[-1]["decision"]["tier"] == "low" and ev[-1]["keywords"] == {}
    assert _stream(client, {"type": "auth", "api_key": "wrong"})[0]["type"] == "error"
    assert _stream(client, {"type": "start"})[0]["type"] == "error"


def test_live_stream_length_cap(make_client):
    from conftest import ADMIN_KEY

    c = make_client(VK_MAX_AUDIO_SECONDS="3")
    ev = _stream(c, {"type": "auth", "api_key": ADMIN_KEY}, seconds=5.0, start={"use_asr": False})
    assert any(e["type"] == "error" and "limit" in e["detail"] for e in ev)


def test_simulated_phone_answers_the_same_in_every_api_process(client, admin):
    """The simulated phone's settings are stored in the database, not in one process's memory."""
    from vaanikavach.api import demo

    cid = client.post("/v1/contacts", headers=admin, files=upload(speechlike(140, 4.0, seed=1)),
                      data={"name": "Maa", "consent": "true"}).json()["id"]
    client.post(f"/v1/demo/devices/{cid}", headers=admin, json={"human": "not_me", "state": "in_call_other"})
    demo._PHONES.clear()                       # as if the next request reached another API process
    demo._ME.clear()
    assert client.get("/v1/contacts", headers=admin).json()[0]["demo_device"] == {"state": "in_call_other", "human": "not_me"}
    assert client.post("/v1/demo/handshake", headers=admin, json={"contact_id": cid}).json()["verdict"] == "denied"
    # deleting the contact removes the simulated phone's settings too
    client.delete(f"/v1/contacts/{cid}", headers=admin)
    from vaanikavach import db

    with db.session() as s:
        assert s.get(db.DemoPhone, cid) is None
