import json

import httpx
import pytest

from app.llm import LLMClient, LLMError


def client(handler) -> LLMClient:
    return LLMClient(
        "http://ollama", "qwen2.5-coder:7b", transport=httpx.MockTransport(handler), mode="local"
    )


def answering(content: str, status: int = 200):
    requests = []

    def handler(request: httpx.Request) -> httpx.Response:
        requests.append(json.loads(request.content))
        return httpx.Response(status, json={"message": {"role": "assistant", "content": content}})

    return handler, requests


def test_the_answer_comes_back_parsed_and_the_schema_goes_with_the_question():
    handler, requests = answering('{"title": "Sum of three"}')
    schema = {"type": "object"}

    answer = client(handler).chat_json("system", "question", schema, temperature=0.2)

    assert answer == {"title": "Sum of three"}
    [sent] = requests
    assert sent["model"] == "qwen2.5-coder:7b"
    assert sent["format"] == schema
    assert sent["stream"] is False
    assert sent["options"]["temperature"] == 0.2
    assert [message["role"] for message in sent["messages"]] == ["system", "user"]


def test_an_answer_that_isnt_json_is_the_models_fault():
    handler, _ = answering("Sure! Here is a variant:")

    with pytest.raises(ValueError, match="wasn't valid JSON"):
        client(handler).chat_json("system", "question", {})


def test_a_missing_model_says_how_to_get_it():
    handler, _ = answering("", status=404)

    with pytest.raises(LLMError, match="ollama pull qwen2.5-coder:7b"):
        client(handler).chat_json("system", "question", {})


def test_ollama_down_is_an_llm_error():
    def handler(request):
        raise httpx.ConnectError("connection refused")

    with pytest.raises(LLMError, match="can't reach Ollama"):
        client(handler).chat_json("system", "question", {})


@pytest.mark.parametrize(
    ("models", "expected"),
    [
        (["qwen2.5-coder:7b", "llama3:latest"], "ok"),
        (["llama3:latest"], "no_model"),
    ],
)
def test_status(models, expected):
    def handler(request):
        return httpx.Response(200, json={"models": [{"name": name} for name in models]})

    assert client(handler).status() == expected


def test_status_when_ollama_is_down():
    def handler(request):
        raise httpx.ConnectError("connection refused")

    assert client(handler).status() == "down"


def openai_answering(content: str, status: int = 200):
    requests = []

    def handler(request: httpx.Request) -> httpx.Response:
        requests.append(
            {
                "path": request.url.path,
                "auth": request.headers.get("authorization"),
                "body": json.loads(request.content),
            }
        )
        return httpx.Response(
            status,
            json={"choices": [{"message": {"role": "assistant", "content": content}}]},
        )

    return handler, requests


def test_fallback_mode_uses_openai_api_when_ollama_is_down():
    def ollama_down(request):
        raise httpx.ConnectError("connection refused")

    api_handler, api_requests = openai_answering('{"title": "From DeepSeek"}')
    llm = LLMClient(
        "http://ollama",
        "qwen2.5-coder:7b",
        transport=httpx.MockTransport(ollama_down),
        mode="fallback",
        fallback_url="https://api.deepseek.com/v1",
        fallback_api_key="sk-test",
        fallback_model="deepseek-chat",
        fallback_transport=httpx.MockTransport(api_handler),
    )

    answer = llm.chat_json("system", "question", {"type": "object"}, temperature=0.3)

    assert answer == {"title": "From DeepSeek"}
    assert llm.status() == "ok"
    [sent] = api_requests
    assert sent["path"] == "/v1/chat/completions"
    assert sent["auth"] == "Bearer sk-test"
    assert sent["body"]["model"] == "deepseek-chat"
    assert sent["body"]["response_format"] == {"type": "json_object"}
    assert sent["body"]["temperature"] == 0.3


def test_fallback_mode_recovers_when_ollama_returns_bad_json_and_strips_fences():
    bad_ollama, _ = answering("not json at all")
    api_handler, _ = openai_answering('```json\n{"score": 2}\n```')
    llm = LLMClient(
        "http://ollama",
        "qwen2.5-coder:7b",
        transport=httpx.MockTransport(bad_ollama),
        mode="fallback",
        fallback_url="https://api.deepseek.com/v1",
        fallback_api_key="sk-test",
        fallback_transport=httpx.MockTransport(api_handler),
    )

    assert llm.chat_json("system", "question", {"type": "object"}) == {"score": 2}


def test_api_mode_calls_openai_compatible_endpoint_directly():
    def should_not_call_ollama(request):
        raise AssertionError("Ollama should not be called in api mode")

    api_handler, api_requests = openai_answering('{"ok": true}')
    llm = LLMClient(
        "http://ollama",
        "qwen2.5-coder:7b",
        transport=httpx.MockTransport(should_not_call_ollama),
        mode="api",
        fallback_url="https://api.deepseek.com/v1",
        fallback_api_key="sk-test",
        fallback_model="deepseek-chat",
        fallback_transport=httpx.MockTransport(api_handler),
    )

    assert llm.model == "deepseek-chat"
    assert llm.status() == "ok"
    assert llm.chat_json("system", "question", {"type": "object"}) == {"ok": True}
    assert len(api_requests) == 1


def test_api_mode_without_key_is_down_and_raises_llm_error():
    llm = LLMClient(
        "http://ollama",
        "qwen2.5-coder:7b",
        mode="api",
        fallback_url="https://api.deepseek.com/v1",
        fallback_api_key="",
    )

    assert llm.status() == "down"
    with pytest.raises(LLMError, match="fallback API isn't configured"):
        llm.chat_json("system", "question", {"type": "object"})
