"""Simulated phones for the console demo (VK_ENABLE_DEMO).

Real handshakes run between real devices (see devices.py). This module only lets someone at a
desk see how the protocol behaves, including attacks on the relay, without a second phone. The
simulated phones live in memory, per tenant, and are never mixed with real devices.
"""
from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy.orm import Session

from .. import db
from ..handshake import Device, DeviceState, Human, Origin, run_handshake
from ..security import Principal, tenant_only
from ..settings import get_settings
from . import common

router = APIRouter(prefix="/v1/demo", tags=["demo (simulated phones)"])
# Signing keys of the simulated phones live in this process (each process pairs its own verifier with its own
# simulated phones, so signatures always check out). What the phone and its owner ANSWER is stored in the
# database, so all API processes behave the same.
_ME: dict[str, Device] = {}
_PHONES: dict[tuple[str, str], Device] = {}


def _phone(s: Session, tenant_id: str, contact_id: str, name: str) -> Device:
    me = _ME.setdefault(tenant_id, Device("console", "You"))
    key = (tenant_id, contact_id)
    if key not in _PHONES:
        _PHONES[key] = Device(f"sim-{contact_id[:8]}", name)
        me.pair(_PHONES[key])
    row = s.get(db.DemoPhone, contact_id)
    _PHONES[key].state = DeviceState(row.state) if row else DeviceState.IDLE
    _PHONES[key].human = Human(row.human) if row else Human.NONE
    return _PHONES[key]


def device_json(s: Session, contact_id: str) -> dict:
    row = s.get(db.DemoPhone, contact_id)
    return {"state": row.state if row else "idle", "human": row.human if row else "none"}


def forget(s: Session, tenant_id: str, contact_id: str) -> None:
    _PHONES.pop((tenant_id, contact_id), None)
    row = s.get(db.DemoPhone, contact_id)
    if row is not None:
        s.delete(row)
        s.commit()


def run(s: Session, tenant_id: str, contact_id: str, name: str, origin: Origin, tamper: str | None = None) -> dict:
    phone = _phone(s, tenant_id, contact_id, name)
    return run_handshake(_ME[tenant_id], phone, origin, tamper).to_json()


def _contact(s: Session, p: Principal, contact_id: str) -> db.Contact:
    if not get_settings().enable_demo:
        raise HTTPException(404, "the demo is disabled on this server")
    row = s.get(db.Contact, contact_id)
    if row is None or (row.owner_type, row.owner_id) != p.owner:
        raise HTTPException(404, "unknown contact")
    return row


class DeviceUpdate(BaseModel):
    state: DeviceState | None = None
    human: Human | None = None


@router.post("/devices/{contact_id}")
def set_device(contact_id: str, upd: DeviceUpdate, p: Principal = Depends(tenant_only), s: Session = Depends(db.get_db)) -> dict:
    """What the contact's simulated phone, and its owner, would answer."""
    contact = _contact(s, p, contact_id)
    row = s.get(db.DemoPhone, contact.id) or db.DemoPhone(contact_id=contact.id, state="idle", human="none")
    if upd.state is not None:
        row.state = upd.state.value
    if upd.human is not None:
        row.human = upd.human.value
    s.add(row)
    s.commit()
    return {"contact": contact.name, "state": row.state, "human": row.human}


class DemoQuery(BaseModel):
    contact_id: str
    origin: Origin = Origin.UNKNOWN_NUMBER
    tamper: str | None = None      # "forge" | "flip" | "replay": an attacker on the relay


@router.post("/handshake")
def demo_handshake(req: DemoQuery, p: Principal = Depends(tenant_only), s: Session = Depends(db.get_db)) -> dict:
    """Run one handshake against a simulated phone (the console's "verify caller" button)."""
    if req.tamper not in (None, "forge", "flip", "replay"):
        raise HTTPException(422, "tamper must be forge, flip or replay")
    row = _contact(s, p, req.contact_id)
    r = run(s, p.id, row.id, row.name, req.origin, req.tamper)
    r["simulated"] = True
    common.HANDSHAKES.labels(r["verdict"]).inc()
    common.log_event(s, p, "handshake_demo", contact=row.name, origin=req.origin.value, handshake=r["verdict"], tamper=req.tamper)
    return r
