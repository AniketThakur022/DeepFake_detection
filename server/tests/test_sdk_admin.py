"""The Python SDK against the app (in-process transport), and the operator CLI."""
import pytest

from conftest import ADMIN_KEY, speechlike, wav_bytes


@pytest.fixture
def transport(client):
    return client._transport                     # the TestClient's in-process transport


def test_service_client(transport, engine):
    from vaanikavach.sdk import Client

    vk = Client("http://testserver", api_key=ADMIN_KEY, transport=transport)
    assert vk.health()["status"] == "ok"
    engine.text = "ओटीपी बताओ"
    r = vk.analyze(wav_bytes(speechlike(seconds=3.0, bright=0.5)), transcript=True)
    assert r["decision"]["tier"] == "high" and r["keywords"]["transcript"] == "ओटीपी बताओ"
    with pytest.raises(RuntimeError, match="422"):
        vk.enrol_contact("Maa", wav_bytes(speechlike()), consent=False)
    c = vk.enrol_contact("Maa", wav_bytes(speechlike(140, 4.0)), consent=True)
    assert [x["name"] for x in vk.contacts()] == ["Maa"]
    assert vk.set_policy(high=80)["high"] == 80 and vk.policy()["high"] == 80
    assert vk.decide(audio_risk=75)["tier"] == "medium"
    assert len(vk.events()) >= 3 and vk.erase_events()["deleted"] >= 3
    vk.delete_contact(c["id"])
    svc = Client("http://testserver", api_key=vk.create_key("gateway")["api_key"], transport=transport)
    assert svc.contacts() == []
    with pytest.raises(RuntimeError, match="401"):
        Client("http://testserver", api_key="nope", transport=transport).contacts()


def test_two_devices_with_the_sdk(make_client, tmp_path):
    from vaanikavach.sdk import DeviceClient

    # One device answers from a second thread, so use a database file: every request then gets its own
    # connection, as with PostgreSQL. (The in-memory test database shares a single connection.)
    transport = make_client(VK_DATABASE_URL=f"sqlite:///{tmp_path / 'sdk.db'}")._transport

    asha = DeviceClient.register("http://testserver", "Asha", transport=transport)
    maa = DeviceClient.register("http://testserver", "Maa", transport=transport)
    peer = maa.accept(asha.invite())
    mine = asha.sync_peers()
    assert peer["device_id"] == asha.device.device_id and mine[0]["safety_number"] == peer["safety_number"]
    assert mine[0]["key_changed"] is False

    # nobody answers within the wait: inconclusive, never "confirmed"
    assert asha.verify_caller(maa.device.device_id, wait_s=0.2, poll_s=0.05)[0] == "inconclusive"
    for q in maa.inbox():
        assert maa.answer(q, human="not_me")["server_verdict"] == "denied"
    assert maa.inbox() == []

    # answer while the asker is polling
    import threading

    def later():
        import time
        for _ in range(100):
            box = maa.inbox()
            if box:
                maa.answer(box[0], human="its_me")
                return
            time.sleep(0.02)

    t = threading.Thread(target=later)
    t.start()
    verdict, reason = asha.verify_caller(maa.device.device_id, wait_s=5, poll_s=0.05)
    t.join()
    assert verdict == "confirmed" and "it is me" in reason

    # a question from an unpaired device is ignored by the SDK before anything is sent
    eve = DeviceClient.register("http://testserver", "Eve", transport=transport)
    assert maa.answer(eve.device.make_query(maa.device.device_id)) is None
    assert asha.delete_everything() == {"deleted": True}
    assert maa.sync_peers() == []


def test_admin_cli(tmp_path, monkeypatch, capsys):
    from cryptography.fernet import Fernet

    from vaanikavach import admin, api, db, security

    monkeypatch.setenv("VK_DATABASE_URL", f"sqlite:///{tmp_path / 'vk.db'}")
    monkeypatch.setenv("VK_ADMIN_API_KEY", ADMIN_KEY)
    api.reset_for_tests()
    try:
        assert admin.main(["gen-data-key"]) == 0
        Fernet(capsys.readouterr().out.strip().encode())                       # a usable Fernet key
        assert admin.main(["gen-admin-key"]) == 0 and len(capsys.readouterr().out.strip()) >= 40
        assert admin.main(["init-db"]) == 0
        capsys.readouterr()
        assert admin.main(["create-key", "--label", "ivr", "--role", "service"]) == 0
        key = capsys.readouterr().out.strip()
        with db.session() as s:
            p = security._lookup(s, key, None)
            assert p is not None and p.role == "service"
            assert security._lookup(s, ADMIN_KEY, None).id == p.id               # same tenant as the bootstrap key
        assert admin.main(["list-keys"]) == 0
        listing = capsys.readouterr().out
        assert "ivr" in listing and "bootstrap admin" in listing and key not in listing
        key_id = next(line.split()[0] for line in listing.splitlines() if "ivr" in line)
        assert admin.main(["revoke-key", key_id]) == 0 and admin.main(["revoke-key", "nope"]) == 1
        with db.session() as s:
            assert security._lookup(s, key, None) is None
        assert admin.main(["purge"]) == 0 and admin.main(["check"]) == 0
        monkeypatch.setenv("VK_ENV", "production")
        api.reset_for_tests()
        assert admin.main(["check"]) == 1 and "PROBLEM" in capsys.readouterr().out
    finally:
        monkeypatch.undo()
        api.reset_for_tests()
        db.init_engine()


def test_warm_up_loads_every_recogniser(engine):
    """The warm-up must ask for each recogniser by language (auto-detection would load only one of them)."""
    from vaanikavach.api.engine import Engine

    asked = []

    class Probe(Engine):
        detector = engine.detector

        def transcribe(self, wav, language):
            asked.append(language)
            return "", language

    out = Probe().warm_up(asr=True)
    assert asked == ["en", "hi", "mr"] and out["recognisers"] == asked
    assert Probe().warm_up(asr=False)["recognisers"] == [] and asked == ["en", "hi", "mr"]
