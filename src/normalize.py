"""Text normalization applied IDENTICALLY to reference and hypothesis.

WHY: we only want to penalize a provider for real mistakes, not for writing
the same word in a different-but-equivalent way ("बीपी" vs "bp", "पचास" vs
"50", "पैरासिटामोल" vs "paracetamol").

The EXACT order of steps (also documented in METHODOLOGY.md -- changing the
order changes scores):
  1. Unicode NFC normalization
  2. Devanagari digits -> ASCII digits
  3. strip punctuation (decimal points inside numbers survive)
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

# Placeholder (a Unicode private-use character that never occurs in text)
# used to protect decimal points like "0.5" while all other punctuation is
# being stripped.
_DOT_PLACEHOLDER = "\ue000"

_DEVANAGARI_DIGITS = str.maketrans("०१२३४५६७८९", "0123456789")

# Anything that is not a Latin letter, digit, Devanagari character, or
# whitespace becomes a space. The Devanagari block includes its own
# punctuation (। ॥ ॰), which is removed separately below.
_NOT_ALLOWED = re.compile(r"[^0-9a-zA-Zऀ-ॿ\s]")
_DECIMAL_POINT = re.compile(r"(?<=\d)\.(?=\d)")
_HAS_DEVANAGARI = re.compile(r"[ऀ-ॿ]")


def _strip_punctuation(text: str) -> str:
    text = _DECIMAL_POINT.sub(_DOT_PLACEHOLDER, text)
    text = _NOT_ALLOWED.sub(" ", text)
    for devanagari_punct in "।॥॰":
        text = text.replace(devanagari_punct, " ")
    return text.replace(_DOT_PLACEHOLDER, ".")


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
        # NFC + lowercase the table entries so they meet the text (which goes
        # through the same treatment) in an identical form.
        def clean(value: str) -> str:
            return unicodedata.normalize("NFC", value.strip()).lower()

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
