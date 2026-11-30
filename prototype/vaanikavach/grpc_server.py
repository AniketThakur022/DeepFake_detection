"""gRPC front-end for the detection core (same engine as the REST / WebSocket API).

Run:  python -m vaanikavach.grpc_server --port 50051

The handshake and contact enrolment are REST-only in this prototype; gRPC covers
recording analysis and live streaming, which is what a contact-centre media
gateway needs.
"""
from __future__ import annotations

import argparse
from concurrent import futures

import grpc
import numpy as np

from .audio import load_audio, speech_ratio
from .config import HOP_S, SAMPLE_RATE, WINDOW_S
from .context import Policy, decide, spot_keywords, transcribe
from .detector import EMA_ALPHA, MIN_SPEECH, Detector
from .grpc_gen import vaanikavach_pb2 as pb
from .grpc_gen import vaanikavach_pb2_grpc as pb_grpc
from .telephony import CONDITIONS, apply_codec


def _decision(d) -> pb.Decision:
    return pb.Decision(audio_risk=d.audio_risk, risk=d.risk, tier=d.tier, action=d.action,
                       pre_transaction_warning=d.pre_transaction_warning, reasons=d.reasons)


class VoiceIntegrity(pb_grpc.VoiceIntegrityServicer):
    def __init__(self, detector: Detector | None = None) -> None:
        self.det = detector or Detector()

    def Analyze(self, request, context):
        channel = request.channel or "as_is"
        if channel not in ("as_is", *CONDITIONS):
            context.abort(grpc.StatusCode.INVALID_ARGUMENT, f"unknown channel '{channel}'")
        try:
            wav = load_audio(request.audio)
        except Exception as e:
            context.abort(grpc.StatusCode.INVALID_ARGUMENT, f"could not decode audio: {e}")
        if channel not in ("as_is", "clean"):
            wav = apply_codec(wav, channel)
        res = self.det.analyze(wav)
        kw = spot_keywords(transcribe(wav)[0]) if request.use_asr else {}
        policy = Policy(medium=request.medium or 40.0, high=request.high or 70.0, mode=request.mode or "consumer")
        risk = res["summary"]["audio_risk"]
        d = decide(risk if risk is not None else 0.0, kw, policy, unknown_number=(request.number or "unknown") == "unknown")
        wins = [pb.WindowScore(start_s=w.start_s, scored=w.scored, risk=w.risk or 0.0, smoothed_risk=w.smoothed_risk or 0.0,
                               spectral=w.spectral or 0.0, prosody=w.prosody or 0.0) for w in res["windows"]]
        return pb.AnalyzeReply(windows=wins, decision=_decision(d), duration_s=res["summary"]["duration_s"],
                               keywords={c: pb.KeywordList(entries=w) for c, w in kw.items()})

    def StreamAnalyze(self, request_iterator, context):
        buf = np.zeros(0, np.float32)
        n_win, hop, nxt, ema, risks = int(WINDOW_S * SAMPLE_RATE), int(HOP_S * SAMPLE_RATE), 0, None, []
        number, mode = "unknown", "consumer"
        for i, chunk in enumerate(request_iterator):
            if i == 0:
                number, mode = chunk.number or number, chunk.mode or mode
            buf = np.concatenate([buf, np.frombuffer(chunk.pcm16, dtype=np.int16).astype(np.float32) / 32768.0])
            while len(buf) - nxt >= n_win:
                w = buf[nxt:nxt + n_win]
                scored = speech_ratio(w) >= MIN_SPEECH
                ws = pb.WindowScore(start_s=nxt / SAMPLE_RATE, scored=scored)
                ev = pb.RiskEvent(window=ws)
                if scored:
                    r = self.det.score_batch(w[None])
                    risk = float(r["risk"][0])
                    ema = risk if ema is None else EMA_ALPHA * risk + (1 - EMA_ALPHA) * ema
                    risks.append(risk)
                    ws.risk, ws.smoothed_risk = risk, ema
                    ws.spectral, ws.prosody = float(r["spectral"][0]), float(r["prosody"][0])
                    ev = pb.RiskEvent(window=ws, decision=_decision(decide(ema, {}, Policy(mode=mode), unknown_number=number == "unknown")))
                yield ev
                nxt += hop
        final = decide(float(np.mean(risks)) if risks else 0.0, {}, Policy(mode=mode), unknown_number=number == "unknown")
        yield pb.RiskEvent(decision=_decision(final), final=True)


def serve(port: int = 50051, detector: Detector | None = None, block: bool = True) -> grpc.Server:
    server = grpc.server(futures.ThreadPoolExecutor(max_workers=4), options=[("grpc.max_receive_message_length", 32 * 1024 * 1024)])
    pb_grpc.add_VoiceIntegrityServicer_to_server(VoiceIntegrity(detector), server)
    server.add_insecure_port(f"127.0.0.1:{port}")
    server.start()
    if block:
        server.wait_for_termination()
    return server


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--port", type=int, default=50051)
    serve(ap.parse_args().port)
