"""Operator commands.

    python -m vaanikavach.admin gen-data-key            # value for VK_DATA_KEY (encrypts voiceprints)
    python -m vaanikavach.admin gen-admin-key           # value for VK_ADMIN_API_KEY
    python -m vaanikavach.admin init-db                 # create tables, register the bootstrap admin key
    python -m vaanikavach.admin create-key --label "contact centre" [--role service|admin]
    python -m vaanikavach.admin list-keys
    python -m vaanikavach.admin revoke-key <key id>
    python -m vaanikavach.admin purge                   # apply the retention limits now
    python -m vaanikavach.admin check                   # validate the configuration for this environment
"""
from __future__ import annotations

import argparse
import secrets
import sys

from cryptography.fernet import Fernet
from sqlalchemy import select

from . import db, security
from .settings import get_settings


def _default_tenant(s) -> db.Tenant:
    t = s.execute(select(db.Tenant).order_by(db.Tenant.created_at)).scalars().first()
    if t is None:
        t = db.Tenant(name="default")
        s.add(t)
        s.flush()
    return t


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="python -m vaanikavach.admin", description="VaaniKavach operator commands")
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("gen-data-key")
    sub.add_parser("gen-admin-key")
    sub.add_parser("init-db")
    ck = sub.add_parser("create-key")
    ck.add_argument("--label", default="")
    ck.add_argument("--role", default="service", choices=["service", "admin"])
    sub.add_parser("list-keys")
    rk = sub.add_parser("revoke-key")
    rk.add_argument("key_id")
    sub.add_parser("purge")
    sub.add_parser("check")
    a = ap.parse_args(argv)

    if a.cmd == "gen-data-key":
        print(Fernet.generate_key().decode())
        return 0
    if a.cmd == "gen-admin-key":
        print("vk_admin_" + secrets.token_urlsafe(32))
        return 0
    cfg = get_settings()
    if a.cmd == "check":
        problems = cfg.validate()
        for p in problems:
            print("PROBLEM:", p)
        print(f"environment: {cfg.env}; database: {cfg.database_url.split('@')[-1]}; redis: {'yes' if cfg.redis_url else 'no'}; "
              f"{'not ready' if problems else 'configuration ok'}")
        return 1 if problems else 0

    db.init_engine()
    with db.session() as s:
        security.bootstrap_admin(s)
        if a.cmd == "init-db":
            print("database ready")
        elif a.cmd == "create-key":
            tenant = _default_tenant(s)
            plain, prefix, key_hash = security.new_api_key(a.role)
            s.add(db.ApiKey(tenant_id=tenant.id, prefix=prefix, key_hash=key_hash, label=a.label, role=a.role))
            s.commit()
            print(plain)
            print("(shown once: only its hash is stored)", file=sys.stderr)
        elif a.cmd == "list-keys":
            for k in s.execute(select(db.ApiKey).order_by(db.ApiKey.created_at)).scalars():
                print(f"{k.id}  {k.prefix}…  {k.role:8s} {'revoked' if k.revoked_at else 'active ':7s}  {k.label}")
        elif a.cmd == "revoke-key":
            k = s.get(db.ApiKey, a.key_id)
            if k is None:
                print("unknown key id", file=sys.stderr)
                return 1
            k.revoked_at = db.now()
            s.commit()
            print("revoked", k.id)
        elif a.cmd == "purge":
            print(db.purge_old(s, cfg.event_retention_days, cfg.handshake_ttl_s))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
