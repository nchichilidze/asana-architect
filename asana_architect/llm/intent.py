"""Parse natural-language prompts into FlowIntent."""

from __future__ import annotations

import json
import os
import re
from dataclasses import dataclass

from asana_architect.llm.heuristic import parse_intent_heuristic
from asana_architect.llm.prompts import INTENT_SYSTEM_PROMPT
from asana_architect.llm.provider import OllamaProvider
from asana_architect.schemas import FlowIntent


class IntentParseError(Exception):
    """Raised when a prompt cannot be turned into a FlowIntent."""


@dataclass(frozen=True)
class ParsedIntent:
    intent: FlowIntent
    provider: str


def parse_prompt_to_intent(prompt: str, *, prefer: str | None = None) -> ParsedIntent:
    """
    Convert a natural-language prompt into FlowIntent.

    Provider selection:
    - ASANA_ARCHITECT_LLM=ollama|heuristic|auto (default auto)
    - auto: try Ollama if reachable, else heuristic fallback
    """
    mode = (prefer or os.getenv("ASANA_ARCHITECT_LLM", "auto")).lower().strip()

    if mode == "heuristic":
        return ParsedIntent(intent=parse_intent_heuristic(prompt), provider="heuristic")

    if mode == "ollama":
        return ParsedIntent(intent=_parse_with_ollama(prompt), provider="ollama")

    # auto
    ollama = OllamaProvider()
    if ollama.available():
        try:
            return ParsedIntent(intent=_parse_with_ollama(prompt, ollama), provider="ollama")
        except (IntentParseError, RuntimeError, ValueError):
            pass
    return ParsedIntent(intent=parse_intent_heuristic(prompt), provider="heuristic")


def _parse_with_ollama(prompt: str, provider: OllamaProvider | None = None) -> FlowIntent:
    client = provider or OllamaProvider()
    last_error: Exception | None = None

    for attempt in range(2):
        user_message = prompt if attempt == 0 else (
            f"{prompt}\n\nReturn ONLY valid JSON matching the schema. Attempt {attempt + 1}."
        )
        try:
            raw = client.complete(INTENT_SYSTEM_PROMPT, user_message)
            data = _extract_json_object(raw)
            return FlowIntent.model_validate(data)
        except (RuntimeError, ValueError, json.JSONDecodeError) as exc:
            last_error = exc

    raise IntentParseError(f"Failed to parse intent via Ollama: {last_error}")


def _extract_json_object(text: str) -> dict:
    cleaned = text.strip()
    fence = re.search(r"```(?:json)?\s*(\{.*?\})\s*```", cleaned, re.DOTALL)
    if fence:
        cleaned = fence.group(1)
    else:
        start = cleaned.find("{")
        end = cleaned.rfind("}")
        if start == -1 or end == -1 or end <= start:
            raise ValueError(f"No JSON object found in model output: {text!r}")
        cleaned = cleaned[start : end + 1]
    data = json.loads(cleaned)
    if not isinstance(data, dict):
        raise ValueError("JSON payload must be an object")
    return data
