import io

import numpy as np
import pytest
import soundfile as sf

from vaanikavach.audio import load_audio, sliding_windows
from vaanikavach.telephony import (CONDITIONS, add_noise, add_reverb, apply_codec, packet_loss, rms_normalise,
                                   simulate_channel)


def test_load_audio_resamples_and_mixes_down(tone_speechlike):
    stereo = np.stack([tone_speechlike, tone_speechlike], axis=1)
    buf = io.BytesIO()
    sf.write(buf, np.repeat(stereo, 3, axis=0), 48_000, format="WAV")
    wav = load_audio(buf.getvalue())
    assert wav.ndim == 1 and wav.dtype == np.float32
    assert abs(len(wav) - len(tone_speechlike)) <= 2


def test_load_audio_rejects_garbage():
    with pytest.raises(ValueError):
        load_audio(b"this is not audio")


def test_sliding_windows_count_and_padding(tone_speechlike):
    five_s = np.tile(tone_speechlike, 3)[: 5 * 16_000]
    w = sliding_windows(five_s)
    assert [round(x.start_s) for x in w] == [0, 1, 2, 3]
    assert all(len(x.samples) == 32_000 for x in w)
    assert len(sliding_windows(five_s[:8_000])) == 1          # short clip -> one padded window


@pytest.mark.parametrize("codec", CONDITIONS)
def test_every_codec_keeps_length_and_band_limits(tone_speechlike, codec):
    out = apply_codec(tone_speechlike, codec)
    assert len(out) == len(tone_speechlike) and np.isfinite(out).all()
    if codec != "clean":                                       # narrow-band codecs remove energy above 4 kHz
        spec = np.abs(np.fft.rfft(out)) ** 2
        freqs = np.fft.rfftfreq(len(out), 1 / 16_000)
        assert spec[freqs > 4300].sum() / spec.sum() < 0.01


def test_packet_loss_rate_and_noise_snr(tone_speechlike):
    rng = np.random.default_rng(0)
    lost = packet_loss(np.ones(160_000, np.float32), 0.10, rng)
    assert 0.06 < (lost == 0).mean() < 0.14
    noisy = add_noise(tone_speechlike, 10.0, rng)
    snr = 10 * np.log10(np.mean(tone_speechlike ** 2) / np.mean((noisy - tone_speechlike) ** 2))
    assert abs(snr - 10.0) < 0.5


def test_rms_normalise_and_reverb(tone_speechlike):
    rng = np.random.default_rng(1)
    out = rms_normalise(tone_speechlike * 0.01)
    assert abs(20 * np.log10(np.sqrt(np.mean(out ** 2))) + 25.0) < 0.2
    assert len(add_reverb(tone_speechlike, 0.3, rng)) == len(tone_speechlike)
    assert np.abs(simulate_channel(tone_speechlike, "gsm", rng, loss_rate=0.05, snr_db=20)).max() <= 1.0
