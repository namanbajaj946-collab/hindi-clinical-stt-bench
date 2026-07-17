"""Scoring: WER/CER plus the clinically-weighted entity metrics.

WER (word error rate) treats every word equally -- but for clinical safety,
getting "paracetamol" and "500" right matters far more than getting "के बाद"
right. So besides WER/CER this module scores two entity types explicitly:
drug names (with dangerous sound-alike detection) and numbers.
"""
from __future__ import annotations

import difflib
from typing import Dict, List, Optional

import jiwer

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
    """All number tokens in a normalized text, in the order they appear."""
    numbers = []
    for token in normalized_text.split():
        canon = canonical_number(token)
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
    """
    hyp_tokens = set(normalized_hyp.split())
    results = []
    for drug in ref_drugs:
        drug = drug.strip().lower()
        if drug in hyp_tokens:
            status = DRUG_CORRECT
        elif confusable.get(drug) in hyp_tokens:
            status = DRUG_DANGEROUS
        else:
            status = DRUG_WRONG
        results.append({"drug": drug, "status": status})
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
