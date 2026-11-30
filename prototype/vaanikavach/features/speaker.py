"""Speaker branch: ECAPA-TDNN voiceprints (SpeechBrain, trained on VoxCeleb)."""
from __future__ import annotations

from functools import lru_cache

import numpy as np
import torch

from ..config import DATA_DIR, SPEAKER_MODEL


@lru_cache(maxsize=1)
def _model():
    from speechbrain.inference.speaker import EncoderClassifier

    return EncoderClassifier.from_hparams(source=SPEAKER_MODEL, savedir=str(DATA_DIR / "pretrained" / "ecapa"),
                                          run_opts={"device": "cpu"})


def embed(windows: np.ndarray) -> np.ndarray:
    """(n, samples) float32 at 16 kHz -> (n, 192) L2-normalised voiceprints."""
    if windows.ndim == 1:
        windows = windows[None]
    with torch.inference_mode():
        e = _model().encode_batch(torch.from_numpy(windows.astype(np.float32))).squeeze(1)
    e = torch.nn.functional.normalize(e, dim=-1)
    return e.numpy()


def cosine(a: np.ndarray, b: np.ndarray) -> float:
    return float(np.dot(a, b) / (np.linalg.norm(a) * np.linalg.norm(b) + 1e-9))
