import asyncio
from contextlib import asynccontextmanager
from types import SimpleNamespace

import pytest
from google.genai import errors, types

from app.agent import service


def fake_genie(monkeypatch, rate_limits):
    """Genie with no tools and a model that is rate limited a number of times first."""
    calls = []

    @asynccontextmanager
    async def connect(*_):
        async def list_tools():
            return SimpleNamespace(tools=[])
        yield SimpleNamespace(list_tools=list_tools)

    async def generate(**_):
        calls.append(1)

        async def chunks():
            if len(calls) <= rate_limits:
                raise errors.ClientError(429, {"error": {"message": "x", "details": [{"retryDelay": "0s"}]}})
            content = types.Content(role="model", parts=[types.Part.from_text(text="Hello")])
            yield types.GenerateContentResponse(candidates=[types.Candidate(content=content)])
        return chunks()

    models = SimpleNamespace(generate_content_stream=generate)
    monkeypatch.setattr(service, "connect_mcp", connect)
    monkeypatch.setattr(service, "get_gemini_client", lambda: SimpleNamespace(aio=SimpleNamespace(models=models)))
    monkeypatch.setattr(service, "retry_delay", lambda _: 0)
    return calls


def test_genie_waits_out_a_rate_limit(monkeypatch):
    calls = fake_genie(monkeypatch, rate_limits=2)
    answer = asyncio.run(service.run_agent("hi", [], "token", {}))
    assert answer["reply"] == "Hello"
    assert len(calls) == 3


def test_genie_answers_when_it_runs_out_of_searches(monkeypatch):
    modes = []

    @asynccontextmanager
    async def connect(*_):
        async def list_tools():
            return SimpleNamespace(tools=[])
        yield SimpleNamespace(list_tools=list_tools)

    async def generate(config, **_):
        async def chunks():
            if config.tool_config:
                modes.append(config.tool_config.function_calling_config.mode)
                part = types.Part.from_text(text="Nothing matches.")
            else:
                part = types.Part.from_function_call(name="search_dishes", args={})
            content = types.Content(role="model", parts=[part])
            yield types.GenerateContentResponse(candidates=[types.Candidate(content=content)])
        return chunks()

    models = SimpleNamespace(generate_content_stream=generate)
    monkeypatch.setattr(service, "connect_mcp", connect)
    monkeypatch.setattr(service, "get_gemini_client", lambda: SimpleNamespace(aio=SimpleNamespace(models=models)))
    answer = asyncio.run(service.run_agent("hi", [], "token", {}))
    assert answer["reply"] == "Nothing matches."
    assert answer["usage"]["model_calls"] == service.MAX_ROUNDS
    assert len(modes) == 1


def test_genie_gives_up_after_retries(monkeypatch):
    fake_genie(monkeypatch, rate_limits=9)
    with pytest.raises(RuntimeError):
        asyncio.run(service.run_agent("hi", [], "token", {}))


def test_retry_delay_reads_the_provider_hint():
    assert service.retry_delay("{'retryDelay': '7s'}") == 8
    assert service.retry_delay("{'retryDelay': '300s'}") == 60
    assert service.retry_delay("no hint") == 5


def test_instruction_contains_profile():
    text = service.build_instruction({"diet": "jain", "allergens": ["peanut"], "city": "Pune", "budget": 400})
    assert "Diet: jain. Allergens: peanut. City: Pune. Budget: ₹400." in text
