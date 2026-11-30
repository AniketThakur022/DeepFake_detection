import sys
from pathlib import Path

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))


@pytest.fixture(scope="session")
def tone_speechlike():
    """Two seconds of a harmonic, amplitude-modulated signal: enough structure for codecs and Praat."""
    sr = 16_000
    t = np.arange(2 * sr) / sr
    f0 = 140 + 20 * np.sin(2 * np.pi * 2.5 * t)
    phase = 2 * np.pi * np.cumsum(f0) / sr
    x = sum(np.sin(k * phase) / k for k in range(1, 12))
    env = 0.55 + 0.45 * np.sin(2 * np.pi * 3.0 * t) ** 2
    return (0.2 * x * env / np.max(np.abs(x))).astype(np.float32)
