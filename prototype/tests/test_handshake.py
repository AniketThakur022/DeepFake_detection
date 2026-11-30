"""Protocol tests for the Pehchaan Handshake."""
import time

import pytest

from vaanikavach.handshake import (Device, DeviceState, Human, Origin, SignedMessage, Verdict, run_handshake,
                                   MAX_AGE_S)


@pytest.fixture
def circle():
    me, maa, stranger = Device("me", "Aniket"), Device("maa", "Maa"), Device("x", "Stranger")
    me.pair(maa)
    return me, maa, stranger


def test_unknown_number_contact_says_not_me(circle):
    me, maa, _ = circle
    maa.human = Human.NOT_ME
    r = run_handshake(me, maa, Origin.UNKNOWN_NUMBER)
    assert r.verdict is Verdict.DENIED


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
    me, maa, stranger = circle
    q = stranger.make_query("maa")
    assert maa.answer(q) is None


def test_stale_and_replayed_queries_are_ignored(circle):
    me, maa, _ = circle
    old = me.make_query("maa", now=time.time() - MAX_AGE_S - 5)
    assert maa.answer(old) is None
    q = me.make_query("maa")
    assert maa.answer(q) is not None
    assert maa.answer(q) is None            # same nonce twice


def test_stale_attestation_is_invalid(circle):
    me, maa, _ = circle
    q = me.make_query("maa")
    reply = maa.answer(q)
    verdict, _ = me.judge(q, reply, now=time.time() + MAX_AGE_S + 5)
    assert verdict is Verdict.INVALID


def test_signature_covers_every_field(circle):
    me, maa, _ = circle
    maa.human = Human.NOT_ME
    q = me.make_query("maa")
    reply = maa.answer(q)
    forged = SignedMessage(dict(reply.body, human="its_me"), reply.signature)
    assert me.judge(q, forged)[0] is Verdict.INVALID
