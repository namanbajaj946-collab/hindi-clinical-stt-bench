"""Google Cloud Speech-to-Text v2 (OPTIONAL provider).

Google needs a service-account JSON file, which takes some console setup.
If the credentials are not configured this provider raises ProviderSkip, and
04_transcribe.py prints a warning and carries on -- it never crashes the run.
"""
from __future__ import annotations

import os
from pathlib import Path

from src.providers.base import Provider, ProviderSkip, TranscriptionResult


class GoogleProvider(Provider):
    name = "google"

    def __init__(self, settings: dict):
        credentials = os.environ.get("GOOGLE_APPLICATION_CREDENTIALS", "")
        project = os.environ.get("GOOGLE_CLOUD_PROJECT", "")
        if not credentials or not Path(credentials).exists() or not project:
            raise ProviderSkip(
                "google: GOOGLE_APPLICATION_CREDENTIALS and/or GOOGLE_CLOUD_PROJECT "
                "not set (or the credentials file does not exist). Skipping this "
                "OPTIONAL provider -- see .env.example to enable it."
            )
        from google.cloud import speech_v2

        self.speech_v2 = speech_v2
        self.client = speech_v2.SpeechClient()
        self.language_code = settings.get("language_code", "hi-IN")
        # "_" means the default recognizer -- no console setup needed.
        self.recognizer = f"projects/{project}/locations/global/recognizers/_"

    def transcribe(self, wav_path: Path) -> TranscriptionResult:
        config = self.speech_v2.RecognitionConfig(
            auto_decoding_config=self.speech_v2.AutoDetectDecodingConfig(),
            language_codes=[self.language_code],
            model="long",
        )
        request = self.speech_v2.RecognizeRequest(
            recognizer=self.recognizer,
            config=config,
            content=wav_path.read_bytes(),
        )
        response = self.client.recognize(request=request)
        # Each result covers a stretch of audio; alternative [0] is the best guess.
        text = " ".join(
            result.alternatives[0].transcript
            for result in response.results
            if result.alternatives
        )
        return TranscriptionResult(
            text=text,
            raw=type(response).to_dict(response),
            model_version="google-stt-v2/long",
            mode="recognize",
        )
