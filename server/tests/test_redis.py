"""Redis-backed message bus and rate limiter (skipped when no redis-server binary is installed).

Two separate app instances share one Redis, the way two API workers or containers would:
a question posted to worker A reaches a phone connected to worker B.
"""
import os
import shutil
import socket
import subprocess
import time

import pytest

from test_server_auth import register
from test_server_devices import pair

pytestmark = pytest.mark.skipif(shutil.which("redis-server") is None, reason="redis-server is not installed")


@pytest.fixture(scope="module")
def redis_url(tmp_path_factory):
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        port = s.getsockname()[1]
    proc = subprocess.Popen(["redis-server", "--port", str(port), "--save", "", "--appendonly", "no", "--bind", "127.0.0.1",
                             "--dir", str(tmp_path_factory.mktemp("redis"))], stdout=subprocess.DEVNULL)
    import redis

    r = redis.Redis(port=port)
    for _ in range(100):
        try:
            if r.ping():
                break
        except redis.ConnectionError:
            time.sleep(0.05)
    else:
        proc.kill()
        pytest.fail("redis-server did not start")
    yield f"redis://127.0.0.1:{port}/0"
    proc.terminate()
    proc.wait(5)


def test_rate_limiter_counts_in_redis(redis_url):
    import redis

    from vaanikavach.ratelimit import RateLimiter

    a, b = RateLimiter(redis_url), RateLimiter(redis_url)          # two workers
    hits = [a.hit("k1", 3, 60), b.hit("k1", 3, 60), a.hit("k1", 3, 60), b.hit("k1", 3, 60)]
    assert hits == [True, True, True, False]
    assert any(k.startswith(b"vk:rl:k1:") for k in redis.Redis.from_url(redis_url).keys("vk:rl:*"))
    # Redis unreachable: the limiter keeps working with local counts instead of failing requests
    down = RateLimiter("redis://127.0.0.1:1/0")
    assert [down.hit("k2", 1, 60), down.hit("k2", 1, 60)] == [True, False]


def test_handshake_crosses_workers(redis_url, make_client, tmp_path):
    from vaanikavach.handshake import Human, Origin, SignedMessage, Verdict

    shared_db = f"sqlite:///{tmp_path / 'shared.db'}"
    worker_a = make_client(VK_REDIS_URL=redis_url, VK_DATABASE_URL=shared_db)
    worker_b = make_client(VK_REDIS_URL=redis_url, VK_DATABASE_URL=shared_db)
    assert worker_a.app is not worker_b.app and worker_a.app.state.bus is not worker_b.app.state.bus
    assert worker_a.get("/v1/ready").json()["bus"] is True

    asha, tok_a = register(worker_a, "Asha")
    maa, tok_m = register(worker_b, "Maa")
    pair(worker_a, asha, tok_a, maa, tok_m)

    with worker_b.websocket_connect("/v1/devices/ws") as ws_m, worker_a.websocket_connect("/v1/devices/ws") as ws_a:
        ws_m.send_json({"type": "auth", "token": tok_m["Authorization"].split()[1]})
        ws_a.send_json({"type": "auth", "token": tok_a["Authorization"].split()[1]})
        assert ws_m.receive_json()["type"] == "ready" and ws_a.receive_json()["type"] == "ready"
        time.sleep(0.2)                                                 # let both Redis subscriptions settle

        q = asha.make_query(maa.device_id, Origin.UNKNOWN_NUMBER)
        assert worker_a.post("/v1/handshake/query", headers=tok_a, json=q.to_json()).status_code == 200
        pushed = ws_m.receive_json()                                    # arrived on the other worker
        assert pushed["type"] == "handshake.query" and pushed["payload"] == q.payload

        maa.human = Human.NOT_ME
        ans = maa.answer(SignedMessage(pushed["payload"], pushed["signature"]))
        assert worker_b.post("/v1/handshake/answer", headers=tok_m, json=ans.to_json()).status_code == 200
        back = ws_a.receive_json()
        assert asha.judge(q, SignedMessage(back["payload"], back["signature"]))[0] is Verdict.DENIED


def test_ready_reports_a_dead_bus(make_client):
    c = make_client(VK_REDIS_URL="redis://127.0.0.1:1/0")
    r = c.get("/v1/ready")
    assert r.status_code == 503 and r.json()["bus"] is False and r.json()["database"] is True
