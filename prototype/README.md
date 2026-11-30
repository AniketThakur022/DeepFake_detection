# VaaniKavach prototype

A working, CPU-only prototype for SIH26104 ("AI-Powered Real-Time Detection and Prevention of Voice Cloning Impersonation Attacks"). It scores call audio or voice notes in 2-second windows, spots money / OTP / urgency requests in Hindi, Marathi and English, verifies a suspicious caller with the Pehchaan Handshake, and returns a risk tier with a recommended action. A web page demonstrates all of it.

**Status: research prototype.** The detector is a small model trained on bootstrap data. The measured results are in [`models/eval_report.md`](models/eval_report.md) and summarised below; read the limitations before quoting any number.

## What works today

| Part | What it does | Where |
|---|---|---|
| Detection core | 2-s sliding windows → spectral branch (frozen XLS-R, first 9 layers, logistic head) + prosody branch (Praat features, gradient boosting) → calibrated fusion → 0–100 risk, smoothed over the call | `vaanikavach/detector.py`, `features/` |
| Phone-channel simulation | AMR-NB (12.2 / 4.75 kbit/s), G.711 A/µ-law, GSM-FR, G.726, narrow-band Opus and Speex, packet loss, noise, reverberation | `vaanikavach/telephony.py` |
| Keyword spotting | Hindi and Marathi (Vakyansh wav2vec2 CTC), English (Whisper small), sound-alike matching for recogniser spelling variants; only keyword categories are kept | `vaanikavach/context.py` |
| Risk policy | Audio score + keywords + number provenance + handshake verdict → tier and action; thresholds and weights configurable; consumer and bank modes | `vaanikavach/context.py` |
| Speaker branch | ECAPA-TDNN voiceprints of protected contacts; a match on an unknown number triggers the handshake | `vaanikavach/features/speaker.py` |
| Pehchaan Handshake | Signed (Ed25519), single-use, time-limited question to the contact's own phone; rejects forged, edited and replayed replies; devices are simulated in-process | `vaanikavach/handshake.py` |
| API | REST (`/v1/analyze`, `/v1/contacts`, `/v1/handshake/*`, `/v1/events`, `/v1/metrics`) and WebSocket streaming (`/v1/stream`); OpenAPI docs at `/docs` | `vaanikavach/api.py` |
| gRPC + SDK | `VoiceIntegrity.Analyze` and `StreamAnalyze` (bidirectional streaming) on the same engine; a small Python client for the REST API | `proto/vaanikavach.proto`, `vaanikavach/grpc_server.py`, `vaanikavach/sdk.py` |
| Demo UI | Risk gauge, per-window timeline, keyword chips, handshake panel with simulated phones and relay attacks, feature-only event log | `vaanikavach/web/` |
| Tests | Unit, protocol, REST, WebSocket and gRPC tests (`pytest -q`) <!-- TESTS_SUMMARY --> | `tests/` |

## Not built yet (said plainly)

- **No Android app.** The on-device claim is supported only by an ONNX / int8 benchmark on a server CPU (`scripts/07_edge_benchmark.py`).
- **No SIP media fork, no React dashboard, no database, no authentication.** The UI is plain HTML/JS, state is in memory, and the API and gRPC ports are unauthenticated (bind them to localhost).
- **No AASIST back-end and no fine-tuning of XLS-R.** The spectral branch is a frozen, truncated XLS-R with a linear head.
- **No consented voice-clone data in Indian languages.** IndicF5 and Indic Parler-TTS are gated on Hugging Face and were not used. The Hindi / Marathi / Telugu synthetic speech comes from open TTS models with their own built-in voices; the only cloned voices in the tests are the English ones in ASVspoof 2019.
- **The handshake has not run between real phones.** Timings are in-process and exclude the network; Android call-state integration is designed, not implemented.
- **AMR-WB / EVS (VoLTE) codecs** are not simulated (no encoder in the available sox / ffmpeg builds).
- **No user study** and no recorded real scam calls.

## Quick start

```bash
python3.12 -m venv .venv && source .venv/bin/activate
pip install --index-url https://download.pytorch.org/whl/cpu torch==2.15.0 torchaudio==2.11.1
pip install -r requirements.txt
```

System packages: `ffmpeg` (with libgsm, libopus, libspeex) and `sox` with `libsox-fmt-all` for the codec simulation.

```bash
uvicorn vaanikavach.api:app --port 8000
```

Open http://localhost:8000. The first analysis downloads the pretrained models from Hugging Face (XLS-R 1.3 GB, the two Vakyansh models, Whisper small, ECAPA), so it needs internet access once and a few GB of disk.

Suggested demo: (1) enrol "Maa" from *English · genuine speaker (enrolment clip)*; (2) pick *English · CLONE of that speaker*, keep "Unknown / new number", press *Analyse*; (3) change what Maa's phone answers and analyse again; (4) try the Hindi and Marathi scam clips with a phone codec, and *Play sample as a live call*.

Command line:

```bash
python -m vaanikavach vaanikavach/web/samples/synthetic_hi_scam.wav --channel amr_nb --keywords
```

gRPC server (port 50051) and the Python SDK:

```bash
python -m vaanikavach.grpc_server --port 50051
```

```python
from vaanikavach.sdk import Client
result = Client("http://localhost:8000").analyze("call.wav", channel="amr_nb")
print(result["decision"]["tier"], result["decision"]["action"])
```

Tests:

```bash
pip install -r requirements-train.txt
pytest -q
```

## API in brief

| Call | Purpose |
|---|---|
| `POST /v1/analyze` (multipart: `file` or `sample`; `channel`, `number`, `mode`, `use_asr`, `transcript`, `medium`, `high`) | Score one recording; returns windows, keywords, speaker matches, handshake result and the decision |
| `WS /v1/stream` | Send `{"type":"start"}`, then PCM16 mono 16 kHz chunks, then `{"type":"stop"}`; receive a `window` event per second and a `final` decision |
| `POST /v1/contacts` (`name`, `file` or `sample`) | Enrol a protected contact from a genuine recording (stores a 192-number voiceprint, not audio) |
| `POST /v1/handshake/query` (`contact`, `origin`, optional `tamper`) | Ask a contact's phone directly: the manual "verify caller" button |
| `POST /v1/handshake/devices/{name}` | Demo control: set what the simulated phone and its owner answer |
| `GET /v1/events` | Feature-only event log (scores, keyword categories, verdicts) |
| `GET /v1/metrics`, `GET /v1/health` | Evaluation numbers; model status and supported codecs |

## Results

<!-- RESULTS_SECTION -->
_Pending: this part is filled in when the evaluation run finishes._

## How the model was built (reproducible)

```bash
export VK_DATA=/path/with/20GB
pip install -r requirements-train.txt
python scripts/01_download_data.py      # FLEURS hi/mr/te + a 6,300-file subset of ASVspoof 2019 LA (range requests)
python scripts/02_synthesize.py piper   # also: mms, kokoro
python scripts/03_build_manifest.py
python scripts/04_prepare_windows.py --tag real  && python scripts/04_prepare_windows.py --tag synth
python scripts/05_embed.py              # about an hour on 4 CPU cores
python scripts/06_train_eval.py         # writes models/detector.joblib and models/metrics.json
python scripts/07_edge_benchmark.py     # ONNX / int8 latency
python scripts/09_report.py             # writes models/eval_report.md
python scripts/08_make_demo_samples.py  # the bundled demo clips
```

### Data and licences

| Data | Role | Licence |
|---|---|---|
| ASVspoof 2019 LA (subset: 3,000 train, 1,000 dev, 2,300 eval files) | English genuine speech and TTS / voice-conversion attacks; eval attacks A07–A19 are unseen in training | ODC-By (speech from VCTK, CC BY 4.0) |
| FLEURS (Hindi, Marathi, Telugu) | Genuine Indian-language read speech. The dataset card states that train speakers differ from dev/test speakers; dev and test may share speakers | CC BY 4.0 |
| MMS-TTS (`facebook/mms-tts-hin/mar/tel`) output | Synthetic Hindi / Marathi (train, test) and Telugu (test only) | Model CC BY-NC 4.0 |
| Piper voices (hi_IN pratham, priyamvada, rohan; mr_IN google; te_IN) output | Synthetic speech; `rohan`, some Marathi speaker ids and all Telugu voices are held out of training | Per voice: e.g. pratham data CC BY-NC-SA 4.0, mr_IN google data CC BY-SA 4.0 |
| Kokoro-82M output (Hindi voices) | Synthetic speech from a system never used in training | Apache 2.0 |

Because non-commercial material is involved, **the trained prototype model is for research and demonstration only.** Pretrained models used at run time: XLS-R 300M (Apache 2.0), SpeechBrain ECAPA (Apache 2.0), faster-whisper small (MIT), Vakyansh Hindi wav2vec2 (MIT) and Marathi wav2vec2 (licence not stated on its model card).

### Shortcut controls

Genuine Indian speech (field recordings) and synthetic speech (clean TTS) come from different sources, which invites shortcuts. To reduce them: silence is trimmed from every clip; every window is level-normalised; synthetic clips often get a real-room noise bed (taken from non-speech parts of FLEURS recordings) and reverberation; most training windows pass through a random telephone codec with packet loss; thresholds are fixed on the dev split; test sets hold out sentences, voices, a whole TTS system and a whole language. The ASVspoof test set does not have the source mismatch (both classes come from the same corpus), so it is the cleaner check. These controls reduce the problem; they do not remove it.

## Layout

```
vaanikavach/   audio.py telephony.py features/{ssl,prosody,speaker}.py detector.py
               context.py handshake.py api.py metrics.py web/
scripts/       01..09 data, training, evaluation and benchmark scripts
models/        detector.joblib (heads only, small), metrics.json, eval_report.md, edge_benchmark.json
tests/         unit, protocol and API tests
```
