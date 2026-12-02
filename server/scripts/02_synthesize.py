"""Generate synthetic speech for the bootstrap Indic set with open TTS models.

No real person's voice is cloned here. Each system speaks with its own built-in
voices, using the first words of FLEURS sentences as text:

* mms    - Meta MMS-TTS (VITS), CC BY-NC 4.0          facebook/mms-tts-{hin,mar,tel}
* piper  - Piper voices (VITS, ONNX), MIT repository  rhasspy/piper-voices
* kokoro - Kokoro-82M (StyleTTS2-based), Apache 2.0   hexgrad/Kokoro-82M (Hindi only)

Output: 16 kHz mono wav files plus a TSV manifest per system under
$VK_DATA/synth/<system>/.
"""
from __future__ import annotations

import sys
from pathlib import Path as _P

sys.path.insert(0, str(_P(__file__).resolve().parents[1]))  # run from anywhere

import argparse
import csv
import random
import time
from pathlib import Path

import numpy as np
import soundfile as sf

from vaanikavach.audio import _resample
from vaanikavach.config import DATA_DIR, SAMPLE_RATE

LANGS = {"hi_in": "hin", "mr_in": "mar", "te_in": "tel"}
PIPER_VOICES = {
    "hi_in": ["hi/hi_IN/pratham/medium/hi_IN-pratham-medium", "hi/hi_IN/priyamvada/medium/hi_IN-priyamvada-medium",
              "hi/hi_IN/rohan/medium/hi_IN-rohan-medium"],
    "mr_in": ["mr/mr_IN/google/medium/mr_IN-google-medium"],
    "te_in": ["te/te_IN/maya/medium/te_IN-maya-medium", "te/te_IN/padmavathi/medium/te_IN-padmavathi-medium",
              "te/te_IN/venkatesh/medium/te_IN-venkatesh-medium"],
}
KOKORO_VOICES = ["hf_alpha", "hf_beta", "hm_omega", "hm_psi"]
# how many sentences to speak per (language, split) for each system
PLAN = {
    # MMS (PyTorch VITS) takes 1.5-4 s per clip on a 4-core CPU, so it gets fewer clips than Piper
    "mms": {("hi_in", "train"): 400, ("mr_in", "train"): 250, ("hi_in", "dev"): 40, ("mr_in", "dev"): 40,
            ("hi_in", "test"): 100, ("mr_in", "test"): 100, ("te_in", "test"): 80},
    "piper": {("hi_in", "train"): 750, ("mr_in", "train"): 750, ("hi_in", "dev"): 100, ("mr_in", "dev"): 100,
              ("hi_in", "test"): 375, ("mr_in", "test"): 250, ("te_in", "test"): 210},
    "kokoro": {("hi_in", "test"): 400},
}


def sentences(lang: str, split: str, n: int, seed: int) -> list[tuple[str, str]]:
    """(sentence id, first 6-10 words) for ``n`` distinct FLEURS sentences."""
    rows = csv.reader(open(DATA_DIR / "fleurs" / lang / f"{split}.tsv", encoding="utf8"), delimiter="\t",
                      quoting=csv.QUOTE_NONE)
    uniq = {}
    for r in rows:
        uniq.setdefault(r[0], r[2])
    rng = random.Random(f"{lang}{split}{seed}")
    ids = sorted(uniq)
    rng.shuffle(ids)
    out = []
    for i in range(n):
        sid = ids[i % len(ids)]
        words = uniq[sid].replace('"', "").split()
        k = rng.randint(6, 10)
        start = 0 if i < len(ids) else rng.randint(0, max(0, len(words) - k))  # reuse: take another part
        out.append((sid, " ".join(words[start:start + k])))
    return out


class MMS:
    def __init__(self) -> None:
        self.cache: dict = {}

    def speak(self, lang: str, text: str, rng: random.Random) -> tuple[np.ndarray, str]:
        import torch
        from transformers import VitsModel, VitsTokenizer

        if lang not in self.cache:
            name = f"facebook/mms-tts-{LANGS[lang]}"
            self.cache[lang] = (VitsTokenizer.from_pretrained(name), VitsModel.from_pretrained(name).eval())
        tok, model = self.cache[lang]
        model.speaking_rate = rng.uniform(0.9, 1.1)
        model.noise_scale = rng.uniform(0.5, 0.8)
        torch.manual_seed(rng.randint(0, 2 ** 31))
        with torch.inference_mode():
            wav = model(**tok(text, return_tensors="pt")).waveform[0].numpy()
        return _resample(wav, model.config.sampling_rate, SAMPLE_RATE), f"mms-{LANGS[lang]}"


class Piper:
    def __init__(self) -> None:
        self.cache: dict = {}

    def _voice(self, key: str):
        from huggingface_hub import hf_hub_download
        from piper import PiperVoice

        if key not in self.cache:
            onnx = hf_hub_download("rhasspy/piper-voices", key + ".onnx")
            hf_hub_download("rhasspy/piper-voices", key + ".onnx.json")
            self.cache[key] = PiperVoice.load(onnx)
        return self.cache[key]

    def speak(self, lang: str, text: str, rng: random.Random, voice_index: int = 0,
              held_out_ok: bool = True) -> tuple[np.ndarray, str]:
        """``held_out_ok=False`` (train/dev) keeps the last voice of each language, and the
        upper 40% of speaker ids of multi-speaker voices, unseen until the test split."""
        from piper import SynthesisConfig

        keys = PIPER_VOICES[lang]
        if not held_out_ok and len(keys) > 1:
            keys = keys[:-1]
        key = keys[voice_index % len(keys)]
        voice = self._voice(key)
        n_spk = voice.config.num_speakers or 1
        if n_spk > 1:
            seen = max(1, int(n_spk * 0.6))
            spk = rng.randrange(n_spk if held_out_ok else seen)
        else:
            spk = None
        cfg = SynthesisConfig(speaker_id=spk, length_scale=rng.uniform(0.9, 1.1), noise_scale=rng.uniform(0.5, 0.8))
        chunks = [c.audio_float_array for c in voice.synthesize(text, syn_config=cfg)]
        wav = np.concatenate(chunks).astype(np.float32)
        name = key.split("/")[-1].replace("-medium", "") + (f"-spk{spk}" if spk is not None else "")
        return _resample(wav, voice.config.sample_rate, SAMPLE_RATE), f"piper-{name}"


class Kokoro:
    def __init__(self) -> None:
        from kokoro import KPipeline

        self.pipe = KPipeline(lang_code="h", repo_id="hexgrad/Kokoro-82M")

    def speak(self, lang: str, text: str, rng: random.Random, voice_index: int = 0) -> tuple[np.ndarray, str]:
        v = KOKORO_VOICES[voice_index % 4]
        parts = [np.asarray(audio, dtype=np.float32) for _, _, audio in self.pipe(text, voice=v, speed=rng.uniform(0.9, 1.1))]
        return _resample(np.concatenate(parts), 24_000, SAMPLE_RATE), f"kokoro-{v}"


def run(system: str, limit: int | None, seed: int = 7) -> None:
    out_dir = DATA_DIR / "synth" / system
    out_dir.mkdir(parents=True, exist_ok=True)
    engine = {"mms": MMS, "piper": Piper, "kokoro": Kokoro}[system]()
    rng = random.Random(f"{system}{seed}")
    man_path = out_dir / "manifest.tsv"
    done = {r["file"] for r in csv.DictReader(open(man_path, encoding="utf8"), delimiter="\t")} if man_path.exists() else set()
    with open(man_path, "a", encoding="utf8", newline="") as fh:
        w = csv.writer(fh, delimiter="\t")
        if not done:
            w.writerow(["file", "lang", "split", "sentence_id", "system", "voice", "seconds", "text"])
        t0, n = time.time(), 0
        for (lang, split), count in PLAN[system].items():
            for i, (sid, text) in enumerate(sentences(lang, split, limit or count, seed)):
                name = f"{system}_{lang}_{split}_{i:04d}.wav"
                kwargs = {} if system == "mms" else {"voice_index": i}
                if system == "piper":
                    kwargs["held_out_ok"] = split == "test"
                if name in done:
                    rng.random()
                    continue
                try:
                    wav, voice = engine.speak(lang, text, rng, **kwargs)
                except Exception as e:  # a sentence the front-end cannot handle: skip, do not fake it
                    print("skip", name, type(e).__name__, str(e)[:80], flush=True)
                    continue
                if len(wav) < SAMPLE_RATE:  # under 1 s: unusable
                    continue
                sf.write(out_dir / name, wav, SAMPLE_RATE, subtype="PCM_16")
                w.writerow([name, lang, split, sid, system, voice, f"{len(wav) / SAMPLE_RATE:.2f}", text])
                n += 1
                if n % 100 == 0:
                    fh.flush()
                    print(f"{system}: {n} clips, {(time.time() - t0) / n:.2f} s/clip", flush=True)
    print(f"{system}: finished, {n} new clips", flush=True)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("system", choices=["mms", "piper", "kokoro"])
    ap.add_argument("--limit", type=int, default=None, help="clips per (language, split), for smoke tests")
    a = ap.parse_args()
    run(a.system, a.limit)
