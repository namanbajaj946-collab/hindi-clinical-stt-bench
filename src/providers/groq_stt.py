"""Groq-hosted Whisper (whisper-large-v3).

Groq exposes an OpenAI-compatible API, so we reuse the openai client library
and only point it at Groq's server address.
"""
from __future__ import annotations

import os
from pathlib import Path

from src.providers.base import Provider, TranscriptionResult, to_plain_dict

GROQ_BASE_URL = "https://api.groq.com/openai/v1"


class GroqProvider(Provider):
    name = "groq"

    def __init__(self, settings: dict):
        api_key = os.environ.get("GROQ_API_KEY")
        if not api_key:
            raise SystemExit(
                "ERROR: 'groq' is enabled in config.yaml but GROQ_API_KEY "
                "is missing. Copy .env.example to .env and fill it in."
            )
        from openai import OpenAI

        self.client = OpenAI(api_key=api_key, base_url=GROQ_BASE_URL)
        self.model = settings.get("model", "whisper-large-v3")

    def transcribe(self, wav_path: Path) -> TranscriptionResult:
        with open(wav_path, "rb") as audio_file:
            response = self.client.audio.transcriptions.create(
                model=self.model,
                file=audio_file,
                language="hi",
            )
        return TranscriptionResult(
            text=response.text or "",
            raw=to_plain_dict(response),
            model_version=self.model,
            mode="transcribe",
        )
