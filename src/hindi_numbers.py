"""Number-word -> digit conversion for Hindi (Devanagari) and English.

WHY: STT systems write numbers inconsistently ("पचास", "fifty", "50").
Doses and vitals are the whole point of this benchmark, so before scoring
we convert number WORDS to digits in both the reference and the hypothesis.

Coverage (limits documented in METHODOLOGY.md):
- Hindi: exact words for 0-100 (Hindi numbers 1-99 are irregular single
  words, so they are simply listed), plus composition with सौ (x100) and
  हज़ार (x1000): "पाँच सौ" -> 500, "एक सौ बीस" -> 120. आधा/आधी and English
  "half" -> 0.5; डेढ़ -> 1.5; ढाई -> 2.5.
- English: zero..hundred, including "twenty five" style composition.
NOT covered: साढ़े ("...and a half"), digit-by-digit readings like
"one twenty" for 120, lakh/crore, and decimals spoken with "point".
"""
from __future__ import annotations

import unicodedata
from typing import Dict, List, Union

Number = Union[int, float]

_HINDI_UNITS: Dict[str, Number] = {
    "शून्य": 0, "एक": 1, "दो": 2, "तीन": 3, "चार": 4,
    "पाँच": 5, "पांच": 5, "छह": 6, "छः": 6, "सात": 7, "आठ": 8, "नौ": 9,
    "दस": 10, "ग्यारह": 11, "बारह": 12, "तेरह": 13, "चौदह": 14,
    "पंद्रह": 15, "पन्द्रह": 15, "सोलह": 16, "सत्रह": 17, "अठारह": 18,
    "उन्नीस": 19, "बीस": 20, "इक्कीस": 21, "बाईस": 22, "तेईस": 23,
    "चौबीस": 24, "पच्चीस": 25, "छब्बीस": 26, "सत्ताईस": 27, "अट्ठाईस": 28,
    "उनतीस": 29, "तीस": 30, "इकतीस": 31, "बत्तीस": 32, "तैंतीस": 33,
    "चौंतीस": 34, "पैंतीस": 35, "छत्तीस": 36, "सैंतीस": 37, "अड़तीस": 38,
    "उनतालीस": 39, "चालीस": 40, "इकतालीस": 41, "बयालीस": 42,
    "तैंतालीस": 43, "चौवालीस": 44, "पैंतालीस": 45, "छियालीस": 46,
    "सैंतालीस": 47, "अड़तालीस": 48, "उनचास": 49, "पचास": 50,
    "इक्यावन": 51, "बावन": 52, "तिरपन": 53, "चौवन": 54, "पचपन": 55,
    "छप्पन": 56, "सत्तावन": 57, "अट्ठावन": 58, "उनसठ": 59, "साठ": 60,
    "इकसठ": 61, "बासठ": 62, "तिरसठ": 63, "चौंसठ": 64, "पैंसठ": 65,
    "छियासठ": 66, "सड़सठ": 67, "अड़सठ": 68, "उनहत्तर": 69, "सत्तर": 70,
    "इकहत्तर": 71, "बहत्तर": 72, "तिहत्तर": 73, "चौहत्तर": 74,
    "पचहत्तर": 75, "छिहत्तर": 76, "सतहत्तर": 77, "अठहत्तर": 78,
    "उनासी": 79, "अस्सी": 80, "इक्यासी": 81, "बयासी": 82, "तिरासी": 83,
    "चौरासी": 84, "पचासी": 85, "छियासी": 86, "सत्तासी": 87, "अट्ठासी": 88,
    "नवासी": 89, "नब्बे": 90, "इक्यानवे": 91, "बानवे": 92, "तिरानवे": 93,
    "चौरानवे": 94, "पंचानवे": 95, "छियानवे": 96, "सत्तानवे": 97,
    "अट्ठानवे": 98, "निन्यानवे": 99,
    # Clinically common fractions ("half tablet", "1.5 tablets")
    "आधा": 0.5, "आधी": 0.5, "डेढ़": 1.5, "ढाई": 2.5,
}

_ENGLISH_UNITS: Dict[str, Number] = {
    "zero": 0, "one": 1, "two": 2, "three": 3, "four": 4, "five": 5,
    "six": 6, "seven": 7, "eight": 8, "nine": 9, "ten": 10,
    "eleven": 11, "twelve": 12, "thirteen": 13, "fourteen": 14,
    "fifteen": 15, "sixteen": 16, "seventeen": 17, "eighteen": 18,
    "nineteen": 19, "twenty": 20, "thirty": 30, "forty": 40, "fifty": 50,
    "sixty": 60, "seventy": 70, "eighty": 80, "ninety": 90,
    "half": 0.5,
}

# Multipliers combine with what came before them: "पाँच सौ" -> 5*100.
# A bare multiplier means 1x: "सौ" alone -> 100.
_MULTIPLIERS: Dict[str, int] = {"सौ": 100, "हज़ार": 1000, "हजार": 1000, "hundred": 100}

# Devanagari letters with a nukta dot (like ड़ in अड़तीस) have two Unicode
# encodings. NFC-normalizing the dictionary keys once here guarantees they
# match text that normalize.py has already NFC-normalized.
UNITS: Dict[str, Number] = {
    unicodedata.normalize("NFC", word): value
    for word, value in {**_HINDI_UNITS, **_ENGLISH_UNITS}.items()
}
MULTIPLIERS: Dict[str, int] = {
    unicodedata.normalize("NFC", word): value for word, value in _MULTIPLIERS.items()
}


def _format_number(value: Number) -> str:
    """5 -> '5', 500.0 -> '500', 0.5 -> '0.5'."""
    if float(value) == int(value):
        return str(int(value))
    return str(float(value))


def convert_number_words(tokens: List[str]) -> List[str]:
    """Replace runs of number words with a digit token.

    ["पाँच", "सौ", "mg"] -> ["500", "mg"]
    ["twenty", "five", "days"] -> ["25", "days"]

    Digit tokens that are ALREADY digits ("120") are left untouched and never
    combined -- otherwise "bp 120 80" would wrongly become "bp 200".
    """
    converted: List[str] = []
    current: Union[Number, None] = None  # the number value being built up

    def flush() -> None:
        if current is not None:
            converted.append(_format_number(current))

    for token in tokens:
        if token in UNITS:
            value = UNITS[token]
            current = value if current is None else current + value
        elif token in MULTIPLIERS:
            current = (1 if current is None else current) * MULTIPLIERS[token]
        else:
            flush()
            current = None
            converted.append(token)
    flush()
    return converted
