"""Shared helpers for the API routers: uploads, per-owner data, policy, events, metrics."""
from __future__ import annotations

import asyncio
import dataclasses
import logging

import numpy as np
from fastapi import HTTPException, UploadFile
from prometheus_client import CollectorRegistry, Counter, Gauge, Histogram
from sqlalchemy import select
from sqlalchemy.orm import Session

from .. import db
from ..audio import load_audio
from ..config import SAMPLE_RATE
from ..context import Policy
from ..security import Principal, decrypt_vec
from ..settings import get_settings

log = logging.getLogger("vaanikavach")

# ---------------------------------------------------------------------------------------- metrics
REGISTRY = CollectorRegistry()
ANALYSES = Counter("vk_analyses_total", "Recordings and streams analysed", ["kind", "tier"], registry=REGISTRY)
ANALYSIS_SECONDS = Histogram("vk_analysis_seconds", "Wall time of one recording analysis", registry=REGISTRY,
                             buckets=(0.5, 1, 2, 4, 8, 16, 32, 64))
HANDSHAKES = Counter("vk_handshakes_total", "Handshake answers relayed, by server-side verdict", ["verdict"], registry=REGISTRY)
REJECTED = Counter("vk_rejected_total", "Requests refused", ["reason"], registry=REGISTRY)
BUSY = Gauge("vk_analyses_in_progress", "Analyses running right now", registry=REGISTRY)
DEVICES_ONLINE = Gauge("vk_devices_connected", "Devices with an open live connection to this worker", registry=REGISTRY)

# ---------------------------------------------------------------------------------------- capacity
_sem: asyncio.Semaphore | None = None


def analysis_slots() -> asyncio.Semaphore:
    global _sem
    if _sem is None:
        _sem = asyncio.Semaphore(get_settings().max_concurrent_analyses)
    return _sem


def reset_slots() -> None:
    global _sem
    _sem = None


async def acquire_slot(timeout: float = 20.0) -> None:
    try:
        await asyncio.wait_for(analysis_slots().acquire(), timeout)
    except asyncio.TimeoutError as e:
        REJECTED.labels("busy").inc()
        raise HTTPException(503, "the server is busy analysing other audio: try again in a few seconds",
                            headers={"Retry-After": "5"}) from e


# ---------------------------------------------------------------------------------------- uploads
async def read_audio(file: UploadFile) -> np.ndarray:
    """Read an upload with a hard size cap, decode it, and enforce the duration cap."""
    cfg = get_settings()
    cap = int(cfg.max_upload_mb * 1024 * 1024)
    chunks, size = [], 0
    while True:
        chunk = await file.read(1024 * 256)
        if not chunk:
            break
        size += len(chunk)
        if size > cap:
            REJECTED.labels("too_large").inc()
            raise HTTPException(413, f"upload is larger than {cfg.max_upload_mb:g} MB")
        chunks.append(chunk)
    try:
        wav = await asyncio.to_thread(load_audio, b"".join(chunks), SAMPLE_RATE, cfg.max_audio_seconds)
    except Exception as e:
        log.info("upload rejected: %s", str(e)[:300])            # decoder details stay in the server log
        REJECTED.labels("undecodable").inc()
        raise HTTPException(415, "could not decode audio: the file is damaged or not a supported audio format") from e
    if len(wav) < SAMPLE_RATE // 2:
        raise HTTPException(422, "audio is shorter than 0.5 s")
    if len(wav) > cfg.max_audio_seconds * SAMPLE_RATE:
        REJECTED.labels("too_long").inc()
        raise HTTPException(413, f"audio is longer than {cfg.max_audio_seconds:g} s")
    return wav


# ---------------------------------------------------------------------------------------- per-owner data
def load_voiceprints(s: Session, p: Principal) -> tuple[dict[str, np.ndarray], dict[str, db.Contact]]:
    """name -> voiceprint, and name -> contact row, for the caller's protected contacts."""
    rows = s.execute(select(db.Contact).where(db.Contact.owner_type == p.kind, db.Contact.owner_id == p.id)).scalars().all()
    prints = {}
    for c in rows:
        if c.voiceprint:
            v = decrypt_vec(c.voiceprint)
            if v is not None:
                prints[c.name] = v
    return prints, {c.name: c for c in rows}


_POLICY_FIELDS = {f.name: f.type for f in dataclasses.fields(Policy)}


def load_policy(s: Session, p: Principal) -> Policy:
    row = s.get(db.PolicyRow, (p.kind, p.id))
    data = dict(row.data) if row else {}
    data.setdefault("mode", "enterprise" if p.kind == "tenant" else "consumer")
    return Policy(**{k: v for k, v in data.items() if k in _POLICY_FIELDS})


def validate_policy(data: dict) -> Policy:
    unknown = set(data) - set(_POLICY_FIELDS)
    if unknown:
        raise HTTPException(422, f"unknown policy field(s): {', '.join(sorted(unknown))}")
    try:
        pol = Policy(**{k: (str(v) if k == "mode" else float(v)) for k, v in data.items()})
    except (TypeError, ValueError) as e:
        raise HTTPException(422, "policy values must be numbers (and mode a string)") from e
    if pol.mode not in ("consumer", "enterprise"):
        raise HTTPException(422, "mode must be 'consumer' or 'enterprise'")
    if not (0 < pol.medium < pol.high <= 100):
        raise HTTPException(422, "thresholds must satisfy 0 < medium < high <= 100")
    for k in _POLICY_FIELDS:
        if k not in ("mode", "medium", "high") and not (0 <= getattr(pol, k) <= 100):
            raise HTTPException(422, f"{k} must be between 0 and 100")
    return pol


def log_event(s: Session, p: Principal, kind: str, **data) -> None:
    """Feature-only event: never pass audio or transcripts here."""
    assert "transcript" not in data and "audio" not in data
    s.add(db.Event(owner_type=p.kind, owner_id=p.id, kind=kind, data=data))
    s.commit()
