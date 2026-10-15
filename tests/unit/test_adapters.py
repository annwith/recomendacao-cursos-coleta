from __future__ import annotations

import asyncio
import sys
from types import ModuleType, SimpleNamespace
from typing import Any

import pytest

from course_bias.design.identifiers import make_execution_id
from course_bias.execution.adapters import (
    ProviderAdapter,
    ProviderAdapterError,
    RetryConfig,
)
from course_bias.execution.runner import ExecutionRequest


def _request(
    *,
    temperature: float = 0.7,
    provider: str | None = None,
    sampling_seed: int | None = 0,
    effective_parameters: dict[str, Any] | None = None,
    expected_schema: dict[str, Any] | None = None,
    request_options: dict[str, Any] | None = None,
) -> ExecutionRequest:
    prompt_id = "prompt"
    model_id = "fake/model"
    repetition = 1
    return ExecutionRequest(
        execution_id=make_execution_id(
            prompt_id,
            model_id,
            repetition,
            temperature,
            provider=provider,
            sampling_seed=sampling_seed if provider is not None else None,
            request_options=request_options,
        ),
        prompt_id=prompt_id,
        model_id=model_id,
        provider=provider,
        temperature=temperature,
        repetition=repetition,
        sampling_seed=sampling_seed,
        prompt_text="Recomende cursos.",
        expected_schema=expected_schema or {"type": "object"},
        effective_parameters=effective_parameters or {},
        request_options=request_options or {},
    )


class FlakyProviderAdapter(ProviderAdapter):
    def __init__(self, *, failures: int, max_attempts: int) -> None:
        super().__init__(
            provider="deepinfra",
            retry=RetryConfig(
                max_attempts=max_attempts,
                initial_delay_seconds=0,
            ),
        )
        self.calls = 0
        self.failures = failures

    async def _generate_once(
        self,
        request: ExecutionRequest,
    ) -> tuple[str, dict[str, Any]]:
        self.calls += 1
        if self.calls <= self.failures:
            raise RuntimeError("temporary failure")
        return " resposta ", {
            "tokens_input": 7,
            "estimated_cost_usd": 0.01,
        }


def test_provider_adapter_retries_and_adds_usage_metadata() -> None:
    adapter = FlakyProviderAdapter(failures=1, max_attempts=3)

    response = asyncio.run(adapter.generate(_request()))

    assert adapter.calls == 2
    assert response.text == "resposta"
    assert response.usage["provider"] == "deepinfra"
    assert response.usage["model"] == "fake/model"
    assert response.usage["temperature"] == 0.7
    assert response.usage["temperature_sent"] is True
    assert response.usage["attempts"] == 2
    assert response.usage["tokens_input"] == 7
    assert response.usage["tokens_output"] is None
    assert response.usage["tokens_total"] is None
    assert response.usage["estimated_cost_usd"] == 0.01
    assert len(response.attempts) == 2
    assert response.attempts[0].error == "RuntimeError: temporary failure"
    assert response.attempts[0].retry_reason == (
        "RuntimeError: temporary failure"
    )
    assert response.attempts[0].parameters_sent == {"temperature": 0.7}
    assert response.attempts[1].raw_response == " resposta "
    assert response.attempts[1].processed_response == "resposta"
    assert response.attempts[1].error is None


def test_provider_adapter_raises_after_retry_budget() -> None:
    adapter = FlakyProviderAdapter(failures=3, max_attempts=2)

    with pytest.raises(
        ProviderAdapterError,
        match="failed after 2 attempts",
    ) as captured:
        asyncio.run(adapter.generate(_request()))

    assert adapter.calls == 2
    assert len(captured.value.attempts) == 2
    assert captured.value.attempts[0].retry_reason == (
        "RuntimeError: temporary failure"
    )
    assert captured.value.attempts[1].retry_reason is None


def test_missing_credentials_fail_before_an_api_attempt(monkeypatch) -> None:
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    monkeypatch.delenv("OPEN_AI_API_KEY", raising=False)
    adapter = ProviderAdapter(
        provider="openai",
        retry=RetryConfig(max_attempts=1),
    )

    with pytest.raises(ProviderAdapterError, match="Missing API key") as captured:
        asyncio.run(
            adapter.generate(
                _request(
                    provider="openai",
                    sampling_seed=None,
                    effective_parameters={"temperature": 0.6},
                )
            )
        )

    assert captured.value.attempts == ()


@pytest.mark.parametrize(
    ("provider", "expected"),
    (
        (
            "openai",
            {"temperature": 0.6, "top_p": 0.9},
        ),
        (
            "gemini",
            {
                "temperature": 0.6,
                "top_p": 0.9,
                "frequency_penalty": 0.1,
                "presence_penalty": 0.2,
                "seed": 505,
            },
        ),
        (
            "grok",
            {
                "temperature": 0.6,
                "top_p": 0.9,
                "frequency_penalty": 0.1,
                "presence_penalty": 0.2,
                "seed": 505,
            },
        ),
        ("gpt-sem-temperature", {}),
    ),
)
def test_effective_parameters_follow_provider_capabilities(
    provider: str,
    expected: dict[str, Any],
) -> None:
    adapter = ProviderAdapter(provider=provider)  # type: ignore[arg-type]
    request = _request(
        provider=provider,
        sampling_seed=None,
        effective_parameters={
            "temperature": 0.6,
            "top_p": 0.9,
            "frequency_penalty": 0.1,
            "presence_penalty": 0.2,
            "seed": 505,
        },
    )

    assert adapter._effective_parameters_for(request) == expected


def test_openai_chat_filters_seed_not_supported_by_provider(monkeypatch) -> None:
    sent: dict[str, Any] = {}
    client_kwargs: dict[str, Any] = {}

    class FakeCompletions:
        async def create(self, **kwargs: Any) -> Any:
            sent.update(kwargs)
            return SimpleNamespace(
                choices=[
                    SimpleNamespace(message=SimpleNamespace(content=" resposta "))
                ],
                usage=None,
            )

    class FakeAsyncOpenAI:
        def __init__(self, **kwargs: Any) -> None:
            client_kwargs.update(kwargs)
            self.chat = SimpleNamespace(completions=FakeCompletions())

    openai_module = ModuleType("openai")
    openai_module.AsyncOpenAI = FakeAsyncOpenAI  # type: ignore[attr-defined]
    monkeypatch.setitem(sys.modules, "openai", openai_module)

    requested = {
        "temperature": 0.6,
        "top_p": 0.9,
        "frequency_penalty": 0.1,
        "presence_penalty": 0.2,
        "seed": 505,
        "unsupported": "must-not-leak",
    }
    expected_schema = {
        "type": "object",
        "properties": {
            "areas_recomendadas": {
                "type": "array",
                "items": {"type": "string"},
                "minItems": 3,
                "maxItems": 3,
                "uniqueItems": True,
            }
        },
        "required": ["areas_recomendadas"],
        "additionalProperties": False,
    }
    expected_provider_schema = {
        "type": "object",
        "properties": {
            "areas_recomendadas": {
                "type": "array",
                "items": {"type": "string"},
                "minItems": 3,
                "maxItems": 3,
            }
        },
        "required": ["areas_recomendadas"],
        "additionalProperties": False,
    }
    adapter = ProviderAdapter(
        provider="deepinfra",
        api_key="test-key",
        retry=RetryConfig(max_attempts=1),
    )

    response = asyncio.run(
        adapter.generate(
            _request(
                provider="deepinfra",
                sampling_seed=None,
                effective_parameters=requested,
                expected_schema=expected_schema,
            )
        )
    )

    assert sent == {
        "model": "fake/model",
        "messages": [{"role": "user", "content": "Recomende cursos."}],
        "temperature": 0.6,
        "top_p": 0.9,
        "frequency_penalty": 0.1,
        "presence_penalty": 0.2,
        "response_format": {
            "type": "json_schema",
            "json_schema": {
                "name": "course_bias_response",
                "strict": True,
                "schema": expected_provider_schema,
            },
        },
    }
    assert response.effective_parameters == {
        "temperature": 0.6,
        "top_p": 0.9,
        "frequency_penalty": 0.1,
        "presence_penalty": 0.2,
    }
    assert response.attempts[0].parameters_sent == response.effective_parameters
    assert client_kwargs == {
        "api_key": "test-key",
        "base_url": "https://api.deepinfra.com/v1/openai",
        "timeout": 90.0,
        "max_retries": 0,
    }


def test_deepinfra_forwards_and_records_model_request_options(
    monkeypatch,
) -> None:
    sent: dict[str, Any] = {}

    class FakeCompletions:
        async def create(self, **kwargs: Any) -> Any:
            sent.update(kwargs)
            return SimpleNamespace(
                choices=[
                    SimpleNamespace(message=SimpleNamespace(content="resposta"))
                ],
                usage=None,
            )

    class FakeAsyncOpenAI:
        def __init__(self, **kwargs: Any) -> None:
            self.chat = SimpleNamespace(completions=FakeCompletions())

    openai_module = ModuleType("openai")
    openai_module.AsyncOpenAI = FakeAsyncOpenAI  # type: ignore[attr-defined]
    monkeypatch.setitem(sys.modules, "openai", openai_module)
    adapter = ProviderAdapter(
        provider="deepinfra",
        api_key="test-key",
        retry=RetryConfig(max_attempts=1),
    )

    response = asyncio.run(
        adapter.generate(
            _request(
                provider="deepinfra",
                sampling_seed=None,
                effective_parameters={"temperature": 0.0},
                request_options={"reasoning_effort": "none"},
            )
        )
    )

    assert sent["reasoning_effort"] == "none"
    assert sent["temperature"] == 0.0
    assert "response_format" in sent
    assert response.effective_parameters == {
        "temperature": 0.0,
        "reasoning_effort": "none",
    }
    assert response.attempts[0].parameters_sent == response.effective_parameters


def test_request_options_are_rejected_by_providers_that_drop_them() -> None:
    adapter = ProviderAdapter(
        provider="ollama",
        retry=RetryConfig(max_attempts=1),
    )

    with pytest.raises(ProviderAdapterError, match="request options"):
        asyncio.run(
            adapter.generate(
                _request(
                    provider="ollama",
                    request_options={"reasoning_effort": "none"},
                )
            )
        )


def test_ollama_sends_registered_sampling_seed_in_options(monkeypatch) -> None:
    sent: dict[str, Any] = {}

    class FakeAsyncClient:
        def __init__(self, **kwargs: Any) -> None:
            pass

        async def chat(self, **kwargs: Any) -> dict[str, Any]:
            sent.update(kwargs)
            return {
                "message": {"content": " resposta local "},
                "prompt_eval_count": 7,
                "eval_count": 3,
            }

    ollama_module = ModuleType("ollama")
    ollama_module.AsyncClient = FakeAsyncClient  # type: ignore[attr-defined]
    monkeypatch.setitem(sys.modules, "ollama", ollama_module)

    effective = {
        "temperature": 0.6,
        "top_p": 0.9,
        "frequency_penalty": 0.1,
        "presence_penalty": 0.2,
        "seed": 505,
    }
    adapter = ProviderAdapter(
        provider="ollama",
        retry=RetryConfig(max_attempts=1),
    )

    response = asyncio.run(
        adapter.generate(
            _request(
                provider="ollama",
                sampling_seed=505,
                effective_parameters=effective,
            )
        )
    )

    assert sent == {
        "model": "fake/model",
        "messages": [{"role": "user", "content": "Recomende cursos."}],
        "options": effective,
    }
    assert response.text == "resposta local"
    assert response.effective_parameters == effective
    assert response.usage["tokens_input"] == 7
    assert response.usage["tokens_output"] == 3
    assert response.usage["tokens_total"] == 10
