# VaaniKavach server

The API server for VaaniKavach (SIH26104, "AI-Powered Real-Time Detection and Prevention of Voice Cloning Impersonation Attacks"). It scores call audio and voice notes in 2-second windows, spots money / OTP / urgency requests in Hindi, Marathi and English, relays the Pehchaan Handshake between paired phones, and returns a risk tier with a recommended action. It also serves the web app in [`../web`](../web).

**Two different levels of maturity live in this folder, and they should not be confused:**

- The **service** around the model (authentication, storage, device pairing, the handshake relay, limits, data deletion, containers) is built and tested as deployable software.
- The **detector** is a small research model trained on bootstrap data. Its measured error rates are below and in [`models/eval_report.md`](models/eval_report.md). It is not production accuracy, and the trained model is for research and demonstration only (see *Data and licences*).

To run the whole stack with HTTPS, PostgreSQL and Redis, see [`../deploy/README.md`](../deploy/README.md). This page covers the server itself.

## What is in it

| Part | What it does | Where |
|---|---|---|
| Detection core | 2-s sliding windows → spectral branch (frozen XLS-R, first 9 layers, logistic head) + prosody branch (Praat features, gradient boosting) → calibrated fusion → 0–100 risk, smoothed over the call | `vaanikavach/detector.py`, `features/` |
| Phone-channel simulation | AMR-NB (12.2 / 4.75 kbit/s), G.711 A/µ-law, GSM-FR, G.726, narrow-band Opus and Speex, packet loss, noise, reverberation | `vaanikavach/telephony.py` |
| Keyword spotting | Hindi and Marathi (Vakyansh wav2vec2 CTC), English (Whisper small), sound-alike matching for recogniser spelling variants; only keyword categories are kept | `vaanikavach/context.py` |
| Risk policy | Audio score + keywords + number provenance + handshake verdict → tier and action; thresholds and weights stored per API key tenant or device | `vaanikavach/context.py`, `api/common.py` |
| Speaker branch | ECAPA-TDNN voiceprints of protected contacts, stored encrypted; a match on an unknown number nominates whose phone to ask | `vaanikavach/features/speaker.py` |
| Pehchaan Handshake | Protocol v2: Ed25519-signed, single-use, time-limited question and answer between two paired devices. Reference client in Python; the same protocol in TypeScript in the web app | `vaanikavach/handshake.py`, `../web/src/lib/handshake.ts` |
| Devices and relay | Device registration, pairing with a one-time 8-digit code, safety numbers, relay of signed questions and answers over WebSocket with a polling fallback | `vaanikavach/api/devices.py` |
| Accounts | API keys for services (admin and service roles, hashed at rest), bearer tokens for devices, every data endpoint authenticated and scoped to its owner | `vaanikavach/security.py`, `api/admin.py` |
| Storage | SQLAlchemy models; PostgreSQL in production, SQLite for development and tests; retention job for events | `vaanikavach/db.py` |
| Limits | Rate limits (Redis or in-process), upload size and duration caps, concurrency cap for analyses and live streams; uploads decoded as untrusted input (plain audio containers only, time limit, length cap while decoding) | `vaanikavach/ratelimit.py`, `api/common.py`, `audio.py` |
| Interfaces | REST and WebSocket (FastAPI; OpenAPI docs at `/docs`), gRPC for media gateways, a Python SDK, an operator CLI | `vaanikavach/api/`, `grpc_server.py`, `sdk.py`, `admin.py` |
| Operations | Liveness and readiness endpoints, Prometheus metrics, security headers, a model warm-up command | `api/admin.py`, `api/__init__.py`, `warmup.py` |

## Run it for development

```bash
python3.12 -m venv .venv && source .venv/bin/activate
pip install --index-url https://download.pytorch.org/whl/cpu torch==2.15.0 torchaudio==2.11.1
pip install -r requirements.txt
```

System packages: `ffmpeg` (with libgsm, libopus, libspeex) and `sox` with `libsox-fmt-all`.

```bash
export VK_ADMIN_API_KEY=$(python -m vaanikavach.admin gen-admin-key)   # note it down: it signs you in to the console
python -m vaanikavach.warmup          # first run downloads the pretrained models (about 4.4 GB)
uvicorn vaanikavach.api:app --port 8000
```

Build the web app once (`cd ../web && npm ci && npm run build`) and the server serves it at http://localhost:8000. Without `VK_DATABASE_URL` it uses a SQLite file in the current folder; without `VK_REDIS_URL` it uses in-process messaging (one worker only).

Score one file from the command line, without the server:

```bash
python -m vaanikavach vaanikavach/assets/samples/synthetic_hi_scam.wav --channel amr_nb --keywords
```

## Configuration

All settings are environment variables (`vaanikavach/settings.py`). With `VK_ENV=production` the server refuses to start unless the admin key is long, the data key is set, the database is PostgreSQL and CORS origins are explicit.

| Variable | Default | Meaning |
|---|---|---|
| `VK_ENV` | `development` | `production` turns on the start-up checks |
| `VK_DATABASE_URL` | `sqlite:///./vaanikavach.db` | for example `postgresql+psycopg://user:pass@host/db` |
| `VK_REDIS_URL` | empty | Redis for the message bus and rate limits; needed when more than one API process runs |
| `VK_ADMIN_API_KEY` | empty | registered as the first admin key at start-up |
| `VK_DATA_KEY` | empty | Fernet key that encrypts voiceprints (`python -m vaanikavach.admin gen-data-key`) |
| `VK_REGISTRATION_CODE` | empty | if set, devices need this code to register |
| `VK_CORS_ORIGINS` | empty | comma-separated origins allowed to call the API from a browser (not needed when the web app is served by this server) |
| `VK_MAX_UPLOAD_MB` / `VK_MAX_AUDIO_SECONDS` | 15 / 180 | caps for one recording or stream |
| `VK_MAX_CONCURRENT_ANALYSES` | 2 | analyses running at once in one process |
| `VK_RATE_PER_MINUTE` / `VK_REGISTER_PER_HOUR` | 60 / 20 | per key or device; per client address |
| `VK_MAX_CONTACTS` | 25 | protected contacts per owner |
| `VK_ENABLE_ASR` | 1 | keyword spotting on or off |
| `VK_ENABLE_DEMO` | 1 | simulated phones in the console |
| `VK_PRELOAD_MODELS` | 0 | load all models at start-up instead of on first use |
| `VK_EVENT_RETENTION_DAYS` | 30 | events older than this are deleted |
| `VK_PAIRING_CODE_TTL_S` | 600 | lifetime of a pairing code |
| `VK_WEB_DIR` | `../web/dist` | folder with the built web app |
| `VK_DATA`, `VK_MODELS`, `HF_HOME` | | where pretrained models are cached, and where the detector bundle is |
| `VK_SSL_ONNX` | empty | path of an ONNX export of the spectral encoder (faster on CPU; see `scripts/07_edge_benchmark.py`) |

## API in brief

Authentication: services send `X-API-Key`; devices send `Authorization: Bearer <device token>`. WebSockets send credentials in their first message, never in the URL. Full reference: `/docs` on a running server.

| Call | Who | Purpose |
|---|---|---|
| `GET /v1/health`, `/v1/ready`, `/v1/info`, `/v1/samples` | anyone | liveness, readiness (database, bus, model files), public settings, bundled demo clips |
| `POST /v1/analyze` (multipart: `file` or `sample`; `channel`, `number`, `language`, `use_asr`, `transcript`, `medium`, `high`, `mode`) | key or device | Score one recording: windows, keywords, voice matches, decision. For a device it also returns `handshake_suggestion`: the paired phone to ask |
| `WS /v1/stream` | key or device | `{"type":"auth",...}`, `{"type":"start"}`, PCM16 mono 16 kHz chunks, `{"type":"stop"}` → a `window` event per second and a `final` decision |
| `POST /v1/decide` | key or device | Recompute the decision when more evidence arrives (the handshake verdict) |
| `GET/POST/DELETE /v1/contacts` | key or device | Protected contacts. Enrolment needs `consent=true`; only an encrypted voiceprint is stored |
| `GET/PUT /v1/policy`, `GET/DELETE /v1/events` | key or device | Thresholds and weights; the feature-only history |
| `POST /v1/devices/register`, `GET/DELETE /v1/devices/me` | device | Create a device identity from its public key; erase the device and everything stored for it |
| `POST /v1/pairing/invite`, `/v1/pairing/accept`, `GET /v1/pairings`, `DELETE /v1/pairings/{id}` | device | Pair two devices with a one-time code |
| `POST /v1/handshake/query`, `/v1/handshake/answer`, `GET /v1/handshake/inbox`, `/v1/handshake/{nonce}` | device | Relay signed questions and answers |
| `WS /v1/devices/ws` | device | Live delivery of questions, answers and pairing events |
| `GET/POST/DELETE /v1/admin/keys`, `GET /metrics` | admin key | API keys; Prometheus metrics |
| `POST /v1/demo/devices/{contact}`, `/v1/demo/handshake` | key | Simulated phones for the console demonstration (`VK_ENABLE_DEMO`) |

gRPC (`proto/vaanikavach.proto`): `VoiceIntegrity.Analyze` and `StreamAnalyze`, with the API key in the `x-api-key` metadata entry:

```bash
python -m vaanikavach.grpc_server --host 0.0.0.0 --port 50051
```

Python SDK:

```python
from vaanikavach.sdk import Client, DeviceClient

vk = Client("https://vaanikavach.example.org", api_key="vk_service_...")
result = vk.analyze("call.wav", channel="amr_nb")
print(result["decision"]["tier"], result["decision"]["action"])

me = DeviceClient.register("https://vaanikavach.example.org", "Asha")
code = me.invite()                      # the other person calls  other.accept(code)
```

Operator commands: `python -m vaanikavach.admin --help` (generate keys, create and revoke API keys, apply retention, check the configuration).

## What is stored, and what is not

- **Audio is never stored.** Uploads and streams are processed in memory and discarded.
- **Transcripts are never stored.** A transcript is returned only when a request asks for it.
- **Voiceprints** (192 numbers per contact) are stored encrypted with `VK_DATA_KEY`. Enrolment requires a consent flag, and a contact or a whole device can be erased through the API.
- **Events** hold scores, tiers, keyword categories and verdicts, and are deleted after `VK_EVENT_RETENTION_DAYS`.
- **API keys and device tokens** are stored as SHA-256 hashes. **Private keys never reach the server**: each device makes its own.

The server is a relay for the handshake and is not trusted by the devices: each device pins the other's public key when pairing, the two people compare a 6-digit safety number, and every reply is verified on the asking device. A server that forged, edited or replayed a reply would be detected (tested in `tests/test_server_devices.py` and `tests/test_handshake.py`).

## Tests

```bash
pip install pytest==9.2.0
python -m pytest tests -q                       # stand-in detector: no model downloads, a few seconds
VK_RUN_MODEL_TESTS=1 python -m pytest tests/test_real_models.py -q   # real models on the bundled clips
```

The main suite replaces the models with a deterministic stand-in so that the API logic (authentication, isolation between owners, limits, pairing, the relay, deletion, gRPC, the SDK, the Redis bus) is tested quickly. `test_real_models.py` runs the real detector, speaker model and speech recognisers end to end. Browser tests for the web app are in [`../web/e2e`](../web/e2e).

## Not built

- **No native Android app.** The family app is a web app: it cannot read the phone's call state or the call audio directly (the user puts the call on loudspeaker), and it receives questions only while it is open.
- **No telephone-network integration** (SIP media fork, operator-side deployment). The gRPC and WebSocket interfaces are what such an integration would call.
- **No AASIST back-end and no fine-tuning of XLS-R.** The spectral branch is a frozen, truncated XLS-R with a linear head.
- **No consented voice-clone data in Indian languages.** The Hindi / Marathi / Telugu synthetic speech comes from open TTS models with their own built-in voices; the only cloned voices in the tests are the English ones in ASVspoof 2019.
- **AMR-WB / EVS (VoLTE) codecs** are not simulated.
- **No user study**, no recorded real scam calls, and no independent security review.

## Results

Measured by `scripts/06_train_eval.py` and `scripts/07_edge_benchmark.py`; full tables in [`models/eval_report.md`](models/eval_report.md). Window = 2 seconds; EER = equal error rate; "phone" = one random telephone codec with 0–5% packet loss. Training used 7,150 windows, calibration 1,819, testing 9,866.

| Test set (never seen in training) | Genuine / synthetic | Fused EER, clean | Fused EER, phone | Synthetic missed at 1% false alarms (clean / phone) |
|---|---|---|---|---|
| English, unseen attacks A07–A19 (ASVspoof 2019 eval subset) | 1,000 / 1,300 | 6.91% | 11.61% | 18.8% / 34.1% |
| Hindi + Marathi, seen TTS systems, new sentences | 918 / 590 | 0.19% | 1.72% | 0.0% / 3.2% |
| Hindi + Marathi, unseen voices | 918 / 235 | 0.86% | 3.82% | 0.0% / 13.2% |
| Hindi, unseen TTS system (Kokoro) | 418 / 200 | 1.47% | 3.54% | 2.5% / 22.0% |
| Telugu (unseen language) | 400 / 290 | 7.25% | 10.72% | 30.0% / 67.6% |

Other measurements:

- **Leave one TTS family out** (spectral branch): MMS 9.5% clean / 17.0% phone; Piper 8.0% / 14.6%.
- **English-only training** scores 39–75% EER on the Indian-language sets.
- **Per codec** (pooled): G.711 5.4–6.1%, Opus 6.3%, G.726 6.8%, GSM 7.3%, AMR-NB 12.2 kbit/s 8.2%, Speex 10.2%, AMR-NB 4.75 kbit/s 12.9%.
- **Genuine speech flagged at the medium threshold** (phone): Marathi 1.6%, English 6.1%, Hindi 6.5%, Telugu 13.0%; male 8.7% against female 2.8% (FLEURS speakers).
- **Codec-twin experiment:** difference-only detector 13.1% EER; added to the baseline it gives +0.10 points (95% interval −0.31 to +0.51), so no significant gain.
- **Speaker branch** (ASVspoof eval, 67 speakers, clean enrolment, phone-coded call, single windows): speaker-verification EER 6.5%; the voice match fires on 61.1% of cloned windows, the detector on 83.1%, either on 95.6%; 6.5% of other genuine speakers falsely match.
- **Edge benchmark** (Intel Xeon 2.30 GHz, not a phone), spectral branch per window: PyTorch 403 ms on one thread / 112 ms on four; ONNX 252 / 79 ms; ONNX int8 150 / 58 ms. Size 405 MB → 140 MB. On 585 test windows the int8 model changes 1.2% of decisions (EER 6.32% → 6.67%).
- **Keyword spotting sanity check** (3 scam scripts and 4 other clips, each clean and through AMR-NB 12.2, AMR-NB 4.75 and GSM): Hindi and English scripts hit every expected category in all four channels; the Marathi script kept money and secrecy in all four and lost urgency under AMR-NB 4.75; the genuine and clone clips produced no hits. On FLEURS reference text, sound-alike matching added category hits in 7 of 1,311 Hindi and 22 of 1,493 Marathi sentences, mostly spelling variants of the same word.
- **Handshake:** a full signed round trip takes about 0.5 ms in-process; network time is not included. Between two browsers through the relay it was tested end to end, not timed.

### Known failures and limits

- The bundled English scam clip (a modern TTS voice) is **missed by the audio detector** (risk 9–29/100 depending on the codec). Only the keyword cues raise it to medium.
- Genuine speech through AMR-NB 4.75 kbit/s gets raised scores (two genuine demo clips reach 24–37/100).
- The Hindi / Marathi results are optimistic: genuine speech (FLEURS field recordings) and synthetic speech (clean TTS) come from different sources, and the synthetic speech is TTS with built-in voices, not clones of real people.
- Everything is measured on single 2-second windows. Longer calls, loudspeaker replay, VoLTE codecs and real scam recordings are untested.
- The risk-policy weights are hand-set, not learned.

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
vaanikavach/   audio.py telephony.py features/{ssl,prosody,speaker}.py detector.py context.py   detection core
               handshake.py                                                                  protocol v2 + reference client
               settings.py db.py security.py ratelimit.py bus.py                             service plumbing
               api/{__init__,admin,analysis,devices,demo,common,engine}.py                   REST + WebSocket
               grpc_server.py sdk.py admin.py warmup.py assets/samples/
scripts/       01..09 data, training, evaluation and benchmark; 10 handshake test vectors
models/        detector.joblib (heads only, small), metrics.json, eval_report.md, edge_benchmark.json
tests/         unit, protocol, API, gRPC, SDK, Redis and real-model tests
```
