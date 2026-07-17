"""Audio helpers: finding ffmpeg, reading/writing WAVs, SNR noise mixing."""
from __future__ import annotations

import random
import shutil
from pathlib import Path
from typing import Dict, Tuple

import numpy as np
import soundfile as sf


def find_ffmpeg() -> str:
    """Return the path of an ffmpeg binary we can run via subprocess.

    Prefers a system-wide ffmpeg. Falls back to the binary bundled with the
    imageio-ffmpeg pip package, so 'pip install -r requirements.txt' is enough
    even on machines without Homebrew.
    """
    system_ffmpeg = shutil.which("ffmpeg")
    if system_ffmpeg:
        return system_ffmpeg
    try:
        import imageio_ffmpeg

        return imageio_ffmpeg.get_ffmpeg_exe()
    except Exception as exc:
        raise SystemExit(
            "ERROR: no ffmpeg on PATH and the imageio-ffmpeg fallback failed "
            f"({exc}). Install ffmpeg (e.g. 'brew install ffmpeg') or rerun "
            "'pip install -r requirements.txt'."
        )


def read_wav_mono(path: Path) -> Tuple[np.ndarray, int]:
    """Read a WAV as float64 samples in [-1, 1], averaging channels to mono."""
    samples, sample_rate = sf.read(str(path), dtype="float64", always_2d=True)
    return samples.mean(axis=1), sample_rate


def write_wav_16bit(path: Path, samples: np.ndarray, sample_rate: int) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    sf.write(str(path), samples, sample_rate, subtype="PCM_16")


def duration_seconds(path: Path) -> float:
    info = sf.info(str(path))
    return info.frames / info.samplerate


def clipped_fraction(samples: np.ndarray) -> float:
    """Fraction of samples at (or virtually at) full scale -- likely clipping."""
    if samples.size == 0:
        return 0.0
    return float(np.mean(np.abs(samples) >= 0.999))


def rms(samples: np.ndarray) -> float:
    """Root-mean-square level: the standard 'average loudness' of a signal."""
    return float(np.sqrt(np.mean(np.square(samples))))


def mix_at_snr(
    speech: np.ndarray, noise: np.ndarray, snr_db: float, rng: random.Random
) -> Tuple[np.ndarray, Dict[str, float]]:
    """Mix noise under speech at a target SNR (SNR explained in 03_mix_noise.py).

    The noise segment starts at a random offset chosen by `rng` (seeded by the
    caller for reproducibility); noise shorter than the speech is looped.
    If the mix would clip, the WHOLE mix (speech and noise together) is scaled
    down, which keeps the SNR exact -- scaling only one of them would not.
    """
    if rms(speech) == 0:
        raise ValueError("speech clip is pure silence -- cannot set an SNR")
    if len(noise) < len(speech):
        repeats = int(np.ceil(len(speech) / len(noise)))
        noise = np.tile(noise, repeats)
    offset = rng.randrange(0, len(noise) - len(speech) + 1)
    segment = noise[offset : offset + len(speech)]
    if rms(segment) == 0:
        raise ValueError("chosen noise segment is pure silence -- use a denser noise file")

    # SNR(dB) = 20 * log10(rms_speech / rms_noise). Solve for the gain that
    # brings the noise to exactly snr_db below the speech.
    noise_gain = rms(speech) / (rms(segment) * (10 ** (snr_db / 20)))
    mix = speech + noise_gain * segment

    peak = float(np.max(np.abs(mix)))
    master_gain = min(1.0, 0.99 / peak) if peak > 0 else 1.0
    return mix * master_gain, {
        "noise_offset": float(offset),
        "noise_gain": noise_gain,
        "master_gain": master_gain,
    }
