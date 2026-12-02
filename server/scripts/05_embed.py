"""Stage B of feature extraction: XLS-R embeddings for the prepared windows, plus
ECAPA voiceprints for ASVspoof windows (speaker experiment).

Embedding costs about 130 ms per window with PyTorch on a 4-core CPU (about 95 ms
with ONNX Runtime: set VK_SSL_ONNX to an export made by features.ssl.export_onnx), so:
  * training and dev clips contribute ONE augmented view each (view "aug0");
    test clips keep both views (clean and phone);
  * the codec-twin embedding (the window after one more AMR-NB pass) is computed
    for a fixed pseudo-random subset of clips only (TWIN_SHARE), which is what
    the re-compression experiment in 06_train_eval.py uses.

Input : $VK_DATA/windows/*.npz   (from 04_prepare_windows.py)
Output: $VK_DATA/feats/<same name>.npz         main embeddings
        $VK_DATA/feats_twin/<same name>.npz    twin embeddings for the subset
"""
from __future__ import annotations

import sys
from pathlib import Path as _P

sys.path.insert(0, str(_P(__file__).resolve().parents[1]))  # run from anywhere

import argparse
import glob
import hashlib
import time
from pathlib import Path

import numpy as np

from vaanikavach.config import DATA_DIR
from vaanikavach.features import speaker, ssl

BATCH = 16
TWIN_SHARE = {"train": 0.35, "dev": 0.60, "test": 0.30}   # share of clips that get a twin embedding


def in_twin_subset(clip_id: str, split: str) -> bool:
    h = int(hashlib.sha256(f"twin|{clip_id}".encode()).hexdigest()[:8], 16) / 0xFFFFFFFF
    return h < TWIN_SHARE[split]


def embed_all(x: np.ndarray) -> np.ndarray:
    return np.concatenate([ssl.embed(x[i:i + BATCH].astype(np.float32) / 32767.0).astype(np.float16)
                           for i in range(0, len(x), BATCH)]) if len(x) else np.zeros((0, len(ssl.POOL_LAYERS), ssl.DIM), np.float16)


def run(pattern: str) -> None:
    out_dir, twin_dir = DATA_DIR / "feats", DATA_DIR / "feats_twin"
    out_dir.mkdir(exist_ok=True)
    twin_dir.mkdir(exist_ok=True)
    files = sorted(glob.glob(str(DATA_DIR / "windows" / pattern)))
    files.sort(key=lambda f: 0 if Path(f).name.startswith("test") else 1 if Path(f).name.startswith("dev") else 2)
    # pass 1: main embeddings
    for f in files:
        out = out_dir / Path(f).name
        if out.exists():
            continue
        z = np.load(f)
        split = Path(f).name.split("_")[0]
        keep = np.ones(len(z["clip_id"]), bool) if split == "test" else (z["view"] == "aug0")
        idx = np.where(keep)[0]
        t0 = time.time()
        emb = embed_all(z["audio"][idx])
        is_asv = np.array([c.startswith("LA_") for c in z["clip_id"][idx]])
        spk = np.zeros((len(idx), 192), np.float16)
        if is_asv.any():
            a = z["audio"][idx[is_asv]].astype(np.float32) / 32767.0
            spk[is_asv] = np.concatenate([speaker.embed(a[i:i + BATCH]) for i in range(0, len(a), BATCH)]).astype(np.float16)
        np.savez(out, ssl=emb, spk=spk, row=idx, prosody=z["prosody"][idx], clip_id=z["clip_id"][idx], view=z["view"][idx],
                 codec=z["codec"][idx], loss=z["loss"][idx], snr=z["snr"][idx], rt60=z["rt60"][idx])
        dt = time.time() - t0
        print(f"{out.name}: {len(idx)} windows in {dt:.0f} s ({1000 * dt / max(len(idx), 1):.0f} ms/window)", flush=True)
    # pass 2: codec-twin embeddings for the subset
    for f in files:
        out = twin_dir / Path(f).name
        if out.exists():
            continue
        z = np.load(f)
        split = Path(f).name.split("_")[0]
        keep = (np.ones(len(z["clip_id"]), bool) if split == "test" else (z["view"] == "aug0")) & \
            np.array([in_twin_subset(c, split) for c in z["clip_id"]])
        idx = np.where(keep)[0]
        t0 = time.time()
        np.savez(out, ssl_twin=embed_all(z["twin"][idx]), row=idx, clip_id=z["clip_id"][idx], view=z["view"][idx])
        print(f"twin {out.name}: {len(idx)} windows in {time.time() - t0:.0f} s", flush=True)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--pattern", default="*_*.npz")
    run(ap.parse_args().pattern)
