"""Protocol tests for the Pehchaan Handshake (v2)."""
import json

import pytest

from vaanikavach import handshake as hs
from vaanikavach.handshake import Device, DeviceState, Human, Origin, SignedMessage, Verdict, run_handshake


@pytest.fixture
def circle():
    me, maa, stranger = Device("me", "Aniket"), Device("maa", "Maa"), Device("x", "Stranger")
    me.pair(maa)
    return me, maa, stranger


def test_unknown_number_contact_says_not_me(circle):
    me, maa, _ = circle
    maa.human = Human.NOT_ME
    assert run_handshake(me, maa, Origin.UNKNOWN_NUMBER).verdict is Verdict.DENIED


def test_unknown_number_idle_phone_is_not_proof(circle):
    me, maa, _ = circle
    maa.state, maa.human = DeviceState.IDLE, Human.NONE
    assert run_handshake(me, maa, Origin.UNKNOWN_NUMBER).verdict is Verdict.NOT_THIS_DEVICE


def test_contact_confirms(circle):
    me, maa, _ = circle
    maa.human = Human.ITS_ME
    assert run_handshake(me, maa, Origin.UNKNOWN_NUMBER).verdict is Verdict.CONFIRMED


def test_spoofed_contact_number_idle_phone_denies(circle):
    me, maa, _ = circle
    assert run_handshake(me, maa, Origin.CONTACT_NUMBER).verdict is Verdict.DENIED
    maa.state = DeviceState.IN_CALL_WITH_YOU
    assert run_handshake(me, maa, Origin.CONTACT_NUMBER).verdict is Verdict.CONFIRMED


def test_busy_elsewhere_is_inconclusive(circle):
    """An attacker who rings the real owner at the same moment gets 'inconclusive', never 'confirmed'."""
    me, maa, _ = circle
    maa.state = DeviceState.IN_CALL_OTHER
    for origin in (Origin.UNKNOWN_NUMBER, Origin.CONTACT_NUMBER):
        assert run_handshake(me, maa, origin).verdict is Verdict.INCONCLUSIVE


def test_web_app_without_call_state_needs_the_tap(circle):
    """A browser cannot see the phone's call state: only the owner's tap decides."""
    me, maa, _ = circle
    maa.state = DeviceState.UNAVAILABLE
    for origin in Origin:
        assert run_handshake(me, maa, origin).verdict is Verdict.INCONCLUSIVE
    maa.human = Human.NOT_ME
    assert all(run_handshake(me, maa, o).verdict is Verdict.DENIED for o in Origin)


def test_offline_is_inconclusive(circle):
    me, maa, _ = circle
    maa.state = DeviceState.OFFLINE
    assert run_handshake(me, maa).verdict is Verdict.INCONCLUSIVE


def test_voice_note_needs_a_human_answer(circle):
    me, maa, _ = circle
    assert run_handshake(me, maa, Origin.VOICE_NOTE).verdict is Verdict.INCONCLUSIVE
    maa.human = Human.NOT_ME
    assert run_handshake(me, maa, Origin.VOICE_NOTE).verdict is Verdict.DENIED


@pytest.mark.parametrize("tamper", ["forge", "flip", "replay"])
def test_relay_attacks_are_rejected(circle, tamper):
    me, maa, _ = circle
    maa.state, maa.human = DeviceState.IDLE, Human.NONE
    assert run_handshake(me, maa, Origin.CONTACT_NUMBER, tamper=tamper).verdict is Verdict.INVALID


def test_unpaired_device_gets_no_presence_information(circle):
    _, maa, stranger = circle
    assert maa.answer(stranger.make_query("maa")) is None


def test_stale_and_replayed_queries_are_ignored(circle):
    me, maa, _ = circle
    old = me.make_query("maa", at_ms=hs.now_ms() - int(hs.MAX_AGE_S * 1000) - 5000)
    assert maa.answer(old) is None
    q = me.make_query("maa")
    assert maa.answer(q) is not None
    assert maa.answer(q) is None            # same nonce twice


def test_stale_attestation_is_invalid(circle):
    me, maa, _ = circle
    q = me.make_query("maa")
    reply = maa.answer(q)
    verdict, _ = me.judge(q, reply, at_ms=hs.now_ms() + int(hs.MAX_AGE_S * 1000) + 5000)
    assert verdict is Verdict.INVALID


def test_signature_covers_every_field(circle):
    me, maa, _ = circle
    maa.human = Human.NOT_ME
    q = me.make_query("maa")
    reply = maa.answer(q)
    forged = SignedMessage(hs.canonical(dict(reply.body, human="its_me")), reply.signature)
    assert me.judge(q, forged)[0] is Verdict.INVALID
    # even a re-ordering of the same JSON text changes the signed bytes
    reordered = SignedMessage(json.dumps(reply.body, sort_keys=False, separators=(", ", ": ")), reply.signature)
    assert me.judge(q, reordered)[0] is Verdict.INVALID


def test_verify_and_public_key_validation(circle):
    me, _, stranger = circle
    msg = me.sign({"hello": "world"})
    assert hs.verify(me.public_key_b64(), msg.payload, msg.signature)
    assert not hs.verify(stranger.public_key_b64(), msg.payload, msg.signature)
    assert not hs.verify("not-base64!", msg.payload, msg.signature)
    assert hs.valid_public_key(me.public_key_b64()) and not hs.valid_public_key("AAAA")


def test_parse_rejects_malformed_payloads():
    good = {"v": 2, "kind": "query", "from": "a", "to": "b", "nonce": "n" * 32, "ts": 1, "origin": "voice_note"}
    assert hs.parse(json.dumps(good), "query")["origin"] == "voice_note"
    for bad in ({**good, "v": 1}, {**good, "origin": "moon"}, {**good, "ts": 1.5}, {**good, "extra": 1},
                {k: v for k, v in good.items() if k != "nonce"}, {**good, "from": ""}, {**good, "ts": True}):
        with pytest.raises(ValueError):
            hs.parse(json.dumps(bad), "query")
    with pytest.raises(ValueError):
        hs.parse("not json", "query")
    with pytest.raises(ValueError):
        hs.parse(json.dumps(good), "attestation")


def test_safety_number_is_symmetric_and_key_dependent(circle):
    me, maa, stranger = circle
    a = hs.safety_number(me.public_key_b64(), maa.public_key_b64())
    assert a == hs.safety_number(maa.public_key_b64(), me.public_key_b64())
    assert a != hs.safety_number(me.public_key_b64(), stranger.public_key_b64())
    assert len(a) == 7 and a[3] == " " and a.replace(" ", "").isdigit()
