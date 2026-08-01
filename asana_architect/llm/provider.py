"""LLM provider protocol and Ollama HTTP implementation."""

from __future__ import annotations

import json
import os
import urllib.error
import urllib.request
from typing import Protocol


class LLMProvider(Protocol):
    name: str

    def complete(self, system: str, user: str) -> str:
        """Return model text for the given system + user messages."""


class OllamaProvider:
    """Talks to a local Ollama server over HTTP (no extra Python dependency)."""

    name = "ollama"

    def __init__(
        self,
        model: str | None = None,
        base_url: str | None = None,
        timeout_seconds: float = 60.0,
    ) -> None:
        self.model = model or os.getenv("ASANA_ARCHITECT_OLLAMA_MODEL", "llama3.1:8b")
        self.base_url = (
            base_url or os.getenv("ASANA_ARCHITECT_OLLAMA_URL", "http://127.0.0.1:11434")
        ).rstrip("/")
        self.timeout_seconds = timeout_seconds

    def available(self) -> bool:
        try:
            with urllib.request.urlopen(
                f"{self.base_url}/api/tags",
                timeout=2.0,
            ) as response:
                return 200 <= response.status < 300
        except (urllib.error.URLError, TimeoutError, OSError):
            return False

    def complete(self, system: str, user: str) -> str:
        payload = {
            "model": self.model,
            "stream": False,
            "format": "json",
            "messages": [
                {"role": "system", "content": system},
                {"role": "user", "content": user},
            ],
        }
        request = urllib.request.Request(
            f"{self.base_url}/api/chat",
            data=json.dumps(payload).encode("utf-8"),
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        try:
            with urllib.request.urlopen(request, timeout=self.timeout_seconds) as response:
                body = json.loads(response.read().decode("utf-8"))
        except urllib.error.URLError as exc:
            raise RuntimeError(
                "Ollama is not reachable. Start it with `ollama serve`, "
                "or set ASANA_ARCHITECT_LLM=heuristic."
            ) from exc

        message = body.get("message") or {}
        content = message.get("content")
        if not content:
            raise RuntimeError(f"Ollama returned an empty response: {body!r}")
        return content
