"""Provider registry: turns the config.yaml 'enabled' list into live objects."""
from __future__ import annotations

from typing import List

from src.providers.base import (  # noqa: F401  (re-exported for convenience)
    Provider,
    ProviderSkip,
    TranscriptionResult,
    to_plain_dict,
    with_retries,
)


def build_providers(config: dict) -> List[Provider]:
    """Construct every provider enabled in config.yaml.

    A provider that raises ProviderSkip (e.g. google without credentials) is
    skipped with a warning. Any other constructor error (like a missing API
    key for an explicitly enabled provider) stops the run loudly.
    """
    from src.providers.google_stt import GoogleProvider
    from src.providers.groq_stt import GroqProvider
    from src.providers.mock import MockProvider
    from src.providers.openai_stt import OpenAIProvider
    from src.providers.sarvam import SarvamProvider

    provider_settings = config.get("providers", {})
    factories = {
        "mock": lambda: MockProvider(seed=int(config.get("seed", 42))),
        "sarvam": lambda: SarvamProvider(provider_settings.get("sarvam", {})),
        "openai": lambda: OpenAIProvider(provider_settings.get("openai", {})),
        "groq": lambda: GroqProvider(provider_settings.get("groq", {})),
        "google": lambda: GoogleProvider(provider_settings.get("google", {})),
    }

    providers: List[Provider] = []
    for name in provider_settings.get("enabled", []):
        if name not in factories:
            raise SystemExit(
                f"ERROR: unknown provider '{name}' in config.yaml. "
                f"Known providers: {sorted(factories)}"
            )
        try:
            providers.append(factories[name]())
        except ProviderSkip as reason:
            print(f"WARNING: {reason}")
    return providers
