"""Train the detection heads, calibrate the fusion, and evaluate honestly.

Everything here runs on pre-computed features (05_embed.py), so it takes minutes
on a CPU. Outputs:
  models/detector.joblib   - spectral head, prosody head, fusion, thresholds
  models/metrics.json      - every number reported in the README / solution brief
  models/eval_report.md    - the same numbers as readable tables

Score convention: higher = more likely synthetic.
"""
from __future__ import annotations

import sys
from pathlib import Path as _P

sys.path.insert(0, str(_P(__file__).resolve().parents[1]))  # run from anywhere

import csv
import glob
import json
import platform
import time
from collections import defaultdict

import joblib
import numpy as np
from sklearn.ensemble import HistGradientBoostingClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.preprocessing import StandardScaler

from vaanikavach.config import DATA_DIR, MODEL_DIR
from vaanikavach.features.prosody import FEATURES as PROSODY_FEATURES
from vaanikavach.features.ssl import POOL_LAYERS
from vaanikavach.metrics import cllr, eer, min_dcf, rates_at

RNG = 2026


def logit(p):
    p = np.clip(p, 1e-6, 1 - 1e-6)
    return np.log(p / (1 - p))


def load() -> dict:
    man = {r["clip_id"]: r for r in csv.DictReader(open(DATA_DIR / "manifest.tsv", encoding="utf8"), delimiter="\t")}
    cols = defaultdict(list)
    for f in sorted(glob.glob(str(DATA_DIR / "feats" / "*.npz"))):
        z = np.load(f)
        for k in ("ssl", "spk", "prosody", "clip_id", "view", "codec", "loss", "snr", "rt60"):
            cols[k].append(z[k])
    d = {k: np.concatenate(v) for k, v in cols.items()}
    d["ssl"] = d["ssl"].astype(np.float32)
    keep = np.array([c in man for c in d["clip_id"]])
    d = {k: v[keep] for k, v in d.items()}
    # codec-twin embeddings exist for a fixed subset of clips (see 05_embed.py)
    twin = {}
    for f in sorted(glob.glob(str(DATA_DIR / "feats_twin" / "*.npz"))):
        z = np.load(f)
        for c, v, e in zip(z["clip_id"], z["view"], z["ssl_twin"]):
            twin[(str(c), str(v))] = e
    keys = list(zip(map(str, d["clip_id"]), map(str, d["view"])))
    d["has_twin"] = np.array([k in twin for k in keys])
    zero = np.zeros(d["ssl"].shape[1:], np.float16)
    d["ssl_twin"] = np.stack([twin.get(k, zero) for k in keys]).astype(np.float32)
    for field in ("label", "source", "system", "lang", "split", "group", "speaker", "gender"):
        d[field] = np.array([man[c][field] for c in d["clip_id"]])
    d["y"] = d["label"].astype(int)
    return d


class Head:
    """Standardise -> logistic regression. Returns a logit (log-odds of synthetic)."""

    def __init__(self, C: float = 0.1):
        self.scaler, self.clf = StandardScaler(), LogisticRegression(C=C, max_iter=2000, class_weight="balanced")

    def fit(self, X, y):
        self.clf.fit(self.scaler.fit_transform(X), y)
        return self

    def score(self, X):
        return self.clf.decision_function(self.scaler.transform(X))


def miss_at_fa(scores, y, fa: float = 0.01) -> float:
    """Share of synthetic windows missed when the threshold lets through at most ``fa`` false alarms
    on the genuine windows of the SAME set (an oracle operating point)."""
    thr = np.quantile(scores[y == 0], 1 - fa)
    return float((scores[y == 1] <= thr).mean())


def metrics(scores, y) -> dict:
    if len(set(y)) < 2:
        return {"n_bona": int((y == 0).sum()), "n_spoof": int((y == 1).sum())}
    e, _ = eer(scores, y)
    return {"eer_pct": round(100 * e, 2), "min_dcf": round(min_dcf(scores, y), 4),
            "miss_pct_at_1pct_false_alarm": round(100 * miss_at_fa(scores, y), 1),
            "n_bona": int((y == 0).sum()), "n_spoof": int((y == 1).sum())}


def test_sets(d) -> dict[str, np.ndarray]:
    """Boolean masks over test windows for each named evaluation set."""
    t, g, lang = d["split"] == "test", d["group"], d["lang"]
    real_hi_mr = t & np.isin(g, ["real_hi", "real_mr"])
    return {
        "asvspoof19_eval (English, unseen attacks A07-A19)": t & (g == "asv_eval"),
        "indic_seen_systems (hi+mr; MMS, Piper seen voices)": real_hi_mr | (t & (g == "seen")),
        "indic_unseen_voice (hi+mr; Piper voices never trained on)": real_hi_mr | (t & (g == "unseen_voice")),
        "indic_unseen_system (hi; Kokoro never trained on)": (t & (g == "real_hi")) | (t & (g == "unseen_system")),
        "unseen_language (Telugu; MMS + Piper)": (t & (g == "real_te")) | (t & (g == "unseen_lang")),
    }


def main() -> None:
    t_start = time.time()
    d = load()
    tr, dv, te = d["split"] == "train", d["split"] == "dev", d["split"] == "test"
    y = d["y"]
    R: dict = {"counts": {s: {"windows": int(m.sum()), "bona_fide": int((m & (y == 0)).sum()),
                              "spoof": int((m & (y == 1)).sum())} for s, m in (("train", tr), ("dev", dv), ("test", te))}}
    sets = test_sets(d)
    clean, phone = d["view"] == "clean", d["view"] == "phone"

    # ------------------------------------------------------------ spectral head: pick layer + C on dev
    L = {layer: i for i, layer in enumerate(POOL_LAYERS)}
    search = {}
    for layer, i in L.items():
        for C in (0.01, 0.1, 1.0):
            h = Head(C).fit(d["ssl"][tr, i], y[tr])
            search[f"layer{layer}_C{C}"] = round(100 * eer(h.score(d["ssl"][dv, i]), y[dv])[0], 2)
    best = min(search, key=search.get)
    layer, C = int(best.split("_")[0][5:]), float(best.split("C")[1])
    li = L[layer]
    R["spectral_head_search_dev_eer_pct"] = search
    R["spectral_head_choice"] = {"layer": layer, "C": C}
    spec = Head(C).fit(d["ssl"][tr, li], y[tr])
    s_spec = spec.score(d["ssl"][:, li])

    # ------------------------------------------------------------ prosody head
    pros = HistGradientBoostingClassifier(max_iter=300, learning_rate=0.06, max_leaf_nodes=15,
                                          l2_regularization=1.0, random_state=RNG, class_weight="balanced")
    pros.fit(d["prosody"][tr], y[tr])
    s_pros = logit(pros.predict_proba(d["prosody"])[:, 1])

    # ------------------------------------------------------------ late fusion + calibration on dev
    fus = LogisticRegression(C=10.0, max_iter=1000, class_weight="balanced").fit(np.c_[s_spec, s_pros][dv], y[dv])
    s_fus = fus.decision_function(np.c_[s_spec, s_pros])            # calibrated log-odds (balanced prior)
    cal_spec = LogisticRegression(C=10.0, max_iter=1000, class_weight="balanced").fit(s_spec[dv, None], y[dv])
    s_spec_cal = cal_spec.decision_function(s_spec[:, None])
    R["fusion_weights"] = {"spectral": round(float(fus.coef_[0][0]), 3), "prosody": round(float(fus.coef_[0][1]), 3),
                           "bias": round(float(fus.intercept_[0]), 3)}

    # operating thresholds on the 0-100 risk scale, fixed on dev (never on test)
    _, thr_eer = eer(s_fus[dv], y[dv])
    risk = lambda s: 100 / (1 + np.exp(-s))  # noqa: E731
    thr_1fa = float(np.quantile(s_fus[dv & (y == 0)], 0.99))       # 1% false alarms on dev genuine speech
    R["dev"] = {"spectral": metrics(s_spec[dv], y[dv]), "prosody": metrics(s_pros[dv], y[dv]),
                "fusion": metrics(s_fus[dv], y[dv]), "fusion_eer_threshold_risk": round(float(risk(thr_eer)), 1),
                "fusion_1pct_false_alarm_threshold_risk": round(float(risk(thr_1fa)), 1)}

    # ------------------------------------------------------------ main results table
    table = {}
    for name, m in sets.items():
        row = {}
        for cond, cm in (("clean", clean), ("phone", phone)):
            mm = m & cm
            row[cond] = {"spectral": metrics(s_spec[mm], y[mm]), "prosody": metrics(s_pros[mm], y[mm]),
                         "fusion": metrics(s_fus[mm], y[mm])}
            row[cond]["fusion"]["cllr"] = round(cllr(s_fus[mm], y[mm]), 3)
            row[cond]["fusion"]["at_medium_40"] = {k: round(100 * v, 2) for k, v in rates_at(risk(s_fus[mm]), y[mm], 40).items()}
            row[cond]["fusion"]["at_high_70"] = {k: round(100 * v, 2) for k, v in rates_at(risk(s_fus[mm]), y[mm], 70).items()}
            row[cond]["fusion"]["at_dev_1pct_fa_threshold"] = {k: round(100 * v, 2) for k, v in rates_at(s_fus[mm], y[mm], thr_1fa).items()}
        table[name] = row
    R["test"] = table

    # ------------------------------------------------------------ per codec (phone view, all test sets pooled)
    per_codec = {}
    for c in sorted(set(d["codec"][te & phone])):
        mm = te & phone & (d["codec"] == c)
        per_codec[c] = metrics(s_fus[mm], y[mm])
    R["test_phone_per_codec_pooled"] = per_codec

    # ------------------------------------------------------------ per language / gender false alarms (genuine speech)
    fair = {}
    for cond, cm in (("clean", clean), ("phone", phone)):
        for lg in ("en", "hi", "mr", "te"):
            mm = te & cm & (y == 0) & (d["lang"] == lg)
            fair[f"{cond}_{lg}"] = {"n": int(mm.sum()), "false_alarm_pct_at_40": round(100 * float((risk(s_fus[mm]) >= 40).mean()), 2),
                                    "false_alarm_pct_at_70": round(100 * float((risk(s_fus[mm]) >= 70).mean()), 2)}
        for gd in ("male", "female"):
            mm = te & cm & (y == 0) & (d["gender"] == gd)
            fair[f"{cond}_{gd}"] = {"n": int(mm.sum()), "false_alarm_pct_at_40": round(100 * float((risk(s_fus[mm]) >= 40).mean()), 2),
                                    "false_alarm_pct_at_70": round(100 * float((risk(s_fus[mm]) >= 70).mean()), 2)}
    R["genuine_false_alarms"] = fair

    # ------------------------------------------------------------ ablation 1: what the Indic + phone training buys
    asv_clean_tr = tr & (d["source"] == "asvspoof19") & (d["codec"] == "clean") & np.isnan(d["snr"])
    asv_tr = tr & (d["source"] == "asvspoof19")
    abl = {}
    for tag, mask in (("A_english_clean_only", asv_clean_tr), ("B_english_with_phone_aug", asv_tr), ("C_full_training_set", tr)):
        h = Head(C).fit(d["ssl"][mask, li], y[mask])
        s = h.score(d["ssl"][:, li])
        abl[tag] = {"train_windows": int(mask.sum()),
                    **{f"{name.split(' ')[0]}_{cond}": metrics(s[m & cm], y[m & cm]).get("eer_pct")
                       for name, m in sets.items() for cond, cm in (("clean", clean), ("phone", phone))}}
    R["ablation_training_data_spectral_eer_pct"] = abl

    # ------------------------------------------------------------ ablation 2: leave one TTS system out
    loso = {}
    for held in ("mms", "piper"):
        mask = tr & (d["source"] != held)
        h = Head(C).fit(d["ssl"][mask, li], y[mask])
        s = h.score(d["ssl"][:, li])
        mm = te & ((np.isin(d["group"], ["real_hi", "real_mr"])) | ((d["source"] == held) & np.isin(d["group"], ["seen", "unseen_voice"])))
        loso[held] = {cond: metrics(s[mm & cm], y[mm & cm]) for cond, cm in (("clean", clean), ("phone", phone))}
    R["ablation_leave_one_tts_system_out_spectral"] = loso

    # ------------------------------------------------------------ experiment: codec-twin (re-compression) cue
    # All variants are trained and tested on the SAME subset of windows (those that have a twin embedding).
    ht = d["has_twin"]
    trT, dvT, teT = tr & ht, dv & ht, te & ht
    e, e2 = d["ssl"][:, li], d["ssl_twin"][:, li]
    variants = {"single_view (baseline)": e, "twin_only": e2, "single+twin_concat": np.c_[e, e2], "delta_only (e - twin)": e - e2}
    twin = {"_subset_windows": {"train": int(trT.sum()), "dev": int(dvT.sum()), "test": int(teT.sum())}}
    twin_scores = {}

    def per_set(sc):
        return {f"{name.split(' ')[0]}_{cond}": metrics(sc[m & cm & ht], y[m & cm & ht]).get("eer_pct")
                for name, m in sets.items() for cond, cm in (("clean", clean), ("phone", phone))}

    for tag, X in variants.items():
        sc = Head(C).fit(X[trT], y[trT]).score(X)
        twin_scores[tag] = sc
        twin[tag] = {"dev_eer_pct": metrics(sc[dvT], y[dvT])["eer_pct"], "pooled_test_eer_pct": metrics(sc[teT], y[teT])["eer_pct"],
                     **per_set(sc)}
    # score-level fusion of the baseline with the delta-only detector (weights fitted on dev)
    pair = np.c_[twin_scores["single_view (baseline)"], twin_scores["delta_only (e - twin)"]]
    s2 = LogisticRegression(C=10.0, max_iter=1000, class_weight="balanced").fit(pair[dvT], y[dvT]).decision_function(pair)
    twin["baseline + delta score fusion"] = {"dev_eer_pct": metrics(s2[dvT], y[dvT])["eer_pct"],
                                             "pooled_test_eer_pct": metrics(s2[teT], y[teT])["eer_pct"], **per_set(s2)}
    twin_scores["baseline + delta score fusion"] = s2
    # paired bootstrap over test windows: does a second (re-compressed) view lower the pooled EER?
    rng = np.random.default_rng(RNG)
    idx = np.where(teT)[0]
    boot = {}
    for tag in ("single+twin_concat", "baseline + delta score fusion"):
        diffs = []
        for _ in range(400):
            b = rng.choice(idx, len(idx))
            diffs.append(eer(twin_scores["single_view (baseline)"][b], y[b])[0] - eer(twin_scores[tag][b], y[b])[0])
        boot[tag] = {"mean": round(100 * float(np.mean(diffs)), 2), "ci95": [round(100 * float(np.percentile(diffs, 2.5)), 2),
                                                                           round(100 * float(np.percentile(diffs, 97.5)), 2)]}
    twin["_pooled_test_eer_gain_vs_baseline_pct_points"] = boot
    R["experiment_codec_twin_spectral_eer_pct"] = twin

    # ------------------------------------------------------------ speaker experiment on ASVspoof eval
    spk_res = {}
    asv = te & (d["group"] == "asv_eval")
    for cond, cm in (("clean", clean), ("phone", phone)):
        m = asv & cm
        emb, spk, lab = d["spk"][m].astype(np.float32), d["speaker"][m], y[m]
        gidx = np.where(m)[0]
        target, impostor, clone, clone_gi = [], [], [], []
        enrolled = {}
        for s_id in sorted(set(spk)):
            bona = np.where((spk == s_id) & (lab == 0))[0]
            if len(bona) >= 5:
                v = emb[bona[:3]].mean(0)
                enrolled[s_id] = (v / np.linalg.norm(v), set(bona[:3]))
        for s_id, (v, used) in enrolled.items():
            sims = emb @ v
            for i in range(len(emb)):
                if i in used:
                    continue
                if lab[i] == 0 and spk[i] == s_id:
                    target.append(sims[i])
                elif lab[i] == 0:
                    impostor.append(sims[i])
                elif spk[i] == s_id:
                    clone.append(sims[i])
                    clone_gi.append(gidx[i])
        target, impostor, clone = map(np.array, (target, impostor, clone))
        sc = np.r_[impostor, target]
        yy = np.r_[np.ones(len(impostor)), np.zeros(len(target))]   # "spoof" role = impostor, score = -similarity
        e_sv, thr = eer(-sc, yy)
        thr_sim = -thr
        spk_res[cond] = {"enrolled_speakers": len(enrolled), "target_trials": int(len(target)),
                         "impostor_trials": int(len(impostor)), "clone_trials": int(len(clone)),
                         "speaker_verification_eer_pct": round(100 * e_sv, 2), "threshold_cosine": round(float(thr_sim), 3),
                         "clones_accepted_as_the_speaker_pct": round(100 * float((clone >= thr_sim).mean()), 1),
                         "median_cosine": {"target": round(float(np.median(target)), 3), "clone": round(float(np.median(clone)), 3),
                                           "impostor": round(float(np.median(impostor)), 3)}}
        # Do the two layers cover each other? For every cloned window: did the voice match fire (which would
        # trigger the handshake), and did the audio detector reach the medium / high tier?
        match, cl_risk = clone >= thr_sim, risk(s_fus[np.array(clone_gi)])
        pct = lambda v: round(100 * float(np.mean(v)), 1)  # noqa: E731
        spk_res[cond]["layer_coverage_on_clones_pct"] = {
            "voice_match_fires": pct(match), "detector_medium_or_higher": pct(cl_risk >= 40),
            "either_layer (medium)": pct(match | (cl_risk >= 40)), "missed_by_both (medium)": pct(~match & (cl_risk < 40)),
            "detector_high": pct(cl_risk >= 70), "either_layer (high)": pct(match | (cl_risk >= 70)),
            "voice_match_fires_among_clones_the_detector_missed (medium)": pct(match[cl_risk < 40]) if (cl_risk < 40).any() else None,
            "clones_the_detector_missed (medium), count": int((cl_risk < 40).sum())}
        # the same question for genuine speech of the enrolled speaker and of other speakers (false triggers)
        spk_res[cond]["false_trigger_pct"] = {"other_genuine_speaker_matches_a_contact": pct(impostor >= thr_sim),
                                              "enrolled_speaker_not_recognised": pct(target < thr_sim)}
    R["speaker_branch_asvspoof_eval"] = spk_res

    # Cross-condition: the contact is enrolled from CLEAN audio (3 windows) and the caller is heard through a
    # phone codec. This is the realistic case for the voice-match trigger.
    key = lambda i: d["clip_id"][i]  # noqa: E731
    ci, pi = np.where(asv & clean)[0], np.where(asv & phone)[0]
    c_emb = {key(i): d["spk"][i].astype(np.float32) for i in ci}
    enrolled = {}
    for s_id in sorted(set(d["speaker"][ci])):
        bona = [i for i in ci if d["speaker"][i] == s_id and y[i] == 0]
        if len(bona) >= 5:
            v = np.mean([c_emb[key(i)] for i in bona[:3]], axis=0)
            enrolled[s_id] = (v / np.linalg.norm(v), {key(i) for i in bona[:3]})
    tgt, imp, cln, cln_gi = [], [], [], []
    for s_id, (v, used) in enrolled.items():
        for i in pi:
            if key(i) in used:
                continue
            sim = float(d["spk"][i].astype(np.float32) @ v)
            if y[i] == 0 and d["speaker"][i] == s_id:
                tgt.append(sim)
            elif y[i] == 0:
                imp.append(sim)
            elif d["speaker"][i] == s_id:
                cln.append(sim)
                cln_gi.append(i)
    tgt, imp, cln = map(np.array, (tgt, imp, cln))
    e_x, thr_x = eer(-np.r_[imp, tgt], np.r_[np.ones(len(imp)), np.zeros(len(tgt))])
    thr_x = -thr_x
    mx, rx = cln >= thr_x, risk(s_fus[np.array(cln_gi)])
    R["speaker_branch_clean_enrolment_phone_call"] = {
        "enrolled_speakers": len(enrolled), "target_trials": int(len(tgt)), "impostor_trials": int(len(imp)), "clone_trials": int(len(cln)),
        "speaker_verification_eer_pct": round(100 * e_x, 2), "threshold_cosine": round(float(thr_x), 3),
        "median_cosine": {"target": round(float(np.median(tgt)), 3), "clone": round(float(np.median(cln)), 3), "impostor": round(float(np.median(imp)), 3)},
        "voice_match_fires_on_clones_pct": pct(mx), "detector_medium_or_higher_pct": pct(rx >= 40),
        "either_layer_pct": pct(mx | (rx >= 40)), "missed_by_both_pct": pct(~mx & (rx < 40)),
        "voice_match_among_clones_the_detector_missed_pct": pct(mx[rx < 40]) if (rx < 40).any() else None,
        "other_genuine_speaker_matches_a_contact_pct": pct(imp >= thr_x)}

    # ------------------------------------------------------------ save artefacts
    MODEL_DIR.mkdir(parents=True, exist_ok=True)
    bundle = {
        "version": 1, "ssl_layer": layer, "ssl_layer_index": li,
        "spec_mean": spec.scaler.mean_.astype(np.float32), "spec_scale": spec.scaler.scale_.astype(np.float32),
        "spec_coef": spec.clf.coef_[0].astype(np.float32), "spec_bias": float(spec.clf.intercept_[0]),
        "prosody_model": pros, "prosody_features": PROSODY_FEATURES,
        "fusion_coef": fus.coef_[0].astype(np.float32), "fusion_bias": float(fus.intercept_[0]),
        "spec_cal_coef": float(cal_spec.coef_[0][0]), "spec_cal_bias": float(cal_spec.intercept_[0]),
        "speaker_threshold_cosine": R["speaker_branch_clean_enrolment_phone_call"]["threshold_cosine"],
    }
    joblib.dump(bundle, MODEL_DIR / "detector.joblib", compress=3)
    R["meta"] = {"created": time.strftime("%Y-%m-%d %H:%M:%S"), "python": platform.python_version(),
                 "seconds": round(time.time() - t_start, 1),
                 "note": "Small-scale prototype evaluation on bootstrap data; not a benchmark result."}
    (MODEL_DIR / "metrics.json").write_text(json.dumps(R, indent=2))
    print(json.dumps(R, indent=2))


if __name__ == "__main__":
    main()
