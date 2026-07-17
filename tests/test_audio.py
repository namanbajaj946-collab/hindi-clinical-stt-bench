"""Noise-mixing tests: the achieved SNR must sit within +-1 dB of the target."""
from __future__ import annotations

import random

import numpy as np
import pytest

from src import audio_utils

RATE = 16000


def tone(seconds: float, amplitude: float = 0.3) -> np.ndarray:
    t = np.arange(int(seconds * RATE)) / RATE
    return amplitude * np.sin(2 * np.pi * 300 * t)


def hiss(seconds: float, amplitude: float = 0.1) -> np.ndarray:
    return amplitude * np.random.default_rng(0).standard_normal(int(seconds * RATE))


def achieved_snr_db(speech: np.ndarray, noise: np.ndarray, meta: dict) -> float:
    """Recompute the speech-to-noise ratio actually present in the mix."""
    if len(noise) < len(speech):  # mirror the tiling mix_at_snr performs
        noise = np.tile(noise, int(np.ceil(len(speech) / len(noise))))
    offset = int(meta["noise_offset"])
    segment = noise[offset : offset + len(speech)] * meta["noise_gain"]
    # the master gain scales speech and noise together, so it cancels out here
    return 20 * np.log10(audio_utils.rms(speech) / audio_utils.rms(segment))


def test_mix_hits_target_snr_within_1_db():
    speech, noise = tone(2.0), hiss(8.0)
    _, meta = audio_utils.mix_at_snr(speech, noise, 10.0, random.Random(7))
    assert abs(achieved_snr_db(speech, noise, meta) - 10.0) <= 1.0


def test_short_noise_is_looped_and_still_hits_snr():
    speech, noise = tone(4.0), hiss(1.0)
    mix, meta = audio_utils.mix_at_snr(speech, noise, 10.0, random.Random(7))
    assert len(mix) == len(speech)
    assert abs(achieved_snr_db(speech, noise, meta) - 10.0) <= 1.0


def test_loud_inputs_never_clip():
    speech, noise = tone(2.0, amplitude=0.99), hiss(4.0, amplitude=0.8)
    mix, meta = audio_utils.mix_at_snr(speech, noise, 0.0, random.Random(7))
    assert float(np.max(np.abs(mix))) <= 0.99 + 1e-9
    assert meta["master_gain"] < 1.0  # it really did have to turn things down


def test_same_seed_same_mix():
    speech, noise = tone(2.0), hiss(8.0)
    mix_a, _ = audio_utils.mix_at_snr(speech, noise, 10.0, random.Random("s01_a01"))
    mix_b, _ = audio_utils.mix_at_snr(speech, noise, 10.0, random.Random("s01_a01"))
    assert np.array_equal(mix_a, mix_b)


def test_silent_speech_is_rejected():
    with pytest.raises(ValueError):
        audio_utils.mix_at_snr(np.zeros(RATE), hiss(2.0), 10.0, random.Random(1))
