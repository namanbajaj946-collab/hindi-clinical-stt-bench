"""Create fake recordings so the whole pipeline can run with zero API cost.

Writes three 'speech' clips into audio/raw as 44.1 kHz STEREO sine tones --
deliberately NOT the benchmark format, so 02_validate_convert.py has real
conversion work to do -- plus a 12-second noise bed at data/noise/opd_bed.wav
(16 kHz mono hiss standing in for OPD crowd noise).

The clip names reuse SAMPLE sentence ids (a01, a02, e01) so the mock provider
can look their texts up. Real recordings will replace these files.

Run:  python tests/make_dummy_audio.py
"""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import numpy as np
import soundfile as sf

from src import common

CLIP_NAMES = ["s01_a01_clean.wav", "s01_a02_clean.wav", "s01_e01_clean.wav"]
SPEECH_RATE = 44100
NOISE_RATE = 16000


def sine(frequency: float, seconds: float, rate: int, amplitude: float = 0.3) -> np.ndarray:
    t = np.arange(int(seconds * rate)) / rate
    return amplitude * np.sin(2 * np.pi * frequency * t)


def main() -> None:
    print("make_dummy_audio: writing 3 fake clips and a fake noise bed ...")
    common.AUDIO_RAW.mkdir(parents=True, exist_ok=True)
    for i, name in enumerate(CLIP_NAMES):
        tone = sine(frequency=220.0 * (i + 1), seconds=2.5 + 0.5 * i, rate=SPEECH_RATE)
        stereo = np.stack([tone, tone], axis=1)
        sf.write(str(common.AUDIO_RAW / name), stereo, SPEECH_RATE, subtype="PCM_16")
        print(f"  audio/raw/{name}")

    rng = np.random.default_rng(42)  # seeded: every run writes identical bytes
    noise = 0.05 * rng.standard_normal(12 * NOISE_RATE)
    noise_path = common.DATA_DIR / "noise" / "opd_bed.wav"
    noise_path.parent.mkdir(parents=True, exist_ok=True)
    sf.write(str(noise_path), noise, NOISE_RATE, subtype="PCM_16")
    print(f"  {noise_path.relative_to(common.REPO_ROOT)}")


if __name__ == "__main__":
    main()
