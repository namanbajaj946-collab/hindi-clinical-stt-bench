"""Scorer tests: drug outcomes, number matching, and the mock's injected errors."""
from __future__ import annotations

import pytest

from src import score
from src.providers.mock import corrupt_number, swap_confusable_drug

CONFUSABLE = {"amlodipine": "amiodarone"}


def test_mock_drug_swap_is_scored_as_dangerous():
    # The exact error 04's mock provider injects must be caught by 05's scorer.
    hyp = swap_confusable_drug("amlodipine 5 mg raat ko", "amlodipine", "amiodarone")
    assert "amiodarone" in hyp
    results = score.score_drugs(["amlodipine"], hyp, CONFUSABLE)
    assert results[0]["status"] == score.DRUG_DANGEROUS


def test_correct_drug():
    results = score.score_drugs(["metformin"], "metformin 500 mg subah", {})
    assert results[0]["status"] == score.DRUG_CORRECT


def test_dropped_drug_is_wrong_or_missing():
    results = score.score_drugs(["metformin"], "500 mg subah shaam", CONFUSABLE)
    assert results[0]["status"] == score.DRUG_WRONG


def test_15_heard_as_50_is_a_number_error():
    result = score.score_numbers(["15"], ["50"])
    assert result["matched"] == 0
    assert result["accuracy"] == 0.0


def test_partial_number_credit():
    # One of three numbers dropped: the other two still earn credit.
    result = score.score_numbers(["120", "80", "72"], ["120", "72"])
    assert result["matched"] == 2
    assert result["accuracy"] == pytest.approx(2 / 3)


def test_no_reference_numbers_means_no_accuracy():
    assert score.score_numbers([], ["5"])["accuracy"] is None


def test_canonical_number_handles_leading_zeros_and_decimals():
    assert score.canonical_number("080") == "80"
    assert score.canonical_number("0.50") == "0.5"
    assert score.canonical_number("mg") is None


def test_corrupt_number_always_changes_the_value():
    assert corrupt_number("15") == "51"          # digit swap, the classic mishearing
    assert corrupt_number("500") not in ("500", "005")
    assert corrupt_number("0.5") != "0.5"
