"""Send every prepared clip to each enabled STT provider and save transcripts.

Reads data/manifest.csv, finds each clip's audio (audio/processed for clean,
audio/noisy for opd) and calls every provider enabled in config.yaml. Every
raw API response is cached as JSON under transcripts/raw/<provider>/, so
re-running never re-bills a clip that already succeeded -- while clips that
FAILED are retried on the next run. On failure the transcript is never
invented: the row is stored with status=error and the run continues.

Also (re)writes a flat transcripts/<provider>.csv and appends the amount of
audio successfully transcribed to results/costs.csv, so spend can be
estimated from each provider's per-minute price.

Run:  python scripts/04_transcribe.py [--limit N] [--force]
"""
from __future__ import annotations

import argparse
import csv
import json
import sys
from datetime import datetime
from pathlib import Path
from typing import List, Tuple

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from src import audio_utils, common
from src.providers import Provider, build_providers, with_retries

TRANSCRIPT_COLUMNS = [
    "filename", "transcript", "model_version", "mode", "run_timestamp", "status", "error",
]
COSTS_COLUMNS = ["run_timestamp", "provider", "model", "api_calls", "audio_seconds"]


def clips_with_audio(manifest: List[dict]) -> Tuple[List[Tuple[dict, Path]], int]:
    """(manifest row, audio path) for every clip whose audio exists, + missing count."""
    available, missing = [], 0
    for row in manifest:
        folder = common.AUDIO_PROCESSED if row["condition"] == "clean" else common.AUDIO_NOISY
        path = folder / row["filename"]
        if path.exists():
            available.append((row, path))
        else:
            missing += 1
    available.sort(key=lambda pair: pair[0]["filename"])
    return available, missing


def transcribe_clip(provider: Provider, audio_path: Path, run_timestamp: str) -> dict:
    """One API call (with retries) -> a cache record. Errors become status=error."""
    record = {
        "filename": audio_path.name,
        "transcript": "",
        "model_version": "",
        "mode": "",
        "run_timestamp": run_timestamp,
        "status": "error",
        "error": "",
        "raw": {},
    }
    try:
        result = with_retries(lambda: provider.transcribe(audio_path))
    except Exception as exc:  # a transcript is NEVER invented on failure
        record["error"] = f"{type(exc).__name__}: {exc}"
        return record
    record.update(
        transcript=result.text,
        model_version=result.model_version,
        mode=result.mode,
        status=result.status,
        error=result.error,
        raw=result.raw,
    )
    return record


def rebuild_provider_csv(provider_name: str) -> int:
    """transcripts/<provider>.csv rebuilt from ALL cached JSONs (cache = truth)."""
    cache_dir = common.TRANSCRIPTS_DIR / "raw" / provider_name
    rows = []
    for path in sorted(cache_dir.glob("*.json")):
        record = json.loads(path.read_text(encoding="utf-8"))
        rows.append({key: record.get(key, "") for key in TRANSCRIPT_COLUMNS})
    common.write_csv_dicts(common.TRANSCRIPTS_DIR / f"{provider_name}.csv", rows, TRANSCRIPT_COLUMNS)
    return len(rows)


def append_costs(row: dict) -> None:
    """Append one bookkeeping row to results/costs.csv (header written once)."""
    path = common.RESULTS_DIR / "costs.csv"
    path.parent.mkdir(parents=True, exist_ok=True)
    is_new = not path.exists()
    with open(path, "a", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=COSTS_COLUMNS)
        if is_new:
            writer.writeheader()
        writer.writerow(row)


def main() -> None:
    print("04_transcribe: sending clips to every enabled STT provider ...")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--limit", type=int, default=0, help="transcribe only the first N clips")
    parser.add_argument("--force", action="store_true", help="ignore the cache and re-call the APIs")
    args = parser.parse_args()

    common.load_env()  # API keys from .env
    config = common.load_config()
    providers = build_providers(config)
    if not providers:
        raise SystemExit(
            "ERROR: no usable provider. Enable at least one under providers.enabled "
            "in config.yaml ('mock' works without any API key)."
        )

    manifest = common.read_csv_plain(common.DATA_DIR / "manifest.csv")
    clips, missing = clips_with_audio(manifest)
    if missing:
        print(f"  NOTE: {missing} manifest clip(s) have no audio yet -- run scripts 02 and 03.")
    if not clips:
        raise SystemExit("ERROR: no audio found for any manifest row. Run scripts 02 and 03 first.")
    if args.limit:
        clips = clips[: args.limit]

    run_timestamp = datetime.now().isoformat(timespec="seconds")
    for provider in providers:
        print(f"  == {provider.name} ==")
        cache_dir = common.TRANSCRIPTS_DIR / "raw" / provider.name
        cache_dir.mkdir(parents=True, exist_ok=True)
        api_calls, api_seconds, errors = 0, 0.0, 0

        for row, audio_path in clips:
            cache_path = cache_dir / (Path(row["filename"]).stem + ".json")
            if cache_path.exists() and not args.force:
                cached = json.loads(cache_path.read_text(encoding="utf-8"))
                if cached.get("status") == "ok":
                    print(f"    {row['filename']}: ok (cached)")
                    continue
                # cached status=error -> fall through and retry the clip
            record = transcribe_clip(provider, audio_path, run_timestamp)
            if record["status"] == "ok":
                api_calls += 1
                api_seconds += audio_utils.duration_seconds(audio_path)
                print(f"    {row['filename']}: ok")
            else:
                errors += 1
                print(f"    {row['filename']}: ERROR -- {record['error']}")
            cache_path.write_text(
                json.dumps(record, ensure_ascii=False, indent=2), encoding="utf-8"
            )

        total = rebuild_provider_csv(provider.name)
        print(f"    wrote transcripts/{provider.name}.csv ({total} rows, {errors} error(s) this run)")
        if api_calls:
            append_costs({
                "run_timestamp": run_timestamp,
                "provider": provider.name,
                "model": getattr(provider, "model", provider.name),
                "api_calls": api_calls,
                "audio_seconds": f"{api_seconds:.2f}",
            })
            print(f"    {api_calls} new API call(s), {api_seconds:.1f}s of audio -> results/costs.csv")


if __name__ == "__main__":
    main()
