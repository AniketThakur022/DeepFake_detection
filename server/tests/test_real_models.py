"""End-to-end checks with the REAL models (detector, speaker model, speech recognisers).

These need the detector bundle and several GB of pretrained models, so they only run when
VK_RUN_MODEL_TESTS=1 (for example after ``python -m vaanikavach.warmup``). Everything else in
the test suite uses a stand-in detector.
"""
import os

import pytest

from conftest import ADMIN_KEY
from vaanikavach.config import MODEL_DIR

pytestmark = pytest.mark.skipif(os.environ.get("VK_RUN_MODEL_TESTS") != "1" or not (MODEL_DIR / "detector.joblib").exists(),
                                reason="set VK_RUN_MODEL_TESTS=1 to run the tests that load the real models")
H = {"X-API-Key": ADMIN_KEY}


@pytest.fixture(scope="module")
def real():
    from fastapi.testclient import TestClient

    from vaanikavach import api
    from vaanikavach.api import engine as eng

    api.reset_for_tests()
    old = eng.ENGINE
    eng.set_engine(eng.Engine())
    with TestClient(api.create_app()) as c:
        yield c
    eng.set_engine(old)


def analyze(c, sample, **data):
    r = c.post("/v1/analyze", headers=H, data={"sample": sample, **data})
    assert r.status_code == 200, r.text
    return r.json()


def test_bundled_samples_over_a_phone_codec(real):
    scam = analyze(real, "synthetic_hi_scam.wav", channel="amr_nb")
    assert scam["decision"]["tier"] == "high" and scam["keywords"]["available"] and scam["keywords"]["language"] == "hi"
    assert {"money", "urgency"} <= set(scam["keywords"]["categories"])
    genuine = analyze(real, "genuine_hi.wav", channel="amr_nb")
    assert genuine["decision"]["tier"] == "low" and genuine["decision"]["audio_risk"] < 40
    assert scam["summary"]["audio_risk"] > genuine["summary"]["audio_risk"] + 30


def test_clone_is_matched_to_the_enrolled_contact(real):
    """Measured on the bundled clips (cosine to the clean enrolment, threshold 0.224): clone as recorded 0.52,
    G.711 0.29, Opus 0.24, GSM 0.21, AMR-NB 0.17. So the voice match fires on some phone codecs and not on
    others, while the detector flags the clone on all of them. The two layers back each other up."""
    r = real.post("/v1/contacts", headers=H, data={"name": "Rohan", "consent": "true", "sample": "genuine_en_enrol.wav"})
    assert r.status_code == 200 and r.json()["voiceprint_dims"] == 192
    for channel in ("as_is", "g711a"):
        clone = analyze(real, "clone_en_call.wav", channel=channel, use_asr="false", simulate_handshake="true")
        assert clone["speaker_matches"][0]["contact"] == "Rohan" and clone["speaker_matches"][0]["match"], channel
        assert clone["handshake"]["verdict"] == "not_this_device" and clone["decision"]["tier"] == "high"
    amr = analyze(real, "clone_en_call.wav", channel="amr_nb", use_asr="false", simulate_handshake="true")
    assert amr["decision"]["tier"] == "high" and amr["summary"]["audio_risk"] >= 70          # caught by the detector
    assert amr["handshake"] is None or amr["speaker_matches"][0]["match"]                    # no match -> nobody is asked
    same_person = analyze(real, "genuine_en_call.wav", channel="amr_nb", use_asr="false")
    assert same_person["speaker_matches"][0]["match"] and same_person["summary"]["audio_risk"] < 40
    other = analyze(real, "genuine_hi.wav", use_asr="false")
    assert not other["speaker_matches"][0]["match"]


def test_warm_up_reports_ready(real):
    from vaanikavach.api.engine import get_engine

    assert get_engine().warm_up(asr=True)["recognisers"] == ["en", "hi", "mr"]
    assert real.get("/v1/ready").json()["models_loaded"] is True
