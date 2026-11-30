"""Audio loading, voice-activity detection and sliding windows."""
from __future__ import annotations

import io
import subprocess
from dataclasses import dataclass
from pathlib import Path

import numpy as np
import soundfile as sf
import webrtcvad

from .config import HOP_S, SAMPLE_RATE, WINDOW_S


def load_audio(src: str | Path | bytes, sr: int = SAMPLE_RATE) -> np.ndarray:
    """Decode any audio file (or bytes) to mono float32 at ``sr`` Hz.

    libsndfile handles wav/flac/ogg directly; everything else (mp3, m4a, opus,
    amr, webm voice notes) goes through ffmpeg.
    """
    data = src if isinstance(src, bytes) else Path(src).read_bytes()
    try:
        wav, file_sr = sf.read(io.BytesIO(data), dtype="float32", always_2d=True)
        wav = wav.mean(axis=1)
        if file_sr != sr:
            wav = _resample(wav, file_sr, sr)
        return np.ascontiguousarray(wav, dtype=np.float32)
    except Exception:
        return _ffmpeg_decode(data, sr)


def _resample(wav: np.ndarray, src_sr: int, dst_sr: int) -> np.ndarray:
    from scipy.signal import resample_poly
    from math import gcd

    g = gcd(src_sr, dst_sr)
    return resample_poly(wav, dst_sr // g, src_sr // g).astype(np.float32)


def _ffmpeg_decode(data: bytes, sr: int) -> np.ndarray:
    proc = subprocess.run(
        ["ffmpeg", "-v", "error", "-i", "pipe:0", "-f", "f32le", "-ac", "1", "-ar", str(sr), "pipe:1"],
        input=data, capture_output=True,
    )
    if proc.returncode != 0 or not proc.stdout:
        raise ValueError(f"could not decode audio: {proc.stderr.decode(errors='ignore')[:200]}")
    return np.frombuffer(proc.stdout, dtype=np.float32).copy()


def peak_normalise(wav: np.ndarray, peak: float = 0.9) -> np.ndarray:
    m = float(np.max(np.abs(wav))) if wav.size else 0.0
    return wav if m < 1e-6 else (wav * (peak / m)).astype(np.float32)


def speech_mask(wav: np.ndarray, sr: int = SAMPLE_RATE, frame_ms: int = 30, mode: int = 2) -> np.ndarray:
    """Per-frame boolean speech decisions from WebRTC VAD (30 ms frames)."""
    vad = webrtcvad.Vad(mode)
    n = int(sr * frame_ms / 1000)
    pcm = (np.clip(wav, -1, 1) * 32767).astype(np.int16)
    frames = len(pcm) // n
    out = np.zeros(frames, dtype=bool)
    for i in range(frames):
        out[i] = vad.is_speech(pcm[i * n:(i + 1) * n].tobytes(), sr)
    return out


def speech_ratio(wav: np.ndarray, sr: int = SAMPLE_RATE) -> float:
    m = speech_mask(wav, sr)
    return float(m.mean()) if m.size else 0.0


@dataclass
class Window:
    index: int
    start_s: float
    end_s: float
    samples: np.ndarray
    speech_ratio: float


def sliding_windows(wav: np.ndarray, sr: int = SAMPLE_RATE, window_s: float = WINDOW_S,
                    hop_s: float = HOP_S, min_speech: float = 0.0) -> list[Window]:
    """Cut audio into overlapping windows. Short clips give one zero-padded window."""
    n, h = int(window_s * sr), int(hop_s * sr)
    if len(wav) < n:
        wav = np.pad(wav, (0, n - len(wav)))
    out: list[Window] = []
    for i, start in enumerate(range(0, len(wav) - n + 1, h)):
        seg = wav[start:start + n]
        ratio = speech_ratio(seg, sr)
        if ratio >= min_speech:
            out.append(Window(i, start / sr, (start + n) / sr, seg, ratio))
    return out
