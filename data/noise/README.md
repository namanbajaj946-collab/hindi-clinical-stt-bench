# OPD background noise

Put a file called `opd_bed.wav` in this folder. `scripts/03_mix_noise.py`
mixes it under every clean recording to simulate a noisy outpatient
department (OPD).

What to record:

- 1–2 minutes of general OPD/waiting-area ambience (murmur, footsteps,
  fans, distant announcements).
- **No intelligible speech of identifiable patients or staff** — walk the
  corridor, don't point the phone at a conversation. This file will be
  published with the dataset.
- Any format is fine as long as it opens as a WAV; ideally convert it to
  16 kHz mono WAV first (ffmpeg does this in one command — see RUNBOOK.md).

For pipeline testing without a real recording, `tests/make_dummy_audio.py`
generates a synthetic stand-in noise file here.

`.wav` files in this folder are gitignored; replace this note if you decide
to version the noise bed.
