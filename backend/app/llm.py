"""The language model, reached through Ollama's HTTP API on the server laptop by default.

Ollama runs outside Docker so that on a Mac it can use the GPU: install it, then
`ollama pull qwen2.5-coder:7b` (OLLAMA_MODEL picks another). Answers come back as JSON that
matches a schema, which needs Ollama 0.5 or newer.

Optionally, an OpenAI-compatible API (such as DeepSeek `deepseek-chat`) can be enabled via
`LLM_MODE`:
  - `local`    (default) — Ollama only; nothing leaves the laptop.
  - `fallback` — try Ollama first; if it fails or returns invalid JSON, fall back to the API.
  - `api`      — call the OpenAI-compatible API directly.
"""

import json
import logging
import re
from typing import Any

import httpx

from app.config import get_settings

logger = logging.getLogger(__name__)
_JSON_FENCE = re.compile(r"^\s*```(?:json)?\s*\n?(.*?)\n?\s*```\s*$", re.DOTALL)


class LLMError(Exception):
    """The language model failed or could not be reached; worth trying again later."""


def _parse_json(content: str) -> Any:
    text = content.strip()
    if match := _JSON_FENCE.match(text):
        text = match.group(1).strip()
    try:
        return json.loads(text)
    except json.JSONDecodeError as error:
        raise ValueError(f"the answer wasn't valid JSON ({error})") from error


class LLMClient:
    def __init__(
        self,
        base_url: str | None = None,
        model: str | None = None,
        *,
        transport: httpx.BaseTransport | None = None,
        # A 7B model on a laptop can take a few minutes for a long answer
        timeout: float = 600,
        mode: str | None = None,
        fallback_url: str | None = None,
        fallback_api_key: str | None = None,
        fallback_model: str | None = None,
        fallback_transport: httpx.BaseTransport | None = None,
    ) -> None:
        settings = get_settings()
        self.mode = (mode or settings.llm_mode or "local").strip().lower()
        self.fallback_url = (
            fallback_url if fallback_url is not None else settings.llm_fallback_url
        ).rstrip("/")
        self.fallback_api_key = (
            fallback_api_key if fallback_api_key is not None else settings.llm_fallback_api_key
        ).strip()
        self.fallback_model = (
            fallback_model if fallback_model is not None else settings.llm_fallback_model
        ).strip() or "deepseek-chat"
        ollama_model = model or settings.ollama_model
        self.model = self.fallback_model if self.mode == "api" else ollama_model
        self._ollama_model = ollama_model
        self._http = httpx.Client(
            base_url=base_url or settings.ollama_url, transport=transport, timeout=timeout
        )
        self._fallback_http = (
            httpx.Client(
                base_url=self.fallback_url,
                transport=fallback_transport,
                timeout=min(timeout, 120),
            )
            if self.fallback_url
            else None
        )

    def _has_fallback(self) -> bool:
        return bool(self._fallback_http is not None and self.fallback_api_key)

    def _ollama_status(self) -> str:
        try:
            response = self._http.get("/api/tags", timeout=2)
            response.raise_for_status()
        except httpx.HTTPError:
            return "down"
        names = {model["name"] for model in response.json().get("models", [])}
        return (
            "ok"
            if self._ollama_model in names or f"{self._ollama_model}:latest" in names
            else "no_model"
        )

    def status(self) -> str:
        """ "ok", "no_model" (Ollama runs but the model isn't pulled) or "down"."""
        if self.mode == "api":
            return "ok" if self._has_fallback() else "down"
        local = self._ollama_status()
        if local == "ok":
            return "ok"
        if self.mode == "fallback" and self._has_fallback():
            return "ok"
        return local

    def _chat_ollama_json(
        self, system: str, user: str, schema: dict[str, Any], *, temperature: float
    ) -> Any:
        body = {
            "model": self._ollama_model,
            "messages": [
                {"role": "system", "content": system},
                {"role": "user", "content": user},
            ],
            "format": schema,
            "stream": False,
            "options": {"temperature": temperature, "num_ctx": 8192},
        }
        try:
            response = self._http.post("/api/chat", json=body)
        except httpx.HTTPError as error:
            raise LLMError(f"can't reach Ollama at {self._http.base_url} ({error})") from error
        if response.status_code == 404:
            name = self._ollama_model
            raise LLMError(f"the model {name} isn't there; run `ollama pull {name}`")
        if response.status_code != 200:
            raise LLMError(f"Ollama answered {response.status_code}: {response.text[:300]}")
        return _parse_json(response.json()["message"]["content"])

    def _chat_openai_json(
        self, system: str, user: str, schema: dict[str, Any], *, temperature: float
    ) -> Any:
        if not self._has_fallback() or self._fallback_http is None:
            raise LLMError(
                "fallback API isn't configured; set LLM_FALLBACK_URL and LLM_FALLBACK_API_KEY"
            )
        contract = (
            f"{system}\n\nReturn ONLY a single valid JSON object matching this JSON Schema:\n"
            f"{json.dumps(schema, separators=(',', ':'))}"
        )
        body = {
            "model": self.fallback_model,
            "messages": [
                {"role": "system", "content": contract},
                {"role": "user", "content": user},
            ],
            "response_format": {"type": "json_object"},
            "temperature": temperature,
        }
        headers = {"Authorization": f"Bearer {self.fallback_api_key}"}
        try:
            response = self._fallback_http.post("/chat/completions", json=body, headers=headers)
        except httpx.HTTPError as error:
            raise LLMError(
                f"can't reach fallback LLM API at {self.fallback_url} ({error})"
            ) from error
        if response.status_code != 200:
            raise LLMError(
                f"fallback LLM API answered {response.status_code}: {response.text[:300]}"
            )
        choices = response.json().get("choices") or []
        if not choices or not isinstance(choices[0].get("message", {}).get("content"), str):
            raise LLMError("fallback LLM API returned no message content")
        return _parse_json(choices[0]["message"]["content"])

    def chat_json(
        self, system: str, user: str, schema: dict[str, Any], *, temperature: float = 0.7
    ) -> Any:
        """Asks the model and returns its answer, parsed. A ValueError means the model
        answered with something that isn't JSON, which is the model's fault, not Ollama's."""
        if self.mode == "api":
            return self._chat_openai_json(system, user, schema, temperature=temperature)
        try:
            return self._chat_ollama_json(system, user, schema, temperature=temperature)
        except (LLMError, ValueError) as error:
            if self.mode == "fallback" and self._has_fallback():
                logger.warning(
                    "Local Ollama failed (%s); falling back to %s", error, self.fallback_model
                )
                return self._chat_openai_json(system, user, schema, temperature=temperature)
            raise
