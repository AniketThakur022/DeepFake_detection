"""Real devices: registration, pairing, and the Pehchaan Handshake relay.

The server is a relay and a directory of public keys. It never holds a device's private key,
so it cannot answer "it's me" on anyone's behalf. It repeats the protocol checks (pairing,
signature, freshness) to keep junk out, but devices verify everything again themselves
against the keys they pinned when pairing.
"""
from __future__ import annotations

import asyncio
import datetime as dt
import json
import secrets

from fastapi import APIRouter, Depends, HTTPException, Request, WebSocket, WebSocketDisconnect
from pydantic import BaseModel, Field
from sqlalchemy import delete, or_, select
from sqlalchemy.orm import Session

from .. import db, handshake as hs, ratelimit
from ..security import Principal, _lookup, device_only, new_device_token
from ..settings import get_settings
from . import common

router = APIRouter(prefix="/v1", tags=["devices and handshake"])


def _bus(request_or_ws):
    return request_or_ws.app.state.bus


def _client_ip(request: Request) -> str:
    """The caller's address. Behind a reverse proxy, run uvicorn with --proxy-headers and --forwarded-allow-ips set
    to the proxy, so that this is the real client and not the proxy; a client-supplied header is never read here."""
    return request.client.host if request.client else "?"


# ------------------------------------------------------------------------------------------ registration
class RegisterRequest(BaseModel):
    owner_name: str = Field(min_length=1, max_length=80)
    public_key: str = Field(description="base64 of the device's 32-byte Ed25519 public key")
    registration_code: str | None = None


@router.post("/devices/register")
def register(req: RegisterRequest, request: Request, s: Session = Depends(db.get_db)) -> dict:
    """Create a device identity. The returned token is shown once: the app keeps it on the device."""
    cfg = get_settings()
    ratelimit.check(f"register:{_client_ip(request)}", cfg.register_per_hour, 3600)
    if cfg.registration_code and not secrets.compare_digest(req.registration_code or "", cfg.registration_code):
        raise HTTPException(403, "a valid registration code is required on this server")
    if not hs.valid_public_key(req.public_key):
        raise HTTPException(422, "public_key must be base64 of a 32-byte Ed25519 public key")
    token, token_hash = new_device_token()
    dev = db.Device(owner_name=req.owner_name.strip(), public_key=req.public_key, token_hash=token_hash)
    s.add(dev)
    s.commit()
    return {"device_id": dev.id, "token": token, "owner_name": dev.owner_name}


def _peers(s: Session, device_id: str) -> list[dict]:
    rows = s.execute(select(db.Pairing).where(or_(db.Pairing.device_a == device_id, db.Pairing.device_b == device_id))).scalars().all()
    me = s.get(db.Device, device_id)
    out = []
    for r in rows:
        other = s.get(db.Device, r.device_b if r.device_a == device_id else r.device_a)
        if other is not None:
            out.append({"device_id": other.id, "owner_name": other.owner_name, "public_key": other.public_key,
                        "safety_number": hs.safety_number(me.public_key, other.public_key), "paired_at": r.created_at.isoformat()})
    return out


@router.get("/devices/me")
def me(p: Principal = Depends(device_only), s: Session = Depends(db.get_db)) -> dict:
    dev = s.get(db.Device, p.id)
    return {"device_id": dev.id, "owner_name": dev.owner_name, "public_key": dev.public_key,
            "created_at": dev.created_at.isoformat(), "peers": _peers(s, dev.id)}


@router.delete("/devices/me")
def delete_me(p: Principal = Depends(device_only), s: Session = Depends(db.get_db)) -> dict:
    """Erase this device and everything stored for it: pairings, contacts and voiceprints, events, handshake messages."""
    s.execute(delete(db.Contact).where(db.Contact.owner_type == "device", db.Contact.owner_id == p.id))
    s.execute(delete(db.Contact).where(db.Contact.peer_device_id == p.id))        # other people's entries for this phone
    s.execute(delete(db.Event).where(db.Event.owner_type == "device", db.Event.owner_id == p.id))
    s.execute(delete(db.PolicyRow).where(db.PolicyRow.owner_type == "device", db.PolicyRow.owner_id == p.id))
    s.execute(delete(db.HandshakeMessage).where(or_(db.HandshakeMessage.from_device == p.id, db.HandshakeMessage.to_device == p.id)))
    s.execute(delete(db.Pairing).where(or_(db.Pairing.device_a == p.id, db.Pairing.device_b == p.id)))
    s.execute(delete(db.PairInvite).where(db.PairInvite.device_id == p.id))
    s.execute(delete(db.Device).where(db.Device.id == p.id))
    s.commit()
    return {"deleted": True}


# ------------------------------------------------------------------------------------------ pairing
@router.post("/pairing/invite")
def pairing_invite(p: Principal = Depends(device_only), s: Session = Depends(db.get_db)) -> dict:
    """An 8-digit code the other person types in. Valid for a few minutes, usable once."""
    ratelimit.check(f"invite:{p.id}", 10, 600)
    s.execute(delete(db.PairInvite).where(db.PairInvite.device_id == p.id))
    code = f"{secrets.randbelow(10**8):08d}"
    ttl = get_settings().pairing_code_ttl_s
    s.add(db.PairInvite(code=code, device_id=p.id, expires_at=db.now() + dt.timedelta(seconds=ttl)))
    s.commit()
    return {"code": code, "expires_in_s": ttl}


class AcceptRequest(BaseModel):
    code: str = Field(min_length=8, max_length=12)


@router.post("/pairing/accept")
async def pairing_accept(req: AcceptRequest, request: Request, p: Principal = Depends(device_only), s: Session = Depends(db.get_db)) -> dict:
    ratelimit.check(f"accept:{p.id}", 10, 600)                      # 10 guesses per 10 minutes against 10^8 codes
    inv = s.get(db.PairInvite, req.code.strip())
    if inv is None or inv.used_at is not None or _aware(inv.expires_at) < db.now():
        raise HTTPException(404, "this pairing code is wrong, already used or expired")
    if inv.device_id == p.id:
        raise HTTPException(422, "a device cannot pair with itself")
    a, b = sorted([inv.device_id, p.id])
    if s.execute(select(db.Pairing).where(db.Pairing.device_a == a, db.Pairing.device_b == b)).scalar_one_or_none() is None:
        s.add(db.Pairing(device_a=a, device_b=b))
    inv.used_at = db.now()
    inviter, joiner = s.get(db.Device, inv.device_id), s.get(db.Device, p.id)
    # each side gets a contact entry for the other; a voiceprint can be added later
    for owner, peer in ((inviter, joiner), (joiner, inviter)):
        row = s.execute(select(db.Contact).where(db.Contact.owner_type == "device", db.Contact.owner_id == owner.id,
                                                 db.Contact.peer_device_id == peer.id)).scalar_one_or_none()
        if row is None:
            name, n = peer.owner_name, 1
            while s.execute(select(db.Contact).where(db.Contact.owner_type == "device", db.Contact.owner_id == owner.id,
                                                     db.Contact.name == name)).scalar_one_or_none() is not None:
                n += 1
                name = f"{peer.owner_name} ({n})"
            s.add(db.Contact(owner_type="device", owner_id=owner.id, name=name, peer_device_id=peer.id))
    s.commit()
    safety = hs.safety_number(inviter.public_key, joiner.public_key)
    await _bus(request).publish(inviter.id, {"type": "pairing", "peer": {"device_id": joiner.id, "owner_name": joiner.owner_name,
                                                                        "public_key": joiner.public_key, "safety_number": safety}})
    return {"peer": {"device_id": inviter.id, "owner_name": inviter.owner_name, "public_key": inviter.public_key,
                     "safety_number": safety}}


@router.get("/pairings")
def pairings(p: Principal = Depends(device_only), s: Session = Depends(db.get_db)) -> list[dict]:
    return _peers(s, p.id)


@router.delete("/pairings/{peer_device_id}")
def unpair(peer_device_id: str, p: Principal = Depends(device_only), s: Session = Depends(db.get_db)) -> dict:
    a, b = sorted([peer_device_id, p.id])
    n = s.execute(delete(db.Pairing).where(db.Pairing.device_a == a, db.Pairing.device_b == b)).rowcount
    for owner, peer in ((p.id, peer_device_id), (peer_device_id, p.id)):
        for c in s.execute(select(db.Contact).where(db.Contact.owner_type == "device", db.Contact.owner_id == owner,
                                                    db.Contact.peer_device_id == peer)).scalars():
            c.peer_device_id = None
    s.commit()
    if not n:
        raise HTTPException(404, "not paired with that device")
    return {"unpaired": peer_device_id}


# ------------------------------------------------------------------------------------------ handshake relay
class Signed(BaseModel):
    payload: str = Field(max_length=2000)
    signature: str = Field(max_length=200)


def _paired(s: Session, x: str, y: str) -> bool:
    a, b = sorted([x, y])
    return s.execute(select(db.Pairing).where(db.Pairing.device_a == a, db.Pairing.device_b == b)).scalar_one_or_none() is not None


def _aware(t: dt.datetime) -> dt.datetime:
    return t if t.tzinfo else t.replace(tzinfo=dt.timezone.utc)


@router.post("/handshake/query")
async def handshake_query(msg: Signed, request: Request, p: Principal = Depends(device_only), s: Session = Depends(db.get_db)) -> dict:
    """Send a signed question to a paired contact's phone."""
    ratelimit.check(f"hsq:{p.id}", 30, 600)
    try:
        q = hs.parse(msg.payload, "query")
    except ValueError as e:
        raise HTTPException(422, f"bad query: {e}") from e
    sender = s.get(db.Device, p.id)
    if q["from"] != p.id:
        raise HTTPException(403, "the query must come from the authenticated device")
    if not _paired(s, p.id, q["to"]):
        raise HTTPException(403, "you can only ask devices you are paired with")
    if not hs.fresh(q["ts"]):
        raise HTTPException(422, "stale query: check this device's clock")
    if not hs.verify(sender.public_key, msg.payload, msg.signature):
        raise HTTPException(422, "signature does not match this device's registered key")
    if s.get(db.HandshakeMessage, q["nonce"]) is not None:
        raise HTTPException(409, "this nonce was already used")
    s.add(db.HandshakeMessage(nonce=q["nonce"], from_device=p.id, to_device=q["to"], origin=q["origin"],
                              query_payload=msg.payload, query_sig=msg.signature))
    s.commit()
    await _bus(request).publish(q["to"], {"type": "handshake.query", "payload": msg.payload, "signature": msg.signature,
                                          "from_name": sender.owner_name})
    common.log_event(s, p, "handshake_asked", origin=q["origin"], contact_device=q["to"])
    return {"nonce": q["nonce"], "relayed": True}


def _pending_for(s: Session, device_id: str) -> list[dict]:
    cutoff = db.now() - dt.timedelta(seconds=hs.MAX_AGE_S)
    rows = s.execute(select(db.HandshakeMessage).where(db.HandshakeMessage.to_device == device_id)
                     .order_by(db.HandshakeMessage.created_at.desc()).limit(20)).scalars().all()
    out = []
    for r in rows:
        if _aware(r.created_at) < cutoff:
            continue
        human = json.loads(r.reply_payload)["human"] if r.reply_payload else "none"
        if human == "none":                         # still waiting for the owner's tap
            sender = s.get(db.Device, r.from_device)
            out.append({"type": "handshake.query", "payload": r.query_payload, "signature": r.query_sig,
                        "from_name": sender.owner_name if sender else "?"})
    return out


@router.get("/handshake/inbox")
def handshake_inbox(p: Principal = Depends(device_only), s: Session = Depends(db.get_db)) -> list[dict]:
    """Questions waiting for this device's owner (polling fallback for the live connection)."""
    return _pending_for(s, p.id)


@router.post("/handshake/answer")
async def handshake_answer(msg: Signed, request: Request, p: Principal = Depends(device_only), s: Session = Depends(db.get_db)) -> dict:
    """The contact's phone answers. May be sent twice: first without, then with the owner's tap."""
    ratelimit.check(f"hsa:{p.id}", 60, 600)
    try:
        r = hs.parse(msg.payload, "attestation")
    except ValueError as e:
        raise HTTPException(422, f"bad attestation: {e}") from e
    row = s.get(db.HandshakeMessage, r["nonce"])
    if row is None or row.to_device != p.id or r["from"] != p.id or r["to"] != row.from_device:
        raise HTTPException(404, "no such question for this device")
    if _aware(row.created_at) < db.now() - dt.timedelta(seconds=hs.MAX_AGE_S) or not hs.fresh(r["ts"]):
        raise HTTPException(410, "this question has expired")
    if not hs.verify(s.get(db.Device, p.id).public_key, msg.payload, msg.signature):
        raise HTTPException(422, "signature does not match this device's registered key")
    if row.reply_payload and json.loads(row.reply_payload)["human"] != "none":
        raise HTTPException(409, "this question was already answered")
    verdict, reason = hs.judge(json.loads(row.query_payload), r)
    row.reply_payload, row.reply_sig, row.verdict, row.answered_at = msg.payload, msg.signature, verdict.value, db.now()
    s.commit()
    common.HANDSHAKES.labels(verdict.value).inc()
    await _bus(request).publish(row.from_device, {"type": "handshake.answer", "payload": msg.payload, "signature": msg.signature})
    if r["human"] != "none":                 # the phone's automatic "question received" reply is not worth a history line
        common.log_event(s, p, "handshake_answered", origin=row.origin, answer=r["human"], asked_by_device=row.from_device)
        asker = Principal("device", row.from_device, "", "device")
        common.log_event(s, asker, "handshake_result", origin=row.origin, handshake=verdict.value, contact_device=p.id)
    return {"nonce": r["nonce"], "relayed": True, "server_verdict": verdict.value, "reason": reason}


@router.get("/handshake/{nonce}")
def handshake_status(nonce: str, p: Principal = Depends(device_only), s: Session = Depends(db.get_db)) -> dict:
    """Polling fallback for the asking device."""
    row = s.get(db.HandshakeMessage, nonce)
    if row is None or row.from_device != p.id:
        raise HTTPException(404, "no such question")
    reply = {"payload": row.reply_payload, "signature": row.reply_sig} if row.reply_payload else None
    return {"nonce": nonce, "reply": reply, "server_verdict": row.verdict,
            "expired": _aware(row.created_at) < db.now() - dt.timedelta(seconds=hs.MAX_AGE_S)}


# ------------------------------------------------------------------------------------------ live connection
@router.websocket("/devices/ws")
async def device_ws(ws: WebSocket) -> None:
    """Live channel to one device. First message: {"type":"auth","token":"<device token>"}.

    Server -> device: "handshake.query", "handshake.answer", "pairing", "ping".
    """
    await ws.accept()
    try:
        first = json.loads(await asyncio.wait_for(ws.receive_text(), 10))
    except (asyncio.TimeoutError, ValueError, WebSocketDisconnect):
        await ws.close(code=4401)
        return
    with db.session() as s:
        p = _lookup(s, None, first.get("token")) if first.get("type") == "auth" else None
        pending = _pending_for(s, p.id) if p and p.kind == "device" else []
    if p is None or p.kind != "device":
        await ws.send_json({"type": "error", "detail": "missing or invalid device token"})
        await ws.close(code=4401)
        return
    common.DEVICES_ONLINE.inc()
    try:
        async with ws.app.state.bus.subscribe(p.id) as q:
            await ws.send_json({"type": "ready", "device_id": p.id})
            for m in pending:
                await ws.send_json(m)

            async def reader() -> None:           # we expect nothing but pings from the client; detect disconnects
                while True:
                    await ws.receive_text()

            read_task = asyncio.create_task(reader())
            try:
                while True:
                    get_task = asyncio.create_task(q.get())
                    done, _ = await asyncio.wait({get_task, read_task}, timeout=25, return_when=asyncio.FIRST_COMPLETED)
                    if read_task in done:
                        get_task.cancel()
                        read_task.exception()          # the client went away: nothing to report
                        return
                    if get_task in done:
                        await ws.send_json(get_task.result())
                    else:
                        get_task.cancel()
                        await ws.send_json({"type": "ping"})
            finally:
                read_task.cancel()
    except (WebSocketDisconnect, RuntimeError):
        return
    finally:
        common.DEVICES_ONLINE.dec()
