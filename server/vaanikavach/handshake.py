"""Pehchaan Handshake (protocol v2): ask the impersonated person's own phone, while the call goes on.

Idea
----
A caller on an UNKNOWN number sounds like someone the user knows. Instead of trusting (or
distrusting) the voice, the user's device asks that contact's own device a signed question:

    "Someone who sounds like you is on a call with me right now. Is it you?"

The contact's device answers with a one-tap reply from the contact and, where the platform
allows it, its call state. A cloned voice cannot forge that answer, however good the clone is.

What triggers the question is the new part: the caller's VOICE nominates whom to ask (speaker
match against the user's protected contacts), so the check also works when the call does not
come from the contact's number. Checking a contact's device for calls that appear to come from
the contact's own number is existing art (Google "fake call detection", June 2026; earlier patents).

Wire format
-----------
A message is ``{"payload": "<JSON text>", "signature": "<base64 Ed25519 signature>"}``.
The signature covers the payload TEXT exactly as sent, so no party ever has to re-serialise
JSON to verify it (browsers and Python would not agree on every detail).

  query        {"v":2,"kind":"query","from":V,"to":C,"nonce":N,"ts":ms,"origin":O}
  attestation  {"v":2,"kind":"attestation","from":C,"to":V,"nonce":N,"ts":ms,
                "device_state":S,"human":H}

Checks, done by the receiving DEVICE (the relay server repeats them but is not trusted):
the two devices were paired beforehand and pinned each other's public key; the signature
verifies against the pinned key; the nonce matches a question this device asked; the
timestamp is fresh. The relay only forwards messages and cannot forge either side.
"""
from __future__ import annotations

import base64
import hashlib
import json
import secrets
import time
from dataclasses import dataclass, field
from enum import Enum

from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey, Ed25519PublicKey
from cryptography.hazmat.primitives.serialization import Encoding, PublicFormat

PROTOCOL_VERSION = 2
MAX_AGE_S = 120.0       # a query or attestation older than this is rejected (also bounds clock skew)


class DeviceState(str, Enum):
    IDLE = "idle"                           # not in any call
    IN_CALL_WITH_YOU = "in_call_with_you"   # in a call with the device that asked
    IN_CALL_OTHER = "in_call_other"         # in a call with someone else
    UNAVAILABLE = "unavailable"             # the platform cannot tell (e.g. a web app)
    OFFLINE = "offline"                     # simulation only: no attestation is produced


class Human(str, Enum):
    NONE = "none"            # contact has not answered the prompt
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


# ------------------------------------------------------------------------------------ primitives
def now_ms() -> int:
    return int(time.time() * 1000)


def b64(b: bytes) -> str:
    return base64.b64encode(b).decode()


def canonical(body: dict) -> str:
    """The JSON text a device signs. Any stable serialisation works: receivers verify the text as sent."""
    return json.dumps(body, sort_keys=True, separators=(",", ":"), ensure_ascii=False)


def verify(public_key_b64: str, payload: str, signature_b64: str) -> bool:
    """True if ``signature`` is a valid Ed25519 signature of the payload text by that key."""
    try:
        key = Ed25519PublicKey.from_public_bytes(base64.b64decode(public_key_b64))
        key.verify(base64.b64decode(signature_b64), payload.encode())
        return True
    except (InvalidSignature, ValueError, TypeError):
        return False


def valid_public_key(public_key_b64: str) -> bool:
    try:
        return len(base64.b64decode(public_key_b64, validate=True)) == 32
    except (ValueError, TypeError):
        return False


def safety_number(pk_a_b64: str, pk_b_b64: str) -> str:
    """Six digits both people compare when pairing. A server that swapped a key would change them."""
    a, b = sorted([base64.b64decode(pk_a_b64), base64.b64decode(pk_b_b64)])
    n = int.from_bytes(hashlib.sha256(b"vaanikavach-pairing-v2" + a + b).digest()[:8], "big") % 1_000_000
    return f"{n:06d}"[:3] + " " + f"{n:06d}"[3:]


_QUERY_KEYS = {"v", "kind", "from", "to", "nonce", "ts", "origin"}
_REPLY_KEYS = {"v", "kind", "from", "to", "nonce", "ts", "device_state", "human"}


def parse(payload: str, kind: str) -> dict:
    """Parse and validate a payload. Raises ValueError with a reason that is safe to show."""
    try:
        body = json.loads(payload)
    except ValueError as e:
        raise ValueError("payload is not JSON") from e
    if not isinstance(body, dict) or body.get("v") != PROTOCOL_VERSION or body.get("kind") != kind:
        raise ValueError(f"not a protocol v{PROTOCOL_VERSION} {kind}")
    want = _QUERY_KEYS if kind == "query" else _REPLY_KEYS
    if set(body) != want:
        raise ValueError("unexpected or missing fields")
    if not all(isinstance(body[k], str) and 0 < len(body[k]) <= 64 for k in ("from", "to", "nonce")):
        raise ValueError("bad id or nonce")
    if not isinstance(body["ts"], int) or isinstance(body["ts"], bool):
        raise ValueError("ts must be integer milliseconds")
    try:
        if kind == "query":
            Origin(body["origin"])
        else:
            if DeviceState(body["device_state"]) is DeviceState.OFFLINE:
                raise ValueError("bad device_state")
            Human(body["human"])
    except ValueError as e:
        raise ValueError("unknown enum value") from e
    return body


def fresh(ts_ms: int, at_ms: int | None = None, max_age_s: float = MAX_AGE_S) -> bool:
    return abs((now_ms() if at_ms is None else at_ms) - ts_ms) <= max_age_s * 1000


def judge(query: dict, reply: dict | None) -> tuple[Verdict, str]:
    """Verdict from a query and its (already verified) attestation. Pure logic, no crypto."""
    if reply is None:
        return Verdict.INCONCLUSIVE, "no reply from the contact's phone (offline, or app not open)"
    if reply.get("from") != query["to"] or reply.get("to") != query["from"] or reply.get("nonce") != query["nonce"]:
        return Verdict.INVALID, "reply does not belong to this question"
    state, human, origin = reply["device_state"], reply["human"], query["origin"]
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
        return Verdict.INCONCLUSIVE, "the contact's phone cannot confirm the call and the contact did not answer"
    # unknown number: the device state alone cannot prove who is speaking on some other phone
    if state == DeviceState.IDLE.value:
        return Verdict.NOT_THIS_DEVICE, ("the contact's own phone is switched on and idle, and the contact has "
                                         "not confirmed: treat the caller as unverified")
    return Verdict.INCONCLUSIVE, "the contact has not answered the prompt yet"


# ------------------------------------------------------------------------------------ signed messages
@dataclass
class SignedMessage:
    payload: str
    signature: str

    @property
    def body(self) -> dict:
        return json.loads(self.payload)

    def to_json(self) -> dict:
        return {"payload": self.payload, "signature": self.signature}


# ------------------------------------------------------------------------------------ a device (reference client)
@dataclass
class Device:
    """Reference implementation of a device, used by the tests and by the console's simulated phones.
    The web app implements the same logic with WebCrypto (web/src/lib/handshake.ts)."""
    device_id: str
    owner: str
    _key: Ed25519PrivateKey = field(default_factory=Ed25519PrivateKey.generate, repr=False)
    peers: dict[str, str] = field(default_factory=dict, repr=False)        # device id -> pinned public key
    state: DeviceState = DeviceState.IDLE
    human: Human = Human.NONE          # how the owner would answer the on-screen prompt
    _pending: dict[str, dict] = field(default_factory=dict, repr=False)    # nonce -> query body
    _seen: set[str] = field(default_factory=set, repr=False)               # nonces already answered

    def public_key_b64(self) -> str:
        return b64(self._key.public_key().public_bytes(Encoding.Raw, PublicFormat.Raw))

    def pair(self, other: "Device") -> str:
        """Exchange and pin public keys (in person). Returns the safety number both would see."""
        self.peers[other.device_id] = other.public_key_b64()
        other.peers[self.device_id] = self.public_key_b64()
        return safety_number(self.public_key_b64(), other.public_key_b64())

    def sign(self, body: dict) -> SignedMessage:
        payload = canonical(body)
        return SignedMessage(payload, b64(self._key.sign(payload.encode())))

    # ---- verifier side ---------------------------------------------------
    def make_query(self, contact_id: str, origin: Origin = Origin.UNKNOWN_NUMBER, at_ms: int | None = None) -> SignedMessage:
        body = {"v": PROTOCOL_VERSION, "kind": "query", "from": self.device_id, "to": contact_id,
                "nonce": secrets.token_hex(16), "ts": now_ms() if at_ms is None else at_ms, "origin": Origin(origin).value}
        self._pending[body["nonce"]] = body
        return self.sign(body)

    def judge(self, query: SignedMessage, reply: SignedMessage | None, at_ms: int | None = None) -> tuple[Verdict, str]:
        """Full verifier-side check of a reply: pinned key, signature, nonce, freshness, then the verdict."""
        q = query.body
        if reply is None:
            return judge(q, None)
        try:
            r = parse(reply.payload, "attestation")
        except ValueError as e:
            return Verdict.INVALID, f"malformed reply: {e}"
        key = self.peers.get(q["to"])
        if key is None or r["from"] != q["to"] or not verify(key, reply.payload, reply.signature):
            return Verdict.INVALID, "signature check failed: reply was not produced by the paired phone"
        if r["nonce"] != q["nonce"] or r["nonce"] not in self._pending:
            return Verdict.INVALID, "nonce mismatch: reply belongs to a different question (possible replay)"
        if not fresh(r["ts"], at_ms):
            return Verdict.INVALID, "stale reply: timestamp outside the freshness window"
        verdict, reason = judge(q, r)
        if r["human"] != Human.NONE.value:                 # the owner's tap is final; until then the phone's
            self._pending.pop(r["nonce"], None)            # automatic reply may still be followed by a tap
        return verdict, reason

    # ---- contact side ----------------------------------------------------
    def answer(self, query: SignedMessage, at_ms: int | None = None) -> SignedMessage | None:
        """The contact's phone answers a question. Returns None if no answer is sent."""
        if self.state is DeviceState.OFFLINE:
            return None
        try:
            q = parse(query.payload, "query")
        except ValueError:
            return None
        key = self.peers.get(q["from"])
        if q["to"] != self.device_id or key is None or not verify(key, query.payload, query.signature):
            return None                                   # strangers cannot probe presence
        if not fresh(q["ts"], at_ms) or q["nonce"] in self._seen:
            return None                                   # stale or replayed question
        self._seen.add(q["nonce"])
        return self.sign({"v": PROTOCOL_VERSION, "kind": "attestation", "from": self.device_id, "to": q["from"],
                          "nonce": q["nonce"], "ts": now_ms() if at_ms is None else at_ms,
                          "device_state": self.state.value, "human": self.human.value})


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
    """One full round between two in-process devices (tests and the console's simulated phones).

    ``tamper`` simulates an attacker who controls the relay:
      "forge"   - replaces the reply with one signed by the attacker's own key
      "flip"    - edits the reply (state -> in_call_with_you, human -> its_me) without re-signing
      "replay"  - answers with a valid "it's me" recorded for an earlier question
    """
    t0 = time.perf_counter()
    transcript: list[dict] = []
    replayed = None
    if tamper == "replay":
        old_q = verifier.make_query(contact.device_id, origin)
        saved = contact.state, contact.human
        contact.state, contact.human = DeviceState.IN_CALL_WITH_YOU, Human.ITS_ME
        replayed = contact.answer(old_q)
        contact.state, contact.human = saved
        verifier.judge(old_q, replayed)

    query = verifier.make_query(contact.device_id, origin)
    transcript.append({"step": "query", "direction": f"{verifier.owner} -> {contact.owner}", **query.to_json()})
    reply = contact.answer(query)

    if reply is not None and tamper in ("forge", "flip"):
        forged_body = dict(reply.body, device_state=DeviceState.IN_CALL_WITH_YOU.value, human=Human.ITS_ME.value)
        if tamper == "forge":
            reply = Device("attacker", "Attacker").sign(forged_body)
        else:
            reply = SignedMessage(canonical(forged_body), reply.signature)
    elif tamper == "replay":
        reply = replayed

    if reply is not None:
        transcript.append({"step": "attestation", "direction": f"{contact.owner} -> {verifier.owner}",
                           "tampered": tamper, **reply.to_json()})
    else:
        transcript.append({"step": "attestation", "direction": f"{contact.owner} -> {verifier.owner}", "payload": None,
                           "note": "no reply"})
    verdict, reason = verifier.judge(query, reply)
    return HandshakeResult(verdict, reason, contact.owner, (time.perf_counter() - t0) * 1000, transcript)
