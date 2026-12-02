"""Operations endpoints: health, readiness, metrics, API keys."""
from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Request, Response
from prometheus_client import CONTENT_TYPE_LATEST, generate_latest
from pydantic import BaseModel, Field
from sqlalchemy import select, text
from sqlalchemy.orm import Session

from .. import __version__, db
from ..config import HOP_S, MODEL_DIR, SAMPLE_RATE, WINDOW_S
from ..security import Principal, admin_only, new_api_key, principal
from ..settings import get_settings
from ..telephony import CONDITIONS
from . import common
from .engine import get_engine

router = APIRouter(tags=["operations"])


@router.get("/v1/health")
def health() -> dict:
    """Liveness: the process is up. No dependencies are touched."""
    return {"status": "ok", "version": __version__}


@router.get("/v1/ready")
async def ready(request: Request, response: Response) -> dict:
    """Readiness: database reachable, message bus reachable, detector files present."""
    checks = {"model_files": (MODEL_DIR / "detector.joblib").exists(), "models_loaded": get_engine().loaded}
    try:
        with db.session() as s:
            s.execute(text("select 1"))
        checks["database"] = True
    except Exception:
        checks["database"] = False
    bus = request.app.state.bus
    checks["bus"] = (await bus.ping()) if hasattr(bus, "ping") else True
    ok = checks["database"] and checks["bus"] and checks["model_files"]
    if not ok:
        response.status_code = 503
    return {"ready": ok, **checks}


@router.get("/v1/info")
def info() -> dict:
    """Public, non-sensitive facts a client needs before signing in."""
    cfg = get_settings()
    return {"version": __version__, "window_s": WINDOW_S, "hop_s": HOP_S, "sample_rate": SAMPLE_RATE,
            "channels": ["as_is", *CONDITIONS[1:]], "keyword_spotting": cfg.enable_asr, "demo": cfg.enable_demo,
            "registration_needs_code": bool(cfg.registration_code), "max_upload_mb": cfg.max_upload_mb,
            "max_audio_seconds": cfg.max_audio_seconds}


@router.get("/v1/whoami")
def whoami(p: Principal = Depends(principal)) -> dict:
    return {"kind": p.kind, "id": p.id, "name": p.name, "role": p.role}


@router.get("/metrics")
def metrics(_: Principal = Depends(admin_only)) -> Response:
    """Prometheus metrics (admin API key required)."""
    return Response(generate_latest(common.REGISTRY), media_type=CONTENT_TYPE_LATEST)


class NewKey(BaseModel):
    label: str = Field(default="", max_length=120)
    role: str = Field(default="service", pattern="^(admin|service)$")


@router.get("/v1/admin/keys")
def list_keys(p: Principal = Depends(admin_only), s: Session = Depends(db.get_db)) -> list[dict]:
    rows = s.execute(select(db.ApiKey).where(db.ApiKey.tenant_id == p.id).order_by(db.ApiKey.created_at)).scalars().all()
    return [{"id": k.id, "prefix": k.prefix + "…", "label": k.label, "role": k.role, "created_at": k.created_at.isoformat(),
             "revoked": k.revoked_at is not None} for k in rows]


@router.post("/v1/admin/keys")
def create_key(req: NewKey, p: Principal = Depends(admin_only), s: Session = Depends(db.get_db)) -> dict:
    """Create an API key for this tenant. The key is returned once and stored only as a hash."""
    plain, prefix, key_hash = new_api_key(req.role)
    row = db.ApiKey(tenant_id=p.id, prefix=prefix, key_hash=key_hash, label=req.label, role=req.role)
    s.add(row)
    s.commit()
    return {"id": row.id, "api_key": plain, "label": row.label, "role": row.role}


@router.delete("/v1/admin/keys/{key_id}")
def revoke_key(key_id: str, p: Principal = Depends(admin_only), s: Session = Depends(db.get_db)) -> dict:
    row = s.get(db.ApiKey, key_id)
    if row is None or row.tenant_id != p.id:
        raise HTTPException(404, "unknown key")
    active_admins = [k for k in s.execute(select(db.ApiKey).where(db.ApiKey.tenant_id == p.id, db.ApiKey.role == "admin",
                                                                 db.ApiKey.revoked_at.is_(None))).scalars() if k.id != key_id]
    if row.role == "admin" and not active_admins:
        raise HTTPException(409, "this is the last active admin key: create another one first")
    row.revoked_at = db.now()
    s.commit()
    return {"revoked": key_id}
