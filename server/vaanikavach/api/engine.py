"""The heavy parts (detector, speech recognisers) behind one replaceable object.

Tests swap ``ENGINE`` for a fake so that API logic can be tested in milliseconds without
downloading several GB of models.
"""
from __future__ import annotations

import threading
import time

import numpy as np

from ..context import Policy, decide, spot_keywords
from ..settings import get_settings
from ..telephony import apply_codec


class Engine:
    """Lazy holder of the real models. One instance per process."""

    def __init__(self) -> None:
        self._detector = None
        self._lock = threading.Lock()

    @property
    def detector(self):
        if self._detector is None:
            with self._lock:
                if self._detector is None:
                    from ..detector import Detector

                    self._detector = Detector()
        return self._detector

    @property
    def loaded(self) -> bool:
        return self._detector is not None

    def transcribe(self, wav: np.ndarray, language: str | None):
        from ..context import transcribe

        return transcribe(wav, language)

    def warm_up(self, asr: bool = True) -> dict:
        """Load every model and run it once (first-run downloads happen here).

        Each speech recogniser is asked for by language: with automatic language detection the test
        signal would pick only one of them, and the others would be missing when a real call needs them."""
        from ..config import INDIC_ASR

        t0 = time.time()
        x = (0.1 * np.sin(2 * np.pi * 140 * np.arange(32000) / 16000)).astype(np.float32)
        self.detector.score_batch(x[None], want_voiceprint=True)
        recognisers = []
        if asr:
            for lang in ("en", *INDIC_ASR):
                self.transcribe(np.tile(x, 2), lang)
                recognisers.append(lang)
        return {"seconds": round(time.time() - t0, 1), "asr": asr, "recognisers": recognisers}


ENGINE = Engine()


def get_engine():
    return ENGINE


def set_engine(e) -> None:
    global ENGINE
    ENGINE = e


def keywords_for(wav: np.ndarray, language: str | None, want_transcript: bool) -> dict:
    if not get_settings().enable_asr:
        return {"available": False, "categories": {}, "reason": "keyword spotting is disabled on this server"}
    t0 = time.perf_counter()
    try:
        text, lang = get_engine().transcribe(wav, language or None)
    except Exception as e:  # recogniser missing or failed: say so, never invent keywords
        return {"available": False, "error": f"{type(e).__name__}: {e}", "categories": {}}
    out = {"available": True, "language": lang, "categories": spot_keywords(text),
           "ms": round((time.perf_counter() - t0) * 1000)}
    if want_transcript:
        out["transcript"] = text
    return out


def analyze_audio(wav: np.ndarray, *, channel: str, contacts: dict[str, np.ndarray], use_asr: bool,
                  want_transcript: bool, language: str | None) -> dict:
    """Detector + keywords + speaker matching for one recording. Pure computation, no storage."""
    det = get_engine().detector
    if channel not in ("as_is", "clean"):
        wav = apply_codec(wav, channel)
    res = det.analyze(wav, want_voiceprint=bool(contacts))
    kw = keywords_for(wav, language, want_transcript) if use_asr else {"available": False, "categories": {}}
    matches = det.match_contacts(det.clip_voiceprint(res["windows"]), contacts)
    return {"summary": res["summary"], "windows": [w.to_json() for w in res["windows"]], "keywords": kw,
            "speaker_matches": matches}


def decision_for(audio_risk: float | None, keywords: dict, policy: Policy, *, unknown_number: bool,
                 voice_match: str | None, handshake_verdict: str | None) -> dict:
    d = decide(audio_risk if audio_risk is not None else 0.0, keywords, policy, unknown_number=unknown_number,
               voice_match=voice_match, handshake_verdict=handshake_verdict)
    if audio_risk is None:
        d.reasons.insert(0, "no window contained enough speech to score")
    return d.to_json()
