"""The detection core: 2-second windows -> branch scores -> fused, calibrated risk.

Branches
  spectral  truncated XLS-R embedding -> standardise -> logistic regression
  prosody   Praat features (pitch, jitter, shimmer, pauses) -> gradient boosting
  speaker   ECAPA-TDNN voiceprint, compared with enrolled protected contacts
            (used by the context engine and the handshake, not by the fusion)

The fused log-odds are mapped to the 0-100 Synthetic-Voice Risk Score and
smoothed across windows with an exponential moving average.
"""
from __future__ import annotations

import time
from dataclasses import dataclass, field

import joblib
import numpy as np

from .audio import sliding_windows
from .config import HOP_S, MODEL_DIR, SAMPLE_RATE, WINDOW_S
from .features import prosody, speaker, ssl
from .telephony import rms_normalise

MIN_SPEECH = 0.30      # windows with less speech than this are not scored
EMA_ALPHA = 0.5        # weight of the newest window in the smoothed score


def _sigmoid(x):
    return 1.0 / (1.0 + np.exp(-x))


def _logit(p):
    p = np.clip(p, 1e-6, 1 - 1e-6)
    return np.log(p / (1 - p))


@dataclass
class WindowScore:
    index: int
    start_s: float
    end_s: float
    speech_ratio: float
    scored: bool
    spectral: float | None = None      # probability-like, 0-1
    prosody: float | None = None       # probability-like, 0-1
    risk: float | None = None          # fused, 0-100
    smoothed_risk: float | None = None
    voiceprint: np.ndarray | None = field(default=None, repr=False)

    def to_json(self) -> dict:
        r = lambda v, n=1: None if v is None else round(float(v), n)  # noqa: E731
        return {"index": self.index, "start_s": r(self.start_s, 2), "end_s": r(self.end_s, 2),
                "speech_ratio": r(self.speech_ratio, 2), "scored": self.scored, "spectral": r(self.spectral, 3),
                "prosody": r(self.prosody, 3), "risk": r(self.risk), "smoothed_risk": r(self.smoothed_risk)}


class Detector:
    def __init__(self, bundle_path=None) -> None:
        self.bundle = joblib.load(bundle_path or MODEL_DIR / "detector.joblib")
        b = self.bundle
        self.layer_index = int(b["ssl_layer_index"])
        self.speaker_threshold = float(b.get("speaker_threshold_cosine", 0.4))

    # ------------------------------------------------------------------ scoring
    def score_batch(self, windows: np.ndarray, want_voiceprint: bool = False) -> dict[str, np.ndarray]:
        """``windows``: (n, 2 s * 16 kHz) float32. Returns per-window arrays and timings (ms)."""
        b = self.bundle
        x = np.stack([rms_normalise(w) for w in windows])
        t0 = time.perf_counter()
        emb = ssl.embed(x)[:, self.layer_index]
        spec_logit = ((emb - b["spec_mean"]) / b["spec_scale"]) @ b["spec_coef"] + b["spec_bias"]
        t1 = time.perf_counter()
        feats = np.stack([prosody.extract(w) for w in x])
        pros_logit = _logit(b["prosody_model"].predict_proba(feats)[:, 1])
        t2 = time.perf_counter()
        fused = b["fusion_coef"][0] * spec_logit + b["fusion_coef"][1] * pros_logit + b["fusion_bias"]
        out = {
            "spectral": _sigmoid(b["spec_cal_coef"] * spec_logit + b["spec_cal_bias"]),
            "prosody": _sigmoid(pros_logit),
            "risk": 100.0 * _sigmoid(fused),
            "ms_spectral": (t1 - t0) * 1000 / len(x), "ms_prosody": (t2 - t1) * 1000 / len(x),
        }
        if want_voiceprint:
            t3 = time.perf_counter()
            out["voiceprint"] = speaker.embed(x)
            out["ms_speaker"] = (time.perf_counter() - t3) * 1000 / len(x)
        return out

    def analyze(self, wav: np.ndarray, want_voiceprint: bool = False, batch: int = 8) -> dict:
        """Score a whole clip. Returns per-window scores and a summary."""
        t0 = time.perf_counter()
        wins = sliding_windows(wav, SAMPLE_RATE, WINDOW_S, HOP_S)
        scores = [WindowScore(w.index, w.start_s, w.end_s, w.speech_ratio, w.speech_ratio >= MIN_SPEECH) for w in wins]
        todo = [i for i, s in enumerate(scores) if s.scored]
        timing = {"ms_spectral": [], "ms_prosody": [], "ms_speaker": []}
        for k in range(0, len(todo), batch):
            idx = todo[k:k + batch]
            res = self.score_batch(np.stack([wins[i].samples for i in idx]), want_voiceprint)
            for j, i in enumerate(idx):
                scores[i].spectral, scores[i].prosody = float(res["spectral"][j]), float(res["prosody"][j])
                scores[i].risk = float(res["risk"][j])
                if want_voiceprint:
                    scores[i].voiceprint = res["voiceprint"][j]
            for key in timing:
                if key in res:
                    timing[key].append(res[key])
        ema = None
        for s in scores:
            if s.scored:
                ema = s.risk if ema is None else EMA_ALPHA * s.risk + (1 - EMA_ALPHA) * ema
            s.smoothed_risk = ema
        scored = [s for s in scores if s.scored]
        risks = np.array([s.risk for s in scored]) if scored else np.array([])
        summary = {
            "duration_s": round(len(wav) / SAMPLE_RATE, 2), "windows": len(scores), "scored_windows": len(scored),
            "audio_risk": round(float(np.mean(risks)), 1) if scored else None,
            "peak_risk": round(float(np.max(risks)), 1) if scored else None,
            "final_smoothed_risk": round(float(scored[-1].smoothed_risk), 1) if scored else None,
            "per_window_ms": {k.replace("ms_", ""): round(float(np.mean(v)), 1) for k, v in timing.items() if v},
            "total_ms": round((time.perf_counter() - t0) * 1000, 1),
        }
        return {"summary": summary, "windows": scores}

    # ------------------------------------------------------------------ speaker matching
    @staticmethod
    def clip_voiceprint(scores: list[WindowScore]) -> np.ndarray | None:
        vs = [s.voiceprint for s in scores if s.voiceprint is not None]
        if not vs:
            return None
        v = np.mean(vs, axis=0)
        return v / (np.linalg.norm(v) + 1e-9)

    def match_contacts(self, voiceprint: np.ndarray | None, contacts: dict[str, np.ndarray]) -> list[dict]:
        """Cosine similarity of the caller's voiceprint to each enrolled contact, best first."""
        if voiceprint is None:
            return []
        out = [{"contact": name, "similarity": round(float(np.dot(voiceprint, v)), 3),
                "match": bool(np.dot(voiceprint, v) >= self.speaker_threshold)} for name, v in contacts.items()]
        return sorted(out, key=lambda r: -r["similarity"])
