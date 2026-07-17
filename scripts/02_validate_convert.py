"""Validate every recording in audio/raw and convert it to the benchmark format.

Each WAV is checked: does it load, is it 1-30 seconds long, is it clipped
(recorded so loud the waveform hit the ceiling and distorted)? Files that
pass are converted with ffmpeg to 16 kHz mono 16-bit -- the plain format
every STT API accepts -- into audio/processed/ under the same name. A
per-file report goes to results/validation_report.csv.

Run:  python scripts/02_validate_convert.py [--force] [--limit N]
"""
from __future__ import annotations

import argparse
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import soundfile as sf

from src import audio_utils, common

REPORT_COLUMNS = [
    "filename",
    "status",
    "duration_s",
    "clipped_pct",
    "sample_rate",
    "channels",
    "notes",
]
MIN_SECONDS, MAX_SECONDS = 1.0, 30.0
CLIP_WARN_FRACTION = 0.01  # warn when >1% of samples sit at full scale


def validate_one(path: Path) -> dict:
    """Check one raw recording; returns a report row (status ok/warn/error)."""
    row = {key: "" for key in REPORT_COLUMNS}
    row.update(filename=path.name, status="ok")
    try:
        common.parse_clip_filename(path.name)
    except ValueError as exc:
        row.update(status="error", notes=str(exc))
        return row
    try:
        info = sf.info(str(path))
        samples, sample_rate = audio_utils.read_wav_mono(path)
    except Exception as exc:
        row.update(status="error", notes=f"could not read audio: {exc}")
        return row

    duration = len(samples) / sample_rate
    clipped = audio_utils.clipped_fraction(samples)
    row.update(
        duration_s=f"{duration:.2f}",
        clipped_pct=f"{100 * clipped:.2f}",
        sample_rate=str(sample_rate),
        channels=str(info.channels),
    )
    if not MIN_SECONDS <= duration <= MAX_SECONDS:
        row.update(
            status="error",
            notes=f"duration {duration:.2f}s outside {MIN_SECONDS:.0f}-{MAX_SECONDS:.0f}s -- broken take?",
        )
    elif clipped > CLIP_WARN_FRACTION:
        row.update(
            status="warn",
            notes=f"{100 * clipped:.1f}% of samples clipped -- consider re-recording at lower volume",
        )
    return row


def convert_one(ffmpeg: str, source: Path, target: Path) -> str:
    """ffmpeg -> 16 kHz mono 16-bit WAV. Returns "" on success, else the error."""
    target.parent.mkdir(parents=True, exist_ok=True)
    command = [
        ffmpeg, "-hide_banner", "-loglevel", "error", "-nostdin", "-y",
        "-i", str(source),
        "-ar", "16000",       # sample rate 16 kHz
        "-ac", "1",           # 1 channel = mono
        "-c:a", "pcm_s16le",  # 16-bit samples
        str(target),
    ]
    result = subprocess.run(command, capture_output=True, text=True)
    if result.returncode != 0:
        target.unlink(missing_ok=True)  # never leave a half-written file behind
        return result.stderr.strip() or f"ffmpeg exited with code {result.returncode}"
    return ""


def main() -> None:
    print("02_validate_convert: checking audio/raw and converting to 16 kHz mono ...")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--force", action="store_true", help="re-convert even if output exists")
    parser.add_argument("--limit", type=int, default=0, help="process only the first N files")
    args = parser.parse_args()

    files = sorted(common.AUDIO_RAW.glob("*.wav"))
    if not files:
        raise SystemExit(
            "ERROR: no WAV files in audio/raw. Record clips with manifest names "
            "(see RUNBOOK.md) or create fake ones: python tests/make_dummy_audio.py"
        )
    if args.limit:
        files = files[: args.limit]

    ffmpeg = audio_utils.find_ffmpeg()
    report, converted, skipped = [], 0, 0
    for path in files:
        row = validate_one(path)
        if row["status"] in ("ok", "warn"):
            target = common.AUDIO_PROCESSED / path.name
            if target.exists() and not args.force:
                skipped += 1
            else:
                error = convert_one(ffmpeg, path, target)
                if error:
                    row.update(status="error", notes=f"ffmpeg failed: {error}")
                else:
                    converted += 1
        marker = {"ok": " ", "warn": "!", "error": "X"}[row["status"]]
        note = f"  ({row['notes']})" if row["notes"] else ""
        print(f"  [{marker}] {path.name}{note}")
        report.append(row)

    report_path = common.RESULTS_DIR / "validation_report.csv"
    common.write_csv_dicts(report_path, report, REPORT_COLUMNS)

    errors = sum(1 for r in report if r["status"] == "error")
    warns = sum(1 for r in report if r["status"] == "warn")
    print(f"  {len(report)} checked: {converted} converted, {skipped} already done, "
          f"{warns} warning(s), {errors} error(s)")
    print(f"  report -> {report_path}")
    if errors:
        print("  NOTE: files marked X were NOT converted -- fix or re-record them.")


if __name__ == "__main__":
    main()
