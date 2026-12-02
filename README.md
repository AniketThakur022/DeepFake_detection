# VaaniKavach

Team Ground Truth (INC-0124) · Smart India Hackathon 2026, problem statement SIH26104: "AI-Powered Real-Time Detection and Prevention of Voice Cloning Impersonation Attacks" (AICTE Cyber Security Cell).

VaaniKavach is a voice-integrity layer for calls and voice notes. It asks two questions. *Is this audio synthetic?* A detection core scores 2-second windows. *Is this person really the caller?* The Pehchaan Handshake asks the impersonated person's own phone, with a signed question that a cloned voice cannot answer. It warns before money or an OTP is shared.

| | |
|---|---|
| ![A cloned voice is flagged and matched to a contact](docs/screenshots/07-clone-detected.png) | ![The contact's own phone is asked](docs/screenshots/04-is-this-you-prompt.png) |
| A cloned voice on an unknown number: high risk, and the voice matches a protected contact. | That contact's own phone is asked. Her answer is signed on her phone and verified on the asking phone. |

## What is here

| Folder | What is in it |
|---|---|
| [`deploy/`](deploy/README.md) | **Run the whole thing:** Docker Compose stack with HTTPS, PostgreSQL and Redis; deployment guide; what was tested |
| [`server/`](server/README.md) | The API server: detection core, keyword spotting (Hindi / Marathi / English), device pairing and handshake relay, API keys, storage, gRPC, Python SDK, training and evaluation scripts, tests |
| [`web/`](web/README.md) | The web app: an installable family app (English and Hindi) and a console for fraud and contact-centre teams |
| [`docs/SOLUTION_BRIEF.md`](docs/SOLUTION_BRIEF.md) | Why this problem, what exists today, what is new in our design, tech stack, overview, measured results |
| [`reports/`](reports/) | The research report (facts and figures, current technologies, prior-art check), every figure with its source. It was written before anything was built, so it speaks of targets; measured results are in the brief |
| [`research_notes/`](research_notes/) | The raw research notes behind the report |
| [`idea-submission/`](idea-submission/) | The idea-submission deck and report. They were written before the build and still describe the project as not yet built |

## Quick start

With Docker (details and requirements in [`deploy/README.md`](deploy/README.md)):

```bash
cd deploy
```

```bash
cp .env.example .env
```

Fill in the three secrets in `.env` as the file explains, then:

```bash
docker compose up -d --build
```

The first start downloads 4.4 GB of pretrained models. Then open `https://localhost/` for the family app and `https://localhost/#/console` for the console.

## Status, stated plainly

**Built and tested as software:** authenticated API (REST, WebSocket, gRPC), PostgreSQL storage, encrypted voiceprints, rate limits, data deletion, device pairing with safety numbers, the handshake between two real browser devices through the relay, the web app, the container stack. Automated checks: 103 server tests, 3 further tests with the real models, 10 web unit tests, and a 17-step two-browser end-to-end test that passes against the running containers. Details: [`deploy/README.md`](deploy/README.md#what-was-tested).

**A research model, not a product-grade detector:** the detector is small and was trained on bootstrap data. On held-out tests its equal error rate per 2-second window ranges from 0.2% (Hindi and Marathi, TTS systems seen in training, clean audio) to 11.6% (English, unseen attack types, phone codecs), and it misses some modern voices completely. The numbers, including the unflattering ones, are in [`docs/SOLUTION_BRIEF.md`](docs/SOLUTION_BRIEF.md) and [`server/models/eval_report.md`](server/models/eval_report.md). The trained model is for research and demonstration only, because some training data is non-commercial.

**Not built:** a native Android app (the family app is a web app: the user puts the call on loudspeaker, and questions arrive only while the app is open), telephone-network integration, a deployment on a public server, tests on real phones, a user study, an independent security review.
