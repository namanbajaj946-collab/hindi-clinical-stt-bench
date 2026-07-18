# Methodology

How every number in `results/` is produced — precisely enough to reproduce or
criticize it. Read the last section ("What this benchmark does NOT claim")
before quoting any number.

## 1. Material

- **Sentences.** Hand-authored Hinglish clinical sentences in five buckets:
  A drug+dose, B symptoms, C doctor's instructions, D vitals/numbers,
  E follow-up. Each sentence declares its clinically-important `drugs` and
  `numbers` up front — scoring never guesses what mattered.
- **Speech.** Volunteers read each sentence once, in quiet, into whatever
  microphone they have. Recordings are converted to 16 kHz mono 16-bit WAV
  (`scripts/02`), the least-common-denominator format all APIs accept.
- **Conditions.**
  - `clean`: the converted recording as-is.
  - `opd`: the same recording with an OPD/ward noise bed mixed under it at a
    fixed signal-to-noise ratio (default **10 dB**, `config.yaml: snr_db`).
    Mixing (`scripts/03`, `src/audio_utils.py:mix_at_snr`) scales the noise so
    its average loudness (RMS) sits exactly `snr_db` decibels below the
    speech; if the sum would clip, speech and noise are scaled down
    *together*, preserving the ratio. The noise start-offset per clip comes
    from a random generator seeded with `"<seed>:<filename>"`, so runs are
    byte-identical on every machine.

## 2. Normalization (applied IDENTICALLY to reference and hypothesis)

A provider must not be penalized for writing the same thing differently
(`बीपी` vs `bp`, `पचास` vs `50`). Before any comparison, both texts pass
through these steps **in exactly this order** (implementation:
`src/normalize.py`; changing the order changes scores):

1. **Unicode NFC normalization** — Devanagari letters with a nukta (ज़, ड़)
   have two byte encodings; NFC forces one, so identical-looking words
   compare equal.
2. **Devanagari digits → ASCII digits** (१२० → 120).
3. **Strip punctuation** — everything that is not a letter, digit, Devanagari
   character, or whitespace becomes a space; danda marks (। ॥ ॰) are removed.
   Three exceptions, applied to reference and hypothesis alike:
   - `.` `/` `-` **between digits survive as-is**: 101.4, 140/90, 6/18,
     30/70, and 2-3 stay whole (in particular a range like "2-3" can never
     fuse into "23");
   - `%` **after a digit becomes the word "percent"** ("0.5%" → "0.5
     percent"), so the symbol and the spoken word compare equal (add
     प्रतिशत/पर्सेंट → percent rows in variants.csv to catch the Hindi
     spellings too);
   - a digit glued to a following letter **splits apart** ("500mg" →
     "500 mg", "12.4kg" → "12.4 kg") — engines often fuse the unit onto the
     number, which would otherwise hide the number from scoring.
4. **Lowercase** Latin letters.
5. **`data/variants.csv` rewrites** — whole-word equivalences, e.g.
   बीपी → bp, टैबलेट → tablet.
6. **Drug spellings → canonical name** — every accepted variant from
   `data/drugs.csv` (Latin misspellings, Devanagari renderings) becomes the
   one canonical Latin name.
7. **Number words → digits** (`src/hindi_numbers.py`) — Hindi number words
   0–100 (every one is an irregular word, so they are a curated dictionary,
   including alternate spellings the engines really produce: पांच/पाँच,
   छे/छह, अठसठ/अड़सठ, ब्यासी/बयासी), composition with सौ/हज़ार (पाँच सौ →
   500, एक सौ छब्बीस → 126), English words zero–thousand ("twenty five" →
   25), fractions आधा/half → 0.5, डेढ़ → 1.5, ढाई → 2.5, सवा → 1.25, and
   spoken decimals with "point" ("दो पॉइंट फाइव" → 2.5 via variants.csv,
   "पॉइंट पांच परसेंट" → 0.5 percent). **Two plain number words in a row are
   separate numbers, never a sum**: "दो तीन महीने" is the spoken range 2-3
   and becomes `2 3`; "एक एक बूँद" (one drop in each eye) becomes `1 1`.
   Words combine into one number only where real speech composes one —
   around a multiplier ("एक सौ चालीस" → 140) or English tens+unit
   ("twenty five" → 25). The alternate-spelling policy mirrors the drug
   rule: a complete word that reads as the number counts (सत्यानवे → 97);
   truncations (निन्याने for 99) and real other words (अवसर for अड़सठ) stay
   errors.
8. **Transliterate leftover Devanagari to Latin** using the
   **Harvard-Kyoto scheme** from `indic-transliteration` (version pinned in
   `requirements.txt`), lowercased.

**Known limitations of this normalization — read before trusting WER:**

- Step 8 is approximate by design. Harvard-Kyoto is a fixed, reversible
  scheme, but a provider's own romanization ("bukhaar") will not always match
  HK's ("bukhAra" → "bukhara"), so **WER on transliterated text overstates
  error**. That is why drug and number metrics — which are immune to this, via
  steps 6–7 — are the headline numbers.
- Step 7 combines number *words* only. A digit token never merges with a
  neighbor: "120 80" stays two numbers (or "बीपी 120 बटा 80" would become
  200), which also means the rare mixed form "3 सौ" stays `3 100` instead of
  300. Number words above 100 that are not सौ/हज़ार compositions are not
  handled.
- Steps 5–6 only know the variants listed in `data/variants.csv` and
  `data/drugs.csv`. An unlisted spelling counts as an error — extending those
  two tables is how the benchmark gets fairer.

## 3. Metrics

All computed by `scripts/05_score.py` on the normalized texts.

- **WER** (word error rate) and **CER** (character error rate) via
  `jiwer`: substitutions+deletions+insertions divided by reference length.
  0 is perfect; values above 1.0 are possible (many insertions). An empty
  transcript scores WER=CER=1.0 (everything deleted).
- **Drug outcomes.** For each drug the sentence declares:
  - `correct` — the canonical name appears in the normalized hypothesis;
  - `dangerous_substitution` — it doesn't, but its known sound-alike from
    `drugs.csv: confusable_with` does. Counted separately because it is the
    worst outcome: the pharmacy dispenses a *real but wrong* drug;
  - `wrong_or_missing` — anything else (garbled, dropped).
  `drug_accuracy = correct / total`. Each transcript token is evidence that
  counts **once**: in a sentence naming both partners of a sound-alike pair,
  a single correctly-transcribed partner is claimed by its own match and
  cannot simultaneously count as a "dangerous substitution" of the other.
- **Number accuracy.** Reference numbers (declared per sentence) are aligned
  against all numbers found in the hypothesis **in order** using difflib's
  longest-matching-blocks. A compound reading contributes each part: "140/90"
  is the numbers 140 and 90, "2-3" is 2 and 3 — matching how the sentences.csv
  `numbers` column lists them (`140;90`); "101.4" stays one number. "15" heard as "50" is a miss; an extra inserted
  number does not destroy credit for the others. `accuracy = matched / total`;
  empty when the sentence declares no numbers.
- **Aggregates** (`results/aggregates.csv`): grouped by provider × condition
  (bucket=ALL) and provider × condition × bucket. WER/CER are
  **reference-length-weighted** means of per-clip rates — i.e. corpus-level:
  total errors / total reference length. Drug/number aggregates are summed
  counts, then `correct/total`. Clips with `status=error` (the provider never
  returned a transcript) are **excluded from metric averages** and reported in
  `clips_errored` instead — silently averaging them in would either hide the
  failure or fabricate a score.

## 4. Providers and settings

Configured in `config.yaml`; keys come from `.env`. One API call per clip,
with exponential-backoff retries (4 attempts). Raw JSON responses are cached —
a clip that succeeded is never re-billed; failed clips are retried on the next
run and recorded as `status=error`, never invented.

| provider | model (default) | settings sent |
|---|---|---|
| `sarvam` | `saaras:v3` | `language_code=hi-IN`, `mode=transcribe` |
| `openai` | `gpt-4o-transcribe` (alt: `whisper-1`) | `language=hi` |
| `groq` | `whisper-large-v3` | OpenAI-compatible endpoint, `language=hi` |
| `google` | Speech-to-Text v2, model `long` | `language_codes=[hi-IN]`, default recognizer; **optional** — skipped with a warning when credentials are absent |
| `mock` | `mock-v1` | free, offline; fakes transcripts from the reference text and injects **seeded** errors (one dangerous drug swap, one number swap, occasional word drops — one extra in `opd`) so the whole pipeline can be exercised at zero cost |

Every transcript row records `model_version` and `mode`, because scores are
only comparable within one model+mode combination.

## 5. Reproducibility

- One `seed` in `config.yaml` drives noise offsets and the mock's errors, both
  keyed per filename — so re-runs, partial runs, and re-ordered files all
  produce identical output.
- Dependency versions are pinned in `requirements.txt`; the transliteration
  scheme is pinned to Harvard-Kyoto; provider `model_version` is recorded per
  transcript. Real STT APIs may still change silently behind the same model
  name — `run_timestamp` in the transcripts is the honest bound on that.

## 6. What this benchmark does NOT claim

- **This is scripted read speech, not real OPD audio.** Volunteers reading
  sentences in quiet rooms, with noise mixed in digitally afterwards. Real
  clinical speech is spontaneous, disfluent, farther from the mic, echoey, and
  spoken *over* noise (people raise their voices in noise — the Lombard
  effect — which digital mixing cannot reproduce).
- **The speaker set is small and not representative** of India's accents,
  ages, or genders. Results say "on these voices", nothing more.
- **The sentence set is small and hand-picked** to probe specific failure
  modes; it is a probe, not a population sample. Bucket-level numbers on few
  sentences are especially noisy.
- **WER/CER here are approximations** (transliteration, step 8 above). Compare
  providers on the entity metrics first.
- **A good score is not a safety certification.** Nothing here shows any
  system is fit for unsupervised clinical transcription; the benchmark exists
  to measure — and publicize — exactly the failures that make supervision
  necessary.
- **No real patients were recorded**; sentences are fictional. The benchmark
  therefore also cannot detect failure modes specific to real patient speech
  (age, illness, distress).
