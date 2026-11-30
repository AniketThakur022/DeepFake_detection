"""Prosody / voice-quality branch: pitch, jitter, shimmer, harmonicity, pauses.

All features are computed with Praat (through parselmouth) on one analysis
window. Unvoiced or silent windows give NaN for pitch-based features; the
gradient-boosting classifier used downstream handles missing values natively.
"""
from __future__ import annotations

import numpy as np
import parselmouth
from parselmouth.praat import call

from ..config import SAMPLE_RATE

FEATURES = [
    "f0_mean_st", "f0_std_st", "f0_range_st", "f0_slope_st_s", "f0_delta_abs_st", "voiced_frac", "voiced_runs",
    "jitter_local", "jitter_rap", "shimmer_local", "shimmer_apq3", "hnr_db",
    "intensity_std_db", "pause_frac", "longest_pause_s", "pause_count", "pause_floor_db",
    "spectral_tilt_db", "cpp_like",
]


def _safe(fn, default=np.nan):
    try:
        v = fn()
        return float(v) if v is not None and np.isfinite(v) else default
    except Exception:
        return default


def extract(window: np.ndarray, sr: int = SAMPLE_RATE) -> np.ndarray:
    snd = parselmouth.Sound(window.astype(np.float64), sampling_frequency=sr)
    out = dict.fromkeys(FEATURES, np.nan)

    pitch = snd.to_pitch(time_step=0.01, pitch_floor=60.0, pitch_ceiling=500.0)
    f0 = pitch.selected_array["frequency"]
    voiced = f0 > 0
    out["voiced_frac"] = float(voiced.mean()) if f0.size else 0.0
    out["voiced_runs"] = float(np.sum(np.diff(voiced.astype(int)) == 1) + (1 if voiced.size and voiced[0] else 0))
    if voiced.sum() >= 5:
        st = 12 * np.log2(f0[voiced] / 100.0)          # semitones re 100 Hz
        t = np.arange(len(f0))[voiced] * 0.01
        out["f0_mean_st"] = float(st.mean())
        out["f0_std_st"] = float(st.std())
        out["f0_range_st"] = float(np.percentile(st, 95) - np.percentile(st, 5))
        out["f0_slope_st_s"] = float(np.polyfit(t, st, 1)[0])
        consecutive = voiced[1:] & voiced[:-1]
        if consecutive.any():
            d = np.abs(np.diff(12 * np.log2(np.where(voiced, f0, 100.0) / 100.0)))[consecutive]
            out["f0_delta_abs_st"] = float(d.mean())
        pp = call(snd, "To PointProcess (periodic, cc)", 60.0, 500.0)
        out["jitter_local"] = _safe(lambda: call(pp, "Get jitter (local)", 0, 0, 0.0001, 0.02, 1.3))
        out["jitter_rap"] = _safe(lambda: call(pp, "Get jitter (rap)", 0, 0, 0.0001, 0.02, 1.3))
        out["shimmer_local"] = _safe(lambda: call([snd, pp], "Get shimmer (local)", 0, 0, 0.0001, 0.02, 1.3, 1.6))
        out["shimmer_apq3"] = _safe(lambda: call([snd, pp], "Get shimmer (apq3)", 0, 0, 0.0001, 0.02, 1.3, 1.6))
        out["hnr_db"] = _safe(lambda: call(snd.to_harmonicity_cc(0.01, 60.0, 0.1, 1.0), "Get mean", 0, 0))

    intensity = snd.to_intensity(minimum_pitch=100.0, time_step=0.01)
    db = intensity.values[0]
    if db.size:
        speech_level = np.percentile(db, 90)
        out["intensity_std_db"] = float(db.std())
        silent = db < speech_level - 25.0               # 25 dB below the loud frames
        out["pause_frac"] = float(silent.mean())
        runs, cur = [], 0
        for s in silent:
            if s:
                cur += 1
            elif cur:
                runs.append(cur)
                cur = 0
        if cur:
            runs.append(cur)
        long_runs = [r for r in runs if r >= 10]        # pauses of at least 100 ms
        out["pause_count"] = float(len(long_runs))
        out["longest_pause_s"] = float(max(runs) * 0.01) if runs else 0.0
        out["pause_floor_db"] = float(np.percentile(db, 5) - speech_level)

    spec = np.abs(np.fft.rfft(window * np.hanning(len(window)))) ** 2 + 1e-12
    freqs = np.fft.rfftfreq(len(window), 1 / sr)
    lo = spec[(freqs >= 100) & (freqs < 1000)].mean()
    hi = spec[(freqs >= 1000) & (freqs < 3400)].mean()
    out["spectral_tilt_db"] = float(10 * np.log10(hi / lo))
    # cepstral-peak prominence proxy: peak of the real cepstrum in the pitch range
    ceps = np.fft.irfft(np.log(spec))
    q_lo, q_hi = int(sr / 500), int(sr / 60)
    seg = ceps[q_lo:q_hi]
    out["cpp_like"] = float(seg.max() - seg.mean()) if seg.size else np.nan
    return np.array([out[k] for k in FEATURES], dtype=np.float32)
