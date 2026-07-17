"""Shared plumbing: config loading, CSV reading/writing, filename parsing.

Every script imports from here so paths and file formats are defined in
exactly one place.
"""
from __future__ import annotations

import csv
from pathlib import Path
from typing import Dict, List, Tuple

import yaml
from dotenv import load_dotenv

# The repo root is one level above src/. All paths are built from it so
# scripts work no matter which directory you run them from.
REPO_ROOT = Path(__file__).resolve().parents[1]
DATA_DIR = REPO_ROOT / "data"
AUDIO_RAW = REPO_ROOT / "audio" / "raw"
AUDIO_PROCESSED = REPO_ROOT / "audio" / "processed"
AUDIO_NOISY = REPO_ROOT / "audio" / "noisy"
TRANSCRIPTS_DIR = REPO_ROOT / "transcripts"
RESULTS_DIR = REPO_ROOT / "results"


def load_config() -> dict:
    """Read config.yaml from the repo root. Exits with a clear message if missing."""
    path = REPO_ROOT / "config.yaml"
    if not path.exists():
        raise SystemExit(f"ERROR: {path} not found. Are you in a full checkout of the repo?")
    with open(path, encoding="utf-8") as f:
        return yaml.safe_load(f)


def load_env() -> None:
    """Load API keys from .env into the environment (silently OK if .env is absent)."""
    load_dotenv(REPO_ROOT / ".env")


def read_csv_dicts(path: Path) -> List[dict]:
    """Read a data CSV into a list of dicts, skipping '#' comment lines.

    Our data files start with a '# SAMPLE DATA ...' marker line, which the
    csv module would misread as data, so comment lines are filtered out first.
    Only use this for the hand-written files in data/ -- machine-written CSVs
    (e.g. transcripts) may contain multi-line quoted fields that a line-based
    filter would corrupt.
    """
    if not path.exists():
        raise SystemExit(f"ERROR: expected data file {path} is missing.")
    with open(path, encoding="utf-8") as f:
        lines = [line for line in f if not line.lstrip().startswith("#")]
    return list(csv.DictReader(lines))


def read_csv_plain(path: Path) -> List[dict]:
    """Read a machine-written CSV (manifest, transcripts, scores) exactly as-is.

    Unlike read_csv_dicts this does NOT drop '#' lines: quoted fields such as
    transcripts may span several lines or begin with '#', so line filtering
    could corrupt them.
    """
    if not path.exists():
        raise SystemExit(
            f"ERROR: {path} is missing. Run the earlier pipeline step first (see RUNBOOK.md)."
        )
    with open(path, encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


def write_csv_dicts(path: Path, rows: List[dict], fieldnames: List[str]) -> None:
    """Write a list of dicts to CSV, creating parent folders as needed."""
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)


def load_sentences() -> Dict[str, dict]:
    """sentences.csv keyed by sentence_id, with drugs/numbers pre-split into lists."""
    sentences: Dict[str, dict] = {}
    for row in read_csv_dicts(DATA_DIR / "sentences.csv"):
        row["drug_list"] = [d.strip() for d in row["drugs"].split(";") if d.strip()]
        row["number_list"] = [n.strip() for n in row["numbers"].split(";") if n.strip()]
        sentences[row["sentence_id"]] = row
    return sentences


def load_drug_tables() -> Tuple[Dict[str, str], Dict[str, str]]:
    """drugs.csv -> (variant_to_canonical, canonical_to_confusable).

    variant_to_canonical maps every accepted spelling -- the canonical name
    itself, Latin misspellings, and Devanagari renderings -- to the one
    canonical Latin name used for scoring.
    """
    variant_to_canonical: Dict[str, str] = {}
    confusable: Dict[str, str] = {}
    for row in read_csv_dicts(DATA_DIR / "drugs.csv"):
        canonical = row["canonical"].strip().lower()
        variant_to_canonical[canonical] = canonical
        for variant in row["variants"].split(";"):
            variant = variant.strip().lower()
            if variant:
                variant_to_canonical[variant] = canonical
        if (row.get("confusable_with") or "").strip():
            confusable[canonical] = row["confusable_with"].strip().lower()
    return variant_to_canonical, confusable


def load_variants() -> List[Tuple[str, str]]:
    """variants.csv -> list of (from, to) rewrites applied to ref AND hyp."""
    return [(row["from"], row["to"]) for row in read_csv_dicts(DATA_DIR / "variants.csv")]


def parse_clip_filename(filename: str) -> Tuple[str, str, str]:
    """'s01_a03_clean.wav' -> ('s01', 'a03', 'clean'). Raises ValueError otherwise."""
    parts = Path(filename).stem.split("_")
    if len(parts) != 3:
        raise ValueError(
            f"Bad clip filename '{filename}': expected "
            "{speaker}_{sentence_id}_{condition}.wav, e.g. s01_a03_clean.wav"
        )
    return parts[0], parts[1], parts[2]
