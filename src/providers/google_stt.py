"""Google Speech-to-Text v1 via plain HTTP with an API key (OPTIONAL provider).

WHY v1 and not v2: Google's newer v2 API only accepts service-account
credentials, which take console setup many people find painful. The v1 REST
endpoint accepts a simple API key (the AIza... string from the Cloud console),
so this provider posts the audio there directly using Python's built-in
urllib -- no Google SDK needed. The API key must belong to a project with
"Cloud Speech-to-Text API" enabled and billing turned on.

If GOOGLE_API_KEY is not set this provider raises ProviderSkip, and
04_transcribe.py prints a warning and carries on.
"""
from __future__ import annotations

import base64
import json
import os
import urllib.error
import urllib.request
from pathlib import Path

from src.providers.base import Provider, ProviderSkip, TranscriptionResult

RECOGNIZE_URL = "https://speech.googleapis.com/v1/speech:recognize"


class GoogleProvider(Provider):
    name = "google"

    def __init__(self, settings: dict):
        api_key = os.environ.get("GOOGLE_API_KEY", "")
        if not api_key:
            raise ProviderSkip(
                "google: GOOGLE_API_KEY not set. Skipping this OPTIONAL provider "
                "-- see .env.example to enable it."
            )
        self.api_key = api_key
        self.language_code = settings.get("language_code", "hi-IN")
        self.model = settings.get("model", "latest_long")

    def transcribe(self, wav_path: Path) -> TranscriptionResult:
        # The WAV file's own header tells Google the sample rate and bit
        # depth, so no encoding fields are needed. Sync recognize allows up
        # to ~1 minute of audio -- far more than one benchmark clip.
        payload = {
            "config": {"languageCode": self.language_code, "model": self.model},
            "audio": {"content": base64.b64encode(wav_path.read_bytes()).decode("ascii")},
        }
        request = urllib.request.Request(
            f"{RECOGNIZE_URL}?key={self.api_key}",
            data=json.dumps(payload).encode("utf-8"),
            headers={"Content-Type": "application/json"},
        )
        try:
            with urllib.request.urlopen(request, timeout=120) as response:
                raw = json.loads(response.read().decode("utf-8"))
        except urllib.error.HTTPError as error:
            # Surface Google's own explanation (e.g. "API not enabled") so a
            # failed run tells you exactly what to fix in the Cloud console.
            detail = error.read().decode("utf-8", errors="replace")[:500]
            raise RuntimeError(f"google returned HTTP {error.code}: {detail}")

        text = " ".join(
            result["alternatives"][0].get("transcript", "")
            for result in raw.get("results", [])
            if result.get("alternatives")
        )
        return TranscriptionResult(
            text=text.strip(),
            raw=raw,
            model_version=f"google-stt-v1/{self.model}",
            mode="recognize",
        )
