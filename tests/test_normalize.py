"""Normalizer tests.

The drug/variant tables here are INLINE on purpose: the owner will replace the
SAMPLE rows in data/*.csv with real content, and doing so must never break the
test suite.
"""
from __future__ import annotations

import pytest

from src.normalize import Normalizer

DRUG_MAP = {
    "amlodipine": "amlodipine",
    "एम्लोडिपिन": "amlodipine",   # Devanagari spelling of the same drug
    "paracetamol": "paracetamol",
    "पैरासिटामोल": "paracetamol",
}
VARIANTS = [("बीपी", "bp"), ("बी पी", "bp")]


@pytest.fixture()
def normalizer() -> Normalizer:
    return Normalizer(VARIANTS, DRUG_MAP)


def test_devanagari_drug_variant_becomes_canonical(normalizer):
    tokens = normalizer.normalize("एम्लोडिपिन 5 mg रोज़ रात को").split()
    assert tokens[0] == "amlodipine"


def test_bp_variant_rewrites_to_latin(normalizer):
    assert normalizer.normalize("बीपी 120").split()[:2] == ["bp", "120"]


def test_hindi_number_word_becomes_digit(normalizer):
    assert normalizer.normalize("तीन दिन से बुखार").split()[0] == "3"


def test_devanagari_digits_become_ascii(normalizer):
    tokens = normalizer.normalize("१२० बटा ८०").split()
    assert tokens[0] == "120" and tokens[-1] == "80"
    # and the two readings must NOT merge into one number ("120 80" != "200")
    assert len(tokens) == 3


def test_half_becomes_half_a_unit(normalizer):
    assert "0.5" in normalizer.normalize("आधा tablet रात को").split()


def test_decimal_point_survives_punctuation_stripping(normalizer):
    assert "2.5" in normalizer.normalize("2.5 mg, रोज़!").split()


def test_everything_ends_up_ascii(normalizer):
    out = normalizer.normalize("मुझे बुखार है और खांसी भी")
    assert all(ord(character) < 128 for character in out)


def test_reference_and_hypothesis_normalize_identically(normalizer):
    # The same content in two scripts/notations must collapse to one form.
    ref = normalizer.normalize("पैरासिटामोल ५०० mg दिन में तीन बार")
    hyp = normalizer.normalize("paracetamol 500 mg दिन में 3 बार")
    assert ref == hyp
