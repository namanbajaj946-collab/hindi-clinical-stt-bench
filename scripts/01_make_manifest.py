"""Build data/manifest.csv -- the master list of every clip the benchmark expects.

For every sentence in data/sentences.csv, every speaker in config.yaml, and
every condition (clean / opd), one row records the exact filename the audio
must have: {speaker}_{sentence_id}_{condition}.wav. The script then looks in
audio/raw and reports which recordings are still missing and which files do
not belong (usually a typo in the name).

Run:  python scripts/01_make_manifest.py
"""
from __future__ import annotations

import sys
from pathlib import Path
from typing import Dict, List, Tuple

# Make 'src' importable no matter where the script is run from.
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from src import common

MANIFEST_COLUMNS = [
    "filename",
    "speaker",
    "sentence_id",
    "condition",
    "bucket",
    "text",
    "drugs",
    "numbers",
]


def build_manifest(
    sentences: Dict[str, dict], speakers: List[str], conditions: List[str]
) -> List[dict]:
    """One manifest row per sentence x speaker x condition.

    Pure function (no files touched) so the tests can call it directly.
    """
    rows = []
    for sentence_id in sorted(sentences):
        sentence = sentences[sentence_id]
        for speaker in speakers:
            for condition in conditions:
                rows.append(
                    {
                        "filename": f"{speaker}_{sentence_id}_{condition}.wav",
                        "speaker": speaker,
                        "sentence_id": sentence_id,
                        "condition": condition,
                        "bucket": sentence["bucket"],
                        "text": sentence["text"],
                        "drugs": sentence["drugs"],
                        "numbers": sentence["numbers"],
                    }
                )
    return rows


def compare_raw_files(
    expected: List[str], found: List[str]
) -> Tuple[List[str], List[str]]:
    """Return (missing, unexpected) filenames, both sorted. Pure function."""
    expected_set, found_set = set(expected), set(found)
    return sorted(expected_set - found_set), sorted(found_set - expected_set)


def main() -> None:
    print("01_make_manifest: listing every expected clip and checking audio/raw ...")
    config = common.load_config()
    speakers = [str(s) for s in config.get("speakers", [])]
    conditions = [str(c) for c in config.get("conditions", [])]
    if not speakers:
        raise SystemExit("ERROR: no speakers listed in config.yaml (key: speakers).")
    if not conditions:
        raise SystemExit("ERROR: no conditions listed in config.yaml (key: conditions).")

    sentences = common.load_sentences()
    rows = build_manifest(sentences, speakers, conditions)
    manifest_path = common.DATA_DIR / "manifest.csv"
    common.write_csv_dicts(manifest_path, rows, MANIFEST_COLUMNS)
    print(f"  wrote {len(rows)} rows -> {manifest_path}")

    # Volunteers record only the *clean* clips; the opd versions are generated
    # later by 03_mix_noise.py. So audio/raw is checked against clean names.
    expected_raw = [r["filename"] for r in rows if r["condition"] == "clean"]
    common.AUDIO_RAW.mkdir(parents=True, exist_ok=True)
    found = [p.name for p in common.AUDIO_RAW.glob("*.wav")]
    missing, unexpected = compare_raw_files(expected_raw, found)

    print(f"  audio/raw: {len(found)} wav file(s) found, {len(expected_raw)} expected")
    for name in missing:
        print(f"  MISSING   : {name}  (not recorded yet)")
    for name in unexpected:
        print(f"  UNEXPECTED: {name}  (no manifest row uses this name -- typo?)")
    if not missing and not unexpected:
        print("  all expected recordings are present.")


if __name__ == "__main__":
    main()
