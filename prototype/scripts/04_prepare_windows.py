"""Stage A of feature extraction: turn every manifest clip into 2-second analysis
windows under controlled channel conditions, and compute prosody features.

What is done to avoid easy shortcuts between genuine field recordings and clean
TTS output (see README, "Shortcut controls"):
  * leading/trailing silence is trimmed from every clip;
  * every window is RMS-normalised to the same level;
  * synthetic clips often get a real-room noise bed (taken from non-speech parts
    of FLEURS recordings) and synthetic reverberation;
  * most training windows, and the "phone" test condition, pass through a
    telephone codec with random packet loss.

Each window is also stored a second time after one more pass through a
low-bit-rate AMR-NB codec (its "codec twin"), for the re-compression experiment.

Output: $VK_DATA/windows/<split>_<shard>.npz with int16 audio, the codec twin,
prosody features and per-window metadata.
"""
from __future__ import annotations

import sys
from pathlib import Path as _P

sys.path.insert(0, str(_P(__file__).resolve().parents[1]))  # run from anywhere

import argparse
import csv
import glob
import hashlib
import os
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np

from vaanikavach.audio import load_audio, speech_mask
from vaanikavach.config import DATA_DIR, SAMPLE_RATE
from vaanikavach.features import prosody
from vaanikavach.telephony import CONDITIONS, add_noise, add_reverb, apply_codec, packet_loss, rms_normalise

WIN = 2 * SAMPLE_RATE
CODECS = [c for c in CONDITIONS if c != "clean"]
SHARD = 600  # clips per shard
TWIN_CODEC = "amr_nb_low"


def trim(wav: np.ndarray) -> np.ndarray:
    import librosa

    out, _ = librosa.effects.trim(wav, top_db=35, frame_length=512, hop_length=128)
    return out if len(out) >= SAMPLE_RATE else wav


def build_noise_bank(lang_split: str, seed: int, seconds: float = 90.0) -> np.ndarray:
    """Concatenate non-speech stretches (>= 0.3 s) of genuine FLEURS recordings."""
    files = sorted(glob.glob(str(DATA_DIR / "fleurs" / lang_split / "*.wav")))
    rng = np.random.default_rng(seed)
    rng.shuffle(files)
    parts, total = [], 0
    for f in files[:400]:
        wav = load_audio(f)
        mask = speech_mask(wav, mode=3)
        n = int(SAMPLE_RATE * 0.03)
        run = 0
        for i, is_speech in enumerate(np.append(mask, True)):
            if not is_speech:
                run += 1
                continue
            if run >= 10:
                seg = wav[(i - run) * n: i * n]
                if np.sqrt(np.mean(seg ** 2)) > 1e-5:
                    parts.append(seg)
                    total += len(seg)
            run = 0
        if total >= seconds * SAMPLE_RATE:
            break
    return np.concatenate(parts).astype(np.float32) if parts else np.zeros(SAMPLE_RATE, np.float32)


_BANKS: dict[str, np.ndarray] = {}


def bank(name: str) -> np.ndarray:
    if name not in _BANKS:
        path = DATA_DIR / "windows" / f"noise_{name}.npy"
        _BANKS[name] = np.load(path)
    return _BANKS[name]


def seed_of(*parts) -> int:
    return int(hashlib.sha256("|".join(map(str, parts)).encode()).hexdigest()[:8], 16)


def process_clip(row: dict) -> list[dict]:
    """Return one record per analysis window of this clip."""
    try:
        wav = trim(load_audio(row["path"]))
    except Exception as e:
        return [{"error": f"{row['clip_id']}: {e}"}]
    is_spoof, is_test = row["label"] == "1", row["split"] == "test"
    is_tts = row["source"] in ("mms", "piper", "kokoro")
    rng = np.random.default_rng(seed_of(row["clip_id"], "base"))
    # one segment of up to 4 s per clip (random position for long recordings)
    seg_len = min(len(wav), 4 * SAMPLE_RATE)
    start = int(rng.integers(0, len(wav) - seg_len + 1))
    seg = wav[start:start + seg_len]
    if len(seg) < WIN:
        seg = np.pad(seg, (0, WIN - len(seg)))

    if is_test:
        views = ["clean", "phone"]
    elif row["source"] == "asvspoof19" and row["split"] == "train":
        views = ["aug0"]                      # 3,000 English clips: one view each is enough
    else:
        views = ["aug0", "aug1"]
    test_start = int(rng.integers(0, len(seg) - WIN + 1))   # same position for both test views
    out = []
    for view in views:
        r = np.random.default_rng(seed_of(row["clip_id"], view))
        x, codec, loss, snr, rt60 = seg.copy(), "clean", 0.0, np.nan, 0.0
        noise_bank = bank("test" if is_test else "train")
        if is_test:
            if view == "phone":
                codec = CODECS[int(r.integers(len(CODECS)))]
                loss = float(r.uniform(0.0, 0.05))
                if is_tts and r.random() < 0.5:           # attacker hides TTS in room sound
                    snr, rt60 = float(r.uniform(15, 30)), float(r.uniform(0.15, 0.5))
        else:
            if r.random() < 0.65:
                codec = CODECS[int(r.integers(len(CODECS)))]
                loss = float(r.uniform(0.0, 0.05)) if r.random() < 0.7 else 0.0
            if (is_tts and r.random() < 0.7) or (not is_tts and r.random() < 0.15):
                snr = float(r.uniform(12, 35))
            if (is_tts and r.random() < 0.5) or (not is_tts and r.random() < 0.1):
                rt60 = float(r.uniform(0.15, 0.6))
        if rt60 > 0:
            x = add_reverb(x, rt60, r)
        if not np.isnan(snr):
            x = add_noise(x, snr, r, noise_bank)
        x = rms_normalise(x)
        if codec != "clean":
            x = apply_codec(x, codec)
        x = packet_loss(x, loss, r)
        x = rms_normalise(x)
        # one 2-s window per view: same position for both test views, random for training
        s0 = test_start if is_test else int(r.integers(0, len(x) - WIN + 1))
        w = x[s0:s0 + WIN]
        # "codec twin": the same window pushed once more through a low-bit-rate AMR-NB codec
        twin = rms_normalise(apply_codec(w, TWIN_CODEC))
        out.append({
            "clip_id": row["clip_id"], "view": view, "codec": codec, "loss": loss, "snr": snr, "rt60": rt60,
            "audio": (np.clip(w, -1, 1) * 32767).astype(np.int16),
            "twin": (np.clip(twin, -1, 1) * 32767).astype(np.int16),
            "prosody": prosody.extract(w),
        })
    return out


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--workers", type=int, default=4)
    ap.add_argument("--splits", default="dev,train,test")
    ap.add_argument("--limit", type=int, default=None)
    ap.add_argument("--tag", choices=["real", "synth"], required=True,
                    help="real = ASVspoof + FLEURS clips; synth = MMS/Piper/Kokoro clips")
    a = ap.parse_args()
    sources = {"real": {"asvspoof19", "fleurs"}, "synth": {"mms", "piper", "kokoro"}}[a.tag]
    out_dir = DATA_DIR / "windows"
    out_dir.mkdir(parents=True, exist_ok=True)
    for name, src, seed in (("train", "hi_in/train", 1), ("test", "te_in/dev", 2)):
        p = out_dir / f"noise_{name}.npy"
        if not p.exists():
            np.save(p, build_noise_bank(src, seed))
            print("noise bank", name, f"{len(np.load(p)) / SAMPLE_RATE:.0f} s", flush=True)

    rows = list(csv.DictReader(open(DATA_DIR / "manifest.tsv", encoding="utf8"), delimiter="\t"))
    for split in a.splits.split(","):
        clips = [r for r in rows if r["split"] == split and r["source"] in sources][: a.limit]
        for si in range(0, len(clips), SHARD):
            path = out_dir / f"{split}_{a.tag}_{si // SHARD:03d}.npz"
            if path.exists():
                continue
            with ProcessPoolExecutor(a.workers) as ex:
                recs = [r for rs in ex.map(process_clip, clips[si:si + SHARD], chunksize=8) for r in rs]
            errs = [r["error"] for r in recs if "error" in r]
            recs = [r for r in recs if "error" not in r]
            np.savez(path,
                     audio=np.stack([r["audio"] for r in recs]),
                     twin=np.stack([r["twin"] for r in recs]),
                     prosody=np.stack([r["prosody"] for r in recs]),
                     clip_id=np.array([r["clip_id"] for r in recs]),
                     view=np.array([r["view"] for r in recs]),
                     codec=np.array([r["codec"] for r in recs]),
                     loss=np.array([r["loss"] for r in recs], dtype=np.float32),
                     snr=np.array([r["snr"] for r in recs], dtype=np.float32),
                     rt60=np.array([r["rt60"] for r in recs], dtype=np.float32))
            print(f"{path.name}: {len(recs)} windows, {len(errs)} errors {errs[:2]}", flush=True)


if __name__ == "__main__":
    os.environ.setdefault("OMP_NUM_THREADS", "1")
    main()
