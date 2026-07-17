"""Free offline provider that fakes transcripts from the reference text.

WHY: lets you test the whole pipeline (04 -> 05 -> 06) end-to-end at zero
cost before spending money on real APIs. To give the scorer something to
find, it deliberately injects errors -- all seeded, so every run is
identical:

- the first sentence (by id) whose drug has a dangerous sound-alike gets
  that drug SWAPPED for the sound-alike (must show up as a
  dangerous_substitution in scoring),
- the first OTHER sentence containing numbers gets one number corrupted
  (e.g. "15" -> "51"),
- occasionally a harmless word is dropped so WER is not always zero, with
  one extra drop in the noisy "opd" condition so clean vs opd differ.
"""
from __future__ import annotations

import random
import re
from pathlib import Path

from src import common
from src.providers.base import Provider, TranscriptionResult


def corrupt_number(number: str) -> str:
    """Deterministically produce a wrong-but-plausible number ('15' -> '51')."""
    if number.isdigit():
        reversed_digits = number[::-1]
        if len(number) > 1 and reversed_digits != number and not reversed_digits.startswith("0"):
            return reversed_digits
        return str(int(number) + 10)
    return "1" + number  # decimals like 0.5 -> 10.5


def swap_confusable_drug(text: str, drug: str, confusable: str) -> str:
    """Replace a drug name with its dangerous sound-alike (whole word)."""
    pattern = rf"(?<!\S){re.escape(drug)}(?!\S)"
    return re.sub(pattern, confusable, text, flags=re.IGNORECASE)


class MockProvider(Provider):
    name = "mock"

    def __init__(self, seed: int):
        self.seed = seed
        self.sentences = common.load_sentences()
        _, self.confusable = common.load_drug_tables()

        # Pick the seeded error targets ONCE, deterministically.
        self.drug_target = None
        self.number_target = None
        for sentence_id in sorted(self.sentences):
            drugs = self.sentences[sentence_id]["drug_list"]
            if self.drug_target is None and any(d.lower() in self.confusable for d in drugs):
                self.drug_target = sentence_id
        for sentence_id in sorted(self.sentences):
            if sentence_id != self.drug_target and self.sentences[sentence_id]["number_list"]:
                self.number_target = sentence_id
                break

    def transcribe(self, wav_path: Path) -> TranscriptionResult:
        speaker, sentence_id, condition = common.parse_clip_filename(wav_path.name)
        sentence = self.sentences.get(sentence_id)
        if sentence is None:
            raise ValueError(f"mock: sentence_id '{sentence_id}' not found in data/sentences.csv")

        text = sentence["text"]
        injected = []

        if sentence_id == self.drug_target:
            for drug in sentence["drug_list"]:
                confusable = self.confusable.get(drug.lower())
                if confusable:
                    text = swap_confusable_drug(text, drug, confusable)
                    injected.append(f"drug_swap:{drug}->{confusable}")
                    break

        if sentence_id == self.number_target:
            number = sentence["number_list"][0]
            wrong = corrupt_number(number)
            text = re.sub(rf"(?<!\S){re.escape(number)}(?!\S)", wrong, text, count=1)
            injected.append(f"number_swap:{number}->{wrong}")

        # Seeded per-file randomness (keyed by filename, so re-runs and file
        # order changes make no difference): sometimes drop a harmless word.
        rng = random.Random(f"{self.seed}:{wav_path.name}")
        protected = {d.lower() for d in sentence["drug_list"]} | set(sentence["number_list"])
        drop_count = (1 if rng.random() < 0.4 else 0) + (1 if condition == "opd" else 0)
        words = text.split()
        for _ in range(drop_count):
            droppable = [i for i, w in enumerate(words) if w.lower() not in protected]
            if len(words) > 4 and droppable:
                words.pop(rng.choice(droppable))
                injected.append("word_drop")
        text = " ".join(words)

        return TranscriptionResult(
            text=text,
            raw={"note": "mock transcript derived from the reference text", "injected_errors": injected},
            model_version="mock-v1",
            mode="transcribe",
        )
