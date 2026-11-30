"""gRPC interface tests (need a detector bundle, like the REST tests)."""
import io

import grpc
import numpy as np
import pytest
import soundfile as sf

from vaanikavach.config import MODEL_DIR

pytestmark = pytest.mark.skipif(not (MODEL_DIR / "detector.joblib").exists(), reason="no trained detector bundle")


@pytest.fixture(scope="module")
def stub():
    from vaanikavach.grpc_gen import vaanikavach_pb2_grpc as pb_grpc
    from vaanikavach.grpc_server import serve

    server = serve(port=50761, block=False)
    channel = grpc.insecure_channel("127.0.0.1:50761")
    yield pb_grpc.VoiceIntegrityStub(channel)
    channel.close()
    server.stop(0)


def test_analyze_and_stream(stub, tone_speechlike):
    from vaanikavach.grpc_gen import vaanikavach_pb2 as pb

    x = np.tile(tone_speechlike, 3)[: 5 * 16_000]
    buf = io.BytesIO()
    sf.write(buf, x, 16_000, format="WAV", subtype="PCM_16")
    r = stub.Analyze(pb.AnalyzeRequest(audio=buf.getvalue(), channel="gsm"))
    assert len(r.windows) == 4 and r.decision.tier in ("low", "medium", "high") and abs(r.duration_s - 5.0) < 0.01

    pcm = (x * 32767).astype(np.int16)
    events = list(stub.StreamAnalyze(pb.AudioChunk(pcm16=pcm[i:i + 4000].tobytes()) for i in range(0, len(pcm), 4000)))
    assert [e.final for e in events] == [False] * 4 + [True]
    assert events[-1].decision.tier in ("low", "medium", "high")


def test_bad_request_is_rejected(stub):
    from vaanikavach.grpc_gen import vaanikavach_pb2 as pb

    with pytest.raises(grpc.RpcError) as err:
        stub.Analyze(pb.AnalyzeRequest(audio=b"not audio"))
    assert err.value.code() == grpc.StatusCode.INVALID_ARGUMENT
