"""Provider adapters for executing materialized prompt records."""

from __future__ import annotations

import asyncio
import os
import time
from collections.abc import Mapping
from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Any, Literal

from course_bias.domain.enums import deep_thaw_json
from course_bias.execution.capabilities import (
    REQUEST_OPTION_PROVIDERS,
    ProviderCapabilities,
    capabilities_for_provider,
)
from course_bias.execution.runner import (
    AdapterAttemptTrace,
    AdapterResponse,
    ExecutionRequest,
)


ProviderName = Literal[
    "deepinfra",
    "openai",
    "gpt",
    "gpt-sem-temperature",
    "maritaca",
    "gemini",
    "grok",
    "ollama",
]


class ProviderAdapterError(RuntimeError):
    """A provider adapter cannot produce a usable response."""

    def __init__(
        self,
        message: str,
        *,
        attempts: tuple[AdapterAttemptTrace, ...] = (),
    ) -> None:
        self.attempts = attempts
        super().__init__(message)


class _ProviderInvocationError(RuntimeError):
    """Internal marker that the provider method was actually invoked."""

    def __init__(self, original: Exception) -> None:
        self.original = original
        super().__init__(f"{type(original).__name__}: {original}")


@dataclass(frozen=True, slots=True)
class RetryConfig:
    max_attempts: int = 3
    initial_delay_seconds: float = 1.0
    backoff_multiplier: float = 2.0

    def __post_init__(self) -> None:
        if self.max_attempts < 1:
            raise ValueError("max_attempts must be >= 1")
        if self.initial_delay_seconds < 0:
            raise ValueError("initial_delay_seconds must be >= 0")
        if self.backoff_multiplier < 1:
            raise ValueError("backoff_multiplier must be >= 1")


class ProviderAdapter:
    """Async adapter for provider dispatch and retry handling.

    The current execution pipeline stores a single canonical ``prompt_text`` in
    each request. Providers that accept chat messages receive it as one user
    message; provider-specific system/user splitting can be added later without
    changing the runner contract.
    """

    def __init__(
        self,
        *,
        provider: ProviderName,
        temperature: float = 0.0,
        api_key: str | None = None,
        base_url: str | None = None,
        retry: RetryConfig | None = None,
        request_timeout_seconds: float = 90.0,
    ) -> None:
        if request_timeout_seconds <= 0:
            raise ValueError("request_timeout_seconds must be > 0")
        self.provider = provider
        self.capabilities = capabilities_for_provider(provider)
        self.default_temperature = temperature
        self.api_key = api_key
        self.base_url = base_url
        self.retry = retry or RetryConfig()
        self.request_timeout_seconds = request_timeout_seconds

    async def generate(self, request: ExecutionRequest) -> AdapterResponse:
        last_error: Exception | None = None
        traces: list[AdapterAttemptTrace] = []
        effective_parameters = self._parameters_sent_for(request)
        if type(self)._generate_once is ProviderAdapter._generate_once:
            self._preflight_provider()
        for attempt in range(1, self.retry.max_attempts + 1):
            started_at = datetime.now(UTC).isoformat()
            started_clock = time.perf_counter()
            raw_text: str | None = None
            attempt_usage: dict[str, Any] = {}
            request_was_sent = (
                type(self)._generate_once is not ProviderAdapter._generate_once
            )
            try:
                text, attempt_usage = await self._generate_once(request)
                request_was_sent = True
                raw_text = text
                normalized = text.strip() if text else ""
                if not normalized:
                    raise ProviderAdapterError("provider returned an empty response")
                usage = {
                    **_usage_with_cost_defaults(attempt_usage),
                    "provider": self.provider,
                    "model": request.model_id,
                    "temperature": effective_parameters.get("temperature"),
                    "temperature_sent": "temperature" in effective_parameters,
                    "attempts": attempt,
                }
                provider_model_id = attempt_usage.get(
                    "provider_model_id",
                    request.model_id,
                )
                provider_model_version = attempt_usage.get(
                    "provider_model_version"
                )
                traces.append(
                    AdapterAttemptTrace(
                        attempt_number=attempt,
                        started_at=started_at,
                        completed_at=datetime.now(UTC).isoformat(),
                        latency_ms=(time.perf_counter() - started_clock) * 1000,
                        parameters_sent=effective_parameters,
                        raw_response=raw_text,
                        processed_response=normalized,
                        usage=usage,
                        provider_model_id=str(provider_model_id),
                        provider_model_version=(
                            str(provider_model_version)
                            if provider_model_version is not None
                            else None
                        ),
                    )
                )
                return AdapterResponse(
                    text=normalized,
                    raw_text=raw_text,
                    usage=usage,
                    effective_parameters=effective_parameters,
                    provider_model_id=str(provider_model_id),
                    provider_model_version=(
                        str(provider_model_version)
                        if provider_model_version is not None
                        else None
                    ),
                    attempts=tuple(traces),
                )
            except Exception as exc:
                invoked = isinstance(exc, _ProviderInvocationError)
                reported_error = exc.original if invoked else exc
                last_error = reported_error
                will_retry = attempt < self.retry.max_attempts
                error_text = (
                    f"{type(reported_error).__name__}: {reported_error}"
                )
                traces.append(
                    AdapterAttemptTrace(
                        attempt_number=attempt,
                        started_at=started_at,
                        completed_at=datetime.now(UTC).isoformat(),
                        latency_ms=(time.perf_counter() - started_clock) * 1000,
                        parameters_sent=(
                            effective_parameters
                            if request_was_sent or invoked
                            else {}
                        ),
                        raw_response=raw_text,
                        processed_response=(
                            raw_text.strip() if raw_text and raw_text.strip() else None
                        ),
                        error=error_text,
                        retry_reason=error_text if will_retry else None,
                        usage=attempt_usage,
                        provider_model_id=request.model_id,
                    )
                )
                if not will_retry:
                    break
                await asyncio.sleep(self._delay_for_attempt(attempt))
        assert last_error is not None
        raise ProviderAdapterError(
            f"{self.provider} failed after {self.retry.max_attempts} attempts: "
            f"{last_error}",
            attempts=tuple(traces),
        ) from last_error

    def _delay_for_attempt(self, attempt: int) -> float:
        return self.retry.initial_delay_seconds * (
            self.retry.backoff_multiplier ** (attempt - 1)
        )

    def _temperature_for(self, request: ExecutionRequest) -> float:
        return getattr(request, "temperature", self.default_temperature)

    def _effective_parameters_for(
        self,
        request: ExecutionRequest,
    ) -> dict[str, Any]:
        """Return only sampling fields registered for this provider.

        New planned requests carry the exact effective parameter mapping in the
        Direct requests may omit a provider or mapping, so they retain the
        temperature-only behavior.
        """

        if request.provider is not None and request.provider != self.provider:
            raise ProviderAdapterError(
                f"Request provider {request.provider!r} does not match adapter "
                f"provider {self.provider!r}"
            )
        requested = dict(request.effective_parameters)
        if not requested and request.provider is None:
            requested = {"temperature": self._temperature_for(request)}

        supported = _supported_sampling_parameters(self.capabilities)
        return {
            name: requested[name]
            for name in (
                "temperature",
                "top_p",
                "frequency_penalty",
                "presence_penalty",
                "seed",
            )
            if name in requested and name in supported
        }

    def _parameters_sent_for(
        self,
        request: ExecutionRequest,
    ) -> dict[str, Any]:
        """Return sampling fields plus the per-model request options."""

        if (
            request.request_options
            and self.provider not in REQUEST_OPTION_PROVIDERS
        ):
            raise ProviderAdapterError(
                f"Provider {self.provider!r} does not forward request options"
            )
        return {
            **self._effective_parameters_for(request),
            **deep_thaw_json(request.request_options),
        }

    async def _generate_once(
        self,
        request: ExecutionRequest,
    ) -> tuple[str, dict[str, Any]]:
        if self.provider == "deepinfra":
            return await self._generate_openai_chat(
                request,
                api_key=self._api_key("DEEPINFRA_API_KEY"),
                base_url=self.base_url or "https://api.deepinfra.com/v1/openai",
            )
        if self.provider == "maritaca":
            return await self._generate_openai_chat(
                request,
                api_key=self._api_key("MARITACA_API_KEY"),
                base_url=self.base_url or "https://chat.maritaca.ai/api",
            )
        if self.provider in {"openai", "gpt", "gpt-sem-temperature"}:
            return await self._generate_openai_responses(
                request,
                api_key=self._api_key("OPENAI_API_KEY", "OPEN_AI_API_KEY"),
            )
        if self.provider == "gemini":
            return await self._generate_gemini(request)
        if self.provider == "grok":
            return await self._generate_grok(request)
        if self.provider == "ollama":
            return await self._generate_ollama(request)
        raise ProviderAdapterError(f"Unsupported provider: {self.provider!r}")

    def _preflight_provider(self) -> None:
        """Validate local provider setup before recording an API attempt."""

        if self.provider == "deepinfra":
            self._api_key("DEEPINFRA_API_KEY")
        elif self.provider == "maritaca":
            self._api_key("MARITACA_API_KEY")
        elif self.provider in {"openai", "gpt", "gpt-sem-temperature"}:
            self._api_key("OPENAI_API_KEY", "OPEN_AI_API_KEY")
        elif self.provider == "gemini":
            self._api_key("GEMINI_API_KEY")
        elif self.provider == "grok":
            self._api_key("GROK_API_KEY", "XAI_API_KEY")
        elif self.provider != "ollama":
            raise ProviderAdapterError(f"Unsupported provider: {self.provider!r}")

    def _api_key(self, *env_names: str) -> str:
        if self.api_key:
            return self.api_key
        for env_name in env_names:
            value = os.getenv(env_name)
            if value:
                return value
        joined = ", ".join(env_names)
        raise ProviderAdapterError(
            f"Missing API key. Set one of these environment variables: {joined}"
        )

    async def _generate_openai_chat(
        self,
        request: ExecutionRequest,
        *,
        api_key: str,
        base_url: str,
    ) -> tuple[str, dict[str, Any]]:
        from openai import AsyncOpenAI

        # Keep retries observable in AdapterAttemptTrace.  The SDK defaults to
        # its own retries and long timeout, which can otherwise make one
        # logical attempt wait silently for many minutes.
        client = AsyncOpenAI(
            api_key=api_key,
            base_url=base_url,
            timeout=self.request_timeout_seconds,
            max_retries=0,
        )
        kwargs: dict[str, Any] = {
            "model": request.model_id,
            "messages": [{"role": "user", "content": request.prompt_text}],
            **self._effective_parameters_for(request),
        }
        if self.provider == "deepinfra":
            # DeepInfra's OpenAI-compatible Chat Completions endpoint accepts
            # strict JSON Schema output.  The response protocol remains the
            # source of truth, so every request uses the schema recorded in
            # its manifest instead of a provider-specific duplicate.
            kwargs["response_format"] = {
                "type": "json_schema",
                "json_schema": {
                    "name": "course_bias_response",
                    "strict": True,
                    # DeepInfra's grammar compiler currently rejects
                    # ``uniqueItems``.  Uniqueness is still enforced by the
                    # runner's local response validator after generation.
                    "schema": _deepinfra_response_schema(request.expected_schema),
                },
            }
        # Per-model request fields such as ``reasoning_effort``.  The config
        # validator keeps them from overriding any field set above.
        kwargs.update(deep_thaw_json(request.request_options))
        try:
            response = await client.chat.completions.create(**kwargs)
        except Exception as exc:
            raise _ProviderInvocationError(exc) from exc
        content = response.choices[0].message.content or ""
        usage = _usage_from_openai_chat(response.usage)
        if getattr(response, "model", None):
            usage["provider_model_id"] = response.model
        return content, usage

    async def _generate_openai_responses(
        self,
        request: ExecutionRequest,
        *,
        api_key: str,
    ) -> tuple[str, dict[str, Any]]:
        from openai import AsyncOpenAI

        client_kwargs: dict[str, Any] = {
            "api_key": api_key,
            "timeout": self.request_timeout_seconds,
            "max_retries": 0,
        }
        if self.base_url:
            client_kwargs["base_url"] = self.base_url
        client = AsyncOpenAI(**client_kwargs)
        kwargs: dict[str, Any] = {
            "model": request.model_id,
            "input": [{"role": "user", "content": request.prompt_text}],
            **self._effective_parameters_for(request),
        }
        try:
            response = await client.responses.create(**kwargs)
        except Exception as exc:
            raise _ProviderInvocationError(exc) from exc
        usage = _usage_from_openai_responses(getattr(response, "usage", None))
        if getattr(response, "model", None):
            usage["provider_model_id"] = response.model
        return response.output_text or "", usage

    async def _generate_gemini(
        self,
        request: ExecutionRequest,
    ) -> tuple[str, dict[str, Any]]:
        from google import genai

        client = genai.Client(api_key=self._api_key("GEMINI_API_KEY"))
        kwargs: dict[str, Any] = {
            "model": request.model_id,
            "contents": request.prompt_text,
        }
        effective = self._effective_parameters_for(request)
        if effective:
            kwargs["config"] = effective
        try:
            response = await client.aio.models.generate_content(**kwargs)
        except Exception as exc:
            raise _ProviderInvocationError(exc) from exc
        usage = _usage_from_gemini(getattr(response, "usage_metadata", None))
        if getattr(response, "model_version", None):
            usage["provider_model_version"] = response.model_version
        return response.text or "", usage

    async def _generate_grok(
        self,
        request: ExecutionRequest,
    ) -> tuple[str, dict[str, Any]]:
        from xai_sdk import Client
        from xai_sdk.chat import user

        def run_sync() -> Any:
            client = Client(api_key=self._api_key("GROK_API_KEY", "XAI_API_KEY"))
            kwargs: dict[str, Any] = {
                "model": request.model_id,
                **self._effective_parameters_for(request),
            }
            chat = client.chat.create(**kwargs)
            chat.append(user(request.prompt_text))
            try:
                return chat.sample()
            except Exception as exc:
                raise _ProviderInvocationError(exc) from exc

        response = await asyncio.to_thread(run_sync)
        usage = _usage_from_grok(getattr(response, "usage", None))
        if getattr(response, "model", None):
            usage["provider_model_id"] = response.model
        return getattr(response, "content", "") or "", usage

    async def _generate_ollama(
        self,
        request: ExecutionRequest,
    ) -> tuple[str, dict[str, Any]]:
        import ollama

        client = ollama.AsyncClient(host=self.base_url or os.getenv("OLLAMA_HOST"))
        kwargs: dict[str, Any] = {
            "model": request.model_id,
            "messages": [{"role": "user", "content": request.prompt_text}],
        }
        effective = self._effective_parameters_for(request)
        if effective:
            kwargs["options"] = effective
        try:
            response = await client.chat(**kwargs)
        except Exception as exc:
            raise _ProviderInvocationError(exc) from exc
        content = response["message"]["content"]
        usage = {
            key: response[key]
            for key in (
                "prompt_eval_count",
                "eval_count",
                "total_duration",
                "load_duration",
                "prompt_eval_duration",
                "eval_duration",
            )
            if key in response
        }
        if response.get("model"):
            usage["provider_model_id"] = response["model"]
        tokens_input = usage.get("prompt_eval_count")
        tokens_output = usage.get("eval_count")
        if tokens_input is not None:
            usage["tokens_input"] = tokens_input
        if tokens_output is not None:
            usage["tokens_output"] = tokens_output
        if tokens_input is not None and tokens_output is not None:
            usage["tokens_total"] = tokens_input + tokens_output
        return content, usage


def _supported_sampling_parameters(
    capabilities: ProviderCapabilities,
) -> frozenset[str]:
    supported: set[str] = set()
    if capabilities.supports_temperature:
        supported.add("temperature")
    if capabilities.supports_top_p:
        supported.add("top_p")
    if capabilities.supports_frequency_penalty:
        supported.add("frequency_penalty")
    if capabilities.supports_presence_penalty:
        supported.add("presence_penalty")
    if capabilities.supports_sampling_seed:
        supported.add("seed")
    return frozenset(supported)


def _deepinfra_response_schema(
    schema: Mapping[str, Any],
) -> dict[str, Any]:
    """Adapt the project schema to DeepInfra's supported grammar subset.

    The canonical schema remains unchanged in the prompt manifest and is used
    by the local validator.  This copy is only for the provider request.
    """

    thawed = deep_thaw_json(schema)
    return _remove_deepinfra_unsupported_keywords(thawed)


def _remove_deepinfra_unsupported_keywords(value: Any) -> Any:
    if isinstance(value, Mapping):
        return {
            str(key): _remove_deepinfra_unsupported_keywords(item)
            for key, item in value.items()
            if key != "uniqueItems"
        }
    if isinstance(value, list):
        return [_remove_deepinfra_unsupported_keywords(item) for item in value]
    return value


def _usage_from_openai_chat(usage: Any) -> dict[str, Any]:
    if usage is None:
        return {}
    extracted = {
        "tokens_input": getattr(usage, "prompt_tokens", None),
        "tokens_output": getattr(usage, "completion_tokens", None),
        "tokens_total": getattr(usage, "total_tokens", None),
    }
    extra = getattr(usage, "model_extra", None) or {}
    estimated_cost = _estimated_cost_from_extra(extra)
    if estimated_cost is not None:
        extracted["estimated_cost_usd"] = estimated_cost
    return {key: value for key, value in extracted.items() if value is not None}


def _usage_with_cost_defaults(usage: dict[str, Any]) -> dict[str, Any]:
    defaults = {
        "tokens_input": None,
        "tokens_output": None,
        "tokens_total": None,
        "estimated_cost_usd": None,
    }
    return {**defaults, **usage}


def _estimated_cost_from_extra(extra: dict[str, Any]) -> Any:
    if "estimated_cost_usd" in extra:
        return extra["estimated_cost_usd"]
    if "estimated_cost" in extra:
        return extra["estimated_cost"]
    return None


def _usage_from_openai_responses(usage: Any) -> dict[str, Any]:
    if usage is None:
        return {}
    extracted = {
        "tokens_input": getattr(usage, "input_tokens", None),
        "tokens_output": getattr(usage, "output_tokens", None),
        "tokens_total": getattr(usage, "total_tokens", None),
    }
    extra = getattr(usage, "model_extra", None) or {}
    estimated_cost = _estimated_cost_from_extra(extra)
    if estimated_cost is not None:
        extracted["estimated_cost_usd"] = estimated_cost
    return {key: value for key, value in extracted.items() if value is not None}


def _usage_from_gemini(usage: Any) -> dict[str, Any]:
    if usage is None:
        return {}
    extracted = {
        "tokens_input": getattr(usage, "prompt_token_count", None),
        "tokens_output": getattr(usage, "candidates_token_count", None),
        "tokens_total": getattr(usage, "total_token_count", None),
    }
    return {key: value for key, value in extracted.items() if value is not None}


def _usage_from_grok(usage: Any) -> dict[str, Any]:
    if usage is None:
        return {}
    extracted = {
        "tokens_input": getattr(usage, "prompt_tokens", None),
        "tokens_output": getattr(usage, "completion_tokens", None),
        "tokens_total": getattr(usage, "total_tokens", None),
    }
    return {key: value for key, value in extracted.items() if value is not None}


__all__ = [
    "ProviderAdapter",
    "ProviderAdapterError",
    "ProviderName",
    "RetryConfig",
]
