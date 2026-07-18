"""Number-word -> digit conversion for Hindi (Devanagari) and English.

WHY: STT systems write numbers inconsistently ("पचास", "fifty", "50").
Doses and vitals are the whole point of this benchmark, so before scoring
we convert number WORDS to digits in both the reference and the hypothesis.

Coverage (limits documented in METHODOLOGY.md):
- Hindi: exact words for 0-100 (Hindi numbers 1-99 are irregular single
  words, so they are simply listed), including alternate spellings the STT
  engines actually produce (छे for 6, अठसठ for 68, एकसठ for 61, अठासी
  for 88), plus composition with सौ (x100) and हज़ार (x1000):
  "पाँच सौ" -> 500, "एक सौ बीस" -> 120, "डेढ़ सौ" -> 150.
  आधा/आधी and English "half" -> 0.5; डेढ़ -> 1.5; ढाई -> 2.5; सवा -> 1.25.
- English: zero..thousand, including "twenty five" style composition.

Two plain number words in a row are SEPARATE numbers, never a sum:
"दो तीन महीने" is the spoken range 2-3 and becomes "2 3"; "एक एक बूँद"
(one drop in EACH eye) becomes "1 1". An earlier version summed every run
of number words, so "दो तीन महीने" silently became "5 महीने" -- a scoring
bug, fixed here. Words only combine where real speech composes one number:
around a multiplier ("एक सौ चालीस" -> 140) and English tens+unit
("twenty five" -> 25).

Decimals spoken with "point" are joined afterwards: "2 point 5" (or
"दो पॉइंट फाइव", once variants.csv has rewritten पॉइंट/फाइव to the English
words) becomes "2.5".

NOT covered: साढ़े ("...and a half"), digit-by-digit readings like
"one twenty" for 120, and lakh/crore.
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
    # Alternate spellings the STT engines actually write (seen in real
    # transcripts) or that are common in print. Same numbers, second forms.
    "छे": 6, "छै": 6, "बाइस": 22, "सताईस": 27, "अठाईस": 28,
    "इकत्तीस": 31, "अडतीस": 38, "चवालीस": 44, "अडतालीस": 48,
    "तिरेपन": 53, "अठावन": 58, "एकसठ": 61, "तिरेसठ": 63, "चौसठ": 64,
    "सरसठ": 67, "सडसठ": 67, "अठसठ": 68, "अडसठ": 68,
    "उन्यासी": 79, "उन्नासी": 79, "सतासी": 87, "अठासी": 88,
    "पचानवे": 95, "अठानवे": 98, "अट्ठारह": 18, "ब्यालीस": 42,
    "ब्यासी": 82, "सत्यानवे": 97,
    # Clinically common fractions ("half tablet", "1.5 tablets"); आदा is an
    # observed STT spelling of आधा -- a complete word that reads as "half".
    # Truncations (निन्याने for 99) and real other words (अवसर for अड़सठ)
    # deliberately stay UNlisted: those are transcription errors, not
    # alternate spellings.
    "आधा": 0.5, "आधी": 0.5, "आदा": 0.5, "डेढ़": 1.5, "ढाई": 2.5, "सवा": 1.25,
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
_MULTIPLIERS: Dict[str, int] = {
    "सौ": 100, "हज़ार": 1000, "हजार": 1000, "hundred": 100, "thousand": 1000,
}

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


def _ends_in_tens(value: Number) -> bool:
    """True for 20, 30 ... 90 -- also 520, 640: a unit digit can follow."""
    return isinstance(value, int) and value % 10 == 0 and 20 <= value % 100 <= 90


def _join_point_decimals(tokens: List[str]) -> List[str]:
    """["3", "point", "75"] -> ["3.75"]; ["point", "5"] -> ["0.5"].

    The spoken forms of a decimal: "3 point 75" and (for values below one,
    as in "Timolol point five percent") a bare "point 5". "point" only ever
    joins with a plain whole number directly after it, so the ordinary
    English word "point" never glues unrelated text together.
    """
    joined: List[str] = []
    i = 0
    while i < len(tokens):
        if tokens[i] == "point" and i + 1 < len(tokens) and tokens[i + 1].isdigit():
            if joined and joined[-1].isdigit():
                joined[-1] = joined[-1] + "." + tokens[i + 1]
            else:
                joined.append("0." + tokens[i + 1])
            i += 2
        else:
            joined.append(tokens[i])
            i += 1
    return joined


def convert_number_words(tokens: List[str]) -> List[str]:
    """Replace number words with digit tokens.

    ["पाँच", "सौ", "mg"]       -> ["500", "mg"]
    ["twenty", "five", "days"]  -> ["25", "days"]
    ["दो", "तीन", "महीने"]      -> ["2", "3", "महीने"]  (spoken range: TWO numbers)
    ["एक", "एक", "बूँद"]        -> ["1", "1", "बूँद"]   (one drop each: TWO numbers)

    Adjacent number words combine into ONE number only where real speech
    composes one: after a multiplier ("एक सौ चालीस" -> 140) or after an
    English-style tens word ("twenty five" -> 25). Everything else flushes
    the finished number and starts a new one.

    Digit tokens that are ALREADY digits ("120") are left untouched and never
    combined -- otherwise "bp 120 80" would wrongly become "bp 200".
    """
    converted: List[str] = []
    current: Union[Number, None] = None  # the number value being built up
    after_multiplier = False  # did `current` just absorb सौ/हज़ार/hundred?

    def flush() -> None:
        if current is not None:
            converted.append(_format_number(current))

    for token in tokens:
        if token in UNITS:
            value = UNITS[token]
            small_integer = isinstance(value, int)
            if current is None:
                current = value
            elif after_multiplier and small_integer and value < 100:
                current += value  # "एक सौ चालीस" -> 100 + 40
                after_multiplier = False
            elif _ends_in_tens(current) and small_integer and 1 <= value <= 9:
                current += value  # "twenty five" -> 25, "five hundred twenty five" -> 525
            else:
                flush()  # two plain number words in a row: separate numbers
                current = value
                after_multiplier = False
        elif token in MULTIPLIERS:
            multiplier = MULTIPLIERS[token]
            if current is None:
                current = multiplier  # bare "सौ" -> 100
            elif current < multiplier:
                current = current * multiplier  # "पाँच सौ" -> 500, "डेढ़ सौ" -> 150
            else:
                flush()  # "सौ सौ" or bigger-than-multiplier: keep the pieces apart
                current = multiplier
            after_multiplier = True
        else:
            flush()
            current = None
            after_multiplier = False
            converted.append(token)
    flush()
    return _join_point_decimals(converted)
