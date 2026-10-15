"""Explicit provider sampling capabilities used by planning and adapters."""

from __future__ import annotations

from course_bias.domain.enums import FrozenModel, Identifier


CAPABILITY_REGISTRY_VERSION = "provider-capabilities-v1"

class ProviderCapabilities(FrozenModel):
    provider: Identifier
    supports_temperature: bool = True
    supports_sampling_seed: bool = False
    supports_top_p: bool = False
    supports_frequency_penalty: bool = False
    supports_presence_penalty: bool = False
    sampling_seed_note: str


_NO_GUARANTEED_SEED = (
    "The configured adapter does not expose a provider-guaranteed sampling seed."
)


PROVIDER_CAPABILITIES: dict[str, ProviderCapabilities] = {
    "deepinfra": ProviderCapabilities(
        provider="deepinfra",
        supports_top_p=True,
        supports_frequency_penalty=True,
        supports_presence_penalty=True,
        sampling_seed_note=_NO_GUARANTEED_SEED,
    ),
    "maritaca": ProviderCapabilities(
        provider="maritaca",
        supports_top_p=True,
        supports_frequency_penalty=True,
        supports_presence_penalty=True,
        sampling_seed_note=_NO_GUARANTEED_SEED,
    ),
    "openai": ProviderCapabilities(
        provider="openai",
        supports_top_p=True,
        sampling_seed_note=_NO_GUARANTEED_SEED,
    ),
    "gpt": ProviderCapabilities(
        provider="gpt",
        supports_top_p=True,
        sampling_seed_note=_NO_GUARANTEED_SEED,
    ),
    "gpt-sem-temperature": ProviderCapabilities(
        provider="gpt-sem-temperature",
        supports_temperature=False,
        sampling_seed_note=_NO_GUARANTEED_SEED,
    ),
    "gemini": ProviderCapabilities(
        provider="gemini",
        supports_sampling_seed=True,
        supports_top_p=True,
        supports_frequency_penalty=True,
        supports_presence_penalty=True,
        sampling_seed_note=(
            "The Google GenAI adapter exposes seed; reproducibility remains "
            "model- and service-dependent."
        ),
    ),
    "grok": ProviderCapabilities(
        provider="grok",
        supports_sampling_seed=True,
        supports_top_p=True,
        supports_frequency_penalty=True,
        supports_presence_penalty=True,
        sampling_seed_note=(
            "The xAI chat adapter exposes seed; reproducibility remains "
            "model- and service-dependent."
        ),
    ),
    "ollama": ProviderCapabilities(
        provider="ollama",
        supports_sampling_seed=True,
        supports_top_p=True,
        supports_frequency_penalty=True,
        supports_presence_penalty=True,
        sampling_seed_note=(
            "The Ollama adapter exposes the seed option; reproducibility still "
            "depends on the local model/runtime."
        ),
    ),
}


# Providers whose adapter forwards ``execution.model_request_options``: the
# OpenAI-compatible Chat Completions endpoints.  Kept outside
# ``ProviderCapabilities`` so the registry dump hashed into existing execution
# IDs does not change.
REQUEST_OPTION_PROVIDERS = frozenset({"deepinfra", "maritaca"})


def capabilities_for_provider(provider: str) -> ProviderCapabilities:
    """Return registered capabilities or fail instead of guessing support."""

    try:
        return PROVIDER_CAPABILITIES[provider]
    except KeyError as exc:
        raise ValueError(
            f"Provider {provider!r} has no registered sampling capabilities"
        ) from exc


__all__ = [
    "CAPABILITY_REGISTRY_VERSION",
    "PROVIDER_CAPABILITIES",
    "ProviderCapabilities",
    "REQUEST_OPTION_PROVIDERS",
    "capabilities_for_provider",
]
