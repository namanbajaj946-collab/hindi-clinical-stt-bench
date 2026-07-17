"""Create the noisy 'opd' version of every clean clip by mixing in ward noise.

WHAT SNR MEANS, in plain words: the signal-to-noise ratio says how much
louder the speech is than the background noise, in decibels (dB). At 20 dB
the speech towers over the noise (a quiet room); at 10 dB -- our default --
the noise is clearly audible under the voice, like a busy OPD corridor; at
0 dB speech and noise are equally loud and even people struggle to follow.
This script measures the average loudness of each clip, scales the noise
recording so it sits exactly snr_db decibels below the voice, and adds the
two together. If that sum would distort, both are turned down together,
which keeps the ratio intact.

Reproducible: each clip's noise start-offset comes from a random generator
seeded with "<seed>:<filename>", so re-runs (in any order) give
byte-identical files.

Run:  python scripts/03_mix_noise.py [--force] [--limit N]
"""
from __future__ import annotations

import argparse
import random
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import soundfile as sf

from src import audio_utils, common

NOISE_SOURCE = common.DATA_DIR / "noise" / "opd_bed.wav"
TARGET_RATE = 16000


def noise_ready_16k(force: bool) -> Path:
    """Return a 16 kHz mono version of the noise bed, converting once if needed."""
    if not NOISE_SOURCE.exists():
        raise SystemExit(
            f"ERROR: {NOISE_SOURCE} not found. Record one (see data/noise/README.md) "
            "or create a fake one: python tests/make_dummy_audio.py"
        )
    info = sf.info(str(NOISE_SOURCE))
    if info.samplerate == TARGET_RATE and info.channels == 1:
        return NOISE_SOURCE

    cache = NOISE_SOURCE.with_name("opd_bed_16k.wav")
    if force or not cache.exists() or cache.stat().st_mtime < NOISE_SOURCE.stat().st_mtime:
        ffmpeg = audio_utils.find_ffmpeg()
        command = [
            ffmpeg, "-hide_banner", "-loglevel", "error", "-nostdin", "-y",
            "-i", str(NOISE_SOURCE),
            "-ar", str(TARGET_RATE), "-ac", "1", "-c:a", "pcm_s16le",
            str(cache),
        ]
        result = subprocess.run(command, capture_output=True, text=True)
        if result.returncode != 0:
            raise SystemExit(f"ERROR: could not convert noise file: {result.stderr.strip()}")
        print(f"  converted noise bed to 16 kHz mono -> {cache.name}")
    return cache


def main() -> None:
    print("03_mix_noise: mixing OPD background noise under every clean clip ...")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--force", action="store_true", help="remix even if output exists")
    parser.add_argument("--limit", type=int, default=0, help="process only the first N clips")
    args = parser.parse_args()

    config = common.load_config()
    if "opd" not in [str(c) for c in config.get("conditions", [])]:
        print("  'opd' is not in config.yaml conditions -- nothing to do.")
        return
    snr_db = float(config.get("snr_db", 10))
    seed = config.get("seed", 42)

    noise, noise_rate = audio_utils.read_wav_mono(noise_ready_16k(args.force))
    clips = sorted(common.AUDIO_PROCESSED.glob("*_clean.wav"))
    if not clips:
        raise SystemExit(
            "ERROR: no clean clips in audio/processed. Run "
            "'python scripts/02_validate_convert.py' first."
        )
    if args.limit:
        clips = clips[: args.limit]

    mixed, skipped, failed = 0, 0, 0
    for clip in clips:
        speaker, sentence_id, _ = common.parse_clip_filename(clip.name)
        target = common.AUDIO_NOISY / f"{speaker}_{sentence_id}_opd.wav"
        if target.exists() and not args.force:
            skipped += 1
            continue
        speech, speech_rate = audio_utils.read_wav_mono(clip)
        if speech_rate != noise_rate:
            raise SystemExit(
                f"ERROR: {clip.name} is {speech_rate} Hz but the noise is {noise_rate} Hz. "
                "Re-run scripts/02_validate_convert.py so everything is 16 kHz."
            )
        # Seeded per-filename: same clip -> same noise offset, on every machine.
        rng = random.Random(f"{seed}:{target.name}")
        try:
            mix, meta = audio_utils.mix_at_snr(speech, noise, snr_db, rng)
        except ValueError as exc:
            print(f"  [X] {clip.name}: {exc}")
            failed += 1
            continue
        audio_utils.write_wav_16bit(target, mix, speech_rate)
        offset_s = meta["noise_offset"] / noise_rate
        print(f"  [ ] {target.name}  (SNR {snr_db:.0f} dB, noise from {offset_s:.1f}s, "
              f"master gain {meta['master_gain']:.2f})")
        mixed += 1

    print(f"  {mixed} mixed, {skipped} already done, {failed} failed -> {common.AUDIO_NOISY}")
    if failed:
        print("  NOTE: failed clips were NOT written -- check the messages above.")


if __name__ == "__main__":
    main()
