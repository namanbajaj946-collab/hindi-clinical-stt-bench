"""Score every provider transcript against the reference sentences.

For each clip the reference sentence and the transcript are first normalized
IDENTICALLY (the 8 pinned steps in src/normalize.py, documented in
METHODOLOGY.md), then compared: WER, CER, drug-name outcomes (correct /
dangerous_substitution / wrong_or_missing) and number accuracy.

Outputs:
  results/scores.csv      one row per provider x clip (plus normalized texts)
  results/aggregates.csv  provider x condition (bucket=ALL) and
                          provider x condition x bucket roll-ups

Run:  python scripts/05_score.py
"""
from __future__ import annotations

import sys
from collections import Counter, defaultdict
from pathlib import Path
from typing import List, Optional

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from src import common, score
from src.normalize import Normalizer

SCORE_COLUMNS = [
    "provider", "filename", "speaker", "sentence_id", "condition", "bucket", "status",
    "wer", "cer", "ref_words", "ref_chars",
    "drugs_total", "drugs_correct", "drugs_dangerous", "drugs_wrong",
    "numbers_total", "numbers_matched", "number_accuracy",
    "ref_normalized", "hyp_normalized",
]
AGG_COLUMNS = [
    "provider", "condition", "bucket", "clips", "clips_errored",
    "wer", "cer",
    "drugs_total", "drugs_correct", "drugs_dangerous", "drugs_wrong", "drug_accuracy",
    "numbers_total", "numbers_matched", "number_accuracy",
]


def score_one(transcript_row: dict, sentence: dict, ref_norm: str,
              normalizer: Normalizer, confusable: dict) -> dict:
    """All metrics for one clip. Rates are floats here; formatting happens later."""
    hyp_norm = normalizer.normalize(transcript_row["transcript"])
    if hyp_norm:
        wer = score.word_error_rate(ref_norm, hyp_norm)
        cer = score.char_error_rate(ref_norm, hyp_norm)
    else:
        wer, cer = 1.0, 1.0  # empty transcript = everything deleted
    drug_counts = Counter(
        r["status"] for r in score.score_drugs(sentence["drug_list"], hyp_norm, confusable)
    )
    numbers = score.score_numbers(sentence["number_list"], score.extract_numbers(hyp_norm))
    return {
        "wer": wer,
        "cer": cer,
        "ref_words": len(ref_norm.split()),
        "ref_chars": len(ref_norm),
        "drugs_total": len(sentence["drug_list"]),
        "drugs_correct": drug_counts[score.DRUG_CORRECT],
        "drugs_dangerous": drug_counts[score.DRUG_DANGEROUS],
        "drugs_wrong": drug_counts[score.DRUG_WRONG],
        "numbers_total": numbers["total"],
        "numbers_matched": numbers["matched"],
        "number_accuracy": numbers["accuracy"],
        "hyp_normalized": hyp_norm,
    }


def aggregate_group(rows: List[dict]) -> dict:
    """Roll clip rows up into one row. WER/CER are weighted by reference length,
    which makes them corpus-level rates: total errors / total reference words."""
    ok = [r for r in rows if r["status"] == "ok"]

    def weighted(rate_key: str, weight_key: str) -> Optional[float]:
        total_weight = sum(r[weight_key] for r in ok)
        if not total_weight:
            return None
        return sum(r[rate_key] * r[weight_key] for r in ok) / total_weight

    def ratio(part_key: str, whole_key: str) -> Optional[float]:
        whole = sum(r[whole_key] for r in ok)
        return (sum(r[part_key] for r in ok) / whole) if whole else None

    return {
        "clips": len(rows),
        "clips_errored": len(rows) - len(ok),
        "wer": weighted("wer", "ref_words"),
        "cer": weighted("cer", "ref_chars"),
        "drugs_total": sum(r["drugs_total"] for r in ok),
        "drugs_correct": sum(r["drugs_correct"] for r in ok),
        "drugs_dangerous": sum(r["drugs_dangerous"] for r in ok),
        "drugs_wrong": sum(r["drugs_wrong"] for r in ok),
        "drug_accuracy": ratio("drugs_correct", "drugs_total"),
        "numbers_total": sum(r["numbers_total"] for r in ok),
        "numbers_matched": sum(r["numbers_matched"] for r in ok),
        "number_accuracy": ratio("numbers_matched", "numbers_total"),
    }


def formatted(rows: List[dict], columns: List[str]) -> List[dict]:
    """floats -> 4-decimal strings, None -> empty, so the CSVs read cleanly."""
    out = []
    for row in rows:
        clean = {}
        for key in columns:
            value = row.get(key, "")
            if value is None:
                clean[key] = ""
            elif isinstance(value, float):
                clean[key] = f"{value:.4f}"
            else:
                clean[key] = value
        out.append(clean)
    return out


def main() -> None:
    print("05_score: normalizing and scoring every transcript ...")
    sentences = common.load_sentences()
    drug_map, confusable = common.load_drug_tables()
    normalizer = Normalizer(common.load_variants(), drug_map)

    provider_csvs = sorted(common.TRANSCRIPTS_DIR.glob("*.csv"))
    if not provider_csvs:
        raise SystemExit("ERROR: no transcripts found. Run 'python scripts/04_transcribe.py' first.")

    ref_norm_cache, warned_ids = {}, set()
    clip_rows: List[dict] = []
    for csv_path in provider_csvs:
        provider = csv_path.stem
        for t in common.read_csv_plain(csv_path):  # plain reader: transcripts may span lines
            try:
                speaker, sentence_id, condition = common.parse_clip_filename(t["filename"])
            except ValueError as exc:
                print(f"  WARNING: skipping row in {csv_path.name}: {exc}")
                continue
            sentence = sentences.get(sentence_id)
            if sentence is None:
                if sentence_id not in warned_ids:
                    print(f"  WARNING: sentence_id '{sentence_id}' is not in data/sentences.csv "
                          "-- transcripts are stale? Skipping its clips.")
                    warned_ids.add(sentence_id)
                continue
            ref_norm = ref_norm_cache.setdefault(
                sentence_id, normalizer.normalize(sentence["text"])
            )
            row = {
                "provider": provider,
                "filename": t["filename"],
                "speaker": speaker,
                "sentence_id": sentence_id,
                "condition": condition,
                "bucket": sentence["bucket"],
                "status": t["status"],
                "ref_normalized": ref_norm,
                "hyp_normalized": "",
            }
            if t["status"] == "ok":
                row.update(score_one(t, sentence, ref_norm, normalizer, confusable))
            clip_rows.append(row)

    if not clip_rows:
        raise SystemExit("ERROR: nothing could be scored -- see the warnings above.")

    # Group into provider x condition x bucket, plus a bucket=ALL roll-up.
    groups = defaultdict(list)
    for row in clip_rows:
        groups[(row["provider"], row["condition"], row["bucket"])].append(row)
        groups[(row["provider"], row["condition"], "ALL")].append(row)
    agg_rows = []
    for provider, condition, bucket in sorted(groups, key=lambda k: (k[0], k[1], k[2] != "ALL", k[2])):
        agg = {"provider": provider, "condition": condition, "bucket": bucket}
        agg.update(aggregate_group(groups[(provider, condition, bucket)]))
        agg_rows.append(agg)

    scores_path = common.RESULTS_DIR / "scores.csv"
    agg_path = common.RESULTS_DIR / "aggregates.csv"
    common.write_csv_dicts(scores_path, formatted(clip_rows, SCORE_COLUMNS), SCORE_COLUMNS)
    common.write_csv_dicts(agg_path, formatted(agg_rows, AGG_COLUMNS), AGG_COLUMNS)
    print(f"  {len(clip_rows)} clip scores -> {scores_path}")
    print(f"  {len(agg_rows)} aggregate rows -> {agg_path}")


if __name__ == "__main__":
    main()
