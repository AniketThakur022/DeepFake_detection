"""Minimal Python SDK for the VaaniKavach REST API (standard library + httpx).

    from vaanikavach.sdk import Client
    vk = Client("http://localhost:8000")
    result = vk.analyze("call.wav", channel="amr_nb")
    print(result["decision"]["tier"], result["decision"]["action"])
"""
from __future__ import annotations

from pathlib import Path

import httpx


class Client:
    def __init__(self, base_url: str = "http://localhost:8000", timeout: float = 300.0) -> None:
        self.http = httpx.Client(base_url=base_url.rstrip("/"), timeout=timeout)

    def health(self) -> dict:
        return self._ok(self.http.get("/v1/health"))

    def analyze(self, audio: str | Path | bytes, *, channel: str = "as_is", number: str = "unknown",
                mode: str = "consumer", keywords: bool = True, medium: float = 40.0, high: float = 70.0) -> dict:
        """Score a recording. ``number``: "unknown", "known" or "contact:<name>"."""
        data = audio if isinstance(audio, bytes) else Path(audio).read_bytes()
        return self._ok(self.http.post("/v1/analyze", files={"file": ("audio", data)},
                                       data={"channel": channel, "number": number, "mode": mode,
                                             "use_asr": str(keywords).lower(), "medium": medium, "high": high}))

    def enrol_contact(self, name: str, audio: str | Path | bytes) -> dict:
        data = audio if isinstance(audio, bytes) else Path(audio).read_bytes()
        return self._ok(self.http.post("/v1/contacts", files={"file": ("audio", data)}, data={"name": name}))

    def verify_caller(self, contact: str, origin: str = "unknown_number") -> dict:
        """Run the Pehchaan Handshake with a protected contact's phone."""
        return self._ok(self.http.post("/v1/handshake/query", json={"contact": contact, "origin": origin}))

    def events(self) -> list[dict]:
        return self._ok(self.http.get("/v1/events"))

    @staticmethod
    def _ok(r: httpx.Response):
        if r.status_code >= 400:
            raise RuntimeError(f"VaaniKavach API error {r.status_code}: {r.text[:300]}")
        return r.json()
