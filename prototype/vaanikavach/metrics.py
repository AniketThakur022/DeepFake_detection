"""Detection metrics. Convention: score = higher means more likely SYNTHETIC."""
from __future__ import annotations

import numpy as np


def _rates(scores: np.ndarray, is_spoof: np.ndarray):
    """Miss rate on bona fide (flagged as synthetic) and false-accept rate on spoof (passed as genuine)
    for every usable threshold. A clip is called synthetic when score >= threshold, so a threshold can
    only fall between two DIFFERENT score values (tied scores always get the same decision)."""
    order = np.argsort(scores, kind="mergesort")
    s, y = scores[order], is_spoof[order].astype(bool)
    n, n_spoof, n_bona = len(s), y.sum(), (~y).sum()
    # k = number of clips called genuine (the k lowest scores); valid only at boundaries between distinct scores
    valid = np.concatenate([[True], s[1:] != s[:-1], [True]])
    spoof_accepted = (np.concatenate([[0], np.cumsum(y)]) / max(n_spoof, 1))[valid]        # P_fa: spoof passed
    bona_rejected = (1 - np.concatenate([[0], np.cumsum(~y)]) / max(n_bona, 1))[valid]     # P_miss: bona fide flagged
    thresholds = np.concatenate([s, [s[-1] + 1e-6]])[valid]                                # flag if score >= threshold
    assert len(thresholds) == valid.sum() and n > 0
    return bona_rejected, spoof_accepted, thresholds


def eer(scores, is_spoof) -> tuple[float, float]:
    """Equal error rate (fraction) and the threshold where it occurs."""
    scores, is_spoof = np.asarray(scores, dtype=float), np.asarray(is_spoof)
    miss, fa, thr = _rates(scores, is_spoof)
    i = int(np.argmin(np.abs(miss - fa)))
    return float((miss[i] + fa[i]) / 2), float(thr[i])


def min_dcf(scores, is_spoof, c_miss: float = 1.0, c_fa: float = 10.0, p_spoof: float = 0.05) -> float:
    """Normalised minimum DCF with the ASVspoof 5 Track 1 parameters
    (Cmiss = 1, Cfa = 10, pi_spf = 0.05): DCF = beta * P_miss + P_fa, divided by min(beta, 1)."""
    scores, is_spoof = np.asarray(scores, dtype=float), np.asarray(is_spoof)
    miss, fa, _ = _rates(scores, is_spoof)
    beta = (c_miss / c_fa) * ((1 - p_spoof) / p_spoof)
    return float(np.min(beta * miss + fa) / min(beta, 1.0))


def cllr(llr_spoof, is_spoof) -> float:
    """Log-likelihood-ratio cost (bits); 1.0 = uninformative, lower is better.
    ``llr_spoof`` = log P(x|spoof)/P(x|bona fide)."""
    llr, y = np.asarray(llr_spoof, dtype=float), np.asarray(is_spoof).astype(bool)
    c_spoof = np.mean(np.log2(1 + np.exp(-llr[y]))) if y.any() else 0.0
    c_bona = np.mean(np.log2(1 + np.exp(llr[~y]))) if (~y).any() else 0.0
    return float(0.5 * (c_spoof + c_bona))


def rates_at(scores, is_spoof, threshold: float) -> dict:
    scores, y = np.asarray(scores, dtype=float), np.asarray(is_spoof).astype(bool)
    flagged = scores >= threshold
    return {
        "false_alarm_rate": float(flagged[~y].mean()) if (~y).any() else float("nan"),   # genuine flagged
        "miss_rate": float((~flagged[y]).mean()) if y.any() else float("nan"),           # synthetic passed
    }
