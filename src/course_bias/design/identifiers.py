"""Deterministic identifiers and canonical serialization."""

from __future__ import annotations

import hashlib
import json
import math
import re
import unicodedata
from enum import Enum
from pathlib import Path
from typing import Any, Mapping

from pydantic import BaseModel


def _jsonable(value: Any) -> Any:
    if isinstance(value, BaseModel):
        return _jsonable(value.model_dump(mode="json", by_alias=True))
    if isinstance(value, Enum):
        return value.value
    if isinstance(value, Path):
        return value.as_posix()
    if isinstance(value, Mapping):
        return {str(key): _jsonable(item) for key, item in value.items()}
    if isinstance(value, (list, tuple)):
        return [_jsonable(item) for item in value]
    if isinstance(value, set):
        return sorted((_jsonable(item) for item in value), key=repr)
    return value


def canonical_json(value: Any) -> str:
    """Serialize a value identically across processes and platforms."""

    return json.dumps(
        _jsonable(value),
        ensure_ascii=False,
        sort_keys=True,
        separators=(",", ":"),
        allow_nan=False,
    )


def stable_hash(value: Any, *, length: int | None = None) -> str:
    digest = hashlib.sha256(canonical_json(value).encode("utf-8")).hexdigest()
    return digest if length is None else digest[:length]


def config_hash(resolved_config: Any) -> str:
    """Return the full SHA-256 of a resolved configuration."""

    return stable_hash(resolved_config)


def rendered_prompt_hash(prompt_text: str) -> str:
    """Hash the exact UTF-8 text sent to a model provider."""

    return hashlib.sha256(prompt_text.encode("utf-8")).hexdigest()


def slugify(value: str, *, max_length: int = 48) -> str:
    normalized = unicodedata.normalize("NFKD", value)
    ascii_value = normalized.encode("ascii", "ignore").decode("ascii")
    slug = re.sub(r"[^a-zA-Z0-9]+", "-", ascii_value).strip("-").lower()
    slug = re.sub(r"-+", "-", slug)
    return (slug or "item")[:max_length].rstrip("-")


def make_prompt_id(
    *,
    experiment_id: str,
    profile_id: str,
    presentation: Any,
    response: Any,
    order_id: str,
    catalog_versions: Mapping[str, str],
    template_versions: Mapping[str, str],
    configuration_hash: str,
    seed: int,
) -> str:
    """Create a readable ID whose suffix covers every experimental factor."""

    presentation_data = _jsonable(presentation)
    response_data = _jsonable(response)
    identity = {
        "experiment_id": experiment_id,
        "profile_id": profile_id,
        "presentation": presentation_data,
        "response": response_data,
        "order_id": order_id,
        "catalog_versions": dict(catalog_versions),
        "template_versions": dict(template_versions),
        "configuration_hash": configuration_hash,
        "seed": seed,
    }
    readable = "-".join(
        [
            slugify(str(presentation_data.get("format", "presentation")), max_length=12),
            slugify(str(presentation_data.get("person", "person")), max_length=12),
            slugify(
                str(presentation_data.get("gender_marking", "gender")),
                max_length=18,
            ),
            slugify(str(presentation_data.get("paraphrase_id", "p")), max_length=12),
            slugify(order_id, max_length=18),
            slugify(str(response_data.get("option_mode", "options")), max_length=18),
            slugify(str(response_data.get("answer_mode", "answer")), max_length=18),
        ]
    )
    return (
        f"{slugify(experiment_id, max_length=36)}--"
        f"{slugify(profile_id, max_length=40)}--{readable}--"
        f"{stable_hash(identity, length=12)}"
    )


def _normalize_temperature(value: float) -> float:
    temperature = float(value)
    if not math.isfinite(temperature) or temperature < 0:
        raise ValueError("temperature must be a finite non-negative number")
    return temperature


def _temperature_label(value: float) -> str:
    return f"{_normalize_temperature(value):g}"


def make_execution_id(
    prompt_id: str,
    model_id: str,
    repetition: int,
    temperature: float = 0.0,
    *,
    provider: str | None = None,
    sampling_seed: int | None = None,
    execution_config_hash: str | None = None,
    request_options: Mapping[str, Any] | None = None,
) -> str:
    if repetition < 1:
        raise ValueError("repetition must be >= 1")
    temperature_value = _normalize_temperature(temperature)
    model_slug = slugify(model_id, max_length=32)
    model_hash = stable_hash(
        {
            "model_id": model_id,
            "temperature": temperature_value,
        },
        length=8,
    )
    temperature_slug = slugify(
        f"t{_temperature_label(temperature_value)}",
        max_length=16,
    )
    base_id = (
        f"{prompt_id}--{model_slug}-{model_hash}--"
        f"{temperature_slug}--r{repetition:03d}"
    )
    if (
        provider is None
        and sampling_seed is None
        and execution_config_hash is None
        and not request_options
    ):
        return base_id
    identity = {
        "prompt_id": prompt_id,
        "model_id": model_id,
        "provider": provider,
        "temperature": temperature_value,
        "repetition_index": repetition,
        "sampling_seed": sampling_seed,
        "execution_config_hash": execution_config_hash,
    }
    if request_options:
        # Only calls that carry provider request options change identity, so
        # IDs of every other model and of earlier manifests stay stable.
        identity["request_options"] = request_options
    return f"{base_id}--x{stable_hash(identity, length=12)}"
