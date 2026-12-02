# VaaniKavach: solution brief for SIH26104


**Problem statement:** SIH26104, "AI-Powered Real-Time Detection and Prevention of Voice Cloning Impersonation Attacks" (AICTE Cyber Security Cell). **Team:** Ground Truth (INC-0124).

**How to read this document.** Every external fact has a source link and was opened during the research (30 November 2026); the full evidence, with a verification code per figure, is in [`reports/VaaniKavach voice clone defence research.md`](../reports/VaaniKavach%20voice%20clone%20defence%20research.md). Statements marked *(inferred)* are our reasoning from those sources. Numbers marked *(measured)* come from our own build and can be reproduced with the scripts in [`server/`](../server/README.md). The detector numbers describe a small research model trained on bootstrap data. They are not production accuracy. Since this brief was first written, the project has grown from a prototype into a deployable service with a web app; sections 7 and 8 describe what exists now.

## 1. The solution in one paragraph

VaaniKavach answers two questions instead of one. **"Is this audio synthetic?"** is answered by a detection core that scores 2-second windows of call audio or voice notes (spectral branch on a truncated XLS-R model, prosody branch, calibrated fusion) and shows a 0–100 risk score. **"Is this person really the caller?"** is answered by the **Pehchaan Handshake**: when a caller on an unknown number sounds like one of the user's protected contacts, the app silently asks that contact's own phone, with a signed challenge, whether it is them. A context engine listens for money, OTP and urgency requests and turns all the evidence into a risk tier and a recommended action before anything is paid.

## 2. Why we selected this problem statement

| Fact | Scope of the number | Source |
|---|---|---|
| India has no official count of voice-clone fraud. The Home Ministry told Parliament that data on AI-driven cybercrime "is not maintained separately by NCRB". | Official statement | [PIB, 20 Aug 2025](https://www.pib.gov.in/PressReleasePage.aspx?PRID=2158408) |
| Reports of "impersonation as a relative / friend" on the telecom department's Chakshu portal rose from 258 in 2024 to 19,564 in 2025. | Attempted-fraud reports. Not losses, and not necessarily cloned voices | [PIB, 5 Feb 2026](https://www.pib.gov.in/PressReleasePage.aspx?PRID=2223779) |
| Citizens reported Rs 22,495 crore lost to cyber fraud in 2025 (24,02,579 complaints). | All cyber fraud, every type | [PIB, 11 Feb 2026](https://www.pib.gov.in/PressReleasePage.aspx?PRID=2226441) |
| Nine press-reported Indian cases (Oct 2023 – Oct 2026) follow one script: a call from an unknown number, a familiar voice in distress, payment within minutes. Losses ran from Rs 50,000 to over Rs 10 crore. | Reported cases. None cites forensic confirmation of synthetic audio | Research report, section 1 (nine links) |
| A voice can be cloned from seconds of audio: Microsoft's VALL-E paper uses a 3-second sample. | Research paper | [arXiv 2301.02111](https://arxiv.org/abs/2301.02111) |
| People cannot reliably hear the difference: listeners detected speech deepfakes 73% of the time; in another study a cloned voice was judged to be the same person about 80% of the time. | Peer-reviewed studies (English, Mandarin) | [Mai et al., PLOS ONE 2023](https://journals.plos.org/plosone/article?id=10.1371/journal.pone.0285333); [Barrington et al., Scientific Reports 2025](https://www.nature.com/articles/s41598-025-94170-3) |
| The exposed population is very large: 1,367.93 million telephone subscribers (Sept 2026); 94.84% of Indian phones run Android (Oct 2026). | Official / market data | [TRAI, 27 Oct 2026](https://trai.gov.in/sites/default/files/2026-10/PR_No140of2026.pdf); [StatCounter](https://gs.statcounter.com/os-market-share/mobile/india) |
| Globally the FBI recorded 22,364 AI-related complaints and $893 million in losses in 2025. | All AI-related fraud, United States | [FBI IC3 2025 report](https://www.ic3.gov/AnnualReport/Reports/2025_IC3Report.pdf) |

Three reasons follow *(inferred)*. The harm is real and personal, and it lands on families and older people. The gap is measurable: the state does not count it, vendors publish no per-language accuracy, and no benchmark covers Indian-language phone audio. And "prevention", the second half of the statement, can be demonstrated by a student team in software.

## 3. Technologies used today, and where each one stops

| Technology | What it actually checks | Where it stops |
|---|---|---|
| **Synthetic-speech detectors** (self-supervised front-ends such as wav2vec 2.0 / XLS-R with AASIST-style back-ends) | Whether the audio looks machine-made | The best ASVspoof 5 system reaches 2.59% EER on that benchmark, yet top systems exceed 10% on other datasets ([ASVspoof 5 analysis](https://arxiv.org/html/2601.03944)). The best open-source model averages 13.84% EER over 14 datasets ([Speech DF Arena](https://arxiv.org/html/2509.02859v1)). English-trained AASIST scores 33–93% EER on Indian languages ([IndicSynth, ACL 2025](https://aclanthology.org/2025.acl-long.1070.pdf)). Clips under 3 s score 9.75% against 2.71% for clips over 6 s in one study ([Fake-Mamba](https://arxiv.org/html/2508.09294v1)). |
| **Commercial detectors** (Pindrop, Reality Defender, Resemble, Hiya, DetectifAI and others) | Same question, as a service | None of the product pages we checked names an Indian language or publishes per-language accuracy (see the idea report, Table 1). |
| **Number and caller-ID controls** (CNAP caller-name display, the 1600 number series for banks, DoT's Financial Fraud Risk Indicator, blocking of spoofed international calls, operator spam labels) | The number, the SIM registrant, or the institution | A scammer with a fresh SIM and a cloned voice passes all of them *(inferred from how each works)*. |
| **Out-of-band call verification** | Whether a known party's device or app is really on the call | Google's fake call detection asks the contact's real phone when a call claims to be from that contact, and both phones need Phone by Google with RCS ([Google, 2 Jun 2026](https://blog.google/security/android-fake-call-detection/)). Its description does not cover calls from numbers outside your contacts *(inferred)*. Bank versions cover the bank's own calls ([Android Help](https://support.google.com/android/answer/17080867); [Monzo, 2023](https://monzo.com/blog/2023/09/06/making-it-clear-when-were-on-a-call-with-you/)). |
| **Challenge–response and safe words** | Whether the caller can do something a clone cannot | Research only for automated challenges ([PITCH](https://arxiv.org/abs/2402.18085)); safe words are manual and need the family to have agreed one. |
| **Watermarks on AI audio** | Whether a cooperating generator marked the audio | Scammers do not use cooperating generators, and the marks do not survive phone codecs (research report, section 2). |
| **Platform limit** | – | A third-party Android app cannot capture call audio: the voice-call audio source "is reserved for use by system components" ([Android docs](https://developer.android.com/reference/android/media/MediaRecorder.AudioSource)). |

The pattern *(inferred)*: detection gives a probability that weakens exactly where India needs it (other languages, phone codecs, short clips), and every deployed control verifies a number or an institution, never the person speaking on an unknown number.

## 4. What is new in our solution

We checked five candidate ideas against papers, patents and products worldwide (research report, section 4). Two survived, and we state them with their limits.

### 4.1 Pehchaan Handshake: the voice nominates whom to ask

**What already exists.** Asking a contact's own phone "are you really calling?" is not new. Google shipped it on 2 June 2026 for calls that claim to come from one of your contacts ([Google](https://blog.google/security/android-fake-call-detection/)), and a patent with 2013 priority describes it ([US 11,005,989](https://patents.google.com/patent/US11005989B1/en)). Storing contacts' voiceprints and noticing "voice matches, number does not" is in a 2014 ZTE patent, which reads it as harmless: "XXX is using a new number" ([US 9,906,642](https://patents.google.com/patent/US9906642B2/en)).

**What we add.** We join the two and reverse the reading. The Indian scam script is a call from an *unknown* number in a familiar voice, where caller-ID checks have nothing to check. In VaaniKavach the caller's voice itself nominates the person to ask:

1. The user enrols protected contacts (family) once. Only a voiceprint vector is stored, and the two phones exchange public keys.
2. A caller on an unknown number sounds like a protected contact (speaker match above threshold). A good clone is built to match, so the better the clone, the more reliably this trigger should fire *(inferred)*; in our test it fired on 61% of cloned windows and on 74% of the clones the detector missed *(measured, section 5)*.
3. The user's phone sends that contact's phone a signed, single-use question. The contact's phone answers automatically from its call state and, where needed, with a one-tap "It's me / Not me".
4. "Not me" is a verdict that does not depend on how the audio sounds. The user sees "Hang up. Maa's phone says this is not her."

**Our claim, worded carefully.** To our knowledge, as of November 2026, no published system uses a match between the caller's voice and an enrolled contact, on a call that does not come from that contact's number, as the trigger for an automatic, cryptographically authenticated query to that contact's own device. This rests on a literature and patent search, not on a formal patent-office search; patent applications filed after mid-2025 are not yet public.

**Honest limits.** Both people need the app. If the real person's phone is in the attacker's hands, it answers normally. An idle phone alone does not disprove "I'm calling from a friend's phone", so in that case the app reports "unverified" and waits for the contact's tap instead of claiming proof. On Android a third-party app cannot hear a normal call, so the automatic voice trigger works on voice notes and speakerphone audio in the app and on call audio routed through a bank, contact centre or operator; a one-tap "ask their phone" button works on any call without audio. In today's build the app is a web app: it cannot read the phone's call state at all, so its verdict rests on the contact's tap, and the contact receives the question only while their app is open.

### 4.2 Codec-twin cue: does re-compression expose synthetic speech?

Image forensics uses "compress it again and see what changes". We tested the audio version: each 2-second window is pushed once more through a low-bit-rate AMR-NB codec, and the detector sees both versions. We found no published work that uses this difference as an explicit detection feature; the nearest paper (PCL-NET, October 2026) trains the difference away ([arXiv 2610.07216](https://arxiv.org/abs/2610.07216)).

**Result *(measured)*: not shown to help.** A detector that sees only the difference between the two versions reaches 13.1% EER on the pooled test windows (chance is 50%), so the re-compression difference does carry information. But adding it to the normal detector changed the pooled test EER from 6.95% to 6.88%, a gain of 0.10 percentage points with a 95% bootstrap interval of −0.31 to +0.51: no significant improvement. Simply concatenating the two embeddings made things worse (−0.87 points). It helped on the unseen-language test (12.3% → 8.9% clean) and not elsewhere. We report it as an open experiment, not as a working feature. (2,473 training and 2,950 test windows; `server/models/eval_report.md`, section 7.)

### 4.3 Measured evidence on Indian languages over phone codecs

The scarcest thing in this field in India is measurement. Our prototype reports error rates per test set, per codec, per language and gender, on Hindi, Marathi and (unseen in training) Telugu, after AMR-NB, G.711, GSM, G.726, Opus and Speex with packet loss. The numbers are small-scale and listed with their weaknesses in section 8.

### What we do not claim

We do not claim to be first with the presence check, with challenge–response, or with on-device detection. We do not claim the detector "works for Indian languages"; we report what it scored on a described test set. We did not clone any real person's voice: the Indian-language synthetic speech comes from open TTS models with built-in voices, and the cloned voices in our tests come from the ASVspoof 2019 research corpus.

## 5. Why this design fits the problem better than a detector alone

| Scenario | Number controls (CNAP, FRI) | Google fake call detection | Detector alone | VaaniKavach |
|---|---|---|---|---|
| Caller ID shows a saved contact, but it is spoofed | Partly | Yes, if both use Phone by Google + RCS | Probability only | Handshake denies it, on any dialer where both have the app |
| **Unknown number, cloned voice of a relative** (the common Indian script) | Passes | Does not apply | Probability only | Voice match triggers the handshake; the relative's tap decides |
| Voice note in a relative's voice | Passes | Does not apply | Probability only | Detector + handshake ("did you send this?") |
| Caller impersonates an official or a bank (not an enrolled contact) | Partly (1600 series) | Does not apply | Probability only | Detector + money/OTP/urgency cues + pre-transaction warning |
| Relative's real phone is in the attacker's hands | Passes | Passes | Probability only | Detector only (handshake fails here, and we say so) |

*(The table is our reading of how each mechanism works, not a measured comparison. The VaaniKavach column describes the design; the build demonstrates it between two browser devices through a relay, and with simulated phones in the console.)*

Each layer covers the other's weak spot. A perfect clone beats the detector but triggers the handshake. A poor clone may not match the voiceprint but is the easiest case for the detector. If the relative's phone is offline, the context cues and the advice "hang up and call back" still apply.

**Measured support for "the layers cover each other"** (cloned voices of 67 speakers in ASVspoof 2019 eval, single 2-second windows, contact enrolled from clean audio and caller heard through a random phone codec):

| On 1,300 cloned windows | Share |
|---|---|
| Audio detector reaches medium risk or higher | 83.1% |
| Voice match fires (the handshake would be triggered) | 61.1% |
| **Either layer** | **95.6%** |
| Missed by both | 4.4% |
| Voice match fires among the clones the detector missed | 74.1% |

The clones that fool the detector are mostly the ones that sound most like the real person, which is exactly what triggers the handshake. Two cautions: these are 2019-era English research clones, and 6.5% of *other genuine speakers* also match a contact on a single 2-second window, so the trigger must only ever ask a question, never accuse.

## 6. Solution overview

```
 Incoming audio                    Detection core (2-s windows, 1-s hop)                Decision
 ──────────────                    ─────────────────────────────────────                ────────
 voice note / speakerphone  ─┐     spectral : truncated XLS-R → logistic head ─┐
 (family app)                ├──▶  prosody  : pitch, jitter, shimmer, pauses  ─┼─▶ calibrated fusion ─▶ audio risk 0–100
 call stream via bank /      │     speaker  : ECAPA voiceprint vs contacts ────┼───────────┐
 contact centre / operator ──┘                                                 │           ▼
 (REST / WebSocket API)            keyword spotting (hi / mr / en):            │   Pehchaan Handshake
                                   money · OTP · urgency · secrecy ────────────┤   signed query to the
                                                                               ▼   contact's own phone
                                                              context engine (configurable policy)
                                                              risk tier + action:  hang up & call back ·
                                                              step-up MFA · escalate · "don't share the OTP"
 Privacy: audio processed in memory · voiceprint vectors only · feature-only event log · no transcripts kept
```

**Flow for the common scam.** (1) A call arrives from an unknown number. (2) Windows are scored; the risk gauge moves. (3) The caller says "accident… send Rs 50,000… don't tell anyone": keyword cues raise the tier and show "Do not share an OTP or send money". (4) The voice matches "Maa": her phone is asked. (5) She taps "Not me" (or her phone confirms she is on this call). (6) The user sees one clear instruction.

## 7. Tech stack

| Layer | Built and running today | Next |
|---|---|---|
| Detection models | Python 3.12, PyTorch 2.15 (CPU), Hugging Face Transformers (XLS-R 300M, first 9 layers, frozen), scikit-learn heads, Praat via parselmouth, SpeechBrain ECAPA-TDNN | Fine-tuned XLS-R + AASIST back-end; consented Indian voice-clone data (IndicF5); GPU training |
| Phone-channel simulation | sox (AMR-NB 12.2 / 4.75 kbit/s), ffmpeg (G.711 A/µ-law, GSM-FR, G.726, Opus, Speex), packet loss, noise, reverb | AMR-WB / EVS (VoLTE), recorded real calls |
| Keyword spotting | Vakyansh wav2vec2 CTC models (Hindi, Marathi), faster-whisper "small" (English, language ID), lexicon with sound-alike matching | Small on-device keyword model; more languages |
| Verification | Pehchaan Handshake protocol v2 between real devices: Ed25519 signatures, nonce + timestamp, pairing with a one-time code and a safety number; Python reference (`cryptography`) and browser implementation (WebCrypto), checked against each other | Push delivery when the app is closed; Android call-state signal; QR pairing |
| API | FastAPI: REST + WebSocket with OpenAPI docs; gRPC (unary + bidirectional streaming); API keys with roles, device tokens, rate limits, upload caps; Python SDK; operator CLI | SIP media fork (FreeSWITCH / Asterisk); SDKs for Android / Java |
| Web app | React 19 + TypeScript + Vite: installable family app (English, Hindi; microphone capture, share target) and a console for fraud teams | Marathi and more languages; professional translation review |
| Storage | PostgreSQL 17 through SQLAlchemy 2 (keys and tokens hashed, voiceprints encrypted with Fernet, feature-only events with retention); Redis 7 for live messages and rate limits | Database migrations; key rotation |
| Deployment | Docker image, Docker Compose stack (API, PostgreSQL, Redis, Caddy for HTTPS, model warm-up job), GitHub Actions CI, Prometheus metrics, health and readiness checks | A public deployment; monitoring and alerting; load tests |
| Edge | ONNX export + int8 quantisation benchmark on a server CPU | Android app with ONNX Runtime, measured on a named phone |

## 8. What is built

Everything below runs today on a CPU. The service is in [`server/`](../server/README.md), the web app in [`web/`](../web/README.md), the deployment stack in [`deploy/`](../deploy/README.md).

| Piece | Status |
|---|---|
| Detection core: 2-second windows, spectral + prosody branches, calibrated fusion, 0–100 risk | Working, trained and evaluated (a small research model) |
| Phone-channel simulation: AMR-NB (12.2 / 4.75 kbit/s), G.711, GSM, G.726, Opus, Speex, packet loss | Working |
| Keyword spotting in Hindi, Marathi and English, with sound-alike matching | Working (checked on 7 clips × 4 channels, not a benchmark) |
| Pehchaan Handshake between two real devices: pairing, safety number, signed question and answer through an untrusted relay; forged, edited, replayed and stale replies rejected on the asking device | Working; tested between two browser profiles on one machine, not yet between two physical phones |
| Voice-match trigger from enrolled contacts (encrypted voiceprints, consent required) | Working |
| Authenticated REST + WebSocket + gRPC APIs, per-tenant policy, Python SDK, operator CLI | Working |
| Family app: live listening, recordings and shared voice notes, "ask their phone", answering, deletion; English and Hindi | Working as an installable web app |
| Console for fraud teams: analysis, live stream, simulated phones with relay attacks, events, policy, keys, model evaluation | Working |
| Deployment: container image, Compose stack with HTTPS, PostgreSQL, Redis, first-run model download | Working; tested on one machine, not on a public server |
| Native Android app, alerts when the app is closed, telephone-network integration, consented Indian voice clones, tests on physical phones | **Not built** |

**Automated checks** *(measured, 2 December 2026)*: 103 server tests with a stand-in detector and 3 with the real models pass; 10 web unit tests pass, including the cross-check of the browser and Python handshake code; a 17-step end-to-end test with two browser profiles and the real models passes against the running containers (through the HTTPS proxy, 16 steps pass and the service-worker step is skipped because the test browser does not trust the local test certificate). What was and was not tested is listed in [`deploy/README.md`](../deploy/README.md#what-was-tested).

**Measured in the containers** (4 cores of a 2.3 GHz Xeon, no GPU): the image is 3.6 GB and the models 4.4 GB; the API process peaked at 3.5 GB of memory; one 2-second window costs about 120 ms (spectral), 25 ms (prosody) and 120–140 ms (voiceprint); a 12-second recording with keyword spotting takes about 5 seconds.

| | |
|---|---|
| ![A cloned voice is flagged and matched to a contact](screenshots/07-clone-detected.png) | ![The contact's own phone is asked](screenshots/04-is-this-you-prompt.png) |
| The family app after checking a recording: a cloned voice from an unknown number, matched to the protected contact "Maa". | Maa's own phone receives the signed question. |
| ![She denied; the risk is raised to 100](screenshots/08-clone-denied-by-real-person.png) | ![Both phones show the same safety number when pairing](screenshots/03-safety-number.png) |
| Her signed "not me" is verified on the asking phone, and the risk becomes 100. | When pairing, both phones compute the same safety number from the two public keys. |

![Console: analysis of a cloned voice over G.711](screenshots/14-console-analysis.png)

### Measured results of the detector *(measured; small research model, 2-second windows, fused score)*

| Test set (never seen in training) | Genuine / synthetic windows | EER, clean | EER, phone codec | Synthetic missed at 1% false alarms (clean / phone) |
|---|---|---|---|---|
| English, unseen attack types (ASVspoof 2019 eval subset) | 1,000 / 1,300 | 6.9% | 11.6% | 18.8% / 34.1% |
| Hindi + Marathi, TTS systems seen in training, new sentences | 918 / 590 | 0.2% | 1.7% | 0.0% / 3.2% |
| Hindi + Marathi, voices never trained on | 918 / 235 | 0.9% | 3.8% | 0.0% / 13.2% |
| Hindi, a TTS system never trained on (Kokoro) | 418 / 200 | 1.5% | 3.5% | 2.5% / 22.0% |
| Telugu, a language never trained on | 400 / 290 | 7.3% | 10.7% | 30.0% / 67.6% |

What the numbers say, including the unflattering parts:

- **Indian-language training data is essential.** A head trained only on clean English scores 39–75% EER on the Indian-language sets, which is no better than guessing; adding Hindi and Marathi data with phone simulation brings Hindi and Marathi to 0.2–3.8%.
- **Unseen generators are the hard case.** When a whole TTS family is left out of training, EER on it is 8–9.5% clean and 15–17% over phone codecs. The 0.2–1.7% figures for seen systems are therefore optimistic, also because genuine and synthetic Indian speech come from different recording sources.
- **Phone codecs cost accuracy**, most of all low-bit-rate ones: pooled EER is 5–7% for G.711, Opus, G.726 and GSM, 8.2% for AMR-NB 12.2 kbit/s, and 12.9% for AMR-NB 4.75 kbit/s.
- **False alarms are uneven.** At the medium threshold, genuine speech is flagged 1.6% (Marathi), 6.1% (English), 6.5% (Hindi) and 13.0% (Telugu) of the time over phone codecs, and male voices about three times as often as female ones (8.7% against 2.8%).
- **The prosody branch adds little** (12–38% EER on its own); nearly all the accuracy comes from the spectral branch.
- **A modern English TTS voice slipped through the audio detector** in our own demo (risk 13/100 over GSM). The context layer still raised it to medium with "Do not share an OTP", because the caller asked for an OTP urgently.
- **On-device cost:** the int8-quantised spectral branch is 140 MB and takes 150 ms per window on one core of a server CPU (58 ms on four), with 1.2% of decisions changed against full precision. No phone has been measured.

Full tables, per language, gender and codec: [`server/models/eval_report.md`](../server/models/eval_report.md).

## 9. What comes next

1. Record consenting volunteers and build the Indian voice-clone set (IndicF5), so the Indian-language tests contain real clones from the same recording source as the genuine speech.
2. Replace the frozen head with a fine-tuned XLS-R + AASIST model and add more TTS and voice-conversion families, the main lever against unseen generators.
3. Build the native Android app on top of the same API and protocol: call-state signal for the handshake, alerts when the app is closed, on-device scoring; measure latency on a named mid-range phone.
4. Put the service on a public server with a real certificate and test it between physical phones on mobile networks, including the offline, busy and borrowed-phone cases, and measure the false-trigger rate of the voice match on longer audio.
5. Get an independent security review of the protocol and the service, and add database migrations and key rotation.
6. Test warnings with real users, older users in particular, in Hindi and Marathi.
