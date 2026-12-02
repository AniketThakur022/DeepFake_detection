"""Authentication, token hashing and encryption of voiceprints."""
from __future__ import annotations

import base64
import hashlib
import hmac
import logging
import secrets
from dataclasses import dataclass

import numpy as np
from cryptography.fernet import Fernet, InvalidToken
from fastapi import Depends, HTTPException, Request
from sqlalchemy import select
from sqlalchemy.orm import Session

from . import db
from .settings import get_settings

log = logging.getLogger("vaanikavach")


def hash_token(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


def new_api_key(role: str = "service") -> tuple[str, str, str]:
    """(plain key shown once, display prefix, hash stored)."""
    plain = f"vk_{role}_{secrets.token_urlsafe(32)}"
    return plain, plain[:14], hash_token(plain)


def new_device_token() -> tuple[str, str]:
    plain = f"vkd_{secrets.token_urlsafe(32)}"
    return plain, hash_token(plain)


# ---------------------------------------------------------------------------- voiceprint encryption
_DEV_KEY = base64.urlsafe_b64encode(hashlib.sha256(b"vaanikavach development key - not for production").digest())


def _fernet() -> Fernet:
    key = get_settings().data_key
    if not key:
        if get_settings().production:
            raise RuntimeError("VK_DATA_KEY is not set")
        log.warning("VK_DATA_KEY is not set: using the built-in development key (never do this in production)")
        return Fernet(_DEV_KEY)
    return Fernet(key.encode())


def encrypt_vec(v: np.ndarray) -> bytes:
    return _fernet().encrypt(np.asarray(v, dtype=np.float32).tobytes())


def decrypt_vec(blob: bytes) -> np.ndarray | None:
    try:
        return np.frombuffer(_fernet().decrypt(blob), dtype=np.float32).copy()
    except InvalidToken:
        log.error("a stored voiceprint could not be decrypted (wrong VK_DATA_KEY?)")
        return None


# ---------------------------------------------------------------------------- principals
@dataclass
class Principal:
    kind: str            # "tenant" | "device"
    id: str
    name: str
    role: str = "service"   # tenants: admin | service; devices: "device"

    @property
    def owner(self) -> tuple[str, str]:
        return self.kind, self.id


def _lookup(s: Session, api_key: str | None, bearer: str | None) -> Principal | None:
    if api_key:
        row = s.execute(select(db.ApiKey).where(db.ApiKey.key_hash == hash_token(api_key),
                                                db.ApiKey.revoked_at.is_(None))).scalar_one_or_none()
        if row is not None and hmac.compare_digest(row.key_hash, hash_token(api_key)):
            tenant = s.get(db.Tenant, row.tenant_id)
            return Principal("tenant", row.tenant_id, tenant.name if tenant else "", row.role)
    if bearer:
        dev = s.execute(select(db.Device).where(db.Device.token_hash == hash_token(bearer))).scalar_one_or_none()
        if dev is not None:
            dev.last_seen_at = db.now()
            s.commit()
            return Principal("device", dev.id, dev.owner_name, "device")
    return None


def _bearer(header: str | None) -> str | None:
    if header and header.lower().startswith("bearer "):
        return header[7:].strip()
    return None


def principal(request: Request, s: Session = Depends(db.get_db)) -> Principal:
    p = _lookup(s, request.headers.get("x-api-key"), _bearer(request.headers.get("authorization")))
    if p is None:
        raise HTTPException(401, "missing or invalid credentials (send X-API-Key, or Authorization: Bearer <device token>)")
    request.state.principal = p
    return p


def device_only(p: Principal = Depends(principal)) -> Principal:
    if p.kind != "device":
        raise HTTPException(403, "this endpoint is for registered devices")
    return p


def tenant_only(p: Principal = Depends(principal)) -> Principal:
    if p.kind != "tenant":
        raise HTTPException(403, "this endpoint needs an API key")
    return p


def admin_only(p: Principal = Depends(tenant_only)) -> Principal:
    if p.role != "admin":
        raise HTTPException(403, "this endpoint needs an admin API key")
    return p


def bootstrap_admin(s: Session) -> None:
    """Make sure the tenant and admin key named by VK_ADMIN_API_KEY exist."""
    key = get_settings().admin_api_key
    if not key:
        return
    if s.execute(select(db.ApiKey).where(db.ApiKey.key_hash == hash_token(key))).scalar_one_or_none():
        return
    tenant = db.Tenant(name="default")
    s.add(tenant)
    s.flush()
    s.add(db.ApiKey(tenant_id=tenant.id, prefix=key[:14], key_hash=hash_token(key), label="bootstrap admin", role="admin"))
    s.commit()
    log.info("bootstrap admin key registered for tenant %s", tenant.id)
