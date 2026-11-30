"""VaaniKavach prototype API (FastAPI): REST + WebSocket streaming + demo UI.

Run:  uvicorn vaanikavach.api:app --port 8000

Privacy stance of the prototype: uploaded audio is processed in memory and
discarded; enrolled contacts are stored as voiceprint vectors only; the event
log keeps scores, keyword categories and verdicts, never audio or transcripts.
Everything is in-memory and disappears when the server stops.
"""
from __future__ import annotations

import asyncio
import json
import time
from collections import deque
from pathlib import Path

import numpy as np
from fastapi import FastAPI, File, Form, HTTPException, UploadFile, WebSocket, WebSocketDisconnect
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from . import __version__
from .audio import load_audio, speech_ratio
from .config import HOP_S, MODEL_DIR, SAMPLE_RATE, WINDOW_S
from .context import Policy, decide, spot_keywords, transcribe
from .detector import EMA_ALPHA, MIN_SPEECH, Detector
from .handshake import Device, DeviceState, Human, Origin, run_handshake
from .telephony import CONDITIONS, apply_codec

WEB_DIR = Path(__file__).resolve().parent / "web"
SAMPLES = WEB_DIR / "samples"

app = FastAPI(title="VaaniKavach prototype API", version=__version__,
              description="Voice-integrity scoring for calls and voice notes. Prototype, not production.")


class State:
    detector: Detector | None = None
    contacts: dict[str, np.ndarray] = {}          # name -> voiceprint (no audio is kept)
    me = Device("me", "You")
    devices: dict[str, Device] = {}               # simulated phones of protected contacts
    events: deque = deque(maxlen=200)             # feature-only event log


S = State()


def detector() -> Detector:
    if S.detector is None:
        S.detector = Detector()
    return S.detector


def log_event(kind: str, **fields) -> None:
    S.events.appendleft({"time": time.strftime("%H:%M:%S"), "kind": kind, **fields})


# ------------------------------------------------------------------------------------------ helpers
def _keywords(wav: np.ndarray, language: str | None, want_transcript: bool) -> dict:
    t0 = time.perf_counter()
    try:
        text, lang = transcribe(wav, language or None)
    except Exception as e:  # ASR model missing or failed: report it, do not invent keywords
        return {"available": False, "error": f"{type(e).__name__}: {e}", "categories": {}}
    out = {"available": True, "language": lang, "categories": spot_keywords(text),
           "ms": round((time.perf_counter() - t0) * 1000)}
    if want_transcript:
        out["transcript"] = text
    return out


def _analyze(wav: np.ndarray, *, channel: str, number: str, mode: str, want_transcript: bool, language: str | None,
             use_asr: bool, auto_handshake: bool, medium: float, high: float) -> dict:
    det = detector()
    if channel not in ("as_is", "clean"):
        wav = apply_codec(wav, channel)
    res = det.analyze(wav, want_voiceprint=bool(S.contacts))
    summary = res["summary"]
    audio_risk = summary["audio_risk"]
    kw = _keywords(wav, language, want_transcript) if use_asr else {"available": False, "categories": {}}

    matches = det.match_contacts(det.clip_voiceprint(res["windows"]), S.contacts)
    top = matches[0] if matches and matches[0]["match"] else None
    unknown_number = number == "unknown"
    claimed = number.split(":", 1)[1] if number.startswith("contact:") else None
    handshake = None
    nominee = claimed or (top["contact"] if top else None)
    if auto_handshake and nominee in S.devices and (unknown_number and top or claimed):
        origin = Origin.CONTACT_NUMBER if claimed else Origin.UNKNOWN_NUMBER
        handshake = run_handshake(S.me, S.devices[nominee], origin).to_json()
        handshake["triggered_by"] = "caller ID shows this contact" if claimed else "voice match on an unknown number"

    decision = decide(audio_risk if audio_risk is not None else 0.0, kw["categories"],
                      Policy(medium=medium, high=high, mode=mode), unknown_number=unknown_number,
                      voice_match=top["contact"] if top else None,
                      handshake_verdict=handshake["verdict"] if handshake else None)
    if audio_risk is None:
        decision.reasons.insert(0, "no window contained enough speech to score")
    log_event("analysis", risk=decision.risk, tier=decision.tier, audio_risk=decision.audio_risk,
              keywords=sorted(kw["categories"]), voice_match=top["contact"] if top else None,
              handshake=handshake["verdict"] if handshake else None, channel=channel, seconds=summary["duration_s"])
    return {"summary": summary, "windows": [w.to_json() for w in res["windows"]], "keywords": kw,
            "speaker_matches": matches, "handshake": handshake, "decision": decision.to_json(),
            "thresholds": {"medium": medium, "high": high}}


# ------------------------------------------------------------------------------------------ REST
@app.get("/v1/health")
def health() -> dict:
    metrics = MODEL_DIR / "metrics.json"
    return {"status": "ok", "version": __version__, "model_ready": (MODEL_DIR / "detector.joblib").exists(),
            "window_s": WINDOW_S, "hop_s": HOP_S, "sample_rate": SAMPLE_RATE, "channels": ["as_is", *CONDITIONS[1:]],
            "contacts": sorted(S.contacts), "metrics_available": metrics.exists()}


@app.get("/v1/metrics")
def metrics() -> JSONResponse:
    p = MODEL_DIR / "metrics.json"
    if not p.exists():
        raise HTTPException(404, "no evaluation has been run yet")
    return JSONResponse(json.loads(p.read_text()))


@app.get("/v1/samples")
def samples() -> list[dict]:
    idx = SAMPLES / "samples.json"
    return json.loads(idx.read_text(encoding="utf8")) if idx.exists() else []


@app.post("/v1/analyze")
async def analyze(file: UploadFile | None = File(None), sample: str | None = Form(None),
                  channel: str = Form("as_is"), number: str = Form("unknown"), mode: str = Form("consumer"),
                  transcript: bool = Form(False), language: str | None = Form(None), use_asr: bool = Form(True),
                  auto_handshake: bool = Form(True), medium: float = Form(40.0), high: float = Form(70.0)) -> dict:
    """Score one recording (a voice note or a recorded call).

    number: "unknown", "known", or "contact:<name>" when the caller ID shows a protected contact's number.
    channel: "as_is" or a codec to simulate first (see /v1/health).
    """
    if channel not in ("as_is", *CONDITIONS):
        raise HTTPException(422, f"unknown channel '{channel}'")
    if file is not None:
        data = await file.read()
    elif sample:
        path = (SAMPLES / Path(sample).name)
        if not path.exists():
            raise HTTPException(404, "unknown sample")
        data = path.read_bytes()
    else:
        raise HTTPException(422, "send a file or a sample name")
    try:
        wav = load_audio(data)
    except Exception as e:
        raise HTTPException(415, f"could not decode audio: {e}") from e
    if len(wav) < SAMPLE_RATE // 2:
        raise HTTPException(422, "audio is shorter than 0.5 s")
    return await asyncio.to_thread(_analyze, wav, channel=channel, number=number, mode=mode,
                                   want_transcript=transcript, language=language, use_asr=use_asr,
                                   auto_handshake=auto_handshake, medium=medium, high=high)


@app.get("/v1/contacts")
def list_contacts() -> list[dict]:
    return [{"name": n, "device": {"state": S.devices[n].state.value, "human": S.devices[n].human.value,
                                   "public_key": S.devices[n].public_key_b64()}} for n in sorted(S.contacts)]


@app.post("/v1/contacts")
async def enrol_contact(name: str = Form(...), file: UploadFile | None = File(None), sample: str | None = Form(None)) -> dict:
    """Enrol a protected contact from a genuine recording. Only the voiceprint vector is kept."""
    data = await file.read() if file is not None else (SAMPLES / Path(sample or "").name).read_bytes()
    wav = load_audio(data)
    res = await asyncio.to_thread(detector().analyze, wav, True)
    vp = Detector.clip_voiceprint(res["windows"])
    if vp is None:
        raise HTTPException(422, "no speech found in the enrolment recording")
    S.contacts[name] = vp
    if name not in S.devices:
        S.devices[name] = Device(f"dev-{len(S.devices) + 1}", name)
        S.me.pair(S.devices[name])
    log_event("contact_enrolled", contact=name, seconds=res["summary"]["duration_s"])
    return {"name": name, "enrolled_from_s": res["summary"]["duration_s"], "voiceprint_dims": int(vp.shape[0]),
            "paired_device": S.devices[name].device_id}


@app.delete("/v1/contacts/{name}")
def delete_contact(name: str) -> dict:
    S.contacts.pop(name, None)
    S.devices.pop(name, None)
    return {"deleted": name}


class DeviceUpdate(BaseModel):
    state: DeviceState | None = None
    human: Human | None = None


@app.post("/v1/handshake/devices/{name}")
def set_device(name: str, upd: DeviceUpdate) -> dict:
    """Demo control: what the contact's (simulated) phone would report."""
    if name not in S.devices:
        raise HTTPException(404, "unknown contact")
    d = S.devices[name]
    if upd.state is not None:
        d.state = upd.state
    if upd.human is not None:
        d.human = upd.human
    return {"name": name, "state": d.state.value, "human": d.human.value}


class HandshakeRequest(BaseModel):
    contact: str
    origin: Origin = Origin.UNKNOWN_NUMBER
    tamper: str | None = None      # "forge" | "flip" | "replay": simulate an attacker on the relay


@app.post("/v1/handshake/query")
def handshake_query(req: HandshakeRequest) -> dict:
    """Ask a protected contact's phone directly (the manual 'verify caller' button)."""
    if req.contact not in S.devices:
        raise HTTPException(404, "unknown contact")
    if req.tamper not in (None, "forge", "flip", "replay"):
        raise HTTPException(422, "tamper must be forge, flip or replay")
    r = run_handshake(S.me, S.devices[req.contact], req.origin, req.tamper).to_json()
    log_event("handshake", contact=req.contact, origin=req.origin.value, verdict=r["verdict"], tamper=req.tamper)
    return r


@app.get("/v1/events")
def events() -> list[dict]:
    """Feature-only event log for the fraud / SOC view."""
    return list(S.events)


# ------------------------------------------------------------------------------------------ streaming
@app.websocket("/v1/stream")
async def stream(ws: WebSocket) -> None:
    """Live scoring. Client sends a JSON 'start' message, then binary PCM16 mono 16 kHz chunks,
    then a JSON 'stop'. The server emits one 'window' event per hop and a 'final' decision."""
    await ws.accept()
    det = detector()
    buf = np.zeros(0, dtype=np.float32)
    cfg = {"number": "unknown", "mode": "consumer", "use_asr": True, "medium": 40.0, "high": 70.0, "language": None}
    n_win, hop, next_start, ema, risks, vps = int(WINDOW_S * SAMPLE_RATE), int(HOP_S * SAMPLE_RATE), 0, None, [], []
    kw: dict[str, list[str]] = {}
    last_asr = 0
    asr_task: asyncio.Task | None = None

    async def run_asr(chunk: np.ndarray) -> None:
        nonlocal kw
        r = await asyncio.to_thread(_keywords, chunk, cfg["language"], False)
        for cat, words in r["categories"].items():
            kw[cat] = sorted(set(kw.get(cat, [])) | set(words))
        await ws.send_json({"type": "keywords", "categories": kw, "available": r["available"]})

    try:
        while True:
            msg = await ws.receive()
            if msg["type"] == "websocket.disconnect":
                break
            if msg.get("text") is not None:
                data = json.loads(msg["text"])
                if data.get("type") == "start":
                    cfg.update({k: data[k] for k in cfg if k in data})
                    await ws.send_json({"type": "ready", "window_s": WINDOW_S, "hop_s": HOP_S})
                    continue
                if data.get("type") == "stop":
                    break
                continue
            pcm = np.frombuffer(msg["bytes"], dtype=np.int16).astype(np.float32) / 32768.0
            buf = np.concatenate([buf, pcm])
            while len(buf) - next_start >= n_win:
                w = buf[next_start:next_start + n_win]
                ratio = speech_ratio(w)
                ev = {"type": "window", "start_s": round(next_start / SAMPLE_RATE, 2), "speech_ratio": round(ratio, 2),
                      "scored": ratio >= MIN_SPEECH}
                if ev["scored"]:
                    res = await asyncio.to_thread(det.score_batch, w[None], bool(S.contacts))
                    r = float(res["risk"][0])
                    ema = r if ema is None else EMA_ALPHA * r + (1 - EMA_ALPHA) * ema
                    risks.append(r)
                    if "voiceprint" in res:
                        vps.append(res["voiceprint"][0])
                    ev.update(risk=round(r, 1), smoothed_risk=round(ema, 1), spectral=round(float(res["spectral"][0]), 3),
                              prosody=round(float(res["prosody"][0]), 3),
                              ms=round(res["ms_spectral"] + res["ms_prosody"], 1))
                    d = decide(ema, kw, Policy(medium=cfg["medium"], high=cfg["high"], mode=cfg["mode"]),
                               unknown_number=cfg["number"] == "unknown")
                    ev["decision"] = d.to_json()
                await ws.send_json(ev)
                next_start += hop
            if cfg["use_asr"] and len(buf) - last_asr >= 4 * SAMPLE_RATE and (asr_task is None or asr_task.done()):
                chunk = buf[max(0, len(buf) - 8 * SAMPLE_RATE):]
                last_asr = len(buf)
                asr_task = asyncio.create_task(run_asr(chunk))
        if asr_task is not None:
            await asr_task
        if cfg["use_asr"] and len(buf) > last_asr + SAMPLE_RATE:
            await run_asr(buf[max(0, len(buf) - 8 * SAMPLE_RATE):])
        audio_risk = float(np.mean(risks)) if risks else 0.0
        vp = None
        if vps:
            vp = np.mean(vps, axis=0)
            vp = vp / (np.linalg.norm(vp) + 1e-9)
        matches = det.match_contacts(vp, S.contacts)
        top = matches[0] if matches and matches[0]["match"] else None
        handshake = None
        if top and cfg["number"] == "unknown" and top["contact"] in S.devices:
            handshake = run_handshake(S.me, S.devices[top["contact"]], Origin.UNKNOWN_NUMBER).to_json()
            handshake["triggered_by"] = "voice match on an unknown number"
        d = decide(audio_risk, kw, Policy(medium=cfg["medium"], high=cfg["high"], mode=cfg["mode"]),
                   unknown_number=cfg["number"] == "unknown", voice_match=top["contact"] if top else None,
                   handshake_verdict=handshake["verdict"] if handshake else None)
        log_event("stream", risk=d.risk, tier=d.tier, audio_risk=d.audio_risk, keywords=sorted(kw),
                  voice_match=top["contact"] if top else None, handshake=handshake["verdict"] if handshake else None,
                  seconds=round(len(buf) / SAMPLE_RATE, 1))
        await ws.send_json({"type": "final", "decision": d.to_json(), "keywords": kw, "speaker_matches": matches,
                            "handshake": handshake, "scored_windows": len(risks)})
        await ws.close()
    except WebSocketDisconnect:
        pass


# ------------------------------------------------------------------------------------------ demo UI
@app.get("/")
def index() -> FileResponse:
    return FileResponse(WEB_DIR / "index.html")


app.mount("/static", StaticFiles(directory=WEB_DIR), name="static")
