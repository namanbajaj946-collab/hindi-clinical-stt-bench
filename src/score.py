"""Scoring: WER/CER plus the clinically-weighted entity metrics.

WER (word error rate) treats every word equally -- but for clinical safety,
getting "paracetamol" and "500" right matters far more than getting "के बाद"
right. So besides WER/CER this module scores two entity types explicitly:
drug names (with dangerous sound-alike detection) and numbers.
"""
from __future__ import annotations

import difflib
import re
from collections import Counter
from typing import Dict, List, Optional

import jiwer

# Inside one token, / and - separate number readings: "140/90" is the two
# numbers 140 and 90, "2-3" is a range's two ends. A decimal point does NOT
# separate: "101.4" is one number.
_NUMBER_SEPARATORS = re.compile(r"[/-]")

DRUG_CORRECT = "correct"
DRUG_DANGEROUS = "dangerous_substitution"
DRUG_WRONG = "wrong_or_missing"


def word_error_rate(reference: str, hypothesis: str) -> float:
    """WER on normalized text. 0.0 = perfect; can exceed 1.0 (many insertions)."""
    return jiwer.wer(reference, hypothesis)


def char_error_rate(reference: str, hypothesis: str) -> float:
    """CER -- like WER but per character; softer on spelling-level mistakes."""
    return jiwer.cer(reference, hypothesis)


def canonical_number(token: str) -> Optional[str]:
    """Canonical digit string: '080' -> '80', '0.50' -> '0.5'. None if not a number."""
    try:
        value = float(token)
    except ValueError:
        return None
    return str(int(value)) if value == int(value) else str(value)


def extract_numbers(normalized_text: str) -> List[str]:
    """All number readings in a normalized text, in the order they appear.

    Compound tokens contribute each part: "bp 140/90" yields ["140", "90"],
    "2-3 din" yields ["2", "3"] -- matching how sentences.csv lists them
    (numbers="140;90"). "101.4" stays a single number.
    """
    numbers = []
    for token in normalized_text.split():
        for part in _NUMBER_SEPARATORS.split(token):
            canon = canonical_number(part)
            if canon is not None:
                numbers.append(canon)
    return numbers


def score_drugs(
    ref_drugs: List[str], normalized_hyp: str, confusable: Dict[str, str]
) -> List[Dict[str, str]]:
    """Classify each reference drug mention.

    correct                : the canonical drug name appears in the hypothesis
    dangerous_substitution : the drug's known dangerous sound-alike appears
                             INSTEAD of it -- the worst possible outcome,
                             because the pharmacy would dispense a real but
                             wrong drug
    wrong_or_missing       : anything else (garbled or dropped)

    Each hypothesis token is evidence that can be used ONCE. In a sentence
    naming both partners of a sound-alike pair ("start Amitriptyline, don't
    stop Amlodipine"), a single "amlodipine" in the transcript belongs to the
    correctly-heard Amlodipine -- it must not ALSO count as a dangerous
    substitution of Amitriptyline. Exact matches are therefore claimed first,
    and substitution evidence only comes from tokens still unclaimed.
    """
    available = Counter(normalized_hyp.split())
    drugs = [drug.strip().lower() for drug in ref_drugs]
    results: List[Optional[Dict[str, str]]] = [None] * len(drugs)
    for i, drug in enumerate(drugs):  # pass 1: claim exact matches
        if available[drug] > 0:
            available[drug] -= 1
            results[i] = {"drug": drug, "status": DRUG_CORRECT}
    for i, drug in enumerate(drugs):  # pass 2: leftovers are subs or misses
        if results[i] is not None:
            continue
        sound_alike = confusable.get(drug, "")
        if sound_alike and available[sound_alike] > 0:
            available[sound_alike] -= 1
            results[i] = {"drug": drug, "status": DRUG_DANGEROUS}
        else:
            results[i] = {"drug": drug, "status": DRUG_WRONG}
    return results


def score_numbers(ref_numbers: List[str], hyp_numbers: List[str]) -> Dict[str, Optional[float]]:
    """Fraction of reference numbers present in the hypothesis IN ORDER.

    Alignment uses difflib, so '15' heard as '50' is a miss, while an extra
    inserted number does not destroy credit for the surrounding ones.
    accuracy is None when the reference contains no numbers.
    """
    ref = [canonical_number(n) or n.strip() for n in ref_numbers]
    matcher = difflib.SequenceMatcher(a=ref, b=hyp_numbers, autojunk=False)
    matched = sum(block.size for block in matcher.get_matching_blocks())
    total = len(ref)
    return {
        "total": total,
        "matched": matched,
        "accuracy": (matched / total) if total else None,
    }
