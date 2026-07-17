"""The interface every STT provider implements, plus shared helpers."""
from __future__ import annotations

import time
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable, Dict


class ProviderSkip(Exception):
    """Raised at construction when a provider cannot run but that is OK
    (e.g. google without credentials). 04_transcribe.py warns and moves on."""


@dataclass
class TranscriptionResult:
    """What one API call produced. status is 'ok' or 'error'; on error the
    text stays empty -- a transcript is NEVER invented."""

    text: str
    raw: Dict = field(default_factory=dict)  # raw API response, kept for audit
    model_version: str = ""
    mode: str = ""       # provider setting worth recording (e.g. sarvam's mode)
    status: str = "ok"
    error: str = ""


class Provider(ABC):
    """One STT service. Construction validates config/keys; transcribe() sends
    one WAV. On failure it simply raises -- retries and error bookkeeping are
    handled centrally in 04_transcribe.py."""

    name: str = "?"

    @abstractmethod
    def transcribe(self, wav_path: Path) -> TranscriptionResult:
        ...


def with_retries(
    call: Callable[[], TranscriptionResult], attempts: int = 4, first_delay: float = 2.0
) -> TranscriptionResult:
    """Run `call`; on exception wait 2s, 4s, 8s... and retry.

    Re-raises the final error so the caller records status=error. WHY retry at
    all: STT APIs fail transiently (rate limits, network blips) and one retry
    usually saves the run.
    """
    delay = first_delay
    for attempt in range(1, attempts + 1):
        try:
            return call()
        except Exception as exc:
            if attempt == attempts:
                raise
            print(f"    attempt {attempt} failed ({exc}); retrying in {delay:.0f}s")
            time.sleep(delay)
            delay *= 2
    raise RuntimeError("unreachable")  # for the type checker


def to_plain_dict(response: object) -> Dict:
    """Best-effort conversion of an SDK response object into a JSON-safe dict,
    so the raw API answer can be saved verbatim next to the transcript."""
    for method_name in ("model_dump", "dict", "to_dict"):
        method = getattr(response, method_name, None)
        if callable(method):
            try:
                return method()
            except Exception:
                pass
    return {"repr": repr(response)}
