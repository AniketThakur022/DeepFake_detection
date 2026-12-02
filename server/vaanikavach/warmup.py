"""Download (on first run) and load every model, then score one window with each.

    python -m vaanikavach.warmup            # detector + speaker model + speech recognisers
    python -m vaanikavach.warmup --no-asr   # skip the speech recognisers

Run once after installing, or as a start-up job in a container, so that the first real
request does not wait for several GB of downloads.
"""
from __future__ import annotations

import argparse
import json

from .api.engine import Engine
from .settings import get_settings


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="python -m vaanikavach.warmup", description=__doc__.split("\n")[0])
    ap.add_argument("--no-asr", action="store_true", help="skip the speech recognisers used for keyword spotting")
    a = ap.parse_args(argv)
    asr = get_settings().enable_asr and not a.no_asr
    print(json.dumps({"models_ready": True, **Engine().warm_up(asr=asr)}))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
