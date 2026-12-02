"""gRPC front-end for contact-centre media gateways (same engine, keys and policy as the REST API).

Run:  python -m vaanikavach.grpc_server --host 0.0.0.0 --port 50051

Every call must carry an API key in the ``x-api-key`` metadata entry. The key's tenant
decides which policy applies and where the (feature-only) event is logged. Contacts, pairing
and the handshake are REST-only.

The server speaks plain HTTP/2: put it behind a TLS-terminating proxy (the bundled Caddy
configuration does this), or pass --tls-cert / --tls-key.
"""
from __future__ import annotations

import argparse
import dataclasses
import logging
from concurrent import futures

import grpc
import numpy as np

from . import db, ratelimit, security
from .api import common
from .api.engine import decision_for, get_engine, keywords_for
from .audio import load_audio, speech_ratio
from .config import HOP_S, SAMPLE_RATE, WINDOW_S
from .detector import EMA_ALPHA, MIN_SPEECH
from .grpc_gen import vaanikavach_pb2 as pb
from .grpc_gen import vaanikavach_pb2_grpc as pb_grpc
from .settings import get_settings
from .telephony import CONDITIONS, apply_codec

log = logging.getLogger("vaanikavach.grpc")


def _decision(d: dict) -> pb.Decision:
    return pb.Decision(audio_risk=d["audio_risk"], risk=d["risk"], tier=d["tier"], action=d["action"],
                       pre_transaction_warning=d["pre_transaction_warning"], reasons=d["reasons"])


class VoiceIntegrity(pb_grpc.VoiceIntegrityServicer):
    def _auth(self, context) -> security.Principal:
        meta = dict(context.invocation_metadata())
        with db.session() as s:
            p = security._lookup(s, meta.get("x-api-key"), None)
        if p is None:
            context.abort(grpc.StatusCode.UNAUTHENTICATED, "missing or invalid API key (metadata: x-api-key)")
        if not ratelimit.limiter().hit(f"{p.kind}:{p.id}", get_settings().rate_per_minute, 60):
            context.abort(grpc.StatusCode.RESOURCE_EXHAUSTED, "rate limit exceeded")
        return p

    @staticmethod
    def _policy(p, medium: float, high: float, mode: str, context):
        with db.session() as s:
            pol = common.load_policy(s, p)
        over = {k: v for k, v in (("medium", medium), ("high", high), ("mode", mode)) if v}
        if over:
            try:
                pol = common.validate_policy({**dataclasses.asdict(pol), **over})
            except Exception as e:          # HTTPException from the shared validator
                context.abort(grpc.StatusCode.INVALID_ARGUMENT, str(getattr(e, "detail", e)))
        return pol

    def Analyze(self, request, context):
        p = self._auth(context)
        cfg = get_settings()
        channel = request.channel or "as_is"
        if channel not in ("as_is", *CONDITIONS):
            context.abort(grpc.StatusCode.INVALID_ARGUMENT, f"unknown channel '{channel}'")
        if len(request.audio) > cfg.max_upload_mb * 1024 * 1024:
            context.abort(grpc.StatusCode.INVALID_ARGUMENT, f"audio is larger than {cfg.max_upload_mb:g} MB")
        try:
            wav = load_audio(request.audio, SAMPLE_RATE, cfg.max_audio_seconds)
        except Exception as e:
            log.info("upload rejected: %s", str(e)[:300])
            context.abort(grpc.StatusCode.INVALID_ARGUMENT, "could not decode audio: the file is damaged or not a supported audio format")
        if not SAMPLE_RATE // 2 <= len(wav) <= cfg.max_audio_seconds * SAMPLE_RATE:
            context.abort(grpc.StatusCode.INVALID_ARGUMENT, f"audio must be between 0.5 s and {cfg.max_audio_seconds:g} s long")
        policy = self._policy(p, request.medium, request.high, request.mode, context)
        if channel not in ("as_is", "clean"):
            wav = apply_codec(wav, channel)
        res = get_engine().detector.analyze(wav)
        kw = keywords_for(wav, None, False)["categories"] if request.use_asr else {}
        d = decision_for(res["summary"]["audio_risk"], kw, policy, unknown_number=(request.number or "unknown") == "unknown",
                         voice_match=None, handshake_verdict=None)
        common.ANALYSES.labels("grpc_recording", d["tier"]).inc()
        with db.session() as s:
            common.log_event(s, p, "analysis", risk=d["risk"], tier=d["tier"], audio_risk=d["audio_risk"], keywords=sorted(kw),
                             channel=channel, seconds=res["summary"]["duration_s"], via="grpc")
        wins = [pb.WindowScore(start_s=w.start_s, scored=w.scored, risk=w.risk or 0.0, smoothed_risk=w.smoothed_risk or 0.0,
                               spectral=w.spectral or 0.0, prosody=w.prosody or 0.0) for w in res["windows"]]
        return pb.AnalyzeReply(windows=wins, decision=_decision(d), duration_s=res["summary"]["duration_s"],
                               keywords={c: pb.KeywordList(entries=w) for c, w in kw.items()})

    def StreamAnalyze(self, request_iterator, context):
        p = self._auth(context)
        det = get_engine().detector
        max_samples = int(get_settings().max_audio_seconds * SAMPLE_RATE)
        buf = np.zeros(0, np.float32)
        n_win, hop, nxt, ema, risks = int(WINDOW_S * SAMPLE_RATE), int(HOP_S * SAMPLE_RATE), 0, None, []
        number, policy = "unknown", None
        for i, chunk in enumerate(request_iterator):
            if i == 0:
                number = chunk.number or number
                policy = self._policy(p, 0, 0, chunk.mode, context)
            buf = np.concatenate([buf, np.frombuffer(chunk.pcm16, dtype=np.int16).astype(np.float32) / 32768.0])
            if len(buf) > max_samples:
                context.abort(grpc.StatusCode.OUT_OF_RANGE, "stream is longer than the server's limit")
            while len(buf) - nxt >= n_win:
                w = buf[nxt:nxt + n_win]
                scored = speech_ratio(w) >= MIN_SPEECH
                ws = pb.WindowScore(start_s=nxt / SAMPLE_RATE, scored=scored)
                ev = pb.RiskEvent(window=ws)
                if scored:
                    r = det.score_batch(w[None])
                    risk = float(r["risk"][0])
                    ema = risk if ema is None else EMA_ALPHA * risk + (1 - EMA_ALPHA) * ema
                    risks.append(risk)
                    ws.risk, ws.smoothed_risk = risk, ema
                    ws.spectral, ws.prosody = float(r["spectral"][0]), float(r["prosody"][0])
                    ev = pb.RiskEvent(window=ws, decision=_decision(decision_for(
                        ema, {}, policy, unknown_number=number == "unknown", voice_match=None, handshake_verdict=None)))
                yield ev
                nxt += hop
        if policy is None:
            policy = self._policy(p, 0, 0, "", context)
        final = decision_for(float(np.mean(risks)) if risks else None, {}, policy, unknown_number=number == "unknown",
                             voice_match=None, handshake_verdict=None)
        common.ANALYSES.labels("grpc_stream", final["tier"]).inc()
        with db.session() as s:
            common.log_event(s, p, "stream", risk=final["risk"], tier=final["tier"], audio_risk=final["audio_risk"], keywords=[],
                             seconds=round(len(buf) / SAMPLE_RATE, 1), via="grpc")
        yield pb.RiskEvent(decision=_decision(final), final=True)


def serve(port: int = 50051, host: str = "127.0.0.1", block: bool = True, tls_cert: str | None = None,
          tls_key: str | None = None) -> grpc.Server:
    cfg = get_settings()
    problems = cfg.validate()
    if problems:
        raise RuntimeError("refusing to start: " + "; ".join(problems))
    db.init_engine()
    with db.session() as s:
        security.bootstrap_admin(s)
    server = grpc.server(futures.ThreadPoolExecutor(max_workers=max(2, cfg.max_concurrent_analyses)),
                         options=[("grpc.max_receive_message_length", int(cfg.max_upload_mb * 1024 * 1024) + 65536)])
    pb_grpc.add_VoiceIntegrityServicer_to_server(VoiceIntegrity(), server)
    if tls_cert and tls_key:
        with open(tls_key, "rb") as k, open(tls_cert, "rb") as c:
            server.add_secure_port(f"{host}:{port}", grpc.ssl_server_credentials([(k.read(), c.read())]))
    else:
        server.add_insecure_port(f"{host}:{port}")
    server.start()
    log.info("gRPC listening on %s:%s", host, port)
    if cfg.preload_models:
        log.info("models ready: %s", get_engine().warm_up(asr=cfg.enable_asr))
    if block:
        server.wait_for_termination()
    return server


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--host", default="127.0.0.1")
    ap.add_argument("--port", type=int, default=50051)
    ap.add_argument("--tls-cert")
    ap.add_argument("--tls-key")
    a = ap.parse_args()
    serve(a.port, a.host, tls_cert=a.tls_cert, tls_key=a.tls_key)
