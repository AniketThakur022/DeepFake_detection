"""Database models and session handling (SQLAlchemy 2, PostgreSQL in production, SQLite for tests).

What is stored, and what is not:
  * API keys and device tokens: only SHA-256 hashes.
  * Protected contacts: a name and an ENCRYPTED voiceprint vector. No audio.
  * Handshake messages: the signed JSON payloads (ids, nonce, time, yes/no answer). No audio.
  * Events: scores, tiers, keyword categories, verdicts. No audio and no transcripts.
"""
from __future__ import annotations

import datetime as dt
import uuid
from collections.abc import Iterator

from sqlalchemy import JSON, DateTime, ForeignKey, Index, LargeBinary, String, Text, UniqueConstraint, create_engine, delete
from sqlalchemy.orm import DeclarativeBase, Mapped, Session, mapped_column, sessionmaker
from sqlalchemy.pool import StaticPool

from .settings import get_settings


def now() -> dt.datetime:
    return dt.datetime.now(dt.timezone.utc)


def new_id() -> str:
    return uuid.uuid4().hex


class Base(DeclarativeBase):
    pass


class Tenant(Base):
    __tablename__ = "tenants"
    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=new_id)
    name: Mapped[str] = mapped_column(String(120))
    created_at: Mapped[dt.datetime] = mapped_column(DateTime(timezone=True), default=now)


class ApiKey(Base):
    __tablename__ = "api_keys"
    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=new_id)
    tenant_id: Mapped[str] = mapped_column(ForeignKey("tenants.id", ondelete="CASCADE"), index=True)
    prefix: Mapped[str] = mapped_column(String(16))
    key_hash: Mapped[str] = mapped_column(String(64), unique=True)
    label: Mapped[str] = mapped_column(String(120), default="")
    role: Mapped[str] = mapped_column(String(16), default="service")        # admin | service
    created_at: Mapped[dt.datetime] = mapped_column(DateTime(timezone=True), default=now)
    revoked_at: Mapped[dt.datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class Device(Base):
    """One installed app (a phone or a browser). Identity = its Ed25519 public key."""
    __tablename__ = "devices"
    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=new_id)
    owner_name: Mapped[str] = mapped_column(String(80))
    public_key: Mapped[str] = mapped_column(String(64))                     # base64 of the 32 raw bytes
    token_hash: Mapped[str] = mapped_column(String(64), unique=True)
    created_at: Mapped[dt.datetime] = mapped_column(DateTime(timezone=True), default=now)
    last_seen_at: Mapped[dt.datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class PairInvite(Base):
    __tablename__ = "pair_invites"
    code: Mapped[str] = mapped_column(String(12), primary_key=True)
    device_id: Mapped[str] = mapped_column(ForeignKey("devices.id", ondelete="CASCADE"))
    expires_at: Mapped[dt.datetime] = mapped_column(DateTime(timezone=True))
    used_at: Mapped[dt.datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class Pairing(Base):
    """Two devices that exchanged public keys. Stored once, with device_a < device_b."""
    __tablename__ = "pairings"
    __table_args__ = (UniqueConstraint("device_a", "device_b"),)
    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=new_id)
    device_a: Mapped[str] = mapped_column(ForeignKey("devices.id", ondelete="CASCADE"), index=True)
    device_b: Mapped[str] = mapped_column(ForeignKey("devices.id", ondelete="CASCADE"), index=True)
    created_at: Mapped[dt.datetime] = mapped_column(DateTime(timezone=True), default=now)


class Contact(Base):
    """A protected contact of a device (family) or of a tenant (enrolled customer)."""
    __tablename__ = "contacts"
    __table_args__ = (UniqueConstraint("owner_type", "owner_id", "name"),)
    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=new_id)
    owner_type: Mapped[str] = mapped_column(String(8))                      # device | tenant
    owner_id: Mapped[str] = mapped_column(String(32), index=True)
    name: Mapped[str] = mapped_column(String(80))
    peer_device_id: Mapped[str | None] = mapped_column(String(32), nullable=True)   # paired phone, if any
    voiceprint: Mapped[bytes | None] = mapped_column(LargeBinary, nullable=True)    # encrypted vector
    consent_at: Mapped[dt.datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[dt.datetime] = mapped_column(DateTime(timezone=True), default=now)


class HandshakeMessage(Base):
    __tablename__ = "handshake_messages"
    nonce: Mapped[str] = mapped_column(String(64), primary_key=True)
    from_device: Mapped[str] = mapped_column(String(32), index=True)
    to_device: Mapped[str] = mapped_column(String(32), index=True)
    origin: Mapped[str] = mapped_column(String(24))
    query_payload: Mapped[str] = mapped_column(Text)
    query_sig: Mapped[str] = mapped_column(String(128))
    reply_payload: Mapped[str | None] = mapped_column(Text, nullable=True)
    reply_sig: Mapped[str | None] = mapped_column(String(128), nullable=True)
    verdict: Mapped[str | None] = mapped_column(String(24), nullable=True)
    created_at: Mapped[dt.datetime] = mapped_column(DateTime(timezone=True), default=now)
    answered_at: Mapped[dt.datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class Event(Base):
    """Feature-only log entry."""
    __tablename__ = "events"
    __table_args__ = (Index("ix_events_owner_time", "owner_type", "owner_id", "time"),)
    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    owner_type: Mapped[str] = mapped_column(String(8))
    owner_id: Mapped[str] = mapped_column(String(32))
    time: Mapped[dt.datetime] = mapped_column(DateTime(timezone=True), default=now)
    kind: Mapped[str] = mapped_column(String(32))
    data: Mapped[dict] = mapped_column(JSON, default=dict)


class DemoPhone(Base):
    """Console demonstration only: what a contact's SIMULATED phone and its owner would answer.
    Kept in the database so that every API process gives the same answer."""
    __tablename__ = "demo_phones"
    contact_id: Mapped[str] = mapped_column(String(32), primary_key=True)
    state: Mapped[str] = mapped_column(String(24), default="idle")
    human: Mapped[str] = mapped_column(String(12), default="none")


class PolicyRow(Base):
    __tablename__ = "policies"
    owner_type: Mapped[str] = mapped_column(String(8), primary_key=True)
    owner_id: Mapped[str] = mapped_column(String(32), primary_key=True)
    data: Mapped[dict] = mapped_column(JSON, default=dict)


_engine = None
_Session: sessionmaker | None = None


def init_engine(url: str | None = None):
    """Create the engine and tables. Called once at start-up (and by tests with a fresh URL)."""
    global _engine, _Session
    url = url or get_settings().database_url
    if url.startswith("sqlite"):
        kw = {"connect_args": {"check_same_thread": False}}
        if ":memory:" in url or url.endswith("://"):
            kw["poolclass"] = StaticPool
        _engine = create_engine(url, **kw)
    else:
        _engine = create_engine(url, pool_pre_ping=True, pool_size=5, max_overflow=10)
    _Session = sessionmaker(_engine, expire_on_commit=False)
    Base.metadata.create_all(_engine)
    return _engine


def session() -> Session:
    if _Session is None:
        init_engine()
    return _Session()


def get_db() -> Iterator[Session]:
    """FastAPI dependency: one session per request."""
    s = session()
    try:
        yield s
    finally:
        s.close()


def purge_old(s: Session, event_days: int, handshake_ttl_s: int) -> dict:
    """Storage limitation: drop events past retention, expired invites and old handshake messages."""
    t = now()
    n_ev = s.execute(delete(Event).where(Event.time < t - dt.timedelta(days=event_days))).rowcount
    n_inv = s.execute(delete(PairInvite).where(PairInvite.expires_at < t)).rowcount
    n_hs = s.execute(delete(HandshakeMessage).where(HandshakeMessage.created_at < t - dt.timedelta(seconds=max(handshake_ttl_s, 60) * 30))).rowcount
    s.commit()
    return {"events": n_ev, "invites": n_inv, "handshakes": n_hs}
