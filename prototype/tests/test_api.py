"""End-to-end API tests. They need a detector bundle (models/detector.joblib, or $VK_MODELS)."""
import io
import json

import numpy as np
import pytest
import soundfile as sf

from vaanikavach.config import MODEL_DIR

pytestmark = pytest.mark.skipif(not (MODEL_DIR / "detector.joblib").exists(), reason="no trained detector bundle")


@pytest.fixture(scope="module")
def client():
    from fastapi.testclient import TestClient

    from vaanikavach.api import app
    with TestClient(app) as c:
        yield c


def wav_bytes(x: np.ndarray) -> bytes:
    buf = io.BytesIO()
    sf.write(buf, x, 16_000, format="WAV", subtype="PCM_16")
    return buf.getvalue()


@pytest.fixture(scope="module")
def speech(tone_speechlike):
    return wav_bytes(np.tile(tone_speechlike, 3)[: 5 * 16_000])


def test_health(client):
    h = client.get("/v1/health").json()
    assert h["status"] == "ok" and h["model_ready"] and "amr_nb" in h["channels"]


def test_analyze_returns_windows_and_decision(client, speech):
    r = client.post("/v1/analyze", files={"file": ("a.wav", speech, "audio/wav")}, data={"use_asr": "false"})
    assert r.status_code == 200, r.text
    j = r.json()
    assert j["summary"]["windows"] == 4 and len(j["windows"]) == 4
    assert 0 <= j["decision"]["risk"] <= 100 and j["decision"]["tier"] in ("low", "medium", "high")
    assert j["keywords"]["available"] is False            # ASR was switched off: no keywords are invented


def test_analyze_with_phone_codec_and_bad_inputs(client, speech):
    r = client.post("/v1/analyze", files={"file": ("a.wav", speech, "audio/wav")}, data={"use_asr": "false", "channel": "amr_nb"})
    assert r.status_code == 200
    assert client.post("/v1/analyze", files={"file": ("a.wav", speech, "audio/wav")}, data={"channel": "nope"}).status_code == 422
    assert client.post("/v1/analyze", files={"file": ("a.txt", b"not audio", "text/plain")}).status_code == 415
    assert client.post("/v1/analyze", data={"use_asr": "false"}).status_code == 422


def test_silence_is_not_scored(client):
    r = client.post("/v1/analyze", files={"file": ("s.wav", wav_bytes(np.zeros(48_000, np.float32)), "audio/wav")}, data={"use_asr": "false"})
    j = r.json()
    assert j["summary"]["scored_windows"] == 0 and j["summary"]["audio_risk"] is None
    assert "no window contained enough speech" in j["decision"]["reasons"][0]


def test_contact_enrolment_handshake_and_event_log(client, speech):
    r = client.post("/v1/contacts", files={"file": ("m.wav", speech, "audio/wav")}, data={"name": "Maa"})
    assert r.status_code == 200 and r.json()["voiceprint_dims"] == 192
    assert [c["name"] for c in client.get("/v1/contacts").json()] == ["Maa"]

    # same "voice" from an unknown number -> voice match -> handshake runs automatically
    client.post("/v1/handshake/devices/Maa", json={"state": "idle", "human": "not_me"})
    j = client.post("/v1/analyze", files={"file": ("a.wav", speech, "audio/wav")}, data={"use_asr": "false", "number": "unknown"}).json()
    assert j["speaker_matches"][0]["contact"] == "Maa" and j["speaker_matches"][0]["match"]
    assert j["handshake"]["verdict"] == "denied" and j["decision"]["risk"] == 100.0 and j["decision"]["tier"] == "high"

    client.post("/v1/handshake/devices/Maa", json={"human": "its_me"})
    j = client.post("/v1/analyze", files={"file": ("a.wav", speech, "audio/wav")}, data={"use_asr": "false", "number": "unknown"}).json()
    assert j["handshake"]["verdict"] == "confirmed" and j["decision"]["tier"] == "low"

    # manual verification, and an attacker on the relay
    client.post("/v1/handshake/devices/Maa", json={"state": "idle", "human": "none"})
    assert client.post("/v1/handshake/query", json={"contact": "Maa", "origin": "contact_number"}).json()["verdict"] == "denied"
    assert client.post("/v1/handshake/query", json={"contact": "Maa", "origin": "unknown_number"}).json()["verdict"] == "not_this_device"
    assert client.post("/v1/handshake/query", json={"contact": "Maa", "origin": "contact_number", "tamper": "forge"}).json()["verdict"] == "invalid"
    assert client.post("/v1/handshake/query", json={"contact": "Nobody"}).status_code == 404

    log = json.dumps(client.get("/v1/events").json())
    assert "analysis" in log and "handshake" in log and "transcript" not in log     # feature-only log
    client.delete("/v1/contacts/Maa")


def test_websocket_stream(client, tone_speechlike):
    pcm = (np.tile(tone_speechlike, 3)[: 5 * 16_000] * 32767).astype(np.int16)
    with client.websocket_connect("/v1/stream") as ws:
        ws.send_text(json.dumps({"type": "start", "use_asr": False, "number": "unknown"}))
        assert ws.receive_json()["type"] == "ready"
        for i in range(0, len(pcm), 4000):
            ws.send_bytes(pcm[i:i + 4000].tobytes())
        ws.send_text(json.dumps({"type": "stop"}))
        events = []
        while True:
            m = ws.receive_json()
            events.append(m)
            if m["type"] == "final":
                break
    windows = [e for e in events if e["type"] == "window"]
    assert len(windows) == 4 and all("risk" in w for w in windows if w["scored"])
    assert events[-1]["decision"]["tier"] in ("low", "medium", "high")


def test_ui_is_served(client):
    assert "VaaniKavach" in client.get("/").text
    assert client.get("/static/app.js").status_code == 200
