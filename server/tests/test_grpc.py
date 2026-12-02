"""gRPC interface: API-key authentication, per-tenant policy, limits (stand-in detector)."""
import grpc
import numpy as np
import pytest

from conftest import ADMIN_KEY, speechlike, wav_bytes

KEY = (("x-api-key", ADMIN_KEY),)


@pytest.fixture
def stub(client):                      # ``client`` gives a fresh database, the bootstrap admin key and the fake engine
    from vaanikavach.grpc_gen import vaanikavach_pb2_grpc as pb_grpc
    from vaanikavach.grpc_server import serve

    server = serve(port=50761, block=False)
    channel = grpc.insecure_channel("127.0.0.1:50761")
    yield pb_grpc.VoiceIntegrityStub(channel)
    channel.close()
    server.stop(0)


def test_api_key_is_required(stub):
    from vaanikavach.grpc_gen import vaanikavach_pb2 as pb

    for meta in (None, (("x-api-key", "vk_admin_wrong"),)):
        with pytest.raises(grpc.RpcError) as err:
            stub.Analyze(pb.AnalyzeRequest(audio=wav_bytes(speechlike())), metadata=meta)
        assert err.value.code() == grpc.StatusCode.UNAUTHENTICATED
    with pytest.raises(grpc.RpcError) as err:
        list(stub.StreamAnalyze(iter([pb.AudioChunk(pcm16=b"\0" * 3200)])))
    assert err.value.code() == grpc.StatusCode.UNAUTHENTICATED


def test_analyze_and_stream(stub, client, engine, admin):
    from vaanikavach.grpc_gen import vaanikavach_pb2 as pb

    engine.text = "तुरंत पैसे भेजो"
    x = speechlike(seconds=5.0, bright=0.5)
    r = stub.Analyze(pb.AnalyzeRequest(audio=wav_bytes(x), channel="as_is", use_asr=True), metadata=KEY)
    assert len(r.windows) == 4 and r.decision.tier == "high" and abs(r.duration_s - 5.0) < 0.01
    assert set(r.keywords) == {"money", "urgency"} and "supervisor" in r.decision.action          # tenant default = enterprise

    r = stub.Analyze(pb.AnalyzeRequest(audio=wav_bytes(speechlike(seconds=5.0)), channel="gsm"), metadata=KEY)
    assert r.decision.tier == "low" and len(r.keywords) == 0

    pcm = (x * 32767).astype(np.int16)
    events = list(stub.StreamAnalyze((pb.AudioChunk(pcm16=pcm[i:i + 4000].tobytes()) for i in range(0, len(pcm), 4000)), metadata=KEY))
    assert [e.final for e in events] == [False] * 4 + [True] and events[-1].decision.tier == "high"
    # the calls were logged for this tenant, features only
    ev = client.get("/v1/events", headers=admin).json()
    assert [e["kind"] for e in ev] == ["stream", "analysis", "analysis"] and all(e["via"] == "grpc" for e in ev)


def test_stored_policy_applies(stub, client, admin):
    from vaanikavach.grpc_gen import vaanikavach_pb2 as pb

    x = wav_bytes(speechlike(seconds=3.0, bright=0.1))
    base = stub.Analyze(pb.AnalyzeRequest(audio=x), metadata=KEY).decision
    assert base.tier == "low" and 0 < base.risk < 40
    client.put("/v1/policy", headers=admin, json={"medium": base.risk - 1, "high": base.risk + 1})
    assert stub.Analyze(pb.AnalyzeRequest(audio=x), metadata=KEY).decision.tier == "medium"
    assert stub.Analyze(pb.AnalyzeRequest(audio=x, medium=base.risk - 2, high=base.risk - 1), metadata=KEY).decision.tier == "high"
    with pytest.raises(grpc.RpcError) as err:
        stub.Analyze(pb.AnalyzeRequest(audio=x, medium=90, high=20), metadata=KEY)
    assert err.value.code() == grpc.StatusCode.INVALID_ARGUMENT


def test_bad_requests_are_rejected(stub):
    from vaanikavach.grpc_gen import vaanikavach_pb2 as pb

    for req in (pb.AnalyzeRequest(audio=b"not audio"), pb.AnalyzeRequest(audio=wav_bytes(speechlike()), channel="nope"),
                pb.AnalyzeRequest(audio=wav_bytes(speechlike(seconds=0.2)))):
        with pytest.raises(grpc.RpcError) as err:
            stub.Analyze(req, metadata=KEY)
        assert err.value.code() == grpc.StatusCode.INVALID_ARGUMENT
