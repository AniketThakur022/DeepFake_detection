"""Central configuration. Paths can be overridden with environment variables."""
from __future__ import annotations

import os
from pathlib import Path

PKG_DIR = Path(__file__).resolve().parent
PROTO_DIR = PKG_DIR.parent

# Large downloaded / generated data lives outside the git repository.
DATA_DIR = Path(os.environ.get("VK_DATA", PROTO_DIR / "data")).resolve()
# Small trained artefacts (classifier heads, calibration) are committed.
MODEL_DIR = Path(os.environ.get("VK_MODELS", PROTO_DIR / "models")).resolve()

SAMPLE_RATE = 16_000          # analysis sample rate (XLS-R and ECAPA expect 16 kHz)
WINDOW_S = 2.0                # sliding analysis window
HOP_S = 1.0                   # hop between windows
SSL_MODEL = "facebook/wav2vec2-xls-r-300m"
SSL_LAYERS = 9                # transformer layers kept (truncated encoder)
SPEAKER_MODEL = "speechbrain/spkrec-ecapa-voxceleb"
ASR_MODEL = os.environ.get("VK_ASR_MODEL", "small")  # faster-whisper size (English + language ID)
INDIC_ASR = {  # wav2vec2 CTC models from the open Vakyansh project (EkStep)
    "hi": "Harveenchadha/vakyansh-wav2vec2-hindi-him-4200",
    "mr": "Harveenchadha/vakyansh-wav2vec2-marathi-mrm-100",
}

# Risk tiers on the 0-100 scale (client-configurable through the API).
DEFAULT_THRESHOLDS = {"medium": 40.0, "high": 70.0}
