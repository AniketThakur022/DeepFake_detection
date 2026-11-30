"""Pehchaan Handshake: ask the impersonated person's own phone, while the call goes on.

Idea
----
A caller on an UNKNOWN number sounds like someone the user knows. Instead of
trusting (or distrusting) the voice, the user's device silently asks that
contact's own device, over the internet, a signed question:

    "Someone who sounds like you is on a call with me right now. Is it you?"

The contact's device answers automatically from its call state and, if needed,
with a one-tap answer from the contact. A cloned voice cannot forge that answer,
however good the clone is.

What triggers the question is the new part: the caller's VOICE nominates whom to
ask (speaker match against the user's protected contacts), so the check also
works when the call does not come from the contact's number. Checking a
contact's device for calls that appear to come from the contact's own number is
existing art (Google "fake call detection", June 2026; earlier patents).

Protocol (all messages are JSON, signed with Ed25519)
-----------------------------------------------------
  Query        V -> C   {v, kind, from, to, nonce, ts, origin}         signed by V
  Attestation  C -> V   {v, kind, from, to, nonce, ts, device_state, human}  signed by C

Checks: both devices must have been paired beforehand (public keys exchanged in
person); the nonce must match; the timestamp must be fresh; the signature must
verify. The relay only forwards opaque messages and cannot forge either side.

This module is a protocol prototype: devices are simulated in-process. On real
phones the relay would be a push service, and ``device_state`` would come from
the telephony call state.
"""
from __future__ import annotations

import base64
import json
import secrets
import time
from dataclasses import dataclass, field
from enum import Enum

from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey, Ed25519PublicKey
from cryptography.hazmat.primitives.serialization import Encoding, PublicFormat

PROTOCOL_VERSION = 1
MAX_AGE_S = 30.0        # a query or attestation older than this is rejected


class DeviceState(str, Enum):
    IDLE = "idle"                           # not in any call
    IN_CALL_WITH_YOU = "in_call_with_you"   # in a call with the device that asked
    IN_CALL_OTHER = "in_call_other"         # in a call with someone else
    OFFLINE = "offline"                     # unreachable: no attestation is produced


class Human(str, Enum):
    NONE = "none"            # contact did not respond to the prompt
    ITS_ME = "its_me"
    NOT_ME = "not_me"


class Origin(str, Enum):
    """Where the suspicious audio claims to come from."""
    CONTACT_NUMBER = "contact_number"   # caller ID shows the contact's own number (may be spoofed)
    UNKNOWN_NUMBER = "unknown_number"   # new / unknown number; the voice sounds like the contact
    VOICE_NOTE = "voice_note"           # a forwarded or received voice message


class Verdict(str, Enum):
    DENIED = "denied"                    # the contact says "not me", or their phone is idle while its
                                         # own number is shown as calling: impersonation
    NOT_THIS_DEVICE = "not_this_device"  # unknown number + the contact's phone is idle and silent:
                                         # the claim "I'm on another phone" is still unproven
    CONFIRMED = "confirmed"              # the contact's phone is on this call, or the contact confirms
    INCONCLUSIVE = "inconclusive"        # no usable answer: fall back to other evidence
    INVALID = "invalid"                  # bad signature, wrong nonce, stale or unpaired: treat as attack


def _b64(b: bytes) -> str:
    return base64.b64encode(b).decode()


def _canonical(body: dict) -> bytes:
    return json.dumps(body, sort_keys=True, separators=(",", ":")).encode()


@dataclass
class SignedMessage:
    body: dict
    signature: str

    def to_json(self) -> dict:
        return {"body": self.body, "signature": self.signature}


@dataclass
class Device:
    """One phone in a trust circle."""
    device_id: str
    owner: str
    _key: Ed25519PrivateKey = field(default_factory=Ed25519PrivateKey.generate, repr=False)
    peers: dict[str, Ed25519PublicKey] = field(default_factory=dict, repr=False)
    state: DeviceState = DeviceState.IDLE
    human: Human = Human.NONE          # how the owner would answer the on-screen prompt
    _pending: dict[str, float] = field(default_factory=dict, repr=False)   # nonce -> time sent
    _seen: set[str] = field(default_factory=set, repr=False)               # nonces already answered

    # ---- pairing -------------------------------------------------------
    @property
    def public_key(self) -> Ed25519PublicKey:
        return self._key.public_key()

    def public_key_b64(self) -> str:
        return _b64(self.public_key.public_bytes(Encoding.Raw, PublicFormat.Raw))

    def pair(self, other: "Device") -> None:
        """Exchange public keys (done in person, e.g. by scanning a QR code)."""
        self.peers[other.device_id] = other.public_key
        other.peers[self.device_id] = self.public_key

    # ---- signing -------------------------------------------------------
    def _sign(self, body: dict) -> SignedMessage:
        return SignedMessage(body, _b64(self._key.sign(_canonical(body))))

    def _verify(self, msg: SignedMessage) -> bool:
        key = self.peers.get(msg.body.get("from", ""))
        if key is None:
            return False
        try:
            key.verify(base64.b64decode(msg.signature), _canonical(msg.body))
            return True
        except (InvalidSignature, ValueError):
            return False

    # ---- verifier side ---------------------------------------------------
    def make_query(self, contact_id: str, origin: Origin = Origin.UNKNOWN_NUMBER,
                   now: float | None = None) -> SignedMessage:
        nonce = secrets.token_hex(16)
        now = time.time() if now is None else now
        self._pending[nonce] = now
        return self._sign({"v": PROTOCOL_VERSION, "kind": "query", "from": self.device_id, "to": contact_id,
                           "nonce": nonce, "ts": now, "origin": Origin(origin).value})

    def judge(self, query: SignedMessage, reply: SignedMessage | None, now: float | None = None) -> tuple[Verdict, str]:
        """Turn the contact's reply into a verdict, with the reason."""
        now = time.time() if now is None else now
        if reply is None:
            return Verdict.INCONCLUSIVE, "no reply from the contact's phone (offline or app not installed)"
        b = reply.body
        if b.get("from") != query.body["to"] or b.get("to") != self.device_id or b.get("kind") != "attestation":
            return Verdict.INVALID, "reply is not addressed to this query"
        if not self._verify(reply):
            return Verdict.INVALID, "signature check failed: reply was not produced by the paired phone"
        if b.get("nonce") != query.body["nonce"] or b["nonce"] not in self._pending:
            return Verdict.INVALID, "nonce mismatch: reply belongs to a different query (possible replay)"
        if abs(now - float(b.get("ts", 0))) > MAX_AGE_S:
            return Verdict.INVALID, "stale reply: timestamp outside the freshness window"
        del self._pending[b["nonce"]]
        state, human, origin = b.get("device_state"), b.get("human"), query.body["origin"]
        if human == Human.NOT_ME.value:
            return Verdict.DENIED, "the contact tapped: this is not me"
        if human == Human.ITS_ME.value:
            return Verdict.CONFIRMED, "the contact tapped: it is me"
        if origin == Origin.VOICE_NOTE.value:
            return Verdict.INCONCLUSIVE, "the contact has not answered yet whether they sent this voice note"
        if origin == Origin.CONTACT_NUMBER.value:
            if state == DeviceState.IN_CALL_WITH_YOU.value:
                return Verdict.CONFIRMED, "the contact's phone is on a call with this phone"
            if state == DeviceState.IDLE.value:
                return Verdict.DENIED, "the contact's number is shown as calling, but their phone is idle"
            return Verdict.INCONCLUSIVE, "the contact's phone is on another call and the contact did not answer"
        # unknown number: the device state alone cannot prove who is speaking on some other phone
        if state == DeviceState.IDLE.value:
            return Verdict.NOT_THIS_DEVICE, ("the contact's own phone is switched on and idle, and the contact has "
                                             "not confirmed: treat the caller as unverified")
        return Verdict.INCONCLUSIVE, "the contact's phone is busy and the contact did not answer the prompt"

    # ---- contact side ----------------------------------------------------
    def answer(self, query: SignedMessage, now: float | None = None) -> SignedMessage | None:
        """Automatic answer from the contact's phone. Returns None if no answer is sent."""
        now = time.time() if now is None else now
        b = query.body
        if self.state is DeviceState.OFFLINE:
            return None
        if b.get("kind") != "query" or b.get("to") != self.device_id:
            return None
        if not self._verify(query):                       # strangers cannot probe presence
            return None
        if abs(now - float(b.get("ts", 0))) > MAX_AGE_S or b["nonce"] in self._seen:
            return None                                   # stale or replayed query
        self._seen.add(b["nonce"])
        return self._sign({"v": PROTOCOL_VERSION, "kind": "attestation", "from": self.device_id, "to": b["from"],
                           "nonce": b["nonce"], "ts": now, "device_state": self.state.value,
                           "human": self.human.value})


@dataclass
class HandshakeResult:
    verdict: Verdict
    reason: str
    contact: str
    elapsed_ms: float
    transcript: list[dict]

    def to_json(self) -> dict:
        return {"verdict": self.verdict.value, "reason": self.reason, "contact": self.contact,
                "elapsed_ms": round(self.elapsed_ms, 2), "transcript": self.transcript}


def run_handshake(verifier: Device, contact: Device, origin: Origin = Origin.UNKNOWN_NUMBER,
                  tamper: str | None = None) -> HandshakeResult:
    """One full round through an (untrusted) relay.

    ``tamper`` simulates an attacker who controls the relay:
      "forge"   - replaces the reply with one signed by the attacker's own key
      "flip"    - edits the reply (idle -> in_call_with_you) without re-signing
      "replay"  - answers with a valid reply recorded for an earlier query
    """
    t0 = time.perf_counter()
    transcript: list[dict] = []
    replayed = None
    if tamper == "replay":                                    # attacker recorded an earlier, genuine "it's me"
        old_q = verifier.make_query(contact.device_id, origin)
        saved_state, saved_human = contact.state, contact.human
        contact.state, contact.human = DeviceState.IN_CALL_WITH_YOU, Human.ITS_ME
        replayed = contact.answer(old_q)
        contact.state, contact.human = saved_state, saved_human
        verifier.judge(old_q, replayed)

    query = verifier.make_query(contact.device_id, origin)
    transcript.append({"step": "query", "direction": f"{verifier.owner} -> {contact.owner}", **query.to_json()})
    reply = contact.answer(query)

    if tamper == "forge" and reply is not None:
        attacker = Device("attacker", "Attacker")
        body = dict(reply.body, device_state=DeviceState.IN_CALL_WITH_YOU.value, human=Human.ITS_ME.value)
        reply = SignedMessage(body, attacker._sign(body).signature)
    elif tamper == "flip" and reply is not None:
        reply = SignedMessage(dict(reply.body, device_state=DeviceState.IN_CALL_WITH_YOU.value), reply.signature)
    elif tamper == "replay":
        reply = replayed

    if reply is not None:
        transcript.append({"step": "attestation", "direction": f"{contact.owner} -> {verifier.owner}",
                           "tampered": tamper, **reply.to_json()})
    else:
        transcript.append({"step": "attestation", "direction": f"{contact.owner} -> {verifier.owner}", "body": None,
                           "note": "no reply"})
    verdict, reason = verifier.judge(query, reply)
    return HandshakeResult(verdict, reason, contact.owner, (time.perf_counter() - t0) * 1000, transcript)
