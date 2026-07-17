---
license: cc-by-4.0
language:
  - hi
  - en
task_categories:
  - automatic-speech-recognition
tags:
  - medical
  - hindi
  - hinglish
  - code-switching
  - benchmark
pretty_name: "TODO: dataset name"
---

# TODO: Dataset name

<!-- Every "TODO" below must be filled in before uploading. -->

## Dataset summary

TODO: 2-3 plain sentences. Example shape: "N scripted Hindi/Hinglish clinical
sentences (drug + dose instructions, symptom descriptions, vitals, follow-up
advice) read aloud by M volunteer speakers, in a clean condition and with OPD
background noise mixed at X dB SNR. Built to benchmark speech-to-text systems
on Indian clinical speech."

## Who made it and why

TODO: who you are, why this exists, link to the GitHub repo (code is MIT
licensed there; this audio + text is CC BY 4.0).

## What one row contains

| column | meaning |
|---|---|
| `file_name` | path of the WAV clip (16 kHz, mono, 16-bit) |
| `text` | the canonical reference sentence the speaker read |
| `speaker` | anonymous speaker code (s01, s02, ...) |
| `condition` | `clean` (quiet recording) or `opd` (noise mixed in afterwards) |
| `bucket` | sentence category (drug+dose, symptoms, instructions, vitals, follow-up) |
| `drugs` | drug names in the sentence, `;`-separated (empty if none) |
| `numbers` | clinically important numbers in the sentence, `;`-separated |

## Speakers and recording setup

TODO: how many speakers, age range, gender mix, native languages/accents,
recording devices and environment, consent procedure (every speaker signed a
CC BY 4.0 release form).

## Known limitations

- Scripted READ speech, not spontaneous doctor-patient conversation.
- The `opd` condition is clean speech with noise mixed in digitally -- real
  noisy recordings differ (room echo, distance, the speaker raising their voice).
- TODO: speaker count / accent coverage caveats.
- No real patient data anywhere: sentences are fictional and contain no
  personal health information.

## Ethical considerations

Voices are personal data. Every speaker consented in writing to open CC BY 4.0
release. Sentences are fictional; any resemblance to real patients is
coincidental. This dataset measures transcription quality -- it must NOT be
used as evidence that any system is safe for unsupervised clinical use.

## Citation

TODO: how you want to be cited (name, year, repo URL).
