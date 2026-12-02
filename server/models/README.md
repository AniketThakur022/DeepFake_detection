# Model card: VaaniKavach prototype detector

**What it is.** `detector.joblib` holds the small trained parts of the detection core: a logistic-regression head on the time-averaged hidden layer 7 of a frozen, truncated XLS-R 300M encoder (spectral branch), a gradient-boosting classifier on 19 Praat prosody features, the fusion weights, and the voice-match threshold. The large pretrained models are downloaded from Hugging Face at run time.

**Intended use.** Research and demonstration for SIH26104. Not for production decisions about real people.

**Training data.** 7,150 two-second windows: ASVspoof 2019 LA train subset (English), FLEURS Hindi and Marathi (genuine), and synthetic Hindi / Marathi speech from MMS-TTS and Piper, most of it passed through simulated telephone codecs. Calibration on 1,819 dev windows.

**Evaluation.** [`eval_report.md`](eval_report.md) (tables), [`metrics.json`](metrics.json) (raw numbers), [`edge_benchmark.json`](edge_benchmark.json) (ONNX / int8 latency on a server CPU).

**Limits.** 6.9% EER on unseen English attacks (11.6% over phone codecs); 8–17% when a TTS family is unseen; weaker on an unseen language; higher false-alarm rate for male voices and for low-bit-rate AMR; misses at least one modern English TTS voice. Indian-language results are optimistic because genuine and synthetic speech come from different sources.

**Licence note.** Trained partly on outputs of non-commercially licensed TTS models and voices (MMS-TTS: CC BY-NC 4.0; Piper `hi_IN-pratham`: CC BY-NC-SA 4.0 data). Treat the trained model as research-only.
