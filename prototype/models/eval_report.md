# VaaniKavach prototype: evaluation report

Generated 2026-11-30 21:44:58. Small-scale prototype evaluation on bootstrap data; not a benchmark result.

Convention: a window is 2 seconds of audio. EER = equal error rate. minDCF uses the ASVspoof 5 Track 1 costs (Cmiss = 1, Cfa = 10, prior of spoof = 0.05). "Phone" = one random telephone codec (AMR-NB 12.2 / 4.75, G.711 A/mu, GSM-FR, G.726, narrow-band Opus or Speex) with 0–5% packet loss; half of the TTS clips also get a room-noise bed and reverberation.

## Data used

| Split | Windows | Genuine | Synthetic |
|---|---|---|---|
| train | 7150 | 3500 | 3650 |
| dev | 1819 | 939 | 880 |
| test | 9866 | 4636 | 5230 |

Spectral head: XLS-R hidden layer 7, logistic regression C = 0.01 (chosen on the dev split). Fusion weights: {'spectral': 1.207, 'prosody': 0.177, 'bias': -0.303}.

## 1. Main results on held-out test sets (window level)

| Test set | Channel | Genuine / synthetic | Spectral EER % | Prosody EER % | Fused EER % | Fused minDCF | Miss % at 1% false alarms | Cllr |
|---|---|---|---|---|---|---|---|---|
| asvspoof19_eval (English, unseen attacks A07-A19) | clean | 1000 / 1300 | 6.78 | 37.09 | 6.91 | 0.1601 | 18.8 | 0.316 |
|  | phone | 1000 / 1300 | 11.3 | 38.09 | 11.61 | 0.2836 | 34.1 | 0.475 |
| indic_seen_systems (hi+mr; MMS, Piper seen voices) | clean | 918 / 590 | 0.19 | 12.2 | 0.19 | 0.0038 | 0.0 | 0.021 |
|  | phone | 918 / 590 | 1.66 | 17.83 | 1.72 | 0.0439 | 3.2 | 0.079 |
| indic_unseen_voice (hi+mr; Piper voices never trained on) | clean | 918 / 235 | 0.86 | 17.44 | 0.86 | 0.0166 | 0.0 | 0.037 |
|  | phone | 918 / 235 | 3.82 | 22.55 | 3.82 | 0.1045 | 13.2 | 0.169 |
| indic_unseen_system (hi; Kokoro never trained on) | clean | 418 / 200 | 1.59 | 16.38 | 1.47 | 0.0318 | 2.5 | 0.064 |
|  | phone | 418 / 200 | 3.54 | 26.53 | 3.54 | 0.0914 | 22.0 | 0.146 |
| unseen_language (Telugu; MMS + Piper) | clean | 400 / 290 | 8.26 | 11.74 | 7.25 | 0.2045 | 30.0 | 0.279 |
|  | phone | 400 / 290 | 11.74 | 19.28 | 10.72 | 0.3016 | 67.6 | 0.4 |

## 2. Fixed operating points (thresholds chosen before testing)

Dev-set thresholds: EER point = risk 52.3; 1% false alarms = risk 88.8. Default tiers: medium at 40, high at 70.

| Test set | Channel | Genuine flagged % (≥40) | Synthetic missed % (<40) | Genuine flagged % (≥70) | Synthetic missed % (<70) | Genuine flagged % (dev 1% point) | Synthetic missed % (dev 1% point) |
|---|---|---|---|---|---|---|---|
| asvspoof19_eval (English, unseen attacks A07-A19) | clean | 2.6 | 11.23 | 1.1 | 18.62 | 0.2 | 27.08 |
|  | phone | 6.1 | 16.92 | 3.6 | 26.69 | 0.9 | 37.23 |
| indic_seen_systems (hi+mr; MMS, Piper seen voices) | clean | 0.87 | 0.0 | 0.22 | 0.17 | 0.11 | 1.69 |
|  | phone | 3.81 | 0.34 | 1.42 | 1.86 | 0.65 | 6.27 |
| indic_unseen_voice (hi+mr; Piper voices never trained on) | clean | 0.87 | 0.85 | 0.22 | 1.7 | 0.11 | 4.68 |
|  | phone | 3.81 | 3.4 | 1.42 | 10.21 | 0.65 | 18.3 |
| indic_unseen_system (hi; Kokoro never trained on) | clean | 1.91 | 0.0 | 0.48 | 3.0 | 0.24 | 11.0 |
|  | phone | 6.46 | 2.0 | 2.63 | 5.0 | 1.44 | 15.5 |
| unseen_language (Telugu; MMS + Piper) | clean | 5.5 | 10.34 | 1.5 | 20.69 | 0.75 | 37.93 |
|  | phone | 13.0 | 8.97 | 8.0 | 16.9 | 3.75 | 31.03 |

## 3. Per codec (phone view, all test sets pooled)

| Codec | Genuine / synthetic | Fused EER % | minDCF |
|---|---|---|---|
| amr_nb | 279 / 347 | 8.16 | 0.2004 |
| amr_nb_low | 286 / 317 | 12.94 | 0.2957 |
| g711a | 277 / 331 | 6.09 | 0.1312 |
| g711u | 296 / 339 | 5.36 | 0.1477 |
| g726 | 297 / 323 | 6.77 | 0.1732 |
| gsm | 302 / 315 | 7.29 | 0.1864 |
| opus_nb | 287 / 331 | 6.31 | 0.1616 |
| speex_nb | 294 / 312 | 10.23 | 0.2899 |

## 4. False alarms on genuine speech, by language and gender

| Group | Windows | Flagged % at 40 | Flagged % at 70 |
|---|---|---|---|
| clean_en | 1000 | 2.6 | 1.1 |
| clean_hi | 418 | 1.91 | 0.48 |
| clean_mr | 500 | 0.0 | 0.0 |
| clean_te | 400 | 5.5 | 1.5 |
| clean_male | 853 | 3.05 | 0.94 |
| clean_female | 465 | 0.86 | 0.0 |
| phone_en | 1000 | 6.1 | 3.6 |
| phone_hi | 418 | 6.46 | 2.63 |
| phone_mr | 500 | 1.6 | 0.4 |
| phone_te | 400 | 13.0 | 8.0 |
| phone_male | 853 | 8.68 | 4.57 |
| phone_female | 465 | 2.8 | 1.29 |

## 5. Ablation: what Indian-language data and phone simulation buy (spectral branch, EER %)

| Training data | Train windows | asvspoof19_eval_clean | asvspoof19_eval_phone | indic_seen_systems_clean | indic_seen_systems_phone | indic_unseen_voice_clean | indic_unseen_voice_phone | indic_unseen_system_clean | indic_unseen_system_phone | unseen_language_clean | unseen_language_phone |
|---|---|---|---|---|---|---|---|---|---|---|---|
| A_english_clean_only | 893 | 3.48 | 15.52 | 50.33 | 40.52 | 53.61 | 38.64 | 74.57 | 50.49 | 75.21 | 55.81 |
| B_english_with_phone_aug | 3000 | 6.3 | 11.09 | 28.12 | 34.55 | 25.46 | 29.76 | 44.99 | 47.43 | 59.28 | 57.54 |
| C_full_training_set | 7150 | 6.78 | 11.3 | 0.19 | 1.66 | 0.86 | 3.82 | 1.59 | 3.54 | 8.26 | 11.74 |

## 6. Ablation: leave one TTS system out of training (spectral branch)

| Held-out system | Channel | EER % | minDCF | Genuine / synthetic |
|---|---|---|---|---|
| mms | clean | 9.49 | 0.2492 | 918 / 200 |
| mms | phone | 17.0 | 0.459 | 918 / 200 |
| piper | clean | 8.03 | 0.2179 | 918 / 625 |
| piper | phone | 14.58 | 0.3915 | 918 / 625 |

## 7. Experiment: codec-twin (re-compression) cue (spectral branch, EER %)

Each window is embedded twice: as received, and after one more pass through AMR-NB 4.75 kbit/s. "delta_only" classifies the difference of the two embeddings and nothing else.

All variants use the same subset of windows that have a twin embedding: train 2473, dev 1077, test 2950.

| Variant | dev_eer_pct | pooled_test_eer_pct | asvspoof19_eval_clean | asvspoof19_eval_phone | indic_seen_systems_clean | indic_seen_systems_phone | indic_unseen_voice_clean | indic_unseen_voice_phone | indic_unseen_system_clean | indic_unseen_system_phone | unseen_language_clean | unseen_language_phone |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| single_view (baseline) | 3.16 | 6.95 | 7.63 | 10.87 | 0.63 | 2.79 | 1.52 | 4.92 | 3.33 | 7.05 | 12.27 | 16.02 |
| twin_only | 8.91 | 13.25 | 15.57 | 18.8 | 3.87 | 3.87 | 9.65 | 8.13 | 7.42 | 5.38 | 19.77 | 21.15 |
| single+twin_concat | 3.34 | 7.76 | 8.36 | 11.6 | 0.63 | 1.54 | 3.22 | 4.56 | 3.33 | 5.38 | 14.02 | 18.77 |
| delta_only (e - twin) | 9.66 | 13.12 | 12.62 | 19.53 | 3.87 | 9.46 | 4.92 | 11.53 | 5.38 | 10.76 | 11.26 | 24.91 |
| baseline + delta score fusion | 2.97 | 6.88 | 7.34 | 10.58 | 0.45 | 1.71 | 1.7 | 4.74 | 3.33 | 5.38 | 8.89 | 14.02 |

Pooled test EER gain over the single-view baseline (percentage points, 400 paired bootstrap resamples; positive = the re-compressed view helps): single+twin_concat: -0.87 (95% interval -1.53 to -0.2); baseline + delta score fusion: 0.1 (95% interval -0.31 to 0.51).

## 8. Speaker branch on ASVspoof 2019 eval: do clones match the real speaker's voiceprint?

| Channel | Speakers | Target / impostor / clone trials | Speaker-verification EER % | Cosine threshold | Clones accepted as the speaker % | Median cosine (target / clone / impostor) |
|---|---|---|---|---|---|---|
| clean | 67 | 799 / 66000 / 1300 | 1.4 | 0.355 | 65.2 | 0.644 / 0.457 / 0.095 |
| phone | 67 | 799 / 66000 / 1300 | 5.76 | 0.388 | 64.8 | 0.577 / 0.453 / 0.213 |

### Do the voice match and the detector cover each other? (cloned windows of enrolled speakers)

| Channel | Voice match fires % | Detector ≥ medium % | Either layer % | Missed by both % | Voice match among clones the detector missed % | Other genuine speaker matches a contact % |
|---|---|---|---|---|---|---|
| clean | 65.2 | 88.8 | 98.7 | 1.3 | 88.4 | 1.4 |
| phone | 64.8 | 83.1 | 96.7 | 3.3 | 80.5 | 5.8 |

"Voice match fires" means the handshake would be triggered; the handshake itself is not simulated here. All figures are for single 2-second windows.

### Realistic case: contact enrolled from clean audio, caller heard through a phone codec

| Speakers | Target / impostor / clone trials | Speaker-verification EER % | Cosine threshold | Median cosine (target / clone / impostor) | Voice match fires on clones % | Detector ≥ medium % | Either layer % | Missed by both % | Voice match among clones the detector missed % | Other genuine speaker matches a contact % |
|---|---|---|---|---|---|---|---|---|---|---|
| 67 | 799 / 66000 / 1300 | 6.49 | 0.224 | 0.406 / 0.268 / 0.088 | 61.1 | 83.1 | 95.6 | 4.4 | 74.1 | 6.5 |

The app uses this cross-condition threshold for the voice-match trigger.

## 9. Edge feasibility: ONNX export and int8 quantisation of the spectral branch

Measured on this machine: Intel(R) Xeon(R) Processor @ 2.30GHz (4 cores). Not a phone.

| Runtime | ms per 2-s window |
|---|---|
| pytorch_fp32_1thread | 403.4 |
| onnx_fp32_1thread | 251.9 |
| onnx_int8_1thread | 149.7 |
| pytorch_fp32_4thread | 111.9 |
| onnx_fp32_4thread | 78.5 |
| onnx_int8_4thread | 58.5 |

Model size: fp32 405 MB, int8 140 MB. On 585 test windows: EER 6.32% (fp32) vs 6.67% (int8); score correlation 0.9977; 1.2% of decisions changed.
