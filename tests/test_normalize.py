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


# The six clinical readings that must come through normalization untouched:
# BP 140/90, Snellen 6/18, Timolol 0.5, temperature 101.4, range 2-3,
# Mixtard 30/70.
@pytest.mark.parametrize(
    "reading", ["140/90", "6/18", "0.5", "101.4", "2-3", "30/70"]
)
def test_digit_separator_readings_survive_as_is(normalizer, reading):
    assert reading in normalizer.normalize(f"value {reading} noted").split()


def test_range_2_3_never_fuses_into_23(normalizer):
    out = normalizer.normalize("दूर की चीज़ें देखने में problem, 2-3 महीने से")
    assert "2-3" in out.split()
    assert "23" not in out


def test_percent_after_digit_becomes_the_word_percent(normalizer):
    tokens = normalizer.normalize("Timolol 0.5% वाली drop").split()
    assert tokens[1:3] == ["0.5", "percent"]


def test_percent_symbol_and_word_normalize_identically(normalizer):
    # "50%", "50 %", and "50 percent" must all collapse to the same form.
    assert (
        normalizer.normalize("50%")
        == normalizer.normalize("50 %")
        == normalizer.normalize("50 percent")
    )


def test_variant_target_with_punctuation_stays_consistent():
    # A variants.csv row like मैम -> ma'am must not smuggle an apostrophe past
    # punctuation stripping: both scripts must land on the same tokens.
    normalizer = Normalizer([("मैम", "ma'am")], {})
    assert normalizer.normalize("मैम") == normalizer.normalize("Ma'am") == "ma am"


def test_adjacent_number_words_stay_separate_numbers(normalizer):
    # A spoken range "दो तीन महीने" (2-3 months) is TWO numbers. An early
    # version summed the run and produced "5 महीने" -- that bug flagged the
    # engines as wrong when they had heard the range correctly.
    tokens = normalizer.normalize("पहले दो तीन महीने से खुजली है").split()
    assert tokens[1:3] == ["2", "3"]
    assert "5" not in tokens


def test_one_one_drop_pattern_stays_two_numbers(normalizer):
    # "एक एक बूँद" = one drop in EACH eye. It must never fuse into "2 बूँद".
    tokens = normalizer.normalize("दोनों आँखों में एक एक बूँद").split()
    assert tokens.count("1") == 2
    assert "2" not in tokens


def test_number_composition_with_sau_still_works(normalizer):
    assert normalizer.normalize("पाँच सौ mg").split()[0] == "500"
    assert normalizer.normalize("एक सौ चालीस").split() == ["140"]


def test_english_tens_plus_unit_still_combine(normalizer):
    assert normalizer.normalize("twenty five days").split()[0] == "25"
    # ...but two plain English digits stay separate ("two three" is not 5).
    assert normalizer.normalize("two three months").split()[:2] == ["2", "3"]


@pytest.mark.parametrize(
    "word, digit",
    [("अठसठ", "68"), ("एकसठ", "61"), ("अठासी", "88"), ("छे", "6")],
)
def test_asr_spelling_variants_of_number_words(normalizer, word, digit):
    # Spellings the engines actually produced in real transcripts.
    assert normalizer.normalize(f"reading {word} today").split()[1] == digit


def test_spoken_decimal_with_point_joins(normalizer):
    # "minus 3 point 75" is how -3.75 is said out loud.
    assert "3.75" in normalizer.normalize("minus 3 point 75 पहुँच गया").split()
    # "seventy five" first combines to 75, then joins across "point".
    assert "3.75" in normalizer.normalize("3 point seventy five").split()
    # The plain English word "point" must never glue unrelated text.
    assert "point" in normalizer.normalize("the point is 5").split()


def test_devanagari_spoken_decimal_via_variants():
    # sarvam really wrote this for "minus 2.5": variants.csv turns the
    # Devanagari-spelled English words into English, then numbers join.
    normalizer = Normalizer([("पॉइंट", "point"), ("फाइव", "five")], {})
    assert normalizer.normalize("दो पॉइंट फाइव") == "2.5"


def test_leading_point_decimal_means_below_one():
    # "Timolol पॉइंट पांच परसेंट" is how "0.5%" is said out loud.
    normalizer = Normalizer([("पॉइंट", "point"), ("परसेंट", "percent")], {})
    tokens = normalizer.normalize("टीमोलोल पॉइंट पांच परसेंट").split()
    assert tokens[1:3] == ["0.5", "percent"]


def test_digit_glued_to_unit_splits_apart(normalizer):
    # openai writes "500mg" as one word; the 500 must still be scoreable.
    assert normalizer.normalize("Metformin 500mg रोज़").split()[1:3] == ["500", "mg"]
    assert "12.4" in normalizer.normalize("weight 12.4kg").split()


def test_everything_ends_up_ascii(normalizer):
    out = normalizer.normalize("मुझे बुखार है और खांसी भी")
    assert all(ord(character) < 128 for character in out)


def test_reference_and_hypothesis_normalize_identically(normalizer):
    # The same content in two scripts/notations must collapse to one form.
    ref = normalizer.normalize("पैरासिटामोल ५०० mg दिन में तीन बार")
    hyp = normalizer.normalize("paracetamol 500 mg दिन में 3 बार")
    assert ref == hyp
