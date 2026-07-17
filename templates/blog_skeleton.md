# TODO: Title — e.g. "I benchmarked speech-to-text on Hindi clinical speech. Here's what scared me."

<!-- A skeleton to write the announcement post from. Every section has notes on
     what belongs in it; delete the notes as you write. -->

## The hook (2-3 sentences)

Open with the single most alarming concrete failure from results/failures.md —
ideally a dangerous drug substitution, quoted verbatim: what the doctor said,
what the machine heard. Then one sentence: this post is about measuring that
properly.

## Why I built this

- Who you are (final-year MBBS student), what you saw in OPD that made
  dictation/transcription feel both inevitable and risky.
- The gap: STT benchmarks exist for English podcasts, not for "paracetamol 500
  mg दिन में तीन बार" said over OPD noise.
- What exists today (generic Hindi ASR numbers) and why that doesn't answer
  the clinical question.

## What the benchmark actually measures

- The five sentence buckets, one example each (use your real sentences).
- Clean vs OPD-noise conditions, and how the noise mixing works (one sentence).
- Why WER is NOT the headline: a 10% WER can hide a swapped drug name.
  The headline metrics: drug accuracy, dangerous substitutions, number accuracy.
- Link METHODOLOGY.md for normalization details; be upfront that WER on
  romanized Hinglish is approximate.

## Results

- Paste the leaderboard table (results/leaderboard.md) and the chart PNG.
- 2-3 observations, e.g.: which provider leads, how much everyone degrades
  under noise, whether any dangerous substitutions occurred and by whom.

## The failures that matter (the heart of the post)

- 3-4 blocks from results/failures.md, each: reference → what each provider
  heard → why it's clinically scary (wrong drug dispensed, 10x dose, wrong
  follow-up interval).

## Honest limitations

- Scripted read speech by N speakers; digitally mixed noise; small sentence
  set; transliteration-based WER. Copy the "does NOT claim" list from
  METHODOLOGY.md in plain words.

## What's next + call for contributions

- More speakers/accents/sentences, real (consented) OPD acoustics, more
  providers.
- Where the data lives (HF link), where the code lives (GitHub link), how to
  add a provider or volunteer a voice (consent form link).

## Footer

- License note (code MIT, data CC BY 4.0), thanks to volunteer speakers,
  contact handle.
