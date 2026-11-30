"""Phone-channel simulation: narrow-band codecs, packet loss and noise.

Every condition takes and returns mono float32 audio at 16 kHz so that the
detector always sees the same input format, as it would after a media gateway
up-samples call audio.

Codecs: AMR-NB (the 2G/3G mobile voice codec) at 12.2 and 4.75 kbit/s through
sox, and G.711 A-law/mu-law, GSM full-rate, G.726, narrow-band Opus and Speex
through ffmpeg. AMR-WB (VoLTE) encoding is not available in the sox/ffmpeg
builds used here and is listed as pending in the README.
"""
from __future__ import annotations

import subprocess

import numpy as np

from .config import SAMPLE_RATE

# name -> (ffmpeg encoder args, container, sample rate inside the codec)
CODECS: dict[str, tuple[list[str], str, int]] = {
    "g711a": (["-c:a", "pcm_alaw"], "wav", 8000),
    "g711u": (["-c:a", "pcm_mulaw"], "wav", 8000),
    "gsm": (["-c:a", "libgsm", "-b:a", "13k"], "gsm", 8000),
    "g726": (["-c:a", "g726", "-b:a", "32k"], "wav", 8000),
    "opus_nb": (["-c:a", "libopus", "-b:a", "8k", "-application", "voip"], "ogg", 8000),
    "speex_nb": (["-c:a", "libspeex", "-b:a", "8k"], "ogg", 8000),
}
# AMR-NB modes (sox -C): 7 = 12.2 kbit/s, 0 = 4.75 kbit/s
AMR_MODES = {"amr_nb": 7, "amr_nb_low": 0}
CONDITIONS = ["clean", *AMR_MODES, *CODECS]


def _run(args: list[str], data: bytes) -> bytes:
    p = subprocess.run(["ffmpeg", "-v", "error", *args], input=data, capture_output=True)
    if p.returncode != 0:
        raise RuntimeError(p.stderr.decode(errors="ignore")[:300])
    return p.stdout


def _amr_nb(wav: np.ndarray, mode: int, sr: int) -> np.ndarray:
    raw = np.asarray(wav, dtype=np.float32).tobytes()
    pcm = ["-t", "raw", "-e", "floating-point", "-b", "32", "-c", "1", "-r", str(sr)]
    enc = subprocess.run(["sox", "-V1", *pcm, "-", "-r", "8000", "-t", "amr-nb", "-C", str(mode), "-"],
                         input=raw, capture_output=True)
    if enc.returncode != 0:
        raise RuntimeError(enc.stderr.decode(errors="ignore")[:300])
    dec = subprocess.run(["sox", "-V1", "-t", "amr-nb", "-", *pcm, "-"], input=enc.stdout, capture_output=True)
    if dec.returncode != 0:
        raise RuntimeError(dec.stderr.decode(errors="ignore")[:300])
    return np.frombuffer(dec.stdout, dtype=np.float32).copy()


def _fit(out: np.ndarray, n: int) -> np.ndarray:
    return out[:n] if len(out) >= n else np.pad(out, (0, n - len(out)))


def apply_codec(wav: np.ndarray, codec: str, sr: int = SAMPLE_RATE) -> np.ndarray:
    """Encode with ``codec`` at its native rate, decode, and return at ``sr``."""
    if codec == "clean":
        return wav
    if codec in AMR_MODES:
        return _fit(_amr_nb(wav, AMR_MODES[codec], sr), len(wav))
    enc, container, codec_sr = CODECS[codec]
    raw = np.asarray(wav, dtype=np.float32).tobytes()
    coded = _run(["-f", "f32le", "-ar", str(sr), "-ac", "1", "-i", "pipe:0",
                  "-ar", str(codec_sr), "-ac", "1", *enc, "-f", container, "pipe:1"], raw)
    back = _run(["-f", container, "-i", "pipe:0", "-f", "f32le", "-ar", str(sr), "-ac", "1", "pipe:1"], coded)
    out = np.frombuffer(back, dtype=np.float32).copy()
    return _fit(out, len(wav))  # codecs add a few ms of delay/padding


def packet_loss(wav: np.ndarray, rate: float, rng: np.random.Generator, sr: int = SAMPLE_RATE,
                frame_ms: int = 20) -> np.ndarray:
    """Drop 20 ms frames at random and fill them with silence (no concealment)."""
    if rate <= 0:
        return wav
    out = wav.copy()
    n = int(sr * frame_ms / 1000)
    for i in range(0, len(out) - n + 1, n):
        if rng.random() < rate:
            out[i:i + n] = 0.0
    return out


def add_noise(wav: np.ndarray, snr_db: float, rng: np.random.Generator,
              noise: np.ndarray | None = None) -> np.ndarray:
    """Add ``noise`` (or pink-ish noise if none is given) at the requested SNR."""
    if noise is None or len(noise) < 16:
        white = rng.standard_normal(len(wav)).astype(np.float32)
        noise = np.cumsum(white) * 0.02 + white * 0.5  # mix of brown and white
        noise = (noise - noise.mean()).astype(np.float32)
    if len(noise) < len(wav):
        noise = np.tile(noise, int(np.ceil(len(wav) / len(noise))))
    start = int(rng.integers(0, len(noise) - len(wav) + 1))
    noise = noise[start:start + len(wav)]
    p_sig = float(np.mean(wav ** 2)) + 1e-12
    p_noise = float(np.mean(noise ** 2)) + 1e-12
    gain = np.sqrt(p_sig / (p_noise * 10 ** (snr_db / 10)))
    return (wav + gain * noise).astype(np.float32)


def simulate_channel(wav: np.ndarray, condition: str, rng: np.random.Generator,
                     loss_rate: float = 0.0, snr_db: float | None = None,
                     noise: np.ndarray | None = None) -> np.ndarray:
    """Noise at the microphone, then the codec, then packet loss on the network."""
    out = wav
    if snr_db is not None:
        out = add_noise(out, snr_db, rng, noise)
    out = apply_codec(out, condition)
    out = packet_loss(out, loss_rate, rng)
    return np.clip(out, -1.0, 1.0).astype(np.float32)


def add_reverb(wav: np.ndarray, rt60_s: float, rng: np.random.Generator, sr: int = SAMPLE_RATE,
               wet: float = 0.35) -> np.ndarray:
    """Convolve with a synthetic room response (exponentially decaying noise)."""
    n = max(int(rt60_s * sr), 32)
    t = np.arange(n) / sr
    rir = rng.standard_normal(n) * np.exp(-6.9 * t / rt60_s)   # -60 dB at rt60
    rir[0] = 0.0
    rir = rir / (np.sqrt(np.sum(rir ** 2)) + 1e-9)
    tail = np.convolve(wav, rir)[: len(wav)]
    return ((1 - wet) * wav + wet * tail).astype(np.float32)


def rms_normalise(wav: np.ndarray, target_db: float = -25.0) -> np.ndarray:
    """Scale to a fixed RMS level so loudness carries no class information."""
    rms = float(np.sqrt(np.mean(wav ** 2))) + 1e-9
    out = wav * (10 ** (target_db / 20) / rms)
    peak = float(np.max(np.abs(out)))
    return (out / peak * 0.99 if peak > 0.99 else out).astype(np.float32)
