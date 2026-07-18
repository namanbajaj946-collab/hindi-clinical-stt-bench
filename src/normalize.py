"""Text normalization applied IDENTICALLY to reference and hypothesis.

WHY: we only want to penalize a provider for real mistakes, not for writing
the same word in a different-but-equivalent way ("बीपी" vs "bp", "पचास" vs
"50", "पैरासिटामोल" vs "paracetamol").

The EXACT order of steps (also documented in METHODOLOGY.md -- changing the
order changes scores):
  1. Unicode NFC normalization
  2. Devanagari digits -> ASCII digits
  3. strip punctuation -- EXCEPT that . / - between digits survive ("101.4",
     "140/90", "6/18", "2-3" stay whole; "2-3" never becomes "23"), a %
     after a digit becomes the word "percent" on both sides, and a digit
     glued to a letter splits apart ("500mg" -> "500 mg")
  4. lowercase Latin letters
  5. variants.csv rewrites (whole-word, both scripts)
  6. drug spelling variants -> canonical Latin drug name (from drugs.csv)
  7. number words -> digits (see hindi_numbers.py)
  8. transliterate any remaining Devanagari to lowercase Latin using the
     Harvard-Kyoto scheme (PINNED -- do not change mid-study). This step is
     approximate: WER computed on transliterated text is an approximation,
     which is why the drug/number entity metrics are the headline numbers.
"""
from __future__ import annotations

import re
import unicodedata
from typing import Dict, List, Tuple

from indic_transliteration import sanscript

from src import hindi_numbers

# Placeholders (Unicode private-use characters that never occur in real text)
# that protect . / - while they sit BETWEEN digits, so clinical readings like
# "101.4", "140/90", and "2-3" survive punctuation stripping in one piece.
_PROTECTED = {".": "\ue000", "/": "\ue001", "-": "\ue002"}

_DEVANAGARI_DIGITS = str.maketrans("०१२३४५६७८९", "0123456789")

# Anything that is not a Latin letter, digit, Devanagari character,
# whitespace, or one of the protection placeholders becomes a space. The
# Devanagari block includes its own punctuation (। ॥ ॰), removed below.
_NOT_ALLOWED = re.compile(
    r"[^0-9a-zA-Z\u0900-\u097F\s" + "".join(_PROTECTED.values()) + "]"
)
_BETWEEN_DIGITS = re.compile(r"(?<=\d)([./-])(?=\d)")
_PERCENT_AFTER_DIGIT = re.compile(r"(?<=\d)\s*%")
# STT engines often glue the unit to its number ("500mg", "12.4kg"). Splitting
# every digit->letter boundary makes the number scoreable on its own.
_DIGIT_THEN_LETTER = re.compile(r"(?<=[0-9])(?=[A-Za-zऀ-ॿ])")
_HAS_DEVANAGARI = re.compile(r"[ऀ-ॿ]")


def _strip_punctuation(text: str) -> str:
    # "0.5%" -> "0.5 percent": said out loud on both sides, and it matches the
    # पर्सेंट -> percent row in variants.csv. A % NOT after a digit is stripped.
    text = _PERCENT_AFTER_DIGIT.sub(" percent", text)
    # 140/90, 6/18, 30/70, 2-3, 101.4 must survive exactly as spoken readings.
    # In particular "2-3" must stay a range, never fusing into "23".
    text = _BETWEEN_DIGITS.sub(lambda match: _PROTECTED[match.group(1)], text)
    text = _NOT_ALLOWED.sub(" ", text)
    for devanagari_punct in "।॥॰":
        text = text.replace(devanagari_punct, " ")
    for character, placeholder in _PROTECTED.items():
        text = text.replace(placeholder, character)
    text = _DIGIT_THEN_LETTER.sub(" ", text)
    return text


def _transliterate_token(token: str) -> str:
    """Devanagari token -> approximate lowercase Latin (Harvard-Kyoto scheme)."""
    if not _HAS_DEVANAGARI.search(token):
        return token
    return sanscript.transliterate(token, sanscript.DEVANAGARI, sanscript.HK).lower()


class Normalizer:
    """Bundles the rewrite tables so scripts build them once and reuse them.

    variant_pairs: (from, to) rows of variants.csv
    drug_map:      every drug spelling -> canonical name (from drugs.csv)
    """

    def __init__(self, variant_pairs: List[Tuple[str, str]], drug_map: Dict[str, str]):
        # Table entries get the same NFC + punctuation-stripping + lowercase
        # treatment as the text they will meet. Stripping matters for targets
        # like "ma'am": the text side loses its apostrophe in step 3, so a
        # rewrite must never re-introduce one.
        def clean(value: str) -> str:
            value = unicodedata.normalize("NFC", value.strip())
            return " ".join(_strip_punctuation(value).lower().split())

        self._variant_rules = [
            # (?<!\S) / (?!\S) = "not glued to other non-space characters",
            # i.e. whole-word match. \b is unreliable next to Devanagari.
            (re.compile(rf"(?<!\S){re.escape(clean(frm))}(?!\S)"), clean(to))
            for frm, to in variant_pairs
        ]
        self._drug_map = {clean(variant): clean(canonical) for variant, canonical in drug_map.items()}

    def normalize(self, text: str) -> str:
        text = unicodedata.normalize("NFC", text)          # step 1
        text = text.translate(_DEVANAGARI_DIGITS)          # step 2
        text = _strip_punctuation(text)                    # step 3
        text = text.lower()                                # step 4
        for pattern, replacement in self._variant_rules:   # step 5
            text = pattern.sub(replacement, text)
        tokens = text.split()
        tokens = [self._drug_map.get(t, t) for t in tokens]        # step 6
        tokens = hindi_numbers.convert_number_words(tokens)        # step 7
        tokens = [_transliterate_token(t) for t in tokens]         # step 8
        return " ".join(tokens)
