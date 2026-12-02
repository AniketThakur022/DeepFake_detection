"""Python SDK for the VaaniKavach REST API (httpx).

A service (contact centre, fraud team) signs in with an API key:

    from vaanikavach.sdk import Client
    vk = Client("https://vaanikavach.example.org", api_key="vk_service_...")
    result = vk.analyze("call.wav", channel="amr_nb")
    print(result["decision"]["tier"], result["decision"]["action"])

A device (one person's installed app) holds its own signing key and a device token:

    from vaanikavach.sdk import DeviceClient
    me = DeviceClient.register("https://vaanikavach.example.org", "Asha")
    code = me.invite()                       # read the 8 digits to the other person
    ...                                      # they call  other.accept(code)
    verdict, reason = me.verify_caller(peer_device_id, wait_s=30)
"""
from __future__ import annotations

import time
from pathlib import Path

import httpx

from . import handshake as hs


class _Base:
    http: httpx.Client

    @staticmethod
    def _ok(r: httpx.Response):
        if r.status_code >= 400:
            raise RuntimeError(f"VaaniKavach API error {r.status_code}: {r.text[:300]}")
        return r.json()

    @staticmethod
    def _bytes(audio: str | Path | bytes) -> bytes:
        return audio if isinstance(audio, bytes) else Path(audio).read_bytes()

    def health(self) -> dict:
        return self._ok(self.http.get("/v1/health"))

    def analyze(self, audio: str | Path | bytes, *, channel: str = "as_is", number: str = "unknown",
                keywords: bool = True, transcript: bool = False, language: str | None = None, **options) -> dict:
        """Score a recording. ``number``: "unknown", "known" or "contact:<name>".
        ``options``: medium, high, mode (override the stored policy for this call), simulate_handshake."""
        data = {"channel": channel, "number": number, "use_asr": str(keywords).lower(), "transcript": str(transcript).lower(),
                **{k: str(v).lower() if isinstance(v, bool) else v for k, v in options.items()}}
        if language:
            data["language"] = language
        return self._ok(self.http.post("/v1/analyze", files={"file": ("audio", self._bytes(audio))}, data=data))

    def decide(self, **evidence) -> dict:
        """Recompute a decision: audio_risk, keywords, unknown_number, voice_match, handshake_verdict."""
        return self._ok(self.http.post("/v1/decide", json=evidence))

    def enrol_contact(self, name: str, audio: str | Path | bytes, *, consent: bool, contact_id: str | None = None) -> dict:
        """Store a protected contact's voiceprint. ``consent`` must be True: the person agreed to be enrolled."""
        data = {"name": name, "consent": str(bool(consent)).lower(), **({"contact_id": contact_id} if contact_id else {})}
        return self._ok(self.http.post("/v1/contacts", files={"file": ("audio", self._bytes(audio))}, data=data))

    def contacts(self) -> list[dict]:
        return self._ok(self.http.get("/v1/contacts"))

    def delete_contact(self, contact_id: str) -> dict:
        return self._ok(self.http.delete(f"/v1/contacts/{contact_id}"))

    def policy(self) -> dict:
        return self._ok(self.http.get("/v1/policy"))

    def set_policy(self, **values) -> dict:
        return self._ok(self.http.put("/v1/policy", json=values))

    def events(self, limit: int = 100) -> list[dict]:
        return self._ok(self.http.get("/v1/events", params={"limit": limit}))

    def erase_events(self) -> dict:
        return self._ok(self.http.delete("/v1/events"))

    def close(self) -> None:
        self.http.close()


class Client(_Base):
    """API-key client for services."""

    def __init__(self, base_url: str = "http://localhost:8000", api_key: str = "", timeout: float = 300.0,
                 transport: httpx.BaseTransport | None = None) -> None:
        self.http = httpx.Client(base_url=base_url.rstrip("/"), timeout=timeout, headers={"X-API-Key": api_key}, transport=transport)

    def create_key(self, label: str = "", role: str = "service") -> dict:
        return self._ok(self.http.post("/v1/admin/keys", json={"label": label, "role": role}))


class DeviceClient(_Base):
    """A device: holds its Ed25519 key and the public keys of the devices it paired with."""

    def __init__(self, base_url: str, device: hs.Device, token: str, timeout: float = 300.0,
                 transport: httpx.BaseTransport | None = None) -> None:
        self.device, self.token = device, token
        self.http = httpx.Client(base_url=base_url.rstrip("/"), timeout=timeout, headers={"Authorization": f"Bearer {token}"},
                                 transport=transport)

    @classmethod
    def register(cls, base_url: str, owner_name: str, registration_code: str | None = None, **kw) -> "DeviceClient":
        device = hs.Device("?", owner_name)
        with httpx.Client(base_url=base_url.rstrip("/"), timeout=30, transport=kw.get("transport")) as http:
            r = cls._ok(http.post("/v1/devices/register", json={"owner_name": owner_name, "public_key": device.public_key_b64(),
                                                               "registration_code": registration_code}))
        device.device_id = r["device_id"]
        return cls(base_url, device, r["token"], **kw)

    # ---- pairing ---------------------------------------------------------
    def invite(self) -> str:
        return self._ok(self.http.post("/v1/pairing/invite"))["code"]

    def accept(self, code: str) -> dict:
        """Pair with the device that issued ``code``. Compare the returned safety_number with the other person."""
        peer = self._ok(self.http.post("/v1/pairing/accept", json={"code": code}))["peer"]
        self.device.peers[peer["device_id"]] = peer["public_key"]
        return peer

    def sync_peers(self) -> list[dict]:
        """Pin the keys of newly paired devices (call after the other person accepted your code).
        A key that is already pinned is never replaced: a changed key is reported, not trusted."""
        peers = self._ok(self.http.get("/v1/pairings"))
        for p in peers:
            pinned = self.device.peers.setdefault(p["device_id"], p["public_key"])
            p["key_changed"] = pinned != p["public_key"]
        return peers

    # ---- asking ----------------------------------------------------------
    def verify_caller(self, peer_device_id: str, origin: str = "unknown_number", wait_s: float = 30.0,
                      poll_s: float = 1.0) -> tuple[str, str]:
        """Ask a paired contact's phone. Returns (verdict, reason), checked on this device against the pinned key."""
        q = self.device.make_query(peer_device_id, hs.Origin(origin))
        self._ok(self.http.post("/v1/handshake/query", json=q.to_json()))
        verdict, reason = hs.judge(q.body, None)           # until a genuine reply arrives: inconclusive
        deadline = time.time() + wait_s
        while time.time() < deadline:
            st = self._ok(self.http.get(f"/v1/handshake/{q.body['nonce']}"))
            if st["reply"]:
                v, reason = self.device.judge(q, hs.SignedMessage(**st["reply"]))
                verdict = v
                if hs.parse(st["reply"]["payload"], "attestation")["human"] != "none" or v is hs.Verdict.INVALID:
                    break                                  # the owner tapped (final), or the reply is not genuine
            time.sleep(poll_s)
        return verdict.value, reason

    # ---- answering -------------------------------------------------------
    def inbox(self) -> list[hs.SignedMessage]:
        return [hs.SignedMessage(m["payload"], m["signature"]) for m in self._ok(self.http.get("/v1/handshake/inbox"))]

    def answer(self, query: hs.SignedMessage, human: str = "none", device_state: str = "unavailable") -> dict | None:
        """Answer a question from a paired device. ``human``: "its_me", "not_me" or "none" (not tapped yet)."""
        try:
            q = hs.parse(query.payload, "query")
        except ValueError:
            return None
        key = self.device.peers.get(q["from"])
        if q["to"] != self.device.device_id or key is None or not hs.verify(key, query.payload, query.signature) or not hs.fresh(q["ts"]):
            return None                                    # not from someone this device paired with: stay silent
        reply = self.device.sign({"v": hs.PROTOCOL_VERSION, "kind": "attestation", "from": self.device.device_id, "to": q["from"],
                                  "nonce": q["nonce"], "ts": hs.now_ms(), "device_state": hs.DeviceState(device_state).value,
                                  "human": hs.Human(human).value})
        return self._ok(self.http.post("/v1/handshake/answer", json=reply.to_json()))

    def delete_everything(self) -> dict:
        """Erase this device and all data stored for it on the server."""
        return self._ok(self.http.delete("/v1/devices/me"))
