# VaaniKavach

Team Ground Truth (INC-0124) · Smart India Hackathon 2026, problem statement SIH26104: "AI-Powered Real-Time Detection and Prevention of Voice Cloning Impersonation Attacks" (AICTE Cyber Security Cell).

VaaniKavach is a voice-integrity layer for calls and voice notes. It asks two questions: *is this audio synthetic?* (a detection core that scores 2-second windows) and *is this person really the caller?* (the Pehchaan Handshake, which asks the impersonated contact's own phone), and it warns before money or an OTP is shared.

| Folder | What is in it |
|---|---|
| [`docs/SOLUTION_BRIEF.md`](docs/SOLUTION_BRIEF.md) | Why this problem, what exists today, what is new in our design, tech stack, overview, and the prototype's measured results |
| [`prototype/`](prototype/README.md) | The working prototype: detection core, keyword spotting (Hindi / Marathi / English), handshake protocol, REST + WebSocket API, demo web UI, tests, training and evaluation scripts |
| [`reports/`](reports/) | The deep research report (facts and figures, current technologies, prior-art check), every figure with its source and verification status. It was written before the prototype existed, so it speaks of targets; the measured results are in the brief |
| [`research_notes/`](research_notes/) | The raw research notes behind the report |
| [`idea-submission/`](idea-submission/) | The idea-submission deck (PPTX, PDF) and report (DOCX, PDF) |

Run the prototype:

```bash
cd prototype
python3.12 -m venv .venv && source .venv/bin/activate
pip install --index-url https://download.pytorch.org/whl/cpu torch==2.15.0 torchaudio==2.11.1
pip install -r requirements.txt
uvicorn vaanikavach.api:app --port 8000
```

Then open http://localhost:8000. Details, limits and how to reproduce the results are in [`prototype/README.md`](prototype/README.md).

The prototype is a research demonstration. Its scores are estimates from a small model trained on bootstrap data, and nothing here is a production accuracy claim.
