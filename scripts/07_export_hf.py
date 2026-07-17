"""Package the benchmark as a Hugging Face 'audiofolder' dataset in hf_dataset/.

Layout produced (exactly what https://huggingface.co/docs/datasets expects):
  hf_dataset/
    README.md       dataset card copied from templates/ (fill in the TODOs!)
    metadata.csv    file_name + reference text + labels, one row per clip
    audio/          the actual WAV files

Nothing is uploaded -- the folder is only prepared locally, so you can check
every file (and your consent forms) before publishing anything.

Run:  python scripts/07_export_hf.py [--force]
"""
from __future__ import annotations

import argparse
import shutil
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from src import common

HF_DIR = common.REPO_ROOT / "hf_dataset"
CARD_TEMPLATE = common.REPO_ROOT / "templates" / "dataset_card.md"
METADATA_COLUMNS = ["file_name", "text", "speaker", "condition", "bucket", "drugs", "numbers"]


def main() -> None:
    print("07_export_hf: building the hf_dataset/ folder ...")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--force", action="store_true", help="re-copy audio even if unchanged")
    args = parser.parse_args()

    if not CARD_TEMPLATE.exists():
        raise SystemExit(f"ERROR: {CARD_TEMPLATE} is missing from the repo checkout.")
    manifest = common.read_csv_plain(common.DATA_DIR / "manifest.csv")

    rows, copied, missing = [], 0, 0
    for row in manifest:
        folder = common.AUDIO_PROCESSED if row["condition"] == "clean" else common.AUDIO_NOISY
        source = folder / row["filename"]
        if not source.exists():
            missing += 1
            continue
        target = HF_DIR / "audio" / row["filename"]
        target.parent.mkdir(parents=True, exist_ok=True)
        if args.force or not target.exists() or target.stat().st_mtime < source.stat().st_mtime:
            shutil.copy2(source, target)
            copied += 1
        rows.append({
            "file_name": f"audio/{row['filename']}",  # relative path, per audiofolder rules
            "text": row["text"],
            "speaker": row["speaker"],
            "condition": row["condition"],
            "bucket": row["bucket"],
            "drugs": row["drugs"],
            "numbers": row["numbers"],
        })

    if not rows:
        raise SystemExit("ERROR: no audio to export. Run scripts 02 and 03 first.")
    common.write_csv_dicts(HF_DIR / "metadata.csv", rows, METADATA_COLUMNS)
    shutil.copyfile(CARD_TEMPLATE, HF_DIR / "README.md")

    print(f"  {len(rows)} clips in metadata.csv ({copied} audio file(s) copied, "
          f"{missing} still missing audio)")
    print(f"  dataset card -> {HF_DIR / 'README.md'}")
    print("  BEFORE UPLOADING: fill in every TODO in hf_dataset/README.md, make sure")
    print("  the sentences are your real (non-SAMPLE) data, and confirm you hold a")
    print("  signed consent form for every speaker (templates/consent_form.md).")


if __name__ == "__main__":
    main()
