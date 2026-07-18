# hindi-clinical-stt-bench

A small, honest benchmark asking one question: **when a doctor speaks
Hindi/Hinglish clinical sentences — "paracetamol 500 mg दिन में तीन बार" — how
safely do today's speech-to-text (STT) systems transcribe them?**

Word error rate alone can't answer that: a transcript can be 90% "correct" and
still swap **amlodipine** (blood pressure) for **amiodarone** (heart rhythm) —
a real, dispensable, wrong drug. So besides WER/CER this benchmark scores what
clinically matters:

- **drug names** — correct / **dangerous sound-alike substitution** / wrong-or-missing
- **numbers** — doses, frequencies, vitals, follow-up intervals
- both in a **clean** recording and with **OPD background noise** mixed in

Everything is scripted read speech from consenting volunteers. No real patient
audio, no real patient data, anywhere. See [METHODOLOGY.md](METHODOLOGY.md)
for what the numbers mean — including what this benchmark does **not** claim —
and [RUNBOOK.md](RUNBOOK.md) for the exact commands.

## Results (2026-07-18 run)

60 owner-authored OPD sentences × 2 conditions, read by four volunteer
speakers (the clips share one collapsed speaker label in the manifest),
scored against
Sarvam `saaras:v3`, OpenAI `gpt-4o-transcribe`, and Groq-hosted
`whisper-large-v3`. Full tables and the worst-failure gallery:
[docs/results-2026-07-18/](docs/results-2026-07-18/).

![WER by provider](docs/results-2026-07-18/leaderboard_chart.png)

| Provider | WER clean | WER opd | Drug acc. clean | Drug acc. opd | Number acc. clean | Number acc. opd |
|---|---|---|---|---|---|---|
| sarvam | **15.1%** | **15.9%** | 80.0% | 73.3% | **98.7%** | **100%** |
| openai | 18.2% | 22.1% | **86.7%** | **80.0%** | 90.9% | 84.4% |
| groq | 29.4% | 34.9% | 73.3% | 46.7% | 80.5% | 80.5% |

Headlines: Sarvam missed exactly **one number out of 154** across both
conditions — and none under OPD noise. OpenAI hears drug names best, but
under noise it invents numbers ("130/85" became "130/40") and whole phrases
("Dolo 650" became "दो लोग 650"), and it needs a script-pinning prompt to
stop writing Hindi audio in Urdu script. Whisper-large-v3's drug accuracy
halves under OPD noise. Zero dangerous sound-alike substitutions this run.
The failure gallery is dominated by vitals: BP readings, Snellen fractions,
and a weight ("68 से 61") that every engine except Sarvam garbled.

**Scoring honesty note.** Entity metrics are only as fair as their
normalization. Our first scoring pass summed adjacent Hindi number words
("दो तीन महीने" → "5 महीने") and lacked spellings like अठसठ (68) — so it
flagged transcripts that were actually *correct*. Both bugs were caught by
auditing the failure gallery against verbatim provider output, fixed
(`src/hindi_numbers.py`), and everything re-scored before publication; every
remaining number miss has been hand-verified as a real transcription error.

## How it works

```
data/sentences.csv        what should be said (reference text + labeled drugs/numbers)
        │ 01_make_manifest
data/manifest.csv         every expected clip: speaker x sentence x condition
        │ (volunteers record audio/raw/{speaker}_{sentence}_clean.wav)
        │ 02_validate_convert          03_mix_noise
audio/processed/*.wav  ──────────►  audio/noisy/*_opd.wav
        │ 04_transcribe  (mock / sarvam / openai / groq / google)
transcripts/<provider>.csv  + raw JSON cache + results/costs.csv
        │ 05_score       (normalize both sides identically, then compare)
results/scores.csv + results/aggregates.csv
        │ 06_report
results/leaderboard.md + results/failures.md + chart      07_export_hf → hf_dataset/
```

## Repo layout

| path | what lives there |
|---|---|
| `config.yaml` | speakers, conditions, SNR, seed, which providers run and with which models |
| `.env.example` | copy to `.env` and add API keys (never committed) |
| `data/` | sentence set, drug table, spelling-variants table, noise bed |
| `audio/raw|processed|noisy/` | recordings (gitignored — audio is released via Hugging Face, not git) |
| `scripts/01..07_*.py` | the pipeline, in running order |
| `scripts/make_social_card.py` | renders the shareable results card (PNG) from the aggregates |
| `src/` | shared library code (normalization, scoring, audio, providers) |
| `transcripts/`, `results/` | machine outputs (gitignored) |
| `tests/` | pytest suite + `make_dummy_audio.py` for a zero-cost dry run |
| `templates/` | consent form, HF dataset card, blog post skeleton |

## Every file's columns

### `data/sentences.csv` (hand-written; `#` comment lines allowed)

| column | meaning |
|---|---|
| `sentence_id` | short id like `a01`; the letter matches the bucket |
| `bucket` | one of `A_drug_dose`, `B_symptom_hinglish`, `C_doctor_instruction`, `D_vitals_numbers`, `E_followup` |
| `text` | the canonical Hinglish sentence the speaker reads |
| `drugs` | `;`-separated drug names in the sentence (canonical spelling), empty if none |
| `numbers` | `;`-separated clinically-important numbers, in spoken order; list a compound reading part by part (BP 140/90 → `140;90`, range 2-3 → `2;3`, but 101.4 stays `101.4`) |
| `trap` | note to self: what mistake this sentence is designed to catch |

### `data/drugs.csv`

| column | meaning |
|---|---|
| `canonical` | the one Latin spelling used for scoring (e.g. `amlodipine`) |
| `variants` | `;`-separated accepted spellings, including Devanagari (`एम्लोडिपिन`) |
| `confusable_with` | the dangerous sound-alike drug, if one exists (e.g. `amiodarone`) |

### `data/variants.csv`

| column | meaning |
|---|---|
| `from` → `to` | whole-word rewrites applied to reference AND hypothesis (e.g. `बीपी` → `bp`), so equivalent spellings never count as errors |

### `data/manifest.csv` (written by 01)

| column | meaning |
|---|---|
| `filename` | `{speaker}_{sentence_id}_{condition}.wav` — the exact required name |
| `speaker` / `sentence_id` / `condition` | the three parts of that name (`condition` is `clean` or `opd`) |
| `bucket` / `text` / `drugs` / `numbers` | copied from sentences.csv for convenience |

### `results/validation_report.csv` (written by 02)

| column | meaning |
|---|---|
| `filename` | raw recording checked |
| `status` | `ok`, `warn` (converted, but see notes), `error` (NOT converted) |
| `duration_s` | length in seconds (must be 1–30) |
| `clipped_pct` | % of samples at full volume (>1% ⇒ distorted recording warning) |
| `sample_rate` / `channels` | original format before conversion |
| `notes` | plain-language explanation of any problem |

### `transcripts/<provider>.csv` (written by 04; one file per provider)

| column | meaning |
|---|---|
| `filename` | clip transcribed |
| `transcript` | the provider's text — empty when `status=error` (never invented) |
| `model_version` | model that answered (e.g. `saaras:v3`, `whisper-large-v3`) |
| `mode` | provider mode setting recorded for reproducibility |
| `run_timestamp` | when this clip was actually transcribed |
| `status` | `ok` or `error` |
| `error` | the error message when `status=error` |

Raw JSON API responses are kept per clip in `transcripts/raw/<provider>/` —
that folder is also the cache: delete a file to force that clip to be re-sent.

### `results/costs.csv` (appended by 04)

| column | meaning |
|---|---|
| `run_timestamp` / `provider` / `model` | which run billed what |
| `api_calls` | successful API calls made in this run (cache hits cost nothing) |
| `audio_seconds` | seconds of audio successfully transcribed — multiply by the provider's per-minute price to estimate spend |

### `results/scores.csv` (written by 05; one row per provider × clip)

| column | meaning |
|---|---|
| `provider` / `filename` / `speaker` / `sentence_id` / `condition` / `bucket` | which transcript of which clip |
| `status` | copied from the transcript row; `error` rows have empty metrics |
| `wer` / `cer` | word / character error rate on normalized text (0 = perfect, can exceed 1) |
| `ref_words` / `ref_chars` | size of the normalized reference (used for aggregation weights) |
| `drugs_total` / `drugs_correct` / `drugs_dangerous` / `drugs_wrong` | drug-name outcomes (see METHODOLOGY.md) |
| `numbers_total` / `numbers_matched` / `number_accuracy` | in-order number matching |
| `ref_normalized` / `hyp_normalized` | both texts after normalization — read these when a score surprises you |

### `results/aggregates.csv` (written by 05)

| column | meaning |
|---|---|
| `provider` / `condition` / `bucket` | the group; `bucket=ALL` rows are the headline roll-up |
| `clips` / `clips_errored` | clips in the group / how many had no transcript |
| `wer` / `cer` | corpus-level rates (reference-length-weighted; errored clips excluded) |
| `drugs_*`, `drug_accuracy` | summed drug outcomes and `correct/total` |
| `numbers_*`, `number_accuracy` | summed number outcomes and `matched/total` |

### `hf_dataset/metadata.csv` (written by 07)

| column | meaning |
|---|---|
| `file_name` | relative WAV path (`audio/...`), per Hugging Face *audiofolder* rules |
| `text` | canonical reference sentence |
| `speaker` / `condition` / `bucket` / `drugs` / `numbers` | as in the manifest |

## Licensing

- **Code** (everything runnable in this repo): [MIT](LICENSE).
- **Audio recordings and sentence texts**: released separately under
  **CC BY 4.0**, with signed speaker consent (see `templates/consent_form.md`).
  Audio is distributed via Hugging Face (`scripts/07_export_hf.py`), not git.

## Safety notes

- API keys live only in `.env` (gitignored). Never commit keys.
- `audio/`, `transcripts/`, `results/` are gitignored: recordings are published
  only through the consented HF release, and transcripts/results are
  regenerable machine output.
- A failed API call is recorded as `status=error` — a transcript is **never**
  fabricated to fill the gap.
- This benchmark measures transcription quality. It is **not** a certification
  that any system is safe for unsupervised clinical use.
