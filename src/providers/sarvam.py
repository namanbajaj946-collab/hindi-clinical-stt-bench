"""Sarvam AI speech-to-text (saaras:v3) -- an India-focused STT service."""
from __future__ import annotations

import os
from pathlib import Path

from src.providers.base import Provider, TranscriptionResult, to_plain_dict


class SarvamProvider(Provider):
    name = "sarvam"

    def __init__(self, settings: dict):
        api_key = os.environ.get("SARVAM_API_KEY")
        if not api_key:
            raise SystemExit(
                "ERROR: 'sarvam' is enabled in config.yaml but SARVAM_API_KEY "
                "is missing. Copy .env.example to .env and fill it in."
            )
        # Imported here (not at the top) so the other providers still work
        # if this SDK is ever missing or broken.
        from sarvamai import SarvamAI

        self.client = SarvamAI(api_subscription_key=api_key)
        self.model = settings.get("model", "saaras:v3")
        self.language_code = settings.get("language_code", "hi-IN")
        self.mode = settings.get("mode", "transcribe")

    def transcribe(self, wav_path: Path) -> TranscriptionResult:
        with open(wav_path, "rb") as audio_file:
            response = self.client.speech_to_text.transcribe(
                file=audio_file,
                model=self.model,
                language_code=self.language_code,
                mode=self.mode,
            )
        return TranscriptionResult(
            text=response.transcript or "",
            raw=to_plain_dict(response),
            model_version=self.model,
            mode=self.mode,  # recorded in outputs, as different modes score differently
        )
