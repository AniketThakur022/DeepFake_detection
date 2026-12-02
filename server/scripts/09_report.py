"""Render models/metrics.json (+ edge_benchmark.json) as models/eval_report.md."""
from __future__ import annotations

import sys
from pathlib import Path as _P

sys.path.insert(0, str(_P(__file__).resolve().parents[1]))  # run from anywhere

import json

from vaanikavach.config import MODEL_DIR


def table(head: list[str], rows: list[list]) -> str:
    out = ["| " + " | ".join(head) + " |", "|" + "|".join("---" for _ in head) + "|"]
    out += ["| " + " | ".join("–" if c is None else str(c) for c in r) + " |" for r in rows]
    return "\n".join(out)


def main() -> None:
    m = json.loads((MODEL_DIR / "metrics.json").read_text())
    L: list[str] = ["# VaaniKavach prototype: evaluation report", "",
                    f"Generated {m['meta']['created']}. {m['meta']['note']}", "",
                    "Convention: a window is 2 seconds of audio. EER = equal error rate. minDCF uses the ASVspoof 5 "
                    "Track 1 costs (Cmiss = 1, Cfa = 10, prior of spoof = 0.05). \"Phone\" = one random telephone codec "
                    "(AMR-NB 12.2 / 4.75, G.711 A/mu, GSM-FR, G.726, narrow-band Opus or Speex) with 0–5% packet loss; "
                    "half of the TTS clips also get a room-noise bed and reverberation.", "",
                    "## Data used", "",
                    table(["Split", "Windows", "Genuine", "Synthetic"],
                          [[k, v["windows"], v["bona_fide"], v["spoof"]] for k, v in m["counts"].items()]), "",
                    f"Spectral head: XLS-R hidden layer {m['spectral_head_choice']['layer']}, logistic regression "
                    f"C = {m['spectral_head_choice']['C']} (chosen on the dev split). Fusion weights: {m['fusion_weights']}.", "",
                    "## 1. Main results on held-out test sets (window level)", ""]
    rows = []
    for name, r in m["test"].items():
        for cond in ("clean", "phone"):
            f, sp, pr = r[cond]["fusion"], r[cond]["spectral"], r[cond]["prosody"]
            rows.append([name if cond == "clean" else "", cond, f"{f.get('n_bona')} / {f.get('n_spoof')}", sp.get("eer_pct"),
                         pr.get("eer_pct"), f.get("eer_pct"), f.get("min_dcf"), f.get("miss_pct_at_1pct_false_alarm"), f.get("cllr")])
    L += [table(["Test set", "Channel", "Genuine / synthetic", "Spectral EER %", "Prosody EER %", "Fused EER %", "Fused minDCF",
                 "Miss % at 1% false alarms", "Cllr"], rows), "",
          "## 2. Fixed operating points (thresholds chosen before testing)", "",
          f"Dev-set thresholds: EER point = risk {m['dev']['fusion_eer_threshold_risk']}; 1% false alarms = risk "
          f"{m['dev']['fusion_1pct_false_alarm_threshold_risk']}. Default tiers: medium at 40, high at 70.", ""]
    rows = []
    for name, r in m["test"].items():
        for cond in ("clean", "phone"):
            f = r[cond]["fusion"]
            rows.append([name if cond == "clean" else "", cond,
                         f["at_medium_40"]["false_alarm_rate"], f["at_medium_40"]["miss_rate"],
                         f["at_high_70"]["false_alarm_rate"], f["at_high_70"]["miss_rate"],
                         f["at_dev_1pct_fa_threshold"]["false_alarm_rate"], f["at_dev_1pct_fa_threshold"]["miss_rate"]])
    L += [table(["Test set", "Channel", "Genuine flagged % (≥40)", "Synthetic missed % (<40)", "Genuine flagged % (≥70)",
                 "Synthetic missed % (<70)", "Genuine flagged % (dev 1% point)", "Synthetic missed % (dev 1% point)"], rows), "",
          "## 3. Per codec (phone view, all test sets pooled)", "",
          table(["Codec", "Genuine / synthetic", "Fused EER %", "minDCF"],
                [[c, f"{v.get('n_bona')} / {v.get('n_spoof')}", v.get("eer_pct"), v.get("min_dcf")]
                 for c, v in m["test_phone_per_codec_pooled"].items()]), "",
          "## 4. False alarms on genuine speech, by language and gender", "",
          table(["Group", "Windows", "Flagged % at 40", "Flagged % at 70"],
                [[k, v["n"], v["false_alarm_pct_at_40"], v["false_alarm_pct_at_70"]] for k, v in m["genuine_false_alarms"].items()]), "",
          "## 5. Ablation: what Indian-language data and phone simulation buy (spectral branch, EER %)", ""]
    abl = m["ablation_training_data_spectral_eer_pct"]
    keys = [k for k in next(iter(abl.values())) if k != "train_windows"]
    L += [table(["Training data", "Train windows", *keys], [[tag, v["train_windows"], *[v[k] for k in keys]] for tag, v in abl.items()]), "",
          "## 6. Ablation: leave one TTS system out of training (spectral branch)", "",
          table(["Held-out system", "Channel", "EER %", "minDCF", "Genuine / synthetic"],
                [[held, cond, v[cond].get("eer_pct"), v[cond].get("min_dcf"), f"{v[cond].get('n_bona')} / {v[cond].get('n_spoof')}"]
                 for held, v in m["ablation_leave_one_tts_system_out_spectral"].items() for cond in ("clean", "phone")]), "",
          "## 7. Experiment: codec-twin (re-compression) cue (spectral branch, EER %)", "",
          "Each window is embedded twice: as received, and after one more pass through AMR-NB 4.75 kbit/s. "
          "\"delta_only\" classifies the difference of the two embeddings and nothing else.", ""]
    tw = dict(m["experiment_codec_twin_spectral_eer_pct"])
    sub, gain = tw.pop("_subset_windows"), tw.pop("_pooled_test_eer_gain_vs_baseline_pct_points")
    keys = [k for k in next(iter(tw.values()))]
    L += [f"All variants use the same subset of windows that have a twin embedding: train {sub['train']}, dev {sub['dev']}, "
          f"test {sub['test']}.", "",
          table(["Variant", *keys], [[tag, *[v[k] for k in keys]] for tag, v in tw.items()]), "",
          "Pooled test EER gain over the single-view baseline (percentage points, 400 paired bootstrap resamples; "
          "positive = the re-compressed view helps): " +
          "; ".join(f"{tag}: {g['mean']} (95% interval {g['ci95'][0]} to {g['ci95'][1]})" for tag, g in gain.items()) + ".", "",
          "## 8. Speaker branch on ASVspoof 2019 eval: do clones match the real speaker's voiceprint?", "",
          table(["Channel", "Speakers", "Target / impostor / clone trials", "Speaker-verification EER %", "Cosine threshold",
                 "Clones accepted as the speaker %", "Median cosine (target / clone / impostor)"],
                [[c, v["enrolled_speakers"], f"{v['target_trials']} / {v['impostor_trials']} / {v['clone_trials']}",
                  v["speaker_verification_eer_pct"], v["threshold_cosine"], v["clones_accepted_as_the_speaker_pct"],
                  f"{v['median_cosine']['target']} / {v['median_cosine']['clone']} / {v['median_cosine']['impostor']}"]
                 for c, v in m["speaker_branch_asvspoof_eval"].items()]), ""]
    L += ["### Do the voice match and the detector cover each other? (cloned windows of enrolled speakers)", "",
          table(["Channel", "Voice match fires %", "Detector ≥ medium %", "Either layer %", "Missed by both %",
                 "Voice match among clones the detector missed %", "Other genuine speaker matches a contact %"],
                [[c, v["layer_coverage_on_clones_pct"]["voice_match_fires"], v["layer_coverage_on_clones_pct"]["detector_medium_or_higher"],
                  v["layer_coverage_on_clones_pct"]["either_layer (medium)"], v["layer_coverage_on_clones_pct"]["missed_by_both (medium)"],
                  v["layer_coverage_on_clones_pct"]["voice_match_fires_among_clones_the_detector_missed (medium)"],
                  v["false_trigger_pct"]["other_genuine_speaker_matches_a_contact"]]
                 for c, v in m["speaker_branch_asvspoof_eval"].items()]), "",
          "\"Voice match fires\" means the handshake would be triggered; the handshake itself is not simulated here. "
          "All figures are for single 2-second windows.", ""]
    x = m["speaker_branch_clean_enrolment_phone_call"]
    L += ["### Realistic case: contact enrolled from clean audio, caller heard through a phone codec", "",
          table(["Speakers", "Target / impostor / clone trials", "Speaker-verification EER %", "Cosine threshold", "Median cosine (target / clone / impostor)",
                 "Voice match fires on clones %", "Detector ≥ medium %", "Either layer %", "Missed by both %",
                 "Voice match among clones the detector missed %", "Other genuine speaker matches a contact %"],
                [[x["enrolled_speakers"], f"{x['target_trials']} / {x['impostor_trials']} / {x['clone_trials']}", x["speaker_verification_eer_pct"],
                  x["threshold_cosine"], f"{x['median_cosine']['target']} / {x['median_cosine']['clone']} / {x['median_cosine']['impostor']}",
                  x["voice_match_fires_on_clones_pct"], x["detector_medium_or_higher_pct"], x["either_layer_pct"], x["missed_by_both_pct"],
                  x["voice_match_among_clones_the_detector_missed_pct"], x["other_genuine_speaker_matches_a_contact_pct"]]]), "",
          "The app uses this cross-condition threshold for the voice-match trigger.", ""]
    eb = MODEL_DIR / "edge_benchmark.json"
    if eb.exists():
        e = json.loads(eb.read_text())
        L += ["## 9. Edge feasibility: ONNX export and int8 quantisation of the spectral branch", "",
              f"Measured on this machine: {e['machine']['model_name']} ({e['machine']['cores']} cores). Not a phone.", "",
              table(["Runtime", "ms per 2-s window"], [[k, v] for k, v in e["latency_ms_per_2s_window"].items()]), "",
              f"Model size: fp32 {e['size_mb']['fp32']} MB, int8 {e['size_mb']['int8']} MB. On {e['agreement_on_test_windows']['n']} "
              f"test windows: EER {e['agreement_on_test_windows']['eer_pct_fp32']}% (fp32) vs "
              f"{e['agreement_on_test_windows']['eer_pct_int8']}% (int8); score correlation "
              f"{e['agreement_on_test_windows']['score_correlation']}; "
              f"{e['agreement_on_test_windows']['decisions_changed_pct_at_0']}% of decisions changed.", ""]
    (MODEL_DIR / "eval_report.md").write_text("\n".join(L), encoding="utf8")
    print("\n".join(L))


if __name__ == "__main__":
    main()
