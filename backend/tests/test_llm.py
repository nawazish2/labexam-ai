import json

import httpx
import pytest

from app.llm import LLMClient, LLMError


def client(handler) -> LLMClient:
    return LLMClient("http://ollama", "qwen2.5-coder:7b", transport=httpx.MockTransport(handler))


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
