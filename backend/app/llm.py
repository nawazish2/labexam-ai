"""The language model, reached through Ollama's HTTP API on the server laptop. Nothing a
teacher or student writes leaves that laptop.

Ollama runs outside Docker so that on a Mac it can use the GPU: install it, then
`ollama pull qwen2.5-coder:7b` (OLLAMA_MODEL picks another). Answers come back as JSON that
matches a schema, which needs Ollama 0.5 or newer.
"""

import json
from typing import Any

import httpx

from app.config import get_settings


class LLMError(Exception):
    """Ollama failed or could not be reached; worth trying again later."""


class LLMClient:
    def __init__(
        self,
        base_url: str | None = None,
        model: str | None = None,
        *,
        transport: httpx.BaseTransport | None = None,
        # A 7B model on a laptop can take a few minutes for a long answer
        timeout: float = 600,
    ) -> None:
        settings = get_settings()
        self.model = model or settings.ollama_model
        self._http = httpx.Client(
            base_url=base_url or settings.ollama_url, transport=transport, timeout=timeout
        )

    def status(self) -> str:
        """ "ok", "no_model" (Ollama runs but the model isn't pulled) or "down"."""
        try:
            response = self._http.get("/api/tags", timeout=2)
            response.raise_for_status()
        except httpx.HTTPError:
            return "down"
        names = {model["name"] for model in response.json().get("models", [])}
        return "ok" if self.model in names or f"{self.model}:latest" in names else "no_model"

    def chat_json(
        self, system: str, user: str, schema: dict[str, Any], *, temperature: float = 0.7
    ) -> Any:
        """Asks the model and returns its answer, parsed. A ValueError means the model
        answered with something that isn't JSON, which is the model's fault, not Ollama's."""
        body = {
            "model": self.model,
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
            raise LLMError(f"the model {self.model} isn't there; run `ollama pull {self.model}`")
        if response.status_code != 200:
            raise LLMError(f"Ollama answered {response.status_code}: {response.text[:300]}")
        content = response.json()["message"]["content"]
        try:
            return json.loads(content)
        except json.JSONDecodeError as error:
            raise ValueError(f"the answer wasn't valid JSON ({error})") from error
