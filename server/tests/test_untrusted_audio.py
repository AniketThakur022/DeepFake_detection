"""Uploads are untrusted: real voice-note formats must decode, playlists must not, and nothing may run away."""
import subprocess

import numpy as np
import pytest

from conftest import ADMIN_KEY, speechlike, wav_bytes
from vaanikavach.audio import load_audio

H = {"X-API-Key": ADMIN_KEY}


def encode(tmp_path, name, *args, seconds=3.0):
    """Encode a speech-like signal with ffmpeg and return the file's bytes."""
    src = tmp_path / "src.wav"
    src.write_bytes(wav_bytes(speechlike(seconds=seconds)))
    out = tmp_path / name
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(src), *args, str(out)], check=True)
    return out.read_bytes()


@pytest.mark.parametrize("name,args", [
    ("note.mp3", ["-c:a", "libmp3lame", "-b:a", "32k"]),
    ("note.m4a", ["-c:a", "aac", "-b:a", "32k"]),                               # index ("moov") at the END of the file
    ("note.ogg", ["-c:a", "libopus", "-b:a", "16k", "-ar", "16000"]),            # WhatsApp-style voice note
    ("note.webm", ["-c:a", "libopus", "-b:a", "16k", "-ar", "16000"]),           # browser MediaRecorder
    ("note.aac", ["-c:a", "aac", "-b:a", "32k", "-f", "adts"]),
    ("note.3gp", ["-c:a", "aac", "-b:a", "24k", "-ar", "16000"]),
    ("note.flac", ["-c:a", "flac"]),
])
def test_common_voice_note_formats_decode(tmp_path, name, args):
    try:
        data = encode(tmp_path, name, *args)
    except subprocess.CalledProcessError:
        pytest.skip(f"this ffmpeg build cannot encode {name}")
    wav = load_audio(data)
    assert abs(len(wav) / 16_000 - 3.0) < 0.25 and float(np.std(wav)) > 0.01


def test_amr_voice_note_decodes(tmp_path):
    """AMR-NB, the format of older phone recorders (encoded here with sox, as in the codec simulation)."""
    src, out = tmp_path / "src.wav", tmp_path / "note.amr"
    src.write_bytes(wav_bytes(speechlike(seconds=3.0)))
    try:
        subprocess.run(["sox", str(src), "-r", "8000", "-c", "1", "-t", "amr-nb", "-C", "7", str(out)], check=True, capture_output=True)
    except (subprocess.CalledProcessError, FileNotFoundError):
        pytest.skip("sox with AMR-NB support is not installed")
    wav = load_audio(out.read_bytes())
    assert abs(len(wav) / 16_000 - 3.0) < 0.25 and float(np.std(wav)) > 0.01


def test_playlists_cannot_make_the_server_open_urls_or_files(tmp_path, client):
    secret = tmp_path / "secret.wav"
    secret.write_bytes(wav_bytes(speechlike()))
    attacks = {
        "hls to a local file": f"#EXTM3U\n#EXT-X-TARGETDURATION:10\n#EXTINF:10.0,\nfile://{secret}\n#EXT-X-ENDLIST\n",
        "hls to a url": "#EXTM3U\n#EXT-X-TARGETDURATION:10\n#EXTINF:10.0,\nhttp://127.0.0.1:9/x.ts\n#EXT-X-ENDLIST\n",
        "concat script": f"ffconcat version 1.0\nfile '{secret}'\n",
    }
    for name, text in attacks.items():
        with pytest.raises(ValueError):
            load_audio(text.encode())
        r = client.post("/v1/analyze", headers=H, files={"file": ("a.m3u8", text.encode(), "audio/mpegurl")})
        assert r.status_code == 415, name


def test_compressed_silence_cannot_exhaust_memory(tmp_path, make_client):
    """An hour of digital silence is a tiny FLAC or MP3; decoding must stop at the server's limit."""
    src = tmp_path / "hour.flac"
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "anullsrc=r=16000:cl=mono", "-t", "3600", "-c:a", "flac", str(src)], check=True)
    data = src.read_bytes()
    assert len(data) < 2_000_000                                                    # about 58 M samples in under 2 MB
    assert len(load_audio(data, max_seconds=10)) == 11 * 16_000                     # stopped just past the limit
    mp3 = tmp_path / "hour.mp3"
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(src), "-c:a", "libmp3lame", "-b:a", "8k", str(mp3)], check=True)
    n = len(load_audio(mp3.read_bytes(), max_seconds=10))
    assert 10.9 * 16_000 <= n <= 11.1 * 16_000                                      # the ffmpeg path stops too
    c = make_client(VK_MAX_AUDIO_SECONDS="10")
    assert c.post("/v1/analyze", headers=H, files={"file": ("a.flac", data, "audio/flac")}).status_code == 413


def test_video_and_garbage_are_handled(tmp_path, client):
    assert client.post("/v1/analyze", headers=H, files={"file": ("x.bin", bytes(range(256)) * 400, "application/octet-stream")}).status_code == 415
    # a video file: only its audio track is read
    src = tmp_path / "src.wav"
    src.write_bytes(wav_bytes(speechlike(seconds=3.0)))
    out = tmp_path / "clip.mp4"
    try:
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "color=c=black:s=64x64:r=5", "-i", str(src), "-shortest",
                        "-c:v", "mpeg4", "-c:a", "aac", str(out)], check=True)
    except subprocess.CalledProcessError:
        pytest.skip("this ffmpeg build cannot make the test video")
    assert abs(len(load_audio(out.read_bytes())) / 16_000 - 3.0) < 0.3
