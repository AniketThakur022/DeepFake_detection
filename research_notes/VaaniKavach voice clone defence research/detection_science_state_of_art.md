# Detection science state of the art (2022–2026): synthetic / cloned speech detection, with numbers

Research date: 30 November 2026. Scope: builds on facts already verified earlier (AASIST, XLS-R+AASIST, ECAPA-TDNN, ASVspoof 2019/2021/5 database facts and metrics, In-the-Wild 200–1000% deterioration, MLAAD v11, existence of IndicSynth / IndicFake / Indic-CodecFake / MLADDC, Malafide, prosody detectors). Those are not re-derived here.

Legend used on every finding:
- **[VERIFIED]** = the figure/statement was read in this session on the linked page (arXiv abs/HTML, ISCA archive, ACL Anthology PDF, GitHub README, Hugging Face card). Where the number came out of an HTML table through automated extraction, this is flagged "(table extraction)" and the cell should be eyeballed once before it goes on a slide.
- **[VERIFIED-SECONDARY]** = the figure was read in this session, but in a *later paper's comparison table*, not in the original paper.
- **[NOT VERIFIED]** = seen only in a search snippet, vendor material, or a page that could not be opened. Do not quote as fact.

All EERs are in %. Numbers on different test sets are never comparable; the test set is named next to every figure.

---

## 1. ASVspoof 5 challenge outcomes (Track 1 baselines, best systems, organisers' conclusions)

### Takeaway
On the ASVspoof 5 Track 1 evaluation set the two official baselines failed badly (AASIST: minDCF 0.7106 / EER 29.12%; RawNet2: 0.8266 / 36.04%), the best closed-condition system reached minDCF 0.2436 / EER 8.61%, and the best open-condition (pre-trained SSL allowed) system reached minDCF 0.0750 / EER 2.59%. The organisers' journal analysis concludes that performance still degrades under adversarial attacks and neural codec compression (Encodec hardest), that several top systems were badly calibrated (actDCF = 1.0), and that "Generalisation remains a challenge" — the top open systems rise above 10% EER on almost every other dataset.

### Cited Findings
**Baselines (Track 1, evaluation set, closed condition)**
- B02 (AASIST): minDCF 0.7106, actDCF 0.9298, Cllr 4.0014, EER 29.12. B01 (RawNet2): minDCF 0.8266, actDCF 0.9922, Cllr 4.0935, EER 36.04. [VERIFIED, table extraction, Table 4] — [Wang et al., "ASVspoof 5: Crowdsourced Speech Data, Deepfakes, and Adversarial Attacks at Scale", arXiv 2408.08739v1](https://arxiv.org/html/2408.08739v1)
- "Attacks significantly compromise the baseline systems, while submissions bring substantial improvements." [VERIFIED] — [arXiv 2408.08739 abstract](https://arxiv.org/abs/2408.08739)
- "Most submissions outperform the baselines, with 27 teams beating the best B02 baseline." [VERIFIED] — [Wang et al., "ASVspoof 5: Evaluation of Spoofing, Deepfake, and Adversarial Attack Detection Using Crowdsourced Speech", arXiv 2601.03944, accepted IEEE TASLP](https://arxiv.org/html/2601.03944)

**Top-5 systems, Track 1 (ranked by minDCF; evaluation set)** [VERIFIED, table extraction, Table 4] — [arXiv 2408.08739v1](https://arxiv.org/html/2408.08739v1)

| Condition | Team | minDCF | actDCF | Cllr | EER % |
|---|---|---|---|---|---|
| Closed | T32 | 0.2436 | 0.9956 | 0.9458 | 8.61 |
| Closed | T47 | 0.2660 | 0.3380 | 0.6091 | 9.18 |
| Closed | T24 | 0.2975 | 0.2976 | 0.4182 | 10.43 |
| Closed | T45 | 0.3948 | 1.0000 | 0.8515 | 14.33 |
| Closed | T13 | 0.4025 | 0.4218 | 0.5238 | 14.75 |
| Open | T45 | 0.0750 | 1.0000 | 0.7923 | 2.59 |
| Open | T36 | 0.0936 | 1.0000 | 0.8874 | 3.41 |
| Open | T27 | 0.0937 | 0.1375 | 0.1927 | 3.42 |
| Open | T23 | 0.1124 | 1.0000 | 0.9179 | 4.16 |
| Open | T43 | 0.1149 | 0.5729 | 0.9562 | 4.04 |

- Track 2 (SASV, closed): baseline B03 (fusion) min a-DCF 0.6806, B04 (integrated) 0.5741; best closed T45 min a-DCF 0.2814; best open T45 0.0756. [VERIFIED, table extraction, Table 5] — [arXiv 2408.08739v1](https://arxiv.org/html/2408.08739v1)
- Number of participants: the 2024 summary paper reports 54 participants; the 2026 journal paper reports results "for the submissions of 53 participating teams". [VERIFIED both; the two documents differ by one] — [arXiv 2408.08739v1](https://arxiv.org/html/2408.08739v1); [arXiv 2601.03944 abs](https://arxiv.org/abs/2601.03944)

**What the top systems had in common** [VERIFIED] — [arXiv 2601.03944](https://arxiv.org/html/2601.03944)
- Closed condition: "there is no use of SSL frontends"; reliance on DSP-style augmentation (SpecAugment, RawBoost, codec compression, speed perturbation); most were ensembles, "fusion strategies typically combining three-to-four subsystems."
- Open condition: SSL front-ends dominate (wav2vec 2.0 and WavLM fine-tuned with a lightweight back-end); "System fusion involves two-to-six subsystems", weighted score averaging most common.

**Organisers' conclusions on remaining difficulty** [VERIFIED] — [arXiv 2601.03944](https://arxiv.org/html/2601.03944); abstract at [arXiv 2601.03944 abs](https://arxiv.org/abs/2601.03944)
- Abstract-level conclusion: many solutions perform well, but "performance degrades under adversarial attacks and the application of neural encoding/compression schemes."
- Codec ranking: "DNN-based Encodec compression and its combination with MP3 are the most challenging", followed by "narrow band 8 kHz DSP-based codecs", then "16 kHz DSP-based codecs."
- Encodec, closed condition: "The top-1 submission in the closed condition is substantially better (minDCF=0.35)" than the second-best (minDCF=0.55). Encodec, open condition: top-3 submissions below minDCF 0.2; "the median minDCF of the top 50% submissions is 0.26"; "In other cases, the median minDCF is below 0.2."
- Neural codecs "can introduce artefacts that are similar to those introduced using vocoders" — i.e. codec-processed bona fide speech can look spoofed.
- Adversarial attacks: "the Malafide attack provokes a substantial increase in the minDCF for attacks A18"; Malacopula "is also damaging, albeit to a lesser extent"; "the adversarial post-processing of spoof/deepfake attacks can increase the decision error rates of many CM systems." Adding Malacopula (A27, A30) "provokes an increase of more than 0.1 in the median min a-DCF for the top 50% of submissions" (Track 2).
- Hardest attacks: closed — "The most challenging attack is that of A19, the concatenative MaryTTS system"; open — "The most challenging to detect is A28" (a YourTTS system, minDCF 0.33). Easiest: "The lowest minDCFs are obtained for attacks A21 and A29" (zero-shot TTS).
- Calibration: the best open system T45 "produces scores in the range of 0 to 1 (likely posterior probabilities), which is incompatible with Bayes' decisions made using LLRs"; a logit transform gives "dramatic improvements"; "calibration-sensitive metrics may be adopted as primary evaluation metrics in future editions."
- Generalisation: "Generalization remains a holy grail in speech spoof/deepfake detection."; "Generalisation remains a challenge."

**Cross-dataset test of four top open-condition ASVspoof 5 systems (EER %, Table IV)** [VERIFIED, table extraction] — [arXiv 2601.03944](https://arxiv.org/html/2601.03944)

| Test set | T36 | T27 | T23 | T43 |
|---|---|---|---|---|
| ASVspoof 5 Track 1 | 3.37 | 3.30 | 4.23 | 4.33 |
| ASVspoof 2015 | 10.8 | 10.40 | 12.3 | 10.6 |
| ASVspoof 2019 LA | 16.27 | 17.33 | 16.73 | 26.63 |
| ASVspoof 2021 LA | 15.73 | 18.7 | 13.13 | 25.57 |
| ASVspoof 2021 DF | 11.57 | 10.63 | 14.87 | 14.2 |
| In-the-Wild | 14.71 | 13.37 | 10.2 | 6.85 |

- "with only one exception (T43, ITW), EERs increase to over 10% for all four systems." and "none of the training configurations leads to acceptable EERs for the full set of databases." [VERIFIED] — [arXiv 2601.03944](https://arxiv.org/html/2601.03944)

**Individual team / post-challenge numbers on the ASVspoof 5 evaluation set**
- BUT (Rohdin et al.): closed (ResNet18) minDCF 0.5809, actDCF 0.8537, Cllr 4.0994, EER 23.34%; open (fusion) minDCF 0.2573, actDCF 1.0000, Cllr 0.9955, EER 9.28%. [VERIFIED] — [arXiv 2408.11152](https://arxiv.org/html/2408.11152v1)
- Nes2Net / Nes2Net-X (trained on ASVspoof 5 train): EER 6.13 / 5.92 on ASVspoof 5 eval; AASIST back-end reference 6.08. [VERIFIED, table extraction, Table VIII] — [Liu et al., Nes2Net, arXiv 2504.05657v2 (IEEE T-IFS 2025)](https://arxiv.org/html/2504.05657v2)
- MoLEx (WavLM-Large + mixture of LoRA experts, trained on ASVspoof 5 train): dev EER 1.25, eval EER 5.56; 12-layer WavLM without MoLEx 9.62; listed "WavLM-RawBoost" comparison 5.5. [VERIFIED, table extraction, Tables III–IV] — [Pan et al., arXiv 2509.09175](https://arxiv.org/html/2509.09175v1)
- WeDefense toolkit recipes: wav2vec2_large_960 + MHFA dev 1.235 / eval 8.083; with MUSAN+RIR augmentation dev 0.648 / eval 4.821; Fbank LCNN-LSTM eval 50.432; ResNet18 eval 32.572. [VERIFIED, table extraction, Tables II–III] — [Zhang et al., WeDefense, arXiv 2601.15240](https://arxiv.org/html/2601.15240)
- Models trained on ASVspoof 2019 LA and tested (zero-shot) on ASVspoof 5: XLSR+SLS 18.76; Wav2Vec2-AASIST 16.24; AASIST 35.53; RawNet2 40.67 (Speech DF Arena "ASVspoof 2024" column). [VERIFIED, table extraction] — [Speech DF Arena, arXiv 2509.02859](https://arxiv.org/html/2509.02859v1); XLSR-SLS 18.76 and W2V2-AASIST 16.25 independently on [HF XLSR-SLS card](https://huggingface.co/SpeechAntiSpoofingBenchmarks/XLSR-SLS) and [HF W2V2-AASIST card](https://huggingface.co/SpeechAntiSpoofingBenchmarks/W2V2-AASIST)

### Inferences
- The gap between dev and eval on ASVspoof 5 is very large for every published system (e.g. 1.235 → 8.083, 1.25 → 5.56, 0.648 → 4.821): low dev EER is not evidence of deployed accuracy.
- An honest statement for the team: "the best ASVspoof 5 open-condition ensembles reach about 2.6–4% EER in-domain, but the same systems sit at 7–27% EER on older or in-the-wild sets" (ASVspoof 5 Table IV).
- Because three of the five top open systems have actDCF = 1.0000, a low EER/minDCF system can still be useless at a fixed operating threshold unless scores are calibrated.
- MoLEx's comparison row "Best challenge submission 8.61" corresponds to the closed-condition winner (T32), not the open-condition winner (2.59% EER); SSL-based single systems at ~5.5% are therefore not better than the best open-condition ensembles.

### Gaps
- Could not verify: per-codec minDCF values for each of C00–C11 and per-attack minDCF values — they are only in figures of arXiv 2601.03944.
- Could not verify: Vicomtech-UGR closed-condition figures (minDCF 0.6598, EER 28.41%) — seen only in a search snippet for [arXiv 2408.10361](https://arxiv.org/pdf/2408.10361). [NOT VERIFIED]
- The identity (architecture) of anonymised teams T32, T45, etc. was not mapped to named papers.
- Table IV's ASVspoof 5 EERs (e.g. T36 3.37) differ slightly from the 2024 summary table (T36 3.41); the papers do not explain the difference in the text read.

---

## 2. Best published results 2024–2026 on ASVspoof 2021 LA/DF and In-the-Wild; public leaderboards; cross-dataset generalisation

### Takeaway
With training on ASVspoof 2019 LA only, the best published single systems (all built on a ~300M-parameter XLS-R/wav2vec 2.0 front-end) report about 0.8–2.9% EER on ASVspoof 2021 LA, 1.5–2.1% on ASVspoof 2021 DF and roughly 5–8% on In-the-Wild. Two public Hugging Face leaderboards exist (Speech DF Arena; Speech Anti-Spoofing Arena); the Speech DF Arena paper shows the best open-source system averaging 13.84% EER over 14 datasets (pooled 15.68%), with 33–51% EER on CodecFake for every open-source model, and states that "not a single model consistently outperforms others across all datasets."

### Cited Findings
**Published EERs, all models trained on ASVspoof 2019 LA (test sets: ASVspoof 2021 LA eval / ASVspoof 2021 DF eval / In-the-Wild)**

| System (year) | 21 LA | 21 DF | In-the-Wild | Status and source |
|---|---|---|---|---|
| XLS-R + AASIST, Tak et al. (2022) | 0.82 | 2.85 | not in README | [VERIFIED] [SSL_Anti-spoofing README](https://github.com/TakHemlata/SSL_Anti-spoofing) |
| XLS-R + SLS, Zhang/Wen/Hu (ACM MM 2024) | 2.87 | 1.92 | 7.46 | [VERIFIED] [SLS GitHub README](https://github.com/QiShanZhang/SLSforASVspoof-2021-DF) |
| XLSR-Conformer + TCM | 1.03 | 2.06 | 7.79 | [VERIFIED-SECONDARY] Table II of [Fake-Mamba, arXiv 2508.09294](https://arxiv.org/html/2508.09294v1) |
| XLSR-Mamba (DuaBiMamba) | 0.93 | 1.88 | 6.71 | [VERIFIED-SECONDARY] [arXiv 2508.09294](https://arxiv.org/html/2508.09294v1) |
| Nes2Net (T-IFS 2025), best (mean of 3 runs) | 1.61 (1.90) | 1.89 (2.12) | 5.80 (7.06) | [VERIFIED, table extraction] [arXiv 2504.05657v2](https://arxiv.org/html/2504.05657v2) |
| Nes2Net-X, best (mean) | 1.73 (1.95) | 1.65 (1.91); 1.49 (1.78) with 5-checkpoint averaging | 5.52 (6.60) | [VERIFIED, table extraction] [arXiv 2504.05657v2](https://arxiv.org/html/2504.05657v2) |
| Fake-Mamba (L), Xuan et al. (2025) | 0.97 | 1.74 | 5.85 | [VERIFIED, table extraction, Table II] [arXiv 2508.09294](https://arxiv.org/html/2508.09294v1) |
| LSR+LSA | 1.19 | 2.43 | 5.92 (5.54 with extra augmentation) | [VERIFIED-SECONDARY] comparison tables in [arXiv 2504.05657v2](https://arxiv.org/html/2504.05657v2) |
| MoE (mixture of experts) | – | 2.54 | 9.17 | [VERIFIED-SECONDARY] [arXiv 2504.05657v2](https://arxiv.org/html/2504.05657v2) |
| MoE-LoRA on Wav2Vec2-AASIST, Laakkonen et al. (2025) | 4.24 | 3.70 | 9.77 | [VERIFIED, table extraction, Table I] [arXiv 2509.13878](https://arxiv.org/html/2509.13878v1) |
| — same paper, full fine-tuning baseline | 5.84 | 5.29 | 14.03 | [VERIFIED, table extraction] [arXiv 2509.13878](https://arxiv.org/html/2509.13878v1) |
| MoLEx (WavLM-Large), Pan et al. (2025) | 4.31 | 3.32 | 9.60 (text: 9.63) | [VERIFIED, table extraction, Table V] [arXiv 2509.09175](https://arxiv.org/html/2509.09175v1) |

- Probing-guided layer selection on a frozen XLS-R-300M (4 layers, 1.34M trainable parameters): "4.94 ± 0.32% EER on In-the-Wild" and "5.07% cross-domain average over four shared datasets", described as a 28% relative improvement over the best prior frozen-backbone result. Training set not named on the abstract page. [VERIFIED] — [Beheshti et al., arXiv 2606.30791 (June 2026, submitted to Computer Speech & Language)](https://arxiv.org/abs/2606.30791)
- MoE-LoRA: average EER over six test sets (19 LA, 21 LA, 21 DF, In-the-Wild, FakeAVCeleb, ASVspoof 5) drops from 8.55 (full fine-tuning) to 6.08; its ASVspoof 5 EER is still 16.75 and In-the-Wild 9.77. [VERIFIED, table extraction] — [arXiv 2509.13878](https://arxiv.org/html/2509.13878v1)
- Model sizes: the XLS-R-based systems above carry about 318–341M parameters in total (XLSR-SLS 341.49M, Fake-Mamba (L) 319.72M); back-end only: Nes2Net 511k parameters / 58.11 MMACs, AASIST back-end 447k / 707.65 MMACs, SLS back-end 23,399k. [VERIFIED, table extraction] — [arXiv 2508.09294](https://arxiv.org/html/2508.09294v1); [arXiv 2504.05657v2](https://arxiv.org/html/2504.05657v2)

**Public leaderboards**
- Speech DF Arena: leaderboard on Hugging Face (Space "Speech-Arena-2025/Speech-DF-Arena", status Running), toolkit on GitHub; "Speech DF Arena provides a toolkit to uniformly evaluate detection systems"; preprint (v1, 2 Sep 2025) covers 14 evaluation sets, 12 open-source and 3 proprietary systems; metrics EER, pooled EER, accuracy, F1. [VERIFIED] — [arXiv 2509.02859](https://arxiv.org/abs/2509.02859); [HF Space](https://huggingface.co/spaces/Speech-Arena-2025/Speech-DF-Arena); [GitHub toolkit](https://github.com/Speech-Arena/speech_df_arena)
- Speech Anti-Spoofing Arena (lab260 / "SpeechAntiSpoofingBenchmarks" organisation on Hugging Face): model cards carry per-dataset EERs with pinned score files; it uses a "deterministic first-64,600-sample window" and curated ASVspoof 2021 trial sets, so absolute EERs differ from the papers' official-key numbers. [VERIFIED via model cards] — [HF W2V2-AASIST card](https://huggingface.co/SpeechAntiSpoofingBenchmarks/W2V2-AASIST); [HF XLSR-SLS card](https://huggingface.co/SpeechAntiSpoofingBenchmarks/XLSR-SLS)

**Speech DF Arena results (EER %, Tables 2–3 of the preprint; selected columns)** [VERIFIED, table extraction; column alignment cross-checked against the primary papers for XLSR+SLS, XLSR-Mamba and Wav2Vec2-AASIST] — [arXiv 2509.02859v1](https://arxiv.org/html/2509.02859v1)

| System | In-the-Wild | ASVspoof 2019 | 21 LA | 21 DF | ASVspoof 5 ("2024") | CodecFake | ADD22 T1 | Avg (14 sets) | Pooled |
|---|---|---|---|---|---|---|---|---|---|
| Whispeak (proprietary) | 1.26 | 0.39 | 3.58 | 3.23 | 9.92 | 0.86 | 11.94 | 3.05 | 3.00 |
| Syntra Detector (proprietary) | 3.97 | 1.48 | 14.05 | 2.02 | 15.96 | 1.18 | 23.58 | 5.76 | 11.29 |
| Resemble Detect (proprietary) | 3.94 | 1.32 | 1.64 | 3.79 | 16.29 | 33.04 | 28.21 | 10.69 | 12.37 |
| XLSR+SLS | 7.45 | 0.23 | 2.86 | 1.91 | 18.76 | 33.43 | 33.95 | 13.84 | 15.68 |
| TCM | 7.79 | 0.18 | 2.99 | 2.14 | 18.85 | 36.00 | 37.40 | 15.77 | 16.35 |
| Nes2NetX | 7.75 | 0.12 | 2.17 | 1.49 | 22.05 | 39.34 | 34.47 | 16.11 | 17.04 |
| Wav2Vec2 AASIST | 11.19 | 0.22 | 0.82 | 6.63 | 16.24 | 43.36 | 31.04 | 18.02 | 19.47 |
| XLSR Mamba | 6.70 | 0.42 | 0.93 | 1.88 | 14.40 | 35.26 | 34.22 | 14.21 | 20.12 |
| AASIST | 43.00 | 0.82 | 11.46 | 21.07 | 35.53 | 51.05 | 47.91 | 34.49 | 33.16 |
| RawNet2 | 49.00 | 4.59 | 9.48 | 22.38 | 40.67 | 49.75 | 50.35 | 35.75 | 35.66 |

- Arena conclusions: "not a single model consistently outperforms others across all datasets."; "While many models perform well on specific datasets, they often struggle against unseen, out-of-distribution attacks."; "Our study presents many systems exhibiting high EER in out-of-domain scenarios."; for pooled vs average EER: "This suggests that these models may perform well on some datasets but are less consistent across pooled evaluations with a global threshold."; "Even basic data augmentation introduces significant challenges for SOTA systems." (reverberation worst). [VERIFIED] — [arXiv 2509.02859v1](https://arxiv.org/html/2509.02859v1)
- Speech Anti-Spoofing Arena, W2V2-AASIST (trained on ASVspoof 2019 LA + RawBoost), EER %: ASVspoof2019_LA 0.22 (in-domain); ASVspoof2021_LA 8.11; ASVspoof2021_DF 8.32; InTheWild 11.22; CD-ADD 38.57; SONAR 46.12; LibriSeVoc 11.21; CFAD 17.28; CVoiceFake_small 21.79; ASVspoof5 16.25. [VERIFIED] — [HF W2V2-AASIST card](https://huggingface.co/SpeechAntiSpoofingBenchmarks/W2V2-AASIST)
- Speech Anti-Spoofing Arena, XLSR-SLS: ASVspoof2021_DF 3.93; ASVspoof2021_LA 7.39; InTheWild 7.46; ASVspoof2019_LA 0.23; CD-ADD 9.81; LibriSeVoc 1.86; SONAR 24.19; CFAD 12.81; CVoiceFake_small 10.53; ASVspoof5 18.76; listed as "#1 of 10" at the time of reading. [VERIFIED] — [HF XLSR-SLS card](https://huggingface.co/SpeechAntiSpoofingBenchmarks/XLSR-SLS)
- DeepFense (456 checkpoints, 13 test sets): macro-average EER by front-end — Wav2Vec2 25.5%, EAT 31.4%, WavLM 32.4%, HuBERT 33.6%; by back-end the spread is under 1% (AASIST 30.3% to MLP 31.1%); best single system (Wav2Vec2 + MLP trained on CodecFake) 17.16%; per-language EER ranges of 25–31% under CodecFake training. [VERIFIED, extraction] — [El Kheir et al., DeepFense, arXiv 2604.08450](https://arxiv.org/html/2604.08450v1)

### Inferences
- "Best EER on ASVspoof 2021" has saturated around 1–2% and is no longer informative; the In-the-Wild column (5–7.5% for the best, 43–49% for non-SSL AASIST/RawNet2) and the multi-dataset average (≥13.8% for open-source systems) are the honest indicators.
- The front-end (a large multilingual SSL model, in practice XLS-R 300M) matters far more than the classifier back-end (DeepFense; Nes2Net vs AASIST back-end differences are a few tenths of a percent).
- Proprietary systems in Speech DF Arena score much better (3–11% average), but the paper gives no training-data disclosure, so overlap with benchmark data cannot be excluded; treat as "vendor-evaluated on public sets", not as proof of generalisation.
- The same model yields different EERs on "the same" test set under different protocols (XLSR-SLS on ASVspoof 2021 DF: 1.92 official keys vs 3.93 Arena trial set; W2V2-AASIST on 21 LA: 0.82 vs 8.11), so protocol must always be named.

### Gaps
- Could not verify: the live Speech DF Arena leaderboard content (page is rendered dynamically; no data file visible in the Space repository). Current standings are therefore unknown.
- Could not verify: the journal version of Speech DF Arena (IEEE Open Journal of Signal Processing 2026, said to cover 14 open-source + 4 proprietary systems) — search snippet only; the arXiv listing shows only v1. [NOT VERIFIED]
- Could not verify: Hiya's claim to rank #1 (average) on Speech DF Arena as of February 2026 — vendor blog, not opened. [NOT VERIFIED]
- Could not verify: ShiftySpeech single-HiFiGAN-vocoder detector reaching 5.70% EER on In-the-Wild — search snippet only for [arXiv 2502.05674](https://arxiv.org/abs/2502.05674). [NOT VERIFIED]
- No MMS-based (Meta Massively Multilingual Speech) detector result on ASVspoof 2021 / In-the-Wild was found in this session.
- Primary papers for TCM, XLSR-Mamba, LSR+LSA and MoE were not opened; their figures are from later comparison tables.

---

## 3. Real-world benchmarks: degradation on in-the-wild / social-media / presented audio

### Takeaway
Every 2024–2026 real-world benchmark shows large drops for detectors trained on laboratory corpora: open-source audio detectors fall to AUC 0.43–0.58 on Deepfake-Eval-2024 (a 48% AUC decrease), ASVspoof-2019-trained AASIST gets 23.51% EER and RawNet2 58.79% on SpoofCeleb, XLSR-AASIST gets 32.51% EER on social-media audio (Fake Speech Wild), and loudspeaker replay raises the best model's EER from 4.7% to 18.2% (ReplayDF). Retraining on in-domain data repairs most of the gap, which shows the problem is distribution shift, not model capacity.

### Cited Findings
- Deepfake-Eval-2024 (in-the-wild deepfakes circulated in 2024): 56.5 hours of audio (1,820 audio files: 1,110 real, 710 fake; 42 languages in the audio set; whole dataset 88 websites, 52 languages). Abstract: "AUC decreasing by 50% for video, 48% for audio, and 45% for image models". Off-the-shelf audio detectors on the set: AASIST AUC 0.43 (accuracy 0.42), RawNet2 AUC 0.53 (0.48), P3 AUC 0.58 (0.36), versus 0.99–1.00 AUC on their original benchmarks. Models were run on four-second segments. After fine-tuning on Deepfake-Eval-2024: AASIST AUC 0.906, RawNet2 0.876, P3 0.920 (accuracy up to 0.855). Best commercial audio detector: accuracy 0.89, AUC 0.93; the paper notes commercial audio performance is likely inflated because labelling partly relied on existing detectors. Commercial models "do not yet reach the accuracy of deepfake forensic analysts". [VERIFIED, table extraction] — [Chandra et al., arXiv 2503.02857v4](https://arxiv.org/html/2503.02857v4); abstract figures at [arXiv 2503.02857](https://arxiv.org/abs/2503.02857)
- SpoofCeleb (2.5M+ utterances, 1,251 speakers, 23 attacks, built from VoxCeleb1), evaluation set, Table 6: RawNet2 trained on ASVspoof 2019 → EER 58.79, minDCF 0.9990; AASIST trained on ASVspoof 2019 → EER 23.51, minDCF 0.4710; RawNet2 trained on SpoofCeleb → EER 1.12, minDCF 0.0290; AASIST trained on SpoofCeleb → EER 2.37, minDCF 0.0328. "existing SDD models not trained on in-the-wild data struggle to distinguish between spoofed samples and bona fide speech." [VERIFIED, table extraction] — [Jung et al., arXiv 2409.17285v2](https://arxiv.org/html/2409.17285v2)
- Fake Speech Wild (FSW; 254 hours from Bilibili, YouTube, Douyin, Ximalaya; Chinese): XLSR-AASIST EER on FSW 32.51 when trained on ASVspoof 2019 LA, 21.82 when trained on Codecfake, 17.23 co-trained (19LA + CFAD + Codecfake); WavLM-AASIST 36.01 / 34.54 / 31.46; after adding FSW training data plus MUSAN/RIR augmentation FSW EER 11.58 and average over all evaluation sets 3.54. [VERIFIED for the 3.54 average in the abstract; other cells VERIFIED by table extraction with garbled headers — re-check before quoting] — [Xie et al., arXiv 2508.10559](https://arxiv.org/html/2508.10559v1)
- Replay (loudspeaker → microphone re-recording), ReplayDF (109 speaker–microphone combinations, six languages, four TTS models; Interspeech 2025): across six open-source detectors the top model W2V2-AASIST has its EER "surging from 4.7% to 18.2%"; even with adaptive room-impulse-response retraining it stays at "an 11.0% EER". [VERIFIED] — [Müller et al., arXiv 2505.14862](https://arxiv.org/abs/2505.14862)
- Presentation over a communication channel (Microsoft, 2025–2026): the gap comes mainly from "the difference between raw deepfake audio" and audio presented through a phone channel; their data framework "improved deepfake detection accuracy by 39% in more robust and realistic lab setups, and by 57% on a real-world benchmark." On a held-out real-call benchmark ("Fraud Academy", 2,263 call segments, 1,120 with spoof attacks, 80 participants) the fully augmented WavLM-LLGF model detects 88.2% of injection attacks and 76.3% of loudspeaker-playback attacks at FAR = 1%. [VERIFIED] — [Delgado et al., "On Deepfake Voice Detection – It's All in the Presentation", arXiv 2509.26471](https://arxiv.org/html/2509.26471)
- ShiftySpeech (3,000+ hours, 7 source domains, 6 TTS systems, 12 vocoders, 3 languages): all tested distribution shifts degrade state-of-the-art SSL-based detectors; authors conclude production deployment should be evaluated against anticipated shifts. [VERIFIED, abstract paraphrase] — [Garg et al., arXiv 2502.05674](https://arxiv.org/abs/2502.05674)
- ASVspoof 2021 DF: best system 15.64% EER on the evaluation set while the best progress-set system was under 1%; the same top system (T23) has 23.39% EER when bona fide trials come from VCC 2018 and 0.33% when both classes come from ASVspoof 2019 data (overfitting to the bona fide source distribution). [VERIFIED, extraction via ar5iv] — [Liu et al., "ASVspoof 2021: Towards Spoofed and Deepfake Speech Detection in the Wild", ar5iv 2210.02437](https://ar5iv.labs.arxiv.org/html/2210.02437)
- In-the-Wild column of Speech DF Arena: AASIST 43.00, RawNet2 49.00, RawGAT-ST 52.53 versus 0.82–4.59 on ASVspoof 2019 for the same models. [VERIFIED, table extraction] — [arXiv 2509.02859v1](https://arxiv.org/html/2509.02859v1)
- In-the-Wild EER for ASVspoof-2019-LA-trained models in the Codecfake paper: Mel-LCNN 47.021, W2V2-LCNN 41.385, WavLM-AASIST 17.917, W2V2-AASIST 23.713. [VERIFIED, table extraction] — [Xie et al., arXiv 2405.04880v3](https://arxiv.org/html/2405.04880v3)

### Inferences
- Size of the drop, stated carefully: lab-trained non-SSL detectors go from ~1–5% EER in-domain to 23–59% EER on in-the-wild sets (SpoofCeleb, In-the-Wild); SSL-based detectors go from <1% to roughly 5–33% depending on the set. These are different test sets, so the figures illustrate a pattern rather than one comparable number.
- Physical replay (playing the clone through a speaker into the phone) is a distinct and under-tested failure mode: it is exactly the scenario for a voice-clone scam played into a handset.
- "Fine-tuned on the target domain" numbers (Deepfake-Eval-2024 AUC ~0.9, SpoofCeleb 1–2% EER, FSW 11.58%) are upper bounds that assume labelled in-domain data; they are not what a student prototype will see on new audio.

### Gaps
- Deepfake-Eval-2024 gives no measured human-analyst accuracy for audio; only an estimate ("at least 90%") from a 7.9% inter-labeler disagreement.
- The Microsoft paper's Base-only → real-world before/after numbers are only in a figure; the 39% / 57% improvements are not defined as relative or absolute in the text read.
- No 2024–2026 benchmark made of real Indian telephone scam calls was found.

---

## 4. Short and streaming audio; low-latency and on-device detectors

### Takeaway
Most detectors are built for a fixed ~4 s window (64,600 samples at 16 kHz) and accuracy falls steeply below 2–3 s: on In-the-Wild, a top XLS-R model has 9.75% EER for clips under 3 s versus 2.71% for clips over 6 s, and standard models' EER rises by a factor of roughly 3 to 13 when the input shrinks from 2 s to 0.5 s (e.g. AASIST 0.99% → 5.88%, RawNet2 1.70% → 21.38% on ADD-C). Lightweight/streaming detectors exist (0.99–2.14M parameters; RTF well under 1), but their reported accuracy is on in-domain test sets, and the one mobile on-device result on a hard benchmark is 11.38% EER on ASVspoof 2021 DF.

### Cited Findings
- Standard input window: W2V2-AASIST and XLSR-SLS take raw 16 kHz audio cropped or padded to 64,600 samples (about 4.04 s); shorter inputs are tile-repeated. [VERIFIED] — [HF W2V2-AASIST card](https://huggingface.co/SpeechAntiSpoofingBenchmarks/W2V2-AASIST)
- "Most existing methods are designed under fixed audio input lengths (3–4s)"; shorter clips are truncated/padded, creating a train/test duration mismatch. [VERIFIED, paraphrase of the paper's statement] — [Shi et al., "Audio Deepfake Detection at the First Greeting: 'Hi!'", arXiv 2601.19573 (Jan 2026 preprint)](https://arxiv.org/html/2601.19573v1)
- EER versus input duration (models trained per duration; average EER over ADD-C conditions C0–C5, i.e. clean plus six codecs under packet loss; Table 1) [VERIFIED, table extraction] — [arXiv 2601.19573](https://arxiv.org/html/2601.19573v1)

| Model | 0.5 s | 1.0 s | 1.5 s | 2.0 s |
|---|---|---|---|---|
| LCNN | 8.89 | 4.51 | 2.47 | 1.50 |
| RawNet2 | 21.38 | 4.43 | 2.43 | 1.70 |
| AASIST | 5.88 | 4.73 | 2.10 | 0.99 |
| AASIST-L | 9.30 | 6.44 | 3.86 | 2.78 |
| RawGAT-ST | 4.52 | 2.74 | 1.75 | 1.02 |
| S-MGAA-MFCC (proposed) | 3.44 | 1.50 | 0.75 | 0.36 |

- S-MGAA efficiency: 0.99M parameters (0.5 s input) to 2.14M (2.0 s); real-time factor 0.38 (0.5 s) to 0.10 (2.0 s); 0.02–0.08 GFLOPs versus 36.12 GFLOPs for RawGAT-ST and 2.23–9.02 for AASIST variants. Training corpus: Fake-or-Real, WaveFake, LJSpeech, MLAAD-EN, M-AILABS, ASVspoof 2021 LA; test set ADD-C (same source corpora). [VERIFIED, table extraction] — [arXiv 2601.19573](https://arxiv.org/html/2601.19573v1)
- In-the-Wild EER by utterance duration for XLS-R + BiMamba models trained on ASVspoof 2019 LA (Table IV): PN-BiMamba, 7 blocks: <3 s 9.75; 3–4 s 4.45; 4–5 s 3.60; 5–6 s 2.83; >6 s 2.71. ConBiMamba, 7 blocks: 9.44 / 5.12 / 3.97 / 4.58 / 3.88. TransBiMamba, 4 blocks: 15.14 / 9.51 / 7.26 / 7.22 / 5.48. [VERIFIED, table extraction] — [Xuan et al., Fake-Mamba, arXiv 2508.09294](https://arxiv.org/html/2508.09294v1)
- Fake-Mamba reports real-time factors for 1–6 s utterances "averaged over 100 runs on the same GPU" and states Fake-Mamba (L) has "consistently lower RTFs for all the utterance durations" than XLSR-Conformer; the exact per-duration RTF values (about 0.028 at 1 s falling to about 0.006 at 6 s) were read from garbled figure text. [statement VERIFIED; exact RTF values NOT VERIFIED] — [arXiv 2508.09294](https://arxiv.org/html/2508.09294v1)
- Deepfake-Eval-2024 had to run open-source audio models "on four-second segments because of their input limit". [VERIFIED] — [arXiv 2503.02857v4](https://arxiv.org/html/2503.02857v4)
- On-device graph model SPECTRA (NeurIPS 2026 "NewInML" affinity-event poster, single author): EER 11.38% on ASVspoof 2021 DF (full-precision model); real-time factor 0.0767 "natively on physical mobile hardware"; model size and device not stated on the page. [VERIFIED as stated on the listing; low evidential weight] — [NeurIPS 2026 listing](https://neurips.cc/virtual/2026/180062)
- SENTRY (Oct 2026 preprint), streaming edge detector using integer wavelet features + gradient-boosted trees: 5.05% EER (94.75% accuracy) on ASVspoof 2019 LA attacks A01–A06 at 8 kHz μ-law telephony; 1.25% EER on WaveFake (closed set); decision returned 220 ns after a feature vector is ready; feature front end on one Arm Cortex-A53 core, classifier synthesised for a Xilinx Zynq UltraScale+ MPSoC. [VERIFIED] — [Banerjee et al., arXiv 2610.24468](https://arxiv.org/abs/2610.24468)
- Browser-plugin detector with a truncated SSL backbone + logistic classifier (Pascu, Oneata, Cucu, Müller; June 2026 preprint): "Outperforms the baseline AASIST by 10%" and "Improves inference speed by 40%" (metric and relative/absolute not specified on the abstract page). [VERIFIED abstract statements] — [arXiv 2606.30780](https://arxiv.org/abs/2606.30780)
- Real-time RVC voice-conversion detection classifying one-second segments with call-level aggregation on the DEEP-VOICE dataset; no numeric accuracy on the abstract page. [VERIFIED description only] — [Chinchmalatpure et al., arXiv 2601.04227](https://arxiv.org/abs/2601.04227)
- Small non-SSL models for reference: AASIST-L has 85,306 parameters, with 0.99% EER / 0.0309 min t-DCF on ASVspoof 2019 LA (AASIST: 0.83% / 0.0275). [VERIFIED] — [clovaai/aasist README](https://github.com/clovaai/aasist)

### Inferences
- For a call-screening prototype, a per-window decision on 1–2 s of audio will be several times less reliable than a decision on ≥4–6 s; scores should be accumulated over a call rather than issued per second.
- The small models that reach <2% EER at 1–2 s do so on test data drawn from the same corpora as their training data (ADD-C); cross-dataset behaviour of such tiny models is likely far worse (compare AASIST/RawNet2 at 43–49% EER on In-the-Wild in Speech DF Arena).
- The accurate models are ~300M-parameter SSL systems; published real-time factors for them are GPU figures. No verified source in this session shows an SSL-class detector meeting phone-CPU latency with In-the-Wild-level accuracy.

### Gaps
- Could not verify: Aurigin "Apollo" vendor claim of <50 ms latency and 2.3% weighted EER at 3 s (Biometric Update article, not opened). [NOT VERIFIED]
- Could not verify: a survey target of "<5 MB, <200 ms latency, RTF <0.1 on mobile CPUs" attributed in a search snippet to [arXiv 2508.16843](https://arxiv.org/abs/2508.16843); the abstract page does not contain it. [NOT VERIFIED]
- Could not verify: truncated-XLS-R browser plugin details (first 7 layers, average EER 8.4% out-of-domain) — search snippet only. [NOT VERIFIED]
- No peer-reviewed study was found that measures a streaming (chunk-by-chunk, causal) version of an XLS-R detector on In-the-Wild.

---

## 5. Telephone channel and codecs (narrowband, packet loss, neural codecs / codec-LM TTS)

### Takeaway
Classical telephony codecs cost some accuracy (narrowband conditions are worse than wideband; baselines lose on average 5.30% EER when ADD-C audio passes through VoLTE/VoIP codecs; EER rises further at 20% packet loss), but the dominant failure is neural codecs: detectors trained on vocoder-era data (ASVspoof 2019) show 36–46% average EER on Codecfake, 33–51% on CodecFake in Speech DF Arena, and 25–36% on VALL-E X / SpeechX demo audio, while codec-aware training brings this to well under 1% in-domain. ASVspoof 5 confirms Encodec (alone or with MP3) is the hardest compression condition, ahead of 8 kHz narrowband codecs.

### Cited Findings
**ASVspoof 2021 LA (telephony codecs and transmission)**
- Abstract: LA countermeasures are "robust to newly introduced encoding and transmission effects." [VERIFIED] — [arXiv 2210.02437](https://arxiv.org/abs/2210.02437)
- Detailed analysis: wideband conditions (no codec, G.722, OPUS) give lower min t-DCF than narrowband ones (a-law, PSTN, μ-law, GSM); among narrowband conditions GSM (C6) and PSTN + VoIP with μ-law (C3) are worst; transmission route has little impact; for attack A18 the median t-DCF rises from about 0.4 under C1 (no encoding) to over 0.8 under C3 and about 0.7 under C6. Best LA system T23: min t-DCF 0.2176, EER 1.32% (pairing read from a garbled table). [VERIFIED, extraction via ar5iv; per-codec values are from figures described in text] — [ar5iv 2210.02437](https://ar5iv.labs.arxiv.org/html/2210.02437)

**ASVspoof 5 codec conditions**
- Conditions: C00 no codec; C01–C07 at 16 kHz; C08–C11 narrowband ("down-sampled to 8 kHz, processed with the codec, and up-sampled to 16 kHz"). [VERIFIED] — [arXiv 2408.08739v1](https://arxiv.org/html/2408.08739v1)
- Difficulty ranking: Encodec and Encodec+MP3 most challenging, then 8 kHz narrowband DSP codecs, then 16 kHz DSP codecs; Encodec closed-condition top-1 minDCF 0.35 versus 0.55 for the runner-up; open condition median minDCF of the top 50% is 0.26 for Encodec and below 0.2 otherwise. [VERIFIED] — [arXiv 2601.03944](https://arxiv.org/html/2601.03944)

**VoLTE/VoIP codecs and packet loss (ADD-C: AMR-WB, EVS, IVAS, OPUS, Speex-WB, SILK; packet-loss rates 0/1/5/10/20%)**
- "the baseline models experienced an average degradation of 5.30% in EER, 3.16% in AUC and 3.34% in F1-score" from clean (C0) to codec (C1) for GMM, LCNN, AASIST trained on original data; "A notable performance drop is observed from C0 to C1–C5."; with codec/packet-loss augmentation "The EER remains unchanged". [VERIFIED] — [Shi et al., arXiv 2504.12423v2](https://arxiv.org/html/2504.12423v2)
- EER by condition in the follow-up paper (Table 1; C0 clean, C1 codec only, C5 codec + 20% packet loss; in-domain test data; the authors note several baselines score worse on clean C0 than on C1 and attribute this to the absence of clean samples in training): LCNN 0.63 → 0.86 → 1.43; AASIST 0.33 → 0.26 → 0.77; AASIST-L 1.02 → 0.91 → 2.46; RawNet2 0.63 → 0.44 → 1.35; proposed MFCC model 0.10 → 0.10 → 0.34. Per-codec EER of the proposed model: OPUS 0.29, SILK 0.47, IVAS 0.50, AMR-WB 0.58, Speex(WB) 0.60, EVS 0.63. [VERIFIED, table extraction] — [Shi et al., arXiv 2508.01467](https://arxiv.org/html/2508.01467v1)
- A 8 kHz μ-law telephony evaluation exists for a lightweight detector: 5.05% EER on ASVspoof 2019 LA A01–A06. [VERIFIED] — [arXiv 2610.24468](https://arxiv.org/abs/2610.24468)

**Neural codecs and codec-language-model TTS (VALL-E-style)**
- CodecFake (Wu, Tseng, Lee; 15 codec models re-synthesising VCTK): AASIST / AASIST-L trained on ASVspoof "usually" show EERs "higher than 30%" across CodecFake test subsets. On codec-based generation (Table 3): ASVspoof-trained AASIST EER 9.93 on VALL-E (Hugging Face implementation), 36.11 on VALL-E X demo audio, 33.33 on SpeechX demo audio; AASIST-L 13.91 / 33.33 / 25.00. After training on CodecFake: "models trained from CodecFake train subsets A and E effectively detect fake speech generated by VALL-E, with remarkably low equal error rates (0.53% and 0.4%)"; best on VALL-E X 5.56 and SpeechX 8.33. [VERIFIED, table extraction] — [arXiv 2406.07237](https://arxiv.org/html/2406.07237v1)
- Codecfake (Xie et al.; 1,058,216 samples, English + Chinese, seven codecs, DAC held out): average EER over codec conditions C1–C7 for models trained on ASVspoof 2019 LA: Mel-LCNN 43.910, W2V2-LCNN 36.123, WavLM-AASIST 46.430, W2V2-AASIST 41.583 (per-condition range 19.481–53.122); codec-trained: 13.203 / 1.205 / 2.895 / 0.177; co-trained W2V2-AASIST with CSAM: 0.077 on codec conditions and 0.616 averaged over 19LA, In-the-Wild and C1–C7 (In-the-Wild 4.689). [VERIFIED, table extraction] — [arXiv 2405.04880v3](https://arxiv.org/html/2405.04880v3)
- Speech DF Arena CodecFake column: XLSR+SLS 33.43, TCM 36.00, Nes2NetX 39.34, Wav2Vec2-AASIST 43.36, AASIST 51.05; proprietary Whispeak 0.86, Syntra 1.18, Resemble Detect 33.04. [VERIFIED, table extraction] — [arXiv 2509.02859v1](https://arxiv.org/html/2509.02859v1)
- A second "Codecfake" paper (Lu et al.) reports codec-trained models reduce average EER by 41.406% relative to vocoder-trained models on its test set. [NOT VERIFIED — search snippet only] — [arXiv 2406.08112](https://arxiv.org/html/2406.08112v1)
- Indic neural-codec speech: AASIST trained on (English) CodecFake drops from 10.13% EER in-domain to 40.32% EER on Indic-CodecFake. [VERIFIED] — [arXiv 2604.19949](https://arxiv.org/html/2604.19949v1)

### Inferences
- For a phone-call use case, two distinct channel problems must be reported separately: (1) telephony codecs/packet loss, which mainly require codec augmentation at training time and cost a modest amount of EER when handled; (2) generation by neural-codec TTS, which defeats vocoder-trained detectors almost completely unless codec data is in training.
- ADD-C models are trained and tested on the same source corpora, so their sub-1% EERs measure codec robustness in isolation, not real-call accuracy.
- Because neural codec compression makes genuine speech look synthetic (ASVspoof 5 organisers), false alarms on genuine calls passing through newer AI codecs are a foreseeable risk.

### Gaps
- No verified per-codec EER table for classic narrowband telephony (G.711 a-law/μ-law, AMR-NB, GSM) with a modern SSL detector was found; ASVspoof 2021 LA reports only min t-DCF distributions in figures.
- ASVspoof 5 per-condition minDCF values for the 8 kHz conditions (C08–C11) are only in figures.
- No quantified study of Indian mobile-network conditions (VoLTE EVS/AMR-WB plus network loss) on Indic speech was found.

---

## 6. Indian languages: reported detection results and the drop for English-trained detectors

### Takeaway
English-trained detectors essentially fail on Indic speech when used without adaptation: AASIST / AASIST-L / RawNet2 trained on ASVspoof 2019 LA score 33–93% EER across IndicSynth test sets for 12 languages (Hindi XTTS-v2: 42.0 / 45.4 / 14.5%; Hindi FreeVC: 81.8 / 81.9 / 48.5%), and a WavLM-based MoLEx that the SEA-Spoof authors quote at 1.25% EER on ASVspoof 5 scores 64.50% (Hindi) and 68.60% (Tamil) on commercial-TTS fakes in SEA-Spoof. After training/fine-tuning on Indic data the same benchmarks report 0.06–0.08% (SEA-Spoof Hindi/Tamil) and 2.3–4.1% per language (Indic-CodecFake with SATYAM) — in-domain figures only.

### Cited Findings
**IndicSynth (ACL 2025; 4,000 hours synthetic, 989 target speakers, 12 languages; licence CC BY-NC 4.0)** — detectors trained on ASVspoof 2019 LA, "evaluated ... on IndicSynth without fine-tuning"; each test set = 4,000 + 4,000 bona fide (IndicSuperb) and 4,000 + 4,000 synthetic clips; EER % (Table 2). [VERIFIED — read directly from the ACL Anthology PDF text] — [Sharma, Ekbote, Gupta, ACL 2025](https://aclanthology.org/2025.acl-long.1070.pdf)

| Language | Generator | AASIST | AASIST-L | RawNet2 |
|---|---|---|---|---|
| Hindi | XTTS-v2 | 42.013 | 45.438 | 14.525 |
| Hindi | FreeVC24 | 81.775 | 81.913 | 48.513 |
| Marathi | XTTS-v2 | 56.712 | 52.825 | 48.037 |
| Marathi | FreeVC24 | 79.512 | 81.587 | 52.525 |
| Tamil | XTTS-v2 | 61.725 | 51.188 | 51.650 |
| Tamil | FreeVC24 | 81.700 | 83.138 | 54.999 |
| Telugu | XTTS-v2 | 54.275 | 52.700 | 46.275 |
| Telugu | FreeVC24 | 75.650 | 79.000 | 52.787 |
| Bengali | XTTS-v2 | 70.125 | 56.150 | 56.737 |
| Bengali | FreeVC24 | 87.963 | 86.563 | 53.537 |
| Bengali | VITS | 93.200 | 89.363 | 48.287 |
| Gujarati | XTTS-v2 | 65.050 | 55.150 | 50.113 |
| Gujarati | FreeVC24 | 86.163 | 86.888 | 53.425 |
| Kannada | XTTS-v2 | 55.563 | 49.188 | 42.425 |
| Kannada | FreeVC24 | 73.30 | 78.950 | 50.874 |
| Malayalam | XTTS-v2 | 67.575 | 55.013 | 46.888 |
| Malayalam | FreeVC24 | 85.825 | 83.600 | 55.675 |
| Odia | XTTS-v2 | 57.488 | 51.575 | 48.487 |
| Odia | FreeVC24 | 78.888 | 82.975 | 44.350 |
| Punjabi | XTTS-v2 | 57.575 | 52.863 | 47.225 |
| Punjabi | FreeVC24 | 81.925 | 82.225 | 53.775 |
| Sanskrit | XTTS-v2 | 33.438 | 38.775 | 7.95 |
| Sanskrit | FreeVC24 | 84.238 | 86.563 | 58.35 |
| Urdu | XTTS-v2 | 62.763 | 55.363 | 49.250 |
| Urdu | FreeVC24 | 78.088 | 79.825 | 50.438 |

- Reference in-domain figures quoted by the same paper: "The Aasist and Aasist-L achieve an EER of 0.83% and 0.99% on the LA evaluation set of the ASVspoof 2019"; RawNet2 22.38% on ASVspoof 2021 DF. Conclusion: "Such observations indicate a lack of generalizability of existing audio deepfake detection models to out-of-domain languages." [VERIFIED] — [ACL 2025.acl-long.1070](https://aclanthology.org/2025.acl-long.1070.pdf)
- A later paper summarises this as AASIST and RawNet2 "observed EERs exceeding 50% across most Indic languages, compared to sub-1% EER on ASVspoof 2019." [VERIFIED quote of the citing paper] — [Rai et al., arXiv 2608.12536](https://arxiv.org/html/2608.12536v1)

**SEA-Spoof (Tamil, Hindi, Thai, Indonesian, Malay, Vietnamese; 711.1 hours: 356.3 spoof / 354.8 bona fide; 10 open-source + 4 commercial generators incl. HeyGen, ElevenLabs, MiniMax, ChatGPT-4o-mini-TTS)** [VERIFIED, table extraction] — [Wu et al., arXiv 2509.19865v2](https://arxiv.org/html/2509.19865v2)
- Overall EER before fine-tuning: AASIST 43.32%, AASIST3 33.93%, MoLEx 43.822%; the paper states MoLEx reaches 1.25% EER on ASVspoof 5 but 43.8% on SEA-Spoof (note: 1.25% is the development-set figure in the MoLEx paper; its evaluation-set EER is 5.56% — see Section 1); after fine-tuning on SEA-Spoof MoLEx 0.2%.
- MoLEx on commercial-system fakes, before → after fine-tuning: Hindi 64.50% → 0.06%; Tamil 68.60% → 0.08%. All languages: open-source fakes 35.80% → 0.19%; commercial fakes 61.40% → 0.28%.
- "commercial models produce significantly harder fakes, yielding higher EERs."; benchmarking "reveals severe cross-lingual degradation".

**Indic-CodecFake (ICF; 12 languages from IndicSUPERB; neural-codec re-synthesis; ACL 2026 Findings per search listing, arXiv April 2026)** [VERIFIED, table extraction] — [Girish et al., arXiv 2604.19949](https://arxiv.org/html/2604.19949v1)
- English-trained → Indic: AASIST trained on CodecFake: 94.21% accuracy / 10.13% EER in-domain → 48.0% accuracy / 40.32% EER on ICF. Reverse (ICF → CodecFake): 29.81% EER.
- Trained on ICF (in-domain): AASIST 12.47% EER (90.60% acc.); MiO 9.04%; fine-tuned Qwen2-audio-base 8.34%; SATYAM 3.27% (98.32% acc.).
- Per-language EER (SATYAM, Table 3): Hindi 2.34, Marathi 2.52, Kannada 2.69, Odia 2.85, Bengali 2.95, Gujarati 2.98, Punjabi 3.16, Urdu 3.38, Sanskrit 3.41, Malayalam 3.64, Telugu 4.01, Tamil 4.11.
- Language-family transfer: Dravidian → Indo-European SATYAM 7.78% / AASIST 33.45%; Indo-European → Dravidian 8.48% / 38.73%. Unseen codecs: SATYAM 5.23% (clean) and 7.41% (noisy); AASIST 14.38% and 16.29%.
- Zero-shot audio-language models are near useless: best (Qwen2-audio-base, prompt 3) 13.41% accuracy / 88.57% EER on ICF.

**MLADDC (NeurIPS 2024 Audio Imagination workshop; 400K files, 1,125+ hours, 20 languages, tracks for 6 Indian and 14 international languages plus partial "Half-Truth" fakes)**
- Baseline with MFCC + CNN, 14-language track only: accuracy 68.44%, EER 40.9%. [VERIFIED abstract] — [Shah et al., MLADDC](https://mlanthology.org/neuripsw/2024/shah2024neuripsw-mladdc)

**IndicFake (TMLR 2025; 4.2M+ samples, 7,350 hours, English + 17 Indian languages)**
- SAFARI-LLM (Whisper + m-HuBERT features, LoRA-tuned LLaMA-7B) "outperforms 14 state-of-the-art models on IndicFake, DECRO, and WaveFake"; the only numeric figures in the abstract are cross-lingual accuracies on other corpora: 94.21% (English→Japanese on WaveFake), 84.48% (English→Chinese on DECRO). [VERIFIED abstract] — [Ranjan, Vatsa, Singh, TMLR 2025](https://mlanthology.org/tmlr/2025/ranjan2025tmlr-indicfake)

**Other Indian-context results**
- IndieFake (27.17 h; 50 English-speaking Indian speakers; fakes from Amazon Polly, Play.ht, ElevenLabs): models trained on ASVspoof 2021 DF reach only ~46–58% test accuracy on IndieFake (LFCC-LCNN 76.36% on In-the-Wild vs 46.311% on IndieFake; RawNet3 57.99% vs 57.001%). [VERIFIED, table extraction; preprint with internal inconsistencies noted] — [Kumar et al., arXiv 2506.19014v2](https://arxiv.org/html/2506.19014v2)
- Out-of-domain TTS generalisation in Indic languages (frozen Whisper-small + DNN): expanding training from one to four TTS systems raises recall on unseen synthetic systems (FreeVC24, XTTS-v2 from IndicSynth) "from about 7% to 51%", described as a ceiling in the tested configurations. [VERIFIED, paraphrase with numbers] — [Rai et al., arXiv 2608.12536 (Aug 2026)](https://arxiv.org/html/2608.12536v1)

### Inferences
- Size of the drop for English-trained detectors on Indic speech: from under 1% EER (ASVspoof 2019 LA) to roughly 33–93% (IndicSynth), ~40% (Indic-CodecFake) and 64–69% (SEA-Spoof Hindi/Tamil commercial fakes). EERs well above 50% mean the score direction is inverted — the detectors systematically call genuine Indic recordings fake and/or the fakes genuine — which points to recording-domain mismatch (bona fide IndicSuperb audio vs studio English) as much as to language.
- The near-zero post-fine-tuning EERs (0.06–0.28%) are same-dataset results and should be read as "the dataset is learnable", not as field accuracy; ICF's cross-family and unseen-codec results (5–8.5% for the best model, 14–39% for AASIST) are the more realistic indication.
- Commercial voice-cloning services (ElevenLabs, HeyGen, MiniMax) are harder to detect than open-source TTS for un-adapted models (61.40% vs 35.80% EER), which matters because scammers use commercial tools.

### Gaps
- No Hindi/Marathi/Tamil/Telugu/Bengali-specific EER was found for MLADDC's 6-Indian-language track or for IndicFake (abstract gives no per-language detection numbers; full TMLR PDF not opened).
- No evaluation of the strongest current SSL detectors (XLS-R + SLS / Nes2Net / Mamba) on IndicSynth was found; the IndicSynth benchmark covers only AASIST, AASIST-L and RawNet2.
- No Indic-language benchmark with telephone-channel audio or code-mixed (Hinglish etc.) speech was found.
- ACL 2026 Findings venue for Indic-CodecFake appeared only in search listings; the arXiv page read lists no venue.

---

## 7. Silence / shortcut artefacts

### Takeaway
ASVspoof-trained detectors lean heavily on silence: a classifier using only leading-silence duration gets 15.1% EER on ASVspoof 2019, and removing silence at test time pushes strong models from about 1–7% EER to 24–29% (AASIST 1.59% → 23.8% on ASVspoof 2019 LA eval). Retraining without silence does not fix it (still ~20–26%). A prototype evaluated only on untrimmed benchmark files will overstate accuracy; any VAD/trimming in a real pipeline changes the result.

### Cited Findings
- Müller et al. (ASVspoof 2021 Workshop): "Bonafide instances tend to have significantly longer leading and trailing silences than spoofed instances."; models trained only on leading-silence duration reach up to 85% accuracy and 15.1% EER; for established models "EER increases from 3.6% (with silence) to 15.5% (trimmed silence)." [VERIFIED] — [arXiv 2106.12914](https://arxiv.org/abs/2106.12914); ISCA entry: [muller21_asvspoof](https://www.isca-archive.org/asvspoof_2021/muller21_asvspoof.html)
- Zhang et al. (IEEE journal manuscript, accepted Aug 2023): removing silence by VAD, "especially at the beginning and end of the speech, results in approximately doubling the EER of CMs" (their earlier finding); silence "has become a hidden track of ASVspoof 2021 Challenge". [VERIFIED — read from the PDF text] — [arXiv 2309.11827](https://arxiv.org/abs/2309.11827)
- Same paper, Table II, ASVspoof 2019 LA evaluation EER % under (i) train+test unprocessed / (ii) train unprocessed, test with silence removed / (iii) train+test with silence removed: SENet 1.14 / 25.5 / 20.1; LCNN 6.76 / 28.7 / 26.4; AASIST 1.59 / 23.8 / 21.0. "The performance of all models degrades dramatically when using speech without silence for prediction, regardless of whether the training was done with or without silence." [VERIFIED — PDF text] — [arXiv 2309.11827](https://arxiv.org/pdf/2309.11827)
- Same paper, Table III, ASVspoof 2021 evaluation EER % (i / ii / iii): SENet DF 22.95 / 39.84 / 30.89, LA 8.71 / 42.42 / 28.31; LCNN DF 22.46 / 35.61 / 33.23, LA 6.89 / 35.75 / 32.96; AASIST DF 16.92 / 31.20 / 27.88, LA 7.52 / 28.66 / 27.66. [VERIFIED — PDF text; AASIST rows reassembled from a column-broken table] — [arXiv 2309.11827](https://arxiv.org/pdf/2309.11827)
- Mechanism in the same paper: Tacotron2-based attacks (A10, A11) "lack silence at the beginning and end", so models "can detect such spoof speech by the duration of silence"; the paper also shows attacks that simply concatenate bona fide silence onto spoofed speech (EER increases of up to 21% for AASIST and up to 50% for SENet), and partial mitigation by 1 kHz low-pass filtering (e.g. AASIST ASVspoof 2019 LA eval after VAD 21.0 → 18.93 filtered). [VERIFIED — PDF text] — [arXiv 2309.11827](https://arxiv.org/pdf/2309.11827)
- Explainability evidence of the same shortcut in an SSL model (Wav2Vec2-AASIST, ICASSP 2025): non-speech regions are highly important for bona fide decisions, and "the XAI results obtained from analyzing limited utterances don't necessarily hold when evaluated on large datasets." [quote VERIFIED on abstract page; the non-speech-region finding is from a search summary of the paper → NOT VERIFIED in full text] — [Grinberg et al., arXiv 2501.13887](https://arxiv.org/abs/2501.13887)
- Dataset-source shortcut: in ASVspoof 2021 DF the top system's EER is 0.33% when bona fide and spoof both derive from ASVspoof 2019 data but 23.39% with VCC 2018 bona fide trials (overfitting to the bona fide source distribution). [VERIFIED, extraction via ar5iv] — [ar5iv 2210.02437](https://ar5iv.labs.arxiv.org/html/2210.02437)
- Label-imbalance shortcut: IndieFake authors attribute poor transfer of ASVspoof 2021 DF pre-training to its roughly 95:5 deepfake-to-bona-fide imbalance. [VERIFIED as the authors' attribution] — [arXiv 2506.19014v2](https://arxiv.org/html/2506.19014v2)

### Inferences
- An honest prototype should report results (a) on untrimmed files and (b) after uniform VAD/silence trimming, and should make sure real and fake training audio share recording source, sample rate, codec history, loudness and silence profile — otherwise the classifier learns "which corpus is this" rather than "is this synthetic".
- IndicSynth's above-chance-inverted EERs (Section 6) are consistent with the same class of shortcut: the bona fide class comes from a single corpus with its own channel signature.
- Mixing real clips from one source (e.g. Common Voice) with fakes from another (e.g. a TTS corpus) — as several community models do — is exactly the set-up in which these shortcuts arise.

### Gaps
- The journal name for Zhang et al. is not stated in the text read (IEEE-style manuscript, "accepted August 03, 2023"); TASLP is likely but unconfirmed.
- No verified study quantifying silence shortcuts in ASVspoof 5 or in MLAAD was found in this session.

---

## 8. Calibration and fusion practice

### Takeaway
Standard practice is score-level fusion of several subsystems (weighted score averaging or logistic-regression fusion) followed by an affine logistic-regression calibration that maps scores to log-likelihood ratios, evaluated with calibration-sensitive metrics (Cllr, actDCF) alongside discrimination metrics (EER, minDCF). ASVspoof 5 showed that many top systems skipped this (actDCF = 1.0), and that calibration learned on development data partly breaks on evaluation data (Cllr 0.076 on dev vs 0.564 on eval after calibration in WeDefense).

### Cited Findings
- "Logistic regression on LLR is a standard approach for calibration and fusion in speaker verification"; BUT implemented logistic-regression calibration in PyTorch with the L-BFGS optimiser, jointly learning affine transforms of countermeasure and ASV scores; effect on dev min a-DCF 0.17874 → 0.16854. [VERIFIED] — [Rohdin et al., arXiv 2408.11152](https://arxiv.org/html/2408.11152v1)
- WeDefense toolkit: provides "the standard affine transformation calibration learned by logistic regression (LR)", score-average fusion and LR-based fusion ("two commonly used score-level fusion methods"), and metrics EER, minDCF, Cllr, actDCF. Calibration effect on ASVspoof 5 (Table IV): ResNet18 dev Cllr 4.143 → 0.538, dev actDCF 0.741 → 0.283, eval Cllr 5.919 → 0.914, eval actDCF 0.887 → 0.723; SSL-MHFA dev Cllr 0.403 → 0.076, dev actDCF 0.121 → 0.047, eval Cllr 1.279 → 0.564, eval actDCF 0.417 → 0.224. [VERIFIED, table extraction] — [arXiv 2601.15240](https://arxiv.org/html/2601.15240)
- ASVspoof 5 organisers: "A high actDCF could be due to either a lack of discrimination, calibration, or both."; T45 (lowest open-condition minDCF) "produces scores in the range of 0 to 1 (likely posterior probabilities), which is incompatible with Bayes' decisions made using LLRs" and a logit transform gives "dramatic improvements"; T27 stays close to the oracle (PAV) curve; "calibration-sensitive metrics may be adopted as primary evaluation metrics in future editions." [VERIFIED] — [arXiv 2601.03944](https://arxiv.org/html/2601.03944)
- Evidence of how uneven calibration was among top systems (Track 1): closed T32 minDCF 0.2436 but actDCF 0.9956, versus T24 minDCF 0.2975 with actDCF 0.2976 and the lowest Cllr 0.4182; open T27 minDCF 0.0937, actDCF 0.1375, Cllr 0.1927 versus T45/T36/T23 with actDCF 1.0000. [VERIFIED, table extraction] — [arXiv 2408.08739v1](https://arxiv.org/html/2408.08739v1)
- Fusion in practice at ASVspoof 5: closed-condition top systems "typically combining three-to-four subsystems"; open condition "System fusion involves two-to-six subsystems" with weighted score averaging most common. [VERIFIED] — [arXiv 2601.03944](https://arxiv.org/html/2601.03944)
- Pooled-threshold reality check: in Speech DF Arena pooled EER (one global threshold across datasets) exceeds average EER for several open-source systems (e.g. XLSR Mamba 14.21 average vs 20.12 pooled), i.e. a threshold tuned on one dataset does not transfer. [VERIFIED, table extraction] — [arXiv 2509.02859v1](https://arxiv.org/html/2509.02859v1)

### Inferences
- For a prototype that shows a user a "probability of fake", raw network outputs (softmax/sigmoid) are not calibrated probabilities; an affine logistic-regression calibration fitted on held-out data from the target domain (and reported with Cllr/actDCF) is the minimum defensible practice.
- Calibration is domain-specific: the dev→eval degradation after calibration (Cllr 0.076 → 0.564) means a threshold chosen on benchmark data should not be presented as valid for Indian phone audio without recalibration on such data.
- EER hides the threshold problem entirely; reporting a fixed-threshold metric (e.g. miss rate at 1% false-alarm rate, as Microsoft does) is more honest for a deployed tool.

### Gaps
- Could not verify: the BOSARIS toolkit page (redirects to a Google login) — so no direct source in this session for Bosaris being the reference implementation; the logistic-regression practice itself is verified through BUT and WeDefense. [NOT VERIFIED: https://sites.google.com/site/bosaristoolkit/]
- Not checked in this session: Wang et al. (Interspeech 2024) on revisiting score fusion for SASV; t-EER / a-DCF definition papers (metrics were verified earlier).

---

## 9. Complementary technologies: watermarking, liveness / pop-noise / replay detection, explainability

### Takeaway
Watermarking (AudioSeal, WavMark, SynthID) only helps when the generator cooperates and the mark survives the channel; independent benchmarks find that neural-codec re-encoding, pitch shift, re-recording over the air and zero-shot TTS/VC regeneration remove current watermarks ("none of the surveyed watermarking schemes is robust enough to withstand all tested distortions in practice"). Liveness cues such as pop noise date from 2015 and have recent poisoning attacks; replay detection is not solved (EER 4.7% → 18.2%). Explainability methods (SHAP, Grad-CAM, relevancy maps) exist but disagree with each other and do not generalise from a few utterances.

### Cited Findings
**Watermarking — what the systems do**
- AudioSeal (Meta; ICML 2024): described as the first audio watermarking technique designed for localized detection of AI-generated speech; generator/detector trained jointly with a localization loss for detection "up to the sample level"; claims "state-of-the-art performance in terms of robustness to real life audio manipulations" and detection "up to two orders of magnitude faster" than existing models. [VERIFIED] — [San Roman et al., arXiv 2401.17264](https://arxiv.org/abs/2401.17264)
- AudioSeal repository: optional 16-bit message; sample-level (1/16,000 s) localisation; streaming support added in v0.2 (Dec 2024); code and model weights under the MIT licence. [VERIFIED] — [facebookresearch/audioseal](https://github.com/facebookresearch/audioseal)
- WavMark: encodes "up to 32 bits of watermark" within a "1-second audio snippet"; average bit error rate 0.48% across ten common attacks (authors' evaluation). [VERIFIED abstract] — [Chen et al., arXiv 2308.12770](https://arxiv.org/abs/2308.12770)
- SynthID (Google DeepMind): "SynthID embeds a watermark into any audio generated or published through our AI music generation model Lyria" and NotebookLM podcast generation; "It's inaudible to the human ear, and can't be altered by common modifications like adding noise", MP3 compression and speed changes (vendor claims; the page states no limitations for audio). [VERIFIED as vendor statements] — [deepmind.google SynthID](https://deepmind.google/technologies/synthid/)

**Watermarking — documented robustness limits**
- AudioMarkBench (AudioSeal, Timbre, WavMark): false-negative rate after EnCodec + MP3: AudioSeal 0.99, AudioSeal-B 1.00, Timbre 0.99, WavMark 1.00; after MP3 + EnCodec: 0.95 / 1.00 / 0.96 / 1.00; "EnCodeC, SoundStream, and Opus achieve very high FNRs"; "current audio watermarking methods are not robust against no-box removal perturbations" not seen in training; "existing audio watermarking methods are not robust to white-box watermark-removal and watermark-forgery perturbations"; "AudioSeal is the most robust against watermark removal and forgery among the evaluated watermarking methods". [VERIFIED, table extraction] — [Liu et al., arXiv 2406.06979v2](https://arxiv.org/html/2406.06979v2)
- SoK (22 schemes surveyed, 9 reproduced, 22 removal attacks in 109 configurations): "none of the surveyed watermarking schemes is robust enough to withstand all tested distortions in practice."; pitch shift brings bit-recovery accuracy below 0.6 for every watermark; physical re-recording drops most schemes below 0.6 accuracy at 2.5 m and 5 m; all watermarks fall to about 50% accuracy under zero-shot TTS regeneration and to roughly chance under voice conversion. [VERIFIED, extraction] — [Wen et al., arXiv 2503.19176v2](https://arxiv.org/html/2503.19176v2)
- RAW-Bench (Interspeech 2025): "neural compression techniques pose the most significant challenge," even when algorithms are trained with such compressions; training with attacks helps but is "insufficient in some cases." [VERIFIED abstract] — [Özer et al., arXiv 2505.19663](https://arxiv.org/abs/2505.19663)
- Nov 2026 preprint: "watermarking models remain vulnerable to resynthesis attacks using neural audio codecs" (augmenting with Mimi and SNAC codecs improves robustness to unseen codecs). [VERIFIED abstract] — [Pauna, Wang, Juvela, arXiv 2611.04716](https://arxiv.org/abs/2611.04716)

**Liveness, pop noise, replay**
- Pop-noise liveness detection (Interspeech 2015): uses breath-induced pop noise — "a distortion that happens when human breath reaches a microphone" — as evidence of a live speaker; experiments indicate it can separate live speech from synthesised speech. [VERIFIED] — [Shiota et al., Interspeech 2015](https://www.isca-archive.org/interspeech_2015/shiota15_interspeech.html)
- Pop-based liveness (VoicePop: GFCC + SVM on plosive pop bursts) is vulnerable to data poisoning: a prior attack drops accuracy "as low as 14.01% with only 20% poisoned samples"; a new phoneme-targeted attack makes the poison harder to see (IEEE IJCB 2026). [VERIFIED abstract] — [Jamdar & Belman, arXiv 2611.01095](https://arxiv.org/abs/2611.01095)
- Replay against deepfake detectors: W2V2-AASIST EER "surging from 4.7% to 18.2%"; 11.0% after RIR-adaptive retraining. [VERIFIED] — [arXiv 2505.14862](https://arxiv.org/abs/2505.14862)
- ASVspoof 2021 physical access: replay can be detected in real physical spaces, but detectors are not robust to differences between simulated and real acoustic environments. [VERIFIED abstract paraphrase] — [arXiv 2210.02437](https://arxiv.org/abs/2210.02437)
- ASVspoof 5 organisers list replay and reverberation among the open challenges for future editions. [VERIFIED] — [arXiv 2601.03944](https://arxiv.org/html/2601.03944)

**Explainability**
- SHAP for spoofing detection (ICASSP 2022): "the community has yet to make notable inroads in providing an explanation for how a classifier produces its output."; SHAP used to expose unexpected classifier behaviour and the artefacts that drive outputs. [VERIFIED] — [Ge et al., arXiv 2110.03309](https://arxiv.org/abs/2110.03309)
- Relevancy-based explanation for transformer detectors (ICASSP 2025), compared with Grad-CAM and SHAP: "The proposed relevancy-based XAI method performs the best overall on a variety of metrics."; XAI methods "differ in their explanations."; "the XAI results obtained from analyzing limited utterances don't necessarily hold when evaluated on large datasets." [VERIFIED] — [Grinberg et al., arXiv 2501.13887](https://arxiv.org/abs/2501.13887)
- Zhang et al. use class activation mapping to show countermeasures attend to silence. [VERIFIED abstract] — [arXiv 2309.11827](https://arxiv.org/abs/2309.11827)
- Toolkit support: WeDefense ships Grad-CAM and UMAP embedding visualisation. [VERIFIED] — [arXiv 2601.15240](https://arxiv.org/html/2601.15240)

### Inferences
- Watermarking is a provenance tool for cooperative generators, not a scam defence: an attacker can use an unwatermarked open-source cloner, and a phone call applies exactly the transformations (codec compression, possibly loudspeaker replay) shown to strip marks. Absence of a watermark proves nothing.
- Pop-noise/liveness cues require close-microphone capture on the speaker's own device; they do not transfer to judging the far-end voice in a received phone call, where the audio has already passed through microphone, codec and network (inference from the mechanism described in Shiota et al.; no source tested this directly).
- Saliency maps shown to a user as "why this was flagged" risk being misleading: methods disagree and may simply highlight silence.

### Gaps
- No independent published robustness evaluation of SynthID's audio watermark was found (SoK tested AudioSeal, Timbre, WavMark, SilentCipher, audiowmark and others, not SynthID).
- Could not verify: the claim that AudioSeal "catastrophically fails" against SpeechTokenizer, Mimi, SNAC and NanoCodec but survives DAC (search snippet attributed to arXiv 2611.04716; not on its abstract page). [NOT VERIFIED]
- Could not verify: arXiv 2506.03425 (explanations in the time-frequency domain via a "RawWrapper") — search snippet only. [NOT VERIFIED]
- No verified numbers for AudioSeal's own claimed robustness (paper tables not opened; abstract gives none).
- No recent (2024–2026) quantitative study of pop-noise liveness on smartphones over a call channel was found.

---

## 10. Openly available pretrained detectors and code (licences, training data, reported performance)

### Takeaway
Several strong detectors are legally usable by a student team: AASIST / AASIST-L (MIT, pretrained, 0.83% / 0.99% EER on ASVspoof 2019 LA), XLS-R + AASIST "SSL_Anti-spoofing" (MIT, pretrained, 0.82% on 21 LA, 2.85% on 21 DF), XLSR-SLS and W2V2-AASIST re-packaged on Hugging Face (MIT cards), Nes2Net (Apache-2.0) and the XLS-R 300M backbone itself (Apache-2.0). All of these are trained on English ASVspoof 2019 LA and inherit the cross-domain failures documented above; toolkits (WeDefense, DeepFense, Speech DF Arena) make like-for-like comparison possible.

### Cited Findings

| Name | Licence (as stated on the page read) | Training data | Reported performance (test set named) | Source and status |
|---|---|---|---|---|
| AASIST / AASIST-L (clovaai) | MIT ("Copyright (c) 2021-present NAVER Corp.") | ASVspoof 2019 LA | ASVspoof 2019 LA eval: AASIST EER 0.83%, min t-DCF 0.0275; AASIST-L 0.99%, 0.0309; AASIST-L 85,306 parameters; pretrained weights included | [VERIFIED] [github.com/clovaai/aasist](https://github.com/clovaai/aasist) |
| SSL_Anti-spoofing (XLS-R 300M + AASIST, Tak et al.) | MIT | ASVspoof 2019 LA train (RawBoost augmentation) | "EER: 0.82%, min t-DCF: 0.2066 on ASVspoof 2021 LA track"; 2.85% on ASVspoof 2021 DF; pretrained LA and DF models on Google Drive; needs fairseq + XLS-R 300M checkpoint, Python 3.7 / torch 1.8.1 | [VERIFIED] [github.com/TakHemlata/SSL_Anti-spoofing](https://github.com/TakHemlata/SSL_Anti-spoofing) |
| W2V2-AASIST (Hugging Face re-package, SpeechAntiSpoofingBenchmarks) | MIT (card points to the source repo) | ASVspoof 2019 LA + RawBoost | Arena EER %: 19 LA 0.22; 21 LA 8.11; 21 DF 8.32; In-the-Wild 11.22; ASVspoof5 16.25; SONAR 46.12; fixed 64,600-sample input | [VERIFIED] [HF card](https://huggingface.co/SpeechAntiSpoofingBenchmarks/W2V2-AASIST) |
| XLS-R + SLS (original repo) | No licence stated on the repository page read | ASVspoof 2019 LA train | 21 DF 1.92%, 21 LA 2.87%, In-the-Wild 7.46%; pretrained model via Google Drive / Baidu | [VERIFIED] [github.com/QiShanZhang/SLSforASVspoof-2021-DF](https://github.com/QiShanZhang/SLSforASVspoof-2021-DF) |
| XLSR-SLS (Hugging Face re-package) | MIT per model card | ASVspoof 2019 LA | Arena EER %: 21 DF 3.93; 21 LA 7.39; In-the-Wild 7.46; 19 LA 0.23; ASVspoof5 18.76; SONAR 24.19 | [VERIFIED] [HF card](https://huggingface.co/SpeechAntiSpoofingBenchmarks/XLSR-SLS) |
| Nes2Net / Nes2Net-X | Apache License 2.0 ("friendly to commercial use, modification, and redistribution") | Repo read = CtrSVDD singing-voice recipe (WavLM front-end); README points to separate repositories for ASVspoof 19/21, In-the-Wild and ASVspoof 5; checkpoints on Google Drive and Hugging Face (nielsr/nes2net-checkpoints) | Paper: 21 LA 1.61–1.73, 21 DF 1.65–1.89, In-the-Wild 5.52–5.80 (trained on ASVspoof 2019); CtrSVDD 2.48–2.53 | [VERIFIED] [github.com/Liu-Tianchi/Nes2Net](https://github.com/Liu-Tianchi/Nes2Net); [arXiv 2504.05657v2](https://arxiv.org/html/2504.05657v2) |
| XLS-R 300M backbone (facebook/wav2vec2-xls-r-300m) | Apache-2.0 | ~436,000 hours unlabelled speech, 128 languages (page header lists 126); 16 kHz input; 300M parameters | n/a (self-supervised front-end) | [VERIFIED] [HF card](https://huggingface.co/facebook/wav2vec2-xls-r-300m) |
| WeDefense toolkit | Code licence not stated on the page read; paper footnote says the repository "will be made available after the review period" | Recipes for ASVspoof 5 and PartialSpoof; models ResNet18, LCNN-LSTM, SSL-AASIST, SSL-MHFA, SSL-SLS, etc.; LR calibration, fusion, Grad-CAM, TorchScript export | ASVspoof 5 eval EER: wav2vec2-large + MHFA 8.083; + MUSAN/RIR 4.821; PartialSpoof eval xlsr_53 + MHFA 0.802 | [VERIFIED] [arXiv 2601.15240](https://arxiv.org/html/2601.15240); repo link given in paper: https://github.com/zlin0/wedefense (not opened) |
| DeepFense framework | Apache 2.0 (per paper) | "over 100 recipes"; 456 checkpoints over 13 test sets; front-ends Wav2Vec 2.0, WavLM, HuBERT, EAT, MERT, Whisper, BEATs | Macro-average EER 25.5% (Wav2Vec2) to 33.6% (HuBERT); best 17.16% | [VERIFIED] [arXiv 2604.08450](https://arxiv.org/html/2604.08450v1) |
| Speech DF Arena toolkit | No licence stated on the repository page read | Evaluation code + protocol format for 14 datasets; wrappers for AASIST, RawGAT-ST, WavLM/HuBERT/Wav2Vec2 ECAPA, TCM, RawNet2, XLSR+SLS, Wav2Vec2 AASIST, Nes2NetX; checkpoints and score files on Google Drive | see Section 2 table | [VERIFIED] [github.com/Speech-Arena/speech_df_arena](https://github.com/Speech-Arena/speech_df_arena) |
| "Dhwani" multilingual detector (community model, hackathon origin) | MIT | XLS-R 300M + AASIST; real: Mozilla Common Voice v24.0 (Indic) + an English set; fake: IndicSynth TTS + an English set; languages English, Hindi, Tamil, Telugu, Malayalam | No accuracy/EER reported; no test set specified | [VERIFIED] [HF card](https://huggingface.co/ayush2635/Dhwani-Multilingual-Deepfake-Audio-Detection-Model) |
| AudioSeal (watermark generator + detector, not a deepfake detector) | MIT for code and model weights | — | see Section 9 | [VERIFIED] [github.com/facebookresearch/audioseal](https://github.com/facebookresearch/audioseal) |

- Data licences relevant to training a prototype: IndicSynth is CC BY-NC 4.0 ("The dataset is licensed under the CC BY-NC 4.0 license."); ReplayDF is released for non-commercial research use. [VERIFIED] — [ACL 2025.acl-long.1070](https://aclanthology.org/2025.acl-long.1070.pdf); [arXiv 2505.14862](https://arxiv.org/abs/2505.14862)
- Other Hugging Face checkpoints surfaced by search but not opened: lab260/AASIST3 (CC BY-NC-ND 4.0, marked outdated), abhishtagatya/wav2vec2-base-960h-asv19-deepfake (Apache-2.0), sukhdeveyash/XLS-R-SLS-Deepfake-Detection (MIT), 01Yassine/AugAll_SpeechModel (gated, XLS-R-2B). [NOT VERIFIED — search snippets only]

### Inferences
- The cleanest legal baseline pair for a student comparison is AASIST (MIT, small, fast, but ~43% EER on In-the-Wild) versus an XLS-R-based model (MIT/Apache, ~7–11% EER on In-the-Wild), both evaluated with the Speech DF Arena or Speech Anti-Spoofing Arena protocols so numbers are comparable to the published tables.
- Code licence, checkpoint licence, backbone licence and training-data licence are four separate things; a model trained on a non-commercial dataset (e.g. IndicSynth, CC BY-NC) should be treated as non-commercial even if its code is MIT.
- A community model such as "Dhwani" (different corpora for real and fake classes, no reported test results) is a useful comparison point but illustrates the shortcut risk from Section 7 and should not be cited as evidence of Indic performance.

### Gaps
- Licence files were not opened individually for: the original XLS-R + SLS repository (no licence shown), Speech DF Arena toolkit (none shown), WeDefense (repository not opened), the separate Nes2Net speech repositories, and the In-the-Wild / ASVspoof dataset licences (dataset facts were verified earlier and not repeated).
- No openly licensed pretrained detector with published, peer-reviewed results on Hindi/Marathi/Tamil/Telugu/Bengali test sets was found; SATYAM (Indic-CodecFake) and SAFARI-LLM (IndicFake) availability and licences were not checked.
- Whether the proprietary systems on Speech DF Arena (Whispeak, Syntra, Resemble Detect) offer research access was not checked.
