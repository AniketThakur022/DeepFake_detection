"""Spectral branch front-end: a truncated, frozen XLS-R encoder.

Only the first ``SSL_LAYERS`` transformer layers of facebook/wav2vec2-xls-r-300m
are kept. Each analysis window is represented by the time-average of selected
hidden layers; a small classifier head (trained separately) turns that into a
synthetic-speech score.
"""
from __future__ import annotations

import os
from functools import lru_cache

import numpy as np
import torch

from ..config import SSL_LAYERS, SSL_MODEL

POOL_LAYERS = (3, 5, 7, 9)   # hidden-state indices that are pooled and stored
DIM = 1024


@lru_cache(maxsize=1)
def _model():
    from transformers import Wav2Vec2Model

    m = Wav2Vec2Model.from_pretrained(SSL_MODEL)
    m.encoder.layers = m.encoder.layers[:SSL_LAYERS]
    m.eval()
    return m


def _normalise(batch: np.ndarray) -> np.ndarray:
    # XLS-R expects zero-mean, unit-variance waveforms (per utterance)
    mean = batch.mean(axis=1, keepdims=True)
    std = batch.std(axis=1, keepdims=True) + 1e-7
    return (batch - mean) / std


@lru_cache(maxsize=1)
def _onnx_session():
    """Optional: an ONNX export of the same truncated encoder (set VK_SSL_ONNX to its path).
    ONNX Runtime is about 1.3x faster than PyTorch on CPU and gives the same embeddings to ~1e-4."""
    path = os.environ.get("VK_SSL_ONNX")
    if not path or not os.path.exists(path):
        return None
    import onnxruntime as ort

    so = ort.SessionOptions()
    so.intra_op_num_threads = int(os.environ.get("OMP_NUM_THREADS", "4"))
    return ort.InferenceSession(path, so, providers=["CPUExecutionProvider"])


def export_onnx(path: str) -> None:
    """Export waveform -> (len(POOL_LAYERS), 1024) pooled hidden states. Call before any embed()."""

    class Pooled(torch.nn.Module):
        def __init__(self):
            super().__init__()
            self.m = _model()

        def forward(self, x):
            x = (x - x.mean(dim=1, keepdim=True)) / (x.std(dim=1, keepdim=True) + 1e-7)
            hs = self.m(x, output_hidden_states=True).hidden_states
            return torch.stack([hs[i].mean(dim=1) for i in POOL_LAYERS], dim=1)

    torch.onnx.export(Pooled().eval(), torch.randn(1, 32000), path, input_names=["wave"], output_names=["emb"],
                      dynamic_axes={"wave": {0: "batch"}}, opset_version=17, dynamo=False)


def embed(windows: np.ndarray) -> np.ndarray:
    """``windows``: (n, samples) float32 at 16 kHz -> (n, len(POOL_LAYERS), 1024) float32."""
    if windows.ndim == 1:
        windows = windows[None]
    sess = _onnx_session()
    if sess is not None:
        return sess.run(None, {"wave": windows.astype(np.float32)})[0]
    x = torch.from_numpy(_normalise(windows.astype(np.float32)))
    with torch.inference_mode():
        hs = _model()(x, output_hidden_states=True).hidden_states
    return torch.stack([hs[i].mean(dim=1) for i in POOL_LAYERS], dim=1).numpy()
