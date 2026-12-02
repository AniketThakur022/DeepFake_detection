"""Edge feasibility check: export the spectral branch to ONNX, quantise it to
int8, and measure (a) latency per 2-second window and (b) how much the scores
change, on held-out test windows.

The numbers are measured on THIS machine's CPU (printed in the output), not on
a phone. They show whether a quantised on-device model is plausible; the real
target ("under 500 ms on a mid-range phone") still has to be measured on a phone.
"""
from __future__ import annotations

import sys
from pathlib import Path as _P

sys.path.insert(0, str(_P(__file__).resolve().parents[1]))  # run from anywhere

import glob
import json
import os
import platform
import time
from pathlib import Path

import joblib
import numpy as np
import torch

from vaanikavach.config import DATA_DIR, MODEL_DIR, SSL_LAYERS
from vaanikavach.features import ssl
from vaanikavach.metrics import eer

N_EVAL = 600


class Wrapper(torch.nn.Module):
    """Waveform -> time-averaged hidden state of the selected layer."""

    def __init__(self, layer: int):
        super().__init__()
        self.m, self.layer = ssl._model(), layer

    def forward(self, x):
        x = (x - x.mean(dim=1, keepdim=True)) / (x.std(dim=1, keepdim=True) + 1e-7)
        hs = self.m(x, output_hidden_states=True).hidden_states
        return hs[self.layer].mean(dim=1)


def bench(fn, x, n=12):
    fn(x)
    t = []
    for _ in range(n):
        t0 = time.perf_counter()
        fn(x)
        t.append((time.perf_counter() - t0) * 1000)
    return round(float(np.median(t)), 1)


def main() -> None:
    import onnxruntime as ort
    from onnxruntime.quantization import QuantType, quantize_dynamic

    b = joblib.load(MODEL_DIR / "detector.joblib")
    layer = int(b["ssl_layer"])
    out_dir = DATA_DIR / "onnx"
    out_dir.mkdir(exist_ok=True)
    fp32, int8 = out_dir / "spectral_fp32.onnx", out_dir / "spectral_int8.onnx"
    wrap = Wrapper(layer).eval()
    dummy = torch.randn(1, 32000)
    if not fp32.exists():
        torch.onnx.export(wrap, dummy, str(fp32), input_names=["wave"], output_names=["emb"],
                          dynamic_axes={"wave": {0: "batch"}}, opset_version=17, dynamo=False)
    if not int8.exists():
        quantize_dynamic(str(fp32), str(int8), weight_type=QuantType.QInt8, op_types_to_quantize=["MatMul", "Gemm"])

    def session(path, threads):
        so = ort.SessionOptions()
        so.intra_op_num_threads = threads
        return ort.InferenceSession(str(path), so, providers=["CPUExecutionProvider"])

    x1 = np.random.default_rng(0).standard_normal((1, 32000)).astype(np.float32)
    res = {"machine": {"cpu": platform.processor() or platform.machine(), "cores": os.cpu_count(),
                       "model_name": next((l.split(":")[1].strip() for l in open("/proc/cpuinfo") if "model name" in l), "")},
           "kept_transformer_layers": SSL_LAYERS, "selected_layer": layer,
           "size_mb": {"fp32": round(sum(f.stat().st_size for f in out_dir.glob("spectral_fp32.onnx*")) / 1e6),
                       "int8": round(int8.stat().st_size / 1e6)},
           "latency_ms_per_2s_window": {}}
    for threads in (1, 4):
        torch.set_num_threads(threads)
        with torch.inference_mode():
            res["latency_ms_per_2s_window"][f"pytorch_fp32_{threads}thread"] = bench(lambda a: wrap(torch.from_numpy(a)), x1)
        for tag, path in (("onnx_fp32", fp32), ("onnx_int8", int8)):
            s = session(path, threads)
            res["latency_ms_per_2s_window"][f"{tag}_{threads}thread"] = bench(lambda a: s.run(None, {"wave": a}), x1)

    # agreement on held-out test windows
    files = sorted(glob.glob(str(DATA_DIR / "windows" / "test_*.npz")))
    rng = np.random.default_rng(1)
    auds, ids = [], []
    for f in files:
        z = np.load(f)
        pick = rng.choice(len(z["clip_id"]), min(len(z["clip_id"]), N_EVAL // len(files) + 1), replace=False)
        auds.append(z["audio"][pick].astype(np.float32) / 32767.0)
        ids += list(z["clip_id"][pick])
    aud = np.concatenate(auds)[:N_EVAL]
    ids = ids[:N_EVAL]
    import csv
    man = {r["clip_id"]: int(r["label"]) for r in csv.DictReader(open(DATA_DIR / "manifest.tsv", encoding="utf8"), delimiter="\t")}
    y = np.array([man[i] for i in ids])
    head = lambda e: ((e - b["spec_mean"]) / b["spec_scale"]) @ b["spec_coef"] + b["spec_bias"]  # noqa: E731
    s_f, s_q = session(fp32, 4), session(int8, 4)
    sc_f = np.concatenate([head(s_f.run(None, {"wave": aud[i:i + 16]})[0]) for i in range(0, len(aud), 16)])
    sc_q = np.concatenate([head(s_q.run(None, {"wave": aud[i:i + 16]})[0]) for i in range(0, len(aud), 16)])
    res["agreement_on_test_windows"] = {
        "n": int(len(y)), "eer_pct_fp32": round(100 * eer(sc_f, y)[0], 2), "eer_pct_int8": round(100 * eer(sc_q, y)[0], 2),
        "score_correlation": round(float(np.corrcoef(sc_f, sc_q)[0, 1]), 4),
        "decisions_changed_pct_at_0": round(100 * float(((sc_f >= 0) != (sc_q >= 0)).mean()), 2)}
    (MODEL_DIR / "edge_benchmark.json").write_text(json.dumps(res, indent=2))
    print(json.dumps(res, indent=2))


if __name__ == "__main__":
    main()
