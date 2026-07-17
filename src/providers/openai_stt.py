"""OpenAI speech-to-text (gpt-4o-transcribe, or whisper-1 via config).

The file is named openai_stt.py (not openai.py) so it can never be confused
with the 'openai' pip package it imports.
"""
from __future__ import annotations

import os
from pathlib import Path

from src.providers.base import Provider, TranscriptionResult, to_plain_dict


class OpenAIProvider(Provider):
    name = "openai"

    def __init__(self, settings: dict):
        if not os.environ.get("OPENAI_API_KEY"):
            raise SystemExit(
                "ERROR: 'openai' is enabled in config.yaml but OPENAI_API_KEY "
                "is missing. Copy .env.example to .env and fill it in."
            )
        from openai import OpenAI

        self.client = OpenAI()  # reads OPENAI_API_KEY from the environment
        self.model = settings.get("model", "gpt-4o-transcribe")
        self.language = settings.get("language", "hi")
        # Without a prompt, gpt-4o-transcribe writes Hindi audio in Urdu
        # (Perso-Arabic) script on some clips and Devanagari on others. The
        # prompt only pins the SCRIPT -- it names no drugs or numbers, so it
        # does not leak benchmark content.
        self.prompt = settings.get("prompt", "")

    def transcribe(self, wav_path: Path) -> TranscriptionResult:
        extra = {"prompt": self.prompt} if self.prompt else {}
        with open(wav_path, "rb") as audio_file:
            response = self.client.audio.transcriptions.create(
                model=self.model,
                file=audio_file,
                language=self.language,
                **extra,
            )
        return TranscriptionResult(
            text=response.text or "",
            raw=to_plain_dict(response),
            model_version=self.model,
            mode="transcribe+script-prompt" if self.prompt else "transcribe",
        )
