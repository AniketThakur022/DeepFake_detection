"""Command line: score one audio file.

    python -m vaanikavach recording.wav --channel amr_nb --keywords
"""
from __future__ import annotations

import argparse
import json

from .audio import load_audio
from .context import decide, spot_keywords, transcribe
from .detector import Detector
from .telephony import CONDITIONS, apply_codec


def main() -> None:
    ap = argparse.ArgumentParser(prog="vaanikavach", description="Synthetic-voice risk score for one recording")
    ap.add_argument("audio")
    ap.add_argument("--channel", default="as_is", choices=["as_is", *CONDITIONS[1:]], help="telephone codec to simulate first")
    ap.add_argument("--keywords", action="store_true", help="also run keyword spotting (loads speech recognisers)")
    ap.add_argument("--known-number", action="store_true", help="the call came from a known number")
    a = ap.parse_args()
    wav = load_audio(a.audio)
    if a.channel != "as_is":
        wav = apply_codec(wav, a.channel)
    res = Detector().analyze(wav)
    kw = spot_keywords(transcribe(wav)[0]) if a.keywords else {}
    risk = res["summary"]["audio_risk"]
    d = decide(risk if risk is not None else 0.0, kw, unknown_number=not a.known_number)
    print(json.dumps({"summary": res["summary"], "keywords": kw, "decision": d.to_json(),
                      "windows": [w.to_json() for w in res["windows"]]}, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
