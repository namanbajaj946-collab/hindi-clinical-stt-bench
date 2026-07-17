# Runbook

The exact commands, in order, from a fresh clone to a leaderboard. Every
command below was run and verified on macOS with the system Python 3.9.

## 1. One-time setup

```bash
git clone <your-repo-url> hindi-clinical-stt-bench   # or skip if you have it
cd hindi-clinical-stt-bench
python3 -m venv .venv
source .venv/bin/activate        # every later command assumes this is active
pip install -r requirements.txt
```

(If you prefer not to activate, prefix every `python`/`pytest` below with
`.venv/bin/`.)

## 2. Zero-cost dry run (mock provider, fake audio)

Proves the whole pipeline works on your machine before any recording or spend.
`config.yaml` ships with only `mock` enabled, so this costs nothing.

```bash
python tests/make_dummy_audio.py        # 3 fake clips + a fake noise bed
python scripts/01_make_manifest.py      # expected-clips list (3 of 6 will be "MISSING" -- fine)
python scripts/02_validate_convert.py   # check + convert to 16 kHz mono
python scripts/03_mix_noise.py          # create the noisy "opd" versions
python scripts/04_transcribe.py         # mock "API": free, offline, seeded errors
python scripts/05_score.py              # WER/CER + drug + number metrics
python scripts/06_report.py             # leaderboard.md, failures.md, chart
python -m pytest                        # must be fully green (24 tests)
```

Now open `results/leaderboard.md` and `results/failures.md`. You should see the
mock's planted **dangerous substitution** (amlodipine → amiodarone) at the top
of failures.md — that is the pipeline catching exactly what it exists to catch.

## 3. Real data

1. **Author the sentence set**: replace the SAMPLE rows in
   `data/sentences.csv`, `data/drugs.csv`, `data/variants.csv` (formats:
   README.md). Keep the `# comment` header lines or delete them; both work.
2. **Record the noise bed**: one 1–5 minute WAV of OPD ambience with **no
   intelligible speech** (rules: `data/noise/README.md`) at
   `data/noise/opd_bed.wav`. Any sample rate/channels — script 03 converts.
3. **Collect consent, then record volunteers** (`templates/consent_form.md` —
   review it with your institution first). Quiet room, phone mic is fine.
   One WAV per sentence, named **exactly** `{speaker}_{sentence_id}_clean.wav`
   (e.g. `s01_a03_clean.wav`), dropped into `audio/raw/`.
   Run `python scripts/01_make_manifest.py` any time to see what is still
   missing or misnamed.
4. **Configure**: list your speakers in `config.yaml` (`speakers: [s01, s02]`),
   enable real providers under `providers.enabled`, and put the matching API
   keys in `.env` (`cp .env.example .env`, then edit).

## 4. Real run

```bash
python scripts/01_make_manifest.py
python scripts/02_validate_convert.py   # fix anything marked X before continuing
python scripts/03_mix_noise.py
python scripts/04_transcribe.py --limit 2    # smoke-test spend on 2 clips first
python scripts/04_transcribe.py              # then the full set
python scripts/05_score.py
python scripts/06_report.py
```

Check `results/costs.csv` after step 04 — it records the audio-seconds each
provider actually billed.

## 5. Publish (optional, after real data + consent forms)

```bash
python scripts/07_export_hf.py
```

Then fill every TODO in `hf_dataset/README.md` and upload the `hf_dataset/`
folder to Hugging Face (web upload works). Never publish with SAMPLE data or
without signed consent forms.

## Re-running: what is safe

- Every script is idempotent — re-running skips work already done.
- 04 caches every API answer in `transcripts/raw/<provider>/`; a clip that
  succeeded is **never re-billed**; failed clips retry automatically next run.
- Force redoing things: `--force` on 02/03/04/07, or delete a cached JSON in
  `transcripts/raw/<provider>/` to re-send just that clip.
- 05 and 06 are free and always safe to re-run.
- After **editing sentences or recording new takes**: re-run from 01; also
  delete stale entries in `transcripts/raw/` for any sentence whose text
  changed (the cached transcript belongs to the old wording).
