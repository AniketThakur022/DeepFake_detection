import io
import os
import sys
from pathlib import Path

import numpy as np
import pytest
import soundfile as sf

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

# Settings for the test process (read once when vaanikavach.api is first imported).
ADMIN_KEY = "test-admin-key-0123456789abcdefghij"
os.environ.setdefault("VK_DATABASE_URL", "sqlite://")
os.environ.setdefault("VK_ADMIN_API_KEY", ADMIN_KEY)
os.environ.setdefault("VK_RATE_PER_MINUTE", "100000")
os.environ.setdefault("VK_REGISTER_PER_HOUR", "100000")
os.environ.setdefault("VK_REDIS_URL", "")


def speechlike(f0: float = 140.0, seconds: float = 2.0, bright: float = 0.0, seed: int = 0) -> np.ndarray:
    """A harmonic, amplitude-modulated signal with enough structure for codecs, Praat and the VAD.
    ``bright`` adds high-frequency energy (the fake detector reads it as "synthetic")."""
    sr = 16_000
    t = np.arange(int(seconds * sr)) / sr
    f = f0 + 0.14 * f0 * np.sin(2 * np.pi * 2.5 * t)
    phase = 2 * np.pi * np.cumsum(f) / sr
    x = sum(np.sin(k * phase) / k for k in range(1, 12))
    x = x + bright * sum(np.sin(k * phase) for k in range(14, 30))
    env = 0.55 + 0.45 * np.sin(2 * np.pi * 3.0 * t) ** 2
    rng = np.random.default_rng(seed)
    return (0.2 * x * env / np.max(np.abs(x)) + 0.001 * rng.standard_normal(len(t))).astype(np.float32)


def wav_bytes(x: np.ndarray, sr: int = 16_000) -> bytes:
    buf = io.BytesIO()
    sf.write(buf, x, sr, format="WAV", subtype="PCM_16")
    return buf.getvalue()


@pytest.fixture(scope="session")
def tone_speechlike():
    return speechlike()


# ------------------------------------------------------------------------------------ fake engine
class FakeEngine:
    """Stands in for the real models: deterministic scores from simple signal statistics."""
    loaded = True

    def __init__(self):
        from vaanikavach.detector import Detector

        class FakeDetector(Detector):
            def __init__(self):
                self.speaker_threshold = 0.9

            def score_batch(self, windows, want_voiceprint=False):
                spec = np.abs(np.fft.rfft(windows, axis=1)) ** 2
                freqs = np.fft.rfftfreq(windows.shape[1], 1 / 16_000)
                bright = spec[:, freqs > 2000].sum(1) / (spec.sum(1) + 1e-9)
                risk = np.clip(bright * 400.0, 0, 100)                       # more high-frequency energy -> "synthetic"
                out = {"spectral": risk / 100, "prosody": risk / 100, "risk": risk, "ms_spectral": 1.0, "ms_prosody": 1.0}
                if want_voiceprint:
                    bands = np.add.reduceat(spec[:, :1920], np.arange(0, 1920, 10), axis=1)   # 192 coarse bands up to 960 Hz
                    v = np.log1p(bands)
                    v = v - v.mean(1, keepdims=True)
                    out["voiceprint"] = v / (np.linalg.norm(v, axis=1, keepdims=True) + 1e-9)
                    out["ms_speaker"] = 1.0
                return out

        self.detector = FakeDetector()
        self.text = ""          # what the fake speech recogniser "hears"
        self.language = "hi"

    def transcribe(self, wav, language):
        return self.text, language or self.language

    def warm_up(self, asr=True):
        return {"seconds": 0.0, "asr": asr}


@pytest.fixture
def engine():
    from vaanikavach.api import engine as eng

    fake = FakeEngine()
    old = eng.ENGINE
    eng.set_engine(fake)
    yield fake
    eng.set_engine(old)


@pytest.fixture
def make_client(engine):
    """Factory for a TestClient on a fresh in-memory database, optionally with extra settings."""
    from fastapi.testclient import TestClient

    opened = []

    def _make(**env):
        from vaanikavach import api

        saved = {k: os.environ.get(k) for k in env}
        os.environ.update({k: str(v) for k, v in env.items()})
        api.reset_for_tests()
        c = TestClient(api.create_app())
        c.__enter__()
        opened.append((c, saved))
        return c

    yield _make
    from vaanikavach import api

    for c, saved in reversed(opened):
        c.__exit__(None, None, None)
        for k, v in saved.items():
            os.environ.pop(k, None) if v is None else os.environ.__setitem__(k, v)
    api.reset_for_tests()


@pytest.fixture
def client(make_client):
    return make_client()


@pytest.fixture
def admin():
    return {"X-API-Key": ADMIN_KEY}
