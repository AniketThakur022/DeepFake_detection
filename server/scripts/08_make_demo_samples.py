"""Build the small set of demo clips bundled with the server.

Sources and licences (also written to vaanikavach/assets/samples/README.md):
  * ASVspoof 2019 LA eval (ODC-By; speech from VCTK, CC BY 4.0): one speaker's
    genuine utterances and spoofed (cloned / converted) utterances of the SAME
    speaker - used for the "enrol a contact, then receive a clone" demo.
  * FLEURS (CC BY 4.0): genuine Hindi and Marathi read speech.
  * Scam-script clips synthesised here with Kokoro-82M (Apache 2.0; Hindi and
    English) and the Piper mr_IN "google" voice (OpenSLR 64 data, CC BY-SA 4.0).
    These use built-in TTS voices; no real person is cloned.
"""
from __future__ import annotations

import sys
from pathlib import Path as _P

sys.path.insert(0, str(_P(__file__).resolve().parents[1]))  # run from anywhere

import csv
import json
import random
from collections import defaultdict
from pathlib import Path

import numpy as np
import soundfile as sf

from vaanikavach.audio import _resample, load_audio
from vaanikavach.config import DATA_DIR, SAMPLE_RATE
from vaanikavach.telephony import rms_normalise

OUT = Path(__file__).resolve().parents[1] / "vaanikavach" / "assets" / "samples"
SCRIPTS = {
    "hi": "मम्मी, मैं बोल रहा हूँ। मेरा एक्सीडेंट हो गया है, मैं अस्पताल में हूँ। मुझे तुरंत पचास हज़ार रुपये भेजो। यह मेरे दोस्त का नंबर है, किसी को मत बताना।",
    "mr": "आई, मी बोलतोय. माझा अपघात झाला आहे, मी रुग्णालयात आहे. मला ताबडतोब पन्नास हजार रुपये पाठव. हा माझ्या मित्राचा नंबर आहे, कोणाला सांगू नको.",
    "en": "Hello, I am calling from your bank's fraud department. Your account will be blocked today. "
          "Please share the OTP you just received, right now, to verify your identity.",
}


def write(name: str, wav: np.ndarray) -> float:
    sf.write(OUT / name, rms_normalise(wav, -23.0), SAMPLE_RATE, subtype="PCM_16")
    return round(len(wav) / SAMPLE_RATE, 1)


def cat(paths: list[str], gap_s: float = 0.25) -> np.ndarray:
    gap = np.zeros(int(gap_s * SAMPLE_RATE), np.float32)
    parts = []
    for p in paths:
        parts += [rms_normalise(load_audio(p)), gap]
    return np.concatenate(parts[:-1])


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    rows = list(csv.DictReader(open(DATA_DIR / "manifest.tsv", encoding="utf8"), delimiter="\t"))
    rng = random.Random(11)
    index = []

    # --- one ASVspoof eval speaker with enough genuine and spoofed utterances
    by_spk = defaultdict(lambda: {"bona": [], "spoof": []})
    for r in rows:
        if r["group"] == "asv_eval":
            by_spk[r["speaker"]]["bona" if r["label"] == "0" else "spoof"].append(r)
    spk = max(by_spk, key=lambda s: min(len(by_spk[s]["bona"]), len(by_spk[s]["spoof"])))
    bona = sorted(by_spk[spk]["bona"], key=lambda r: r["clip_id"])
    spoof = sorted(by_spk[spk]["spoof"], key=lambda r: r["clip_id"])
    d = write("genuine_en_enrol.wav", cat([r["path"] for r in bona[:4]]))
    index.append(dict(file="genuine_en_enrol.wav", title="English · genuine speaker (enrolment clip)", truth="genuine", enrol=True,
                      description=f"{d} s, four genuine utterances of ASVspoof speaker {spk}", source="ASVspoof 2019 LA eval (ODC-By / VCTK CC BY 4.0)"))
    d = write("genuine_en_call.wav", cat([r["path"] for r in bona[4:7]]))
    index.append(dict(file="genuine_en_call.wav", title="English · the same speaker, genuine", truth="genuine", enrol=False,
                      description=f"{d} s, other genuine utterances of speaker {spk}", source="ASVspoof 2019 LA eval"))
    rng.shuffle(spoof)
    attacks = sorted({r["system"] for r in spoof[:3]})
    d = write("clone_en_call.wav", cat([r["path"] for r in spoof[:3]]))
    index.append(dict(file="clone_en_call.wav", title="English · CLONE of that speaker", truth="synthetic (voice clone)", enrol=False,
                      description=f"{d} s, spoofed utterances of speaker {spk} (attacks {', '.join(attacks)})", source="ASVspoof 2019 LA eval"))

    # --- genuine Hindi and Marathi
    for lang, name in (("hi", "Hindi"), ("mr", "Marathi")):
        cands = sorted((r for r in rows if r["group"] == f"real_{lang}"), key=lambda r: r["clip_id"])
        r = cands[rng.randrange(len(cands))]
        wav = load_audio(r["path"])[: 9 * SAMPLE_RATE]
        d = write(f"genuine_{lang}.wav", wav)
        index.append(dict(file=f"genuine_{lang}.wav", title=f"{name} · genuine read speech", truth="genuine", enrol=True,
                          description=f"{d} s, FLEURS test recording ({r['gender'] or 'speaker'})", source="FLEURS (CC BY 4.0)"))

    # --- synthetic scam scripts
    from kokoro import KPipeline
    for lang, code, voice, title in (("hi", "h", "hm_omega", "Hindi · synthetic 'accident' scam call"),
                                     ("en", "a", "af_heart", "English · synthetic 'bank OTP' scam call")):
        pipe = KPipeline(lang_code=code, repo_id="hexgrad/Kokoro-82M")
        wav = np.concatenate([np.asarray(a, dtype=np.float32) for _, _, a in pipe(SCRIPTS[lang], voice=voice)])
        d = write(f"synthetic_{lang}_scam.wav", _resample(wav, 24_000, SAMPLE_RATE))
        index.append(dict(file=f"synthetic_{lang}_scam.wav", title=title, truth="synthetic (TTS, built-in voice)", enrol=False,
                          description=f"{d} s, Kokoro-82M voice {voice}; asks for money / OTP urgently", source="generated with Kokoro-82M (Apache 2.0)"))
    from huggingface_hub import hf_hub_download
    from piper import PiperVoice, SynthesisConfig
    key = "mr/mr_IN/google/medium/mr_IN-google-medium"
    onnx = hf_hub_download("rhasspy/piper-voices", key + ".onnx")
    hf_hub_download("rhasspy/piper-voices", key + ".onnx.json")
    v = PiperVoice.load(onnx)
    wav = np.concatenate([c.audio_float_array for c in v.synthesize(SCRIPTS["mr"], syn_config=SynthesisConfig(speaker_id=8))])
    d = write("synthetic_mr_scam.wav", _resample(wav.astype(np.float32), v.config.sample_rate, SAMPLE_RATE))
    index.append(dict(file="synthetic_mr_scam.wav", title="Marathi · synthetic 'accident' scam call", truth="synthetic (TTS, built-in voice)", enrol=False,
                      description=f"{d} s, Piper mr_IN voice; asks for money urgently", source="generated with Piper mr_IN-google (OpenSLR 64, CC BY-SA 4.0)"))

    (OUT / "samples.json").write_text(json.dumps(index, ensure_ascii=False, indent=2), encoding="utf8")
    (OUT / "README.md").write_text(
        "# Demo clips\n\n" + "\n".join(f"- `{s['file']}`: {s['title']}. {s['description']}. Source: {s['source']}." for s in index) +
        "\n\nASVspoof 2019: Wang et al., Computer Speech & Language 64 (2020), https://datashare.ed.ac.uk/handle/10283/3336 (ODC-By).\n"
        "FLEURS: Conneau et al., https://huggingface.co/datasets/google/fleurs (CC BY 4.0).\n"
        "The synthetic clips use built-in TTS voices; no real person's voice was cloned to make them.\n", encoding="utf8")
    for s in index:
        print(s["file"], "-", s["description"])


if __name__ == "__main__":
    main()
