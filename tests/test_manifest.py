"""Manifest-building tests (pure functions from scripts/01_make_manifest.py)."""
from __future__ import annotations

from conftest import load_script

manifest_script = load_script("01_make_manifest")

SENTENCES = {
    "a01": {"bucket": "A_drug_dose", "text": "t1", "drugs": "paracetamol", "numbers": "500;3"},
    "b01": {"bucket": "B_symptom_hinglish", "text": "t2", "drugs": "", "numbers": "3"},
}


def test_build_manifest_covers_every_combination():
    rows = manifest_script.build_manifest(SENTENCES, ["s01", "s02"], ["clean", "opd"])
    assert len(rows) == 2 * 2 * 2  # sentences x speakers x conditions
    filenames = {row["filename"] for row in rows}
    assert "s01_a01_clean.wav" in filenames
    assert "s02_b01_opd.wav" in filenames


def test_build_manifest_carries_sentence_fields():
    rows = manifest_script.build_manifest(SENTENCES, ["s01"], ["clean"])
    a01 = next(row for row in rows if row["sentence_id"] == "a01")
    assert a01["bucket"] == "A_drug_dose"
    assert a01["text"] == "t1"
    assert a01["drugs"] == "paracetamol"
    assert a01["numbers"] == "500;3"


def test_compare_raw_files_reports_missing_and_unexpected():
    expected = ["s01_a01_clean.wav", "s01_b01_clean.wav"]
    found = ["s01_b01_clean.wav", "s01_zz9_clean.wav"]
    missing, unexpected = manifest_script.compare_raw_files(expected, found)
    assert missing == ["s01_a01_clean.wav"]
    assert unexpected == ["s01_zz9_clean.wav"]
