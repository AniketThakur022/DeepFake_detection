"""Authentication, API keys, isolation between owners, limits and operations endpoints."""
import pytest

from conftest import ADMIN_KEY, speechlike, wav_bytes


def upload(x):
    return {"file": ("a.wav", wav_bytes(x), "audio/wav")}


def register(client, name="Aniket"):
    from vaanikavach.handshake import Device

    d = Device("?", name)
    r = client.post("/v1/devices/register", json={"owner_name": name, "public_key": d.public_key_b64()})
    assert r.status_code == 200, r.text
    d.device_id = r.json()["device_id"]
    return d, {"Authorization": f"Bearer {r.json()['token']}"}


def test_credentials_are_required_everywhere(client):
    for method, path in (("get", "/v1/contacts"), ("get", "/v1/events"), ("get", "/v1/policy"), ("get", "/v1/model"),
                         ("get", "/v1/devices/me"), ("get", "/v1/admin/keys"), ("get", "/metrics"), ("get", "/v1/pairings")):
        assert getattr(client, method)(path).status_code == 401, path
    assert client.post("/v1/analyze", files=upload(speechlike())).status_code == 401
    assert client.get("/v1/contacts", headers={"X-API-Key": "vk_admin_wrong"}).status_code == 401
    assert client.get("/v1/contacts", headers={"Authorization": "Bearer nope"}).status_code == 401


def test_public_endpoints_and_security_headers(client):
    r = client.get("/v1/health")
    assert r.json()["status"] == "ok"
    assert r.headers["x-content-type-options"] == "nosniff" and "frame-ancestors 'none'" in r.headers["content-security-policy"]
    assert r.headers["cache-control"] == "no-store"
    info = client.get("/v1/info").json()
    assert "amr_nb" in info["channels"] and info["registration_needs_code"] is False
    ready = client.get("/v1/ready").json()
    assert ready["ready"] and ready["database"] and ready["bus"]
    assert len(client.get("/v1/samples").json()) >= 8


def test_roles(client, admin):
    dev, tok = register(client)
    assert client.get("/v1/whoami", headers=admin).json()["role"] == "admin"
    assert client.get("/v1/whoami", headers=tok).json() == {"kind": "device", "id": dev.device_id, "name": "Aniket", "role": "device"}
    assert client.get("/v1/admin/keys", headers=tok).status_code == 403           # a device is not an admin
    assert client.get("/metrics", headers=tok).status_code == 403
    assert client.get("/v1/devices/me", headers=admin).status_code == 403         # an API key is not a device
    assert "vk_analyses_total" in client.get("/metrics", headers=admin).text


def test_api_key_lifecycle(client, admin):
    r = client.post("/v1/admin/keys", headers=admin, json={"label": "contact centre", "role": "service"}).json()
    svc = {"X-API-Key": r["api_key"]}
    assert r["api_key"].startswith("vk_service_")
    assert client.get("/v1/contacts", headers=svc).status_code == 200
    assert client.get("/v1/admin/keys", headers=svc).status_code == 403           # service keys cannot manage keys
    listed = client.get("/v1/admin/keys", headers=admin).json()
    assert len(listed) == 2 and all(r["api_key"] not in str(k) for k in listed)   # full key is never listed again
    assert client.delete(f"/v1/admin/keys/{r['id']}", headers=admin).status_code == 200
    assert client.get("/v1/contacts", headers=svc).status_code == 401             # revoked
    boot = next(k for k in listed if k["role"] == "admin")
    assert client.delete(f"/v1/admin/keys/{boot['id']}", headers=admin).status_code == 409   # last admin key is protected
    assert client.post("/v1/admin/keys", headers=admin, json={"role": "root"}).status_code == 422


def test_owners_cannot_see_each_others_data(client, admin):
    a, tok_a = register(client, "Asha")
    b, tok_b = register(client, "Bala")
    voice = speechlike(140)
    assert client.post("/v1/contacts", headers=tok_a, files=upload(voice), data={"name": "Maa", "consent": "true"}).status_code == 200
    client.post("/v1/analyze", headers=tok_a, files=upload(voice), data={"use_asr": "false"})
    assert [c["name"] for c in client.get("/v1/contacts", headers=tok_a).json()] == ["Maa"]
    assert client.get("/v1/contacts", headers=tok_b).json() == [] and client.get("/v1/contacts", headers=admin).json() == []
    assert client.get("/v1/events", headers=tok_b).json() == [] and client.get("/v1/events", headers=admin).json() == []
    cid = client.get("/v1/contacts", headers=tok_a).json()[0]["id"]
    assert client.delete(f"/v1/contacts/{cid}", headers=tok_b).status_code == 404
    # Bala's own analysis does not match Asha's contact
    r = client.post("/v1/analyze", headers=tok_b, files=upload(voice), data={"use_asr": "false"}).json()
    assert r["speaker_matches"] == []


def test_upload_limits(make_client):
    c = make_client(VK_MAX_UPLOAD_MB="0.05", VK_MAX_AUDIO_SECONDS="3")
    h = {"X-API-Key": ADMIN_KEY}
    assert c.post("/v1/analyze", headers=h, files=upload(speechlike(seconds=2.0)), data={"use_asr": "false"}).status_code == 413  # 64 kB > 50 kB
    c2 = make_client(VK_MAX_UPLOAD_MB="5", VK_MAX_AUDIO_SECONDS="3")
    assert c2.post("/v1/analyze", headers=h, files=upload(speechlike(seconds=2.0)), data={"use_asr": "false"}).status_code == 200
    assert c2.post("/v1/analyze", headers=h, files=upload(speechlike(seconds=4.0)), data={"use_asr": "false"}).status_code == 413
    assert c2.post("/v1/analyze", headers=h, files={"file": ("a.txt", b"not audio", "text/plain")}).status_code == 415
    assert c2.post("/v1/analyze", headers=h, files=upload(speechlike(seconds=0.2))).status_code == 422
    assert c2.post("/v1/analyze", headers=h, data={"use_asr": "false"}).status_code == 422
    assert c2.post("/v1/analyze", headers=h, files=upload(speechlike()), data={"channel": "nope"}).status_code == 422


def test_rate_limit(make_client):
    c = make_client(VK_RATE_PER_MINUTE="3")
    h = {"X-API-Key": ADMIN_KEY}
    codes = [c.post("/v1/analyze", headers=h, files=upload(speechlike()), data={"use_asr": "false"}).status_code for _ in range(5)]
    assert codes == [200, 200, 200, 429, 429]


def test_registration_code_and_rate(make_client):
    from vaanikavach.handshake import Device

    c = make_client(VK_REGISTRATION_CODE="family-2026", VK_REGISTER_PER_HOUR="3")
    body = {"owner_name": "X", "public_key": Device("?", "X").public_key_b64()}
    assert c.get("/v1/info").json()["registration_needs_code"] is True
    assert c.post("/v1/devices/register", json=body).status_code == 403
    assert c.post("/v1/devices/register", json={**body, "registration_code": "family-2026"}).status_code == 200
    assert c.post("/v1/devices/register", json={**body, "public_key": "AAAA", "registration_code": "family-2026"}).status_code == 422
    assert c.post("/v1/devices/register", json=body).status_code == 429          # 4th attempt from this address in the hour


def test_policy_is_per_owner_and_validated(client, admin):
    _, tok = register(client)
    assert client.get("/v1/policy", headers=tok).json()["mode"] == "consumer"
    assert client.get("/v1/policy", headers=admin).json()["mode"] == "enterprise"
    assert client.put("/v1/policy", headers=admin, json={"medium": 10, "high": 20}).json()["high"] == 20
    assert client.get("/v1/policy", headers=tok).json()["high"] == 70                        # untouched
    for bad in ({"medium": 80, "high": 50}, {"high": 150}, {"mode": "nonsense"}, {"otp": -5}, {"surprise": 1}, {"medium": "x"}):
        assert client.put("/v1/policy", headers=admin, json=bad).status_code == 422, bad
    r = client.post("/v1/analyze", headers=admin, files=upload(speechlike(bright=0.05)), data={"use_asr": "false"}).json()
    assert r["thresholds"] == {"medium": 10.0, "high": 20.0}
    assert "supervisor" in r["decision"]["action"] or r["decision"]["tier"] != "high"


def test_production_refuses_weak_configuration(monkeypatch):
    from vaanikavach.settings import Settings

    monkeypatch.setenv("VK_ENV", "production")
    monkeypatch.setenv("VK_ADMIN_API_KEY", "change-me")
    monkeypatch.setenv("VK_DATA_KEY", "")
    monkeypatch.setenv("VK_DATABASE_URL", "sqlite://")
    monkeypatch.setenv("VK_CORS_ORIGINS", "*")
    assert len(Settings().validate()) == 4
    monkeypatch.setenv("VK_ADMIN_API_KEY", "x" * 40)
    monkeypatch.setenv("VK_DATA_KEY", "k")
    monkeypatch.setenv("VK_DATABASE_URL", "postgresql+psycopg://u:p@db/vk")
    monkeypatch.setenv("VK_CORS_ORIGINS", "https://app.example.org")
    assert Settings().validate() == []


def test_web_app_is_served(make_client, tmp_path):
    dist = tmp_path / "dist"
    (dist / "assets").mkdir(parents=True)
    (dist / "index.html").write_text("<!doctype html><title>app</title>")
    (dist / "assets" / "app-abc.js").write_text("console.log(1)")
    (dist / "sw.js").write_text("// sw")
    (dist / "manifest.webmanifest").write_text("{}")
    (tmp_path / "secret.txt").write_text("no")
    c = make_client(VK_WEB_DIR=str(dist))
    assert "<title>app</title>" in c.get("/").text and c.get("/").headers["cache-control"] == "no-cache"
    assert c.get("/some/client/route").text == c.get("/").text                      # client-side routes fall back to the app
    assert c.head("/").status_code == 200
    r = c.get("/assets/app-abc.js")
    assert r.headers["content-type"].startswith("text/javascript") and "immutable" in r.headers["cache-control"]
    assert c.get("/sw.js").headers["cache-control"] == "no-cache"
    assert c.get("/manifest.webmanifest").headers["content-type"].startswith("application/manifest+json")
    assert "no" not in c.get("/../secret.txt").text and "no" != c.get("/%2e%2e/secret.txt").text   # no path traversal
    assert c.get("/v1/nope").status_code == 404 and c.get("/v1/health").json()["status"] == "ok"
    assert "script-src 'self'" in c.get("/").headers["content-security-policy"]
