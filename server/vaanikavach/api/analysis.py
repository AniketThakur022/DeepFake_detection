"""Scoring endpoints: one recording, live streams, protected contacts, policy and events."""
from __future__ import annotations

import asyncio
import dataclasses
import json
import time
from pathlib import Path

import numpy as np
from fastapi import APIRouter, Depends, File, Form, HTTPException, Request, UploadFile, WebSocket, WebSocketDisconnect
from pydantic import BaseModel
from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from .. import db, ratelimit
from ..audio import speech_ratio
from ..config import HOP_S, MODEL_DIR, SAMPLE_RATE, WINDOW_S
from ..context import Policy
from ..detector import EMA_ALPHA, MIN_SPEECH
from ..handshake import Origin
from ..security import Principal, _lookup, encrypt_vec, principal
from ..settings import get_settings
from ..telephony import CONDITIONS
from . import common, demo
from .engine import analyze_audio, decision_for, get_engine, keywords_for

router = APIRouter(prefix="/v1", tags=["analysis"])
SAMPLES = Path(__file__).resolve().parents[1] / "assets" / "samples"


def _limit(p: Principal) -> None:
    ratelimit.check(f"{p.kind}:{p.id}", get_settings().rate_per_minute)


def _policy(s: Session, p: Principal, medium: float | None, high: float | None, mode: str | None) -> Policy:
    pol = common.load_policy(s, p)
    over = {k: v for k, v in (("medium", medium), ("high", high), ("mode", mode)) if v not in (None, "", 0)}
    return common.validate_policy({**dataclasses.asdict(pol), **over}) if over else pol


def _who_to_ask(p: Principal, rows: dict, number: str, top: dict | None) -> tuple[str | None, Origin, str]:
    """Which protected contact should be asked, why, and with which origin.

    Either the caller ID shows a contact's number (number = "contact:<name>"), or the call comes from an
    unknown number and the caller's VOICE matches a protected contact."""
    claimed = number.split(":", 1)[1] if number.startswith("contact:") else None
    if claimed:
        return (claimed if claimed in rows else None), Origin.CONTACT_NUMBER, "caller ID shows this contact"
    if number == "unknown" and top and top["contact"] in rows:
        return top["contact"], Origin.UNKNOWN_NUMBER, "voice match on an unknown number"
    return None, Origin.UNKNOWN_NUMBER, ""


def _suggestion(p: Principal, rows: dict, number: str, top: dict | None) -> dict | None:
    """For a device: the paired phone to ask. The device then runs the handshake itself (only it holds its key)."""
    nominee, origin, why = _who_to_ask(p, rows, number, top)
    if nominee is None or p.kind != "device" or not rows[nominee].peer_device_id:
        return None
    return {"contact": nominee, "contact_id": rows[nominee].id, "peer_device_id": rows[nominee].peer_device_id,
            "origin": origin.value, "triggered_by": why}


@router.get("/samples")
def samples() -> list[dict]:
    idx = SAMPLES / "samples.json"
    return json.loads(idx.read_text(encoding="utf8")) if idx.exists() else []


@router.get("/model")
def model_report(_: Principal = Depends(principal)) -> dict:
    """The measured evaluation of the bundled detector."""
    p = MODEL_DIR / "metrics.json"
    if not p.exists():
        raise HTTPException(404, "no evaluation file is bundled with this build")
    out = json.loads(p.read_text())
    edge = MODEL_DIR / "edge_benchmark.json"
    if edge.exists():
        out["edge_benchmark"] = json.loads(edge.read_text())
    return out


@router.post("/analyze")
async def analyze(request: Request, file: UploadFile | None = File(None), sample: str | None = Form(None),
                  channel: str = Form("as_is"), number: str = Form("unknown"), mode: str | None = Form(None),
                  transcript: bool = Form(False), language: str | None = Form(None), use_asr: bool = Form(True),
                  simulate_handshake: bool = Form(False), medium: float | None = Form(None), high: float | None = Form(None),
                  p: Principal = Depends(principal), s: Session = Depends(db.get_db)) -> dict:
    """Score one recording (a voice note or a recorded call).

    number: "unknown", "known", or "contact:<name>" when the caller ID shows a protected contact's number.
    channel: "as_is", or a telephone codec to simulate first (see /v1/info).
    The audio is processed in memory and discarded; only scores and keyword categories are logged.
    """
    _limit(p)
    if channel not in ("as_is", *CONDITIONS):
        raise HTTPException(422, f"unknown channel '{channel}'")
    if file is not None:
        wav = await common.read_audio(file)
    elif sample:
        path = SAMPLES / Path(sample).name
        if not path.is_file():
            raise HTTPException(404, "unknown sample")
        from ..audio import load_audio

        wav = await asyncio.to_thread(load_audio, path)
    else:
        raise HTTPException(422, "send a file or a sample name")
    policy = _policy(s, p, medium, high, mode)
    prints, rows = common.load_voiceprints(s, p)

    await common.acquire_slot()
    common.BUSY.inc()
    t0 = time.perf_counter()
    try:
        res = await asyncio.to_thread(analyze_audio, wav, channel=channel, contacts=prints, use_asr=use_asr,
                                      want_transcript=transcript, language=language)
    finally:
        common.BUSY.dec()
        common.analysis_slots().release()
    common.ANALYSIS_SECONDS.observe(time.perf_counter() - t0)

    top = res["speaker_matches"][0] if res["speaker_matches"] and res["speaker_matches"][0]["match"] else None
    unknown_number = number == "unknown"
    suggestion, handshake = _suggestion(p, rows, number, top), None
    if suggestion is None and simulate_handshake and get_settings().enable_demo and p.kind == "tenant":
        nominee, origin, why = _who_to_ask(p, rows, number, top)        # console demo: ask a simulated phone
        if nominee is not None:
            handshake = demo.run(s, p.id, rows[nominee].id, nominee, origin)
            handshake["triggered_by"], handshake["simulated"] = why, True
    for m in res["speaker_matches"]:
        r = rows.get(m["contact"])
        m["paired"] = bool(r and r.peer_device_id)

    decision = decision_for(res["summary"]["audio_risk"], res["keywords"]["categories"], policy, unknown_number=unknown_number,
                            voice_match=top["contact"] if top else None,
                            handshake_verdict=handshake["verdict"] if handshake else None)
    common.ANALYSES.labels("recording", decision["tier"]).inc()
    common.log_event(s, p, "analysis", risk=decision["risk"], tier=decision["tier"], audio_risk=decision["audio_risk"],
                     keywords=sorted(res["keywords"]["categories"]), voice_match=top["contact"] if top else None,
                     handshake=handshake["verdict"] if handshake else None, channel=channel, seconds=res["summary"]["duration_s"])
    return {**res, "handshake": handshake, "handshake_suggestion": suggestion, "decision": decision,
            "thresholds": {"medium": policy.medium, "high": policy.high}, "number": number}


class DecideRequest(BaseModel):
    audio_risk: float | None = None
    keywords: dict[str, list[str]] = {}
    unknown_number: bool = True
    voice_match: str | None = None
    handshake_verdict: str | None = None


@router.post("/decide")
def decide_again(req: DecideRequest, p: Principal = Depends(principal), s: Session = Depends(db.get_db)) -> dict:
    """Recompute the decision once more evidence is in (for example the handshake verdict)."""
    if req.handshake_verdict not in (None, "denied", "not_this_device", "confirmed", "inconclusive", "invalid"):
        raise HTTPException(422, "unknown handshake verdict")
    d = decision_for(req.audio_risk, req.keywords, common.load_policy(s, p), unknown_number=req.unknown_number,
                     voice_match=req.voice_match, handshake_verdict=req.handshake_verdict)
    common.log_event(s, p, "decision", risk=d["risk"], tier=d["tier"], audio_risk=d["audio_risk"], keywords=sorted(req.keywords),
                     voice_match=req.voice_match, handshake=req.handshake_verdict)
    return d


# ------------------------------------------------------------------------------------------ contacts
def _contact_json(c: db.Contact) -> dict:
    return {"id": c.id, "name": c.name, "has_voiceprint": c.voiceprint is not None, "peer_device_id": c.peer_device_id,
            "paired": c.peer_device_id is not None, "created_at": c.created_at.isoformat()}


@router.get("/contacts")
def list_contacts(p: Principal = Depends(principal), s: Session = Depends(db.get_db)) -> list[dict]:
    rows = s.execute(select(db.Contact).where(db.Contact.owner_type == p.kind, db.Contact.owner_id == p.id)
                     .order_by(db.Contact.name)).scalars().all()
    out = [_contact_json(c) for c in rows]
    if p.kind == "tenant" and get_settings().enable_demo:
        for c in out:
            c["demo_device"] = demo.device_json(s, c["id"])
    return out


@router.post("/contacts")
async def enrol_contact(name: str = Form(...), consent: bool = Form(False), file: UploadFile | None = File(None),
                        sample: str | None = Form(None), contact_id: str | None = Form(None),
                        p: Principal = Depends(principal), s: Session = Depends(db.get_db)) -> dict:
    """Enrol a protected contact from a genuine recording, or add a voiceprint to a paired contact.

    A voiceprint is biometric data: ``consent=true`` confirms that the person agreed to be enrolled.
    Only an encrypted voiceprint vector is stored; the recording is discarded.
    """
    _limit(p)
    name = name.strip()[:80]
    if not name:
        raise HTTPException(422, "name is required")
    if not consent:
        raise HTTPException(422, "consent=true is required: confirm that this person agreed to have their voice enrolled")
    if file is not None:
        wav = await common.read_audio(file)
    elif sample and (SAMPLES / Path(sample).name).is_file():
        from ..audio import load_audio

        wav = await asyncio.to_thread(load_audio, SAMPLES / Path(sample).name)
    else:
        raise HTTPException(422, "send a genuine recording of the contact")
    existing = s.get(db.Contact, contact_id) if contact_id else s.execute(
        select(db.Contact).where(db.Contact.owner_type == p.kind, db.Contact.owner_id == p.id, db.Contact.name == name)).scalar_one_or_none()
    if existing is not None and (existing.owner_type, existing.owner_id) != p.owner:
        raise HTTPException(404, "unknown contact")
    if existing is None:
        n = len(s.execute(select(db.Contact.id).where(db.Contact.owner_type == p.kind, db.Contact.owner_id == p.id)).all())
        if n >= get_settings().max_contacts:
            raise HTTPException(409, f"contact limit reached ({get_settings().max_contacts})")
    await common.acquire_slot()
    try:
        det = get_engine().detector
        res = await asyncio.to_thread(det.analyze, wav, True)
    finally:
        common.analysis_slots().release()
    vp = det.clip_voiceprint(res["windows"])
    if vp is None:
        raise HTTPException(422, "no speech found in the enrolment recording")
    row = existing or db.Contact(owner_type=p.kind, owner_id=p.id, name=name)
    row.voiceprint, row.consent_at = encrypt_vec(vp), db.now()
    s.add(row)
    s.commit()
    common.log_event(s, p, "contact_enrolled", contact=name, seconds=res["summary"]["duration_s"])
    return {**_contact_json(row), "enrolled_from_s": res["summary"]["duration_s"], "voiceprint_dims": int(vp.shape[0]),
            "genuine_recording_risk": res["summary"]["audio_risk"]}


@router.delete("/contacts/{contact_id}")
def delete_contact(contact_id: str, p: Principal = Depends(principal), s: Session = Depends(db.get_db)) -> dict:
    row = s.get(db.Contact, contact_id)
    if row is None or (row.owner_type, row.owner_id) != p.owner:
        raise HTTPException(404, "unknown contact")
    s.delete(row)
    s.commit()
    demo.forget(s, p.id, contact_id)
    return {"deleted": contact_id}


# ------------------------------------------------------------------------------------------ policy and events
@router.get("/policy")
def get_policy(p: Principal = Depends(principal), s: Session = Depends(db.get_db)) -> dict:
    return dataclasses.asdict(common.load_policy(s, p))


@router.put("/policy")
def put_policy(data: dict, p: Principal = Depends(principal), s: Session = Depends(db.get_db)) -> dict:
    """Client-configurable thresholds and weights (risk points on the 0-100 scale)."""
    pol = common.validate_policy({**dataclasses.asdict(common.load_policy(s, p)), **data})
    row = s.get(db.PolicyRow, (p.kind, p.id)) or db.PolicyRow(owner_type=p.kind, owner_id=p.id)
    row.data = dataclasses.asdict(pol)
    s.add(row)
    s.commit()
    return row.data


@router.get("/events")
def events(limit: int = 100, p: Principal = Depends(principal), s: Session = Depends(db.get_db)) -> list[dict]:
    """Feature-only event log (scores, keyword categories, verdicts): no audio, no transcripts."""
    rows = s.execute(select(db.Event).where(db.Event.owner_type == p.kind, db.Event.owner_id == p.id)
                     .order_by(db.Event.id.desc()).limit(max(1, min(limit, 500)))).scalars().all()
    return [{"id": e.id, "time": e.time.isoformat(), "kind": e.kind, **e.data} for e in rows]


@router.delete("/events")
def erase_events(p: Principal = Depends(principal), s: Session = Depends(db.get_db)) -> dict:
    n = s.execute(delete(db.Event).where(db.Event.owner_type == p.kind, db.Event.owner_id == p.id)).rowcount
    s.commit()
    return {"deleted": n}


# ------------------------------------------------------------------------------------------ live stream
@router.websocket("/stream")
async def stream(ws: WebSocket) -> None:
    """Live scoring.

    1. Client sends {"type":"auth","token":...} (device token) or {"type":"auth","api_key":...}.
    2. Client sends {"type":"start", ...options}, then binary PCM16 mono 16 kHz chunks, then {"type":"stop"}.
    3. Server emits one "window" event per hop, "keywords" updates, and a "final" decision.
    Credentials travel in the first message, not in the URL, so they never reach access logs.
    """
    await ws.accept()
    try:
        first = json.loads(await asyncio.wait_for(ws.receive_text(), 10))
    except (asyncio.TimeoutError, ValueError, WebSocketDisconnect, KeyError):
        await ws.close(code=4401)
        return
    with db.session() as s:
        p = _lookup(s, first.get("api_key"), first.get("token")) if first.get("type") == "auth" else None
        if p is None:
            await ws.send_json({"type": "error", "detail": "missing or invalid credentials"})
            await ws.close(code=4401)
            return
        policy = common.load_policy(s, p)
        prints, rows = common.load_voiceprints(s, p)
    if not ratelimit.limiter().hit(f"{p.kind}:{p.id}", get_settings().rate_per_minute, 60):
        await ws.send_json({"type": "error", "detail": "rate limit exceeded"})
        await ws.close(code=4429)
        return
    det = get_engine().detector
    cfg = {"number": "unknown", "use_asr": True, "language": None}
    buf = np.zeros(0, dtype=np.float32)
    n_win, hop, next_start, ema, risks, vps = int(WINDOW_S * SAMPLE_RATE), int(HOP_S * SAMPLE_RATE), 0, None, [], []
    max_samples = int(get_settings().max_audio_seconds * SAMPLE_RATE)
    kw: dict[str, list[str]] = {}
    last_asr, asr_task = 0, None

    async def run_asr(chunk: np.ndarray) -> None:
        r = await asyncio.to_thread(keywords_for, chunk, cfg["language"], False)
        for cat, words in r["categories"].items():
            kw[cat] = sorted(set(kw.get(cat, [])) | set(words))
        await ws.send_json({"type": "keywords", "categories": kw, "available": r["available"]})

    try:
        await ws.send_json({"type": "ready", "window_s": WINDOW_S, "hop_s": HOP_S, "sample_rate": SAMPLE_RATE})
        while True:
            msg = await ws.receive()
            if msg["type"] == "websocket.disconnect":
                return
            if msg.get("text") is not None:
                data = json.loads(msg["text"])
                if data.get("type") == "start":
                    cfg.update({k: data[k] for k in cfg if k in data})
                elif data.get("type") == "stop":
                    break
                continue
            pcm = np.frombuffer(msg["bytes"], dtype=np.int16).astype(np.float32) / 32768.0
            buf = np.concatenate([buf, pcm])
            if len(buf) > max_samples:
                await ws.send_json({"type": "error", "detail": "stream is longer than the server's limit"})
                break
            while len(buf) - next_start >= n_win:
                w = buf[next_start:next_start + n_win]
                ratio = speech_ratio(w)
                ev = {"type": "window", "start_s": round(next_start / SAMPLE_RATE, 2), "speech_ratio": round(ratio, 2),
                      "scored": ratio >= MIN_SPEECH}
                if ev["scored"]:
                    async with common.analysis_slots():          # bounded CPU use across all streams
                        res = await asyncio.to_thread(det.score_batch, w[None], bool(prints))
                    r = float(res["risk"][0])
                    ema = r if ema is None else EMA_ALPHA * r + (1 - EMA_ALPHA) * ema
                    risks.append(r)
                    if "voiceprint" in res:
                        vps.append(res["voiceprint"][0])
                    ev.update(risk=round(r, 1), smoothed_risk=round(ema, 1), spectral=round(float(res["spectral"][0]), 3),
                              prosody=round(float(res["prosody"][0]), 3), ms=round(res["ms_spectral"] + res["ms_prosody"], 1))
                    ev["decision"] = decision_for(ema, kw, policy, unknown_number=cfg["number"] == "unknown",
                                                  voice_match=None, handshake_verdict=None)
                await ws.send_json(ev)
                next_start += hop
            if cfg["use_asr"] and get_settings().enable_asr and len(buf) - last_asr >= 4 * SAMPLE_RATE and (asr_task is None or asr_task.done()):
                last_asr = len(buf)
                asr_task = asyncio.create_task(run_asr(buf[max(0, len(buf) - 8 * SAMPLE_RATE):]))
        if asr_task is not None:
            await asr_task
        if cfg["use_asr"] and get_settings().enable_asr and len(buf) > last_asr + SAMPLE_RATE:
            await run_asr(buf[max(0, len(buf) - 8 * SAMPLE_RATE):])
        audio_risk = float(np.mean(risks)) if risks else None
        vp = None
        if vps:
            vp = np.mean(vps, axis=0)
            vp = vp / (np.linalg.norm(vp) + 1e-9)
        matches = det.match_contacts(vp, prints)
        top = matches[0] if matches and matches[0]["match"] else None
        d = decision_for(audio_risk, kw, policy, unknown_number=cfg["number"] == "unknown",
                         voice_match=top["contact"] if top else None, handshake_verdict=None)
        common.ANALYSES.labels("stream", d["tier"]).inc()
        with db.session() as s:
            common.log_event(s, p, "stream", risk=d["risk"], tier=d["tier"], audio_risk=d["audio_risk"], keywords=sorted(kw),
                             voice_match=top["contact"] if top else None, seconds=round(len(buf) / SAMPLE_RATE, 1))
        for m in matches:
            m["paired"] = bool(rows[m["contact"]].peer_device_id) if m["contact"] in rows else False
        await ws.send_json({"type": "final", "decision": d, "keywords": kw, "speaker_matches": matches, "scored_windows": len(risks),
                            "handshake_suggestion": _suggestion(p, rows, cfg["number"], top),
                            "thresholds": {"medium": policy.medium, "high": policy.high}})
        await ws.close()
    except WebSocketDisconnect:
        return
