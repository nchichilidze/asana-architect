"""Keyword/regex intent parser — works offline without Ollama."""

from __future__ import annotations

import re

from asana_architect.schemas import FlowIntent

FOCUS_PATTERNS: list[tuple[re.Pattern[str], str]] = [
    (re.compile(r"\bbackbend", re.I), "backbend"),
    (re.compile(r"\bbalanc", re.I), "balance"),
    (re.compile(r"\bhip[s]?\b|\bhip[\s-]?open", re.I), "hip_opener"),
    (re.compile(r"\btwist", re.I), "twist"),
    (re.compile(r"\bforward[\s-]?fold", re.I), "forward_fold"),
    (re.compile(r"\brestorative\b", re.I), "restorative"),
    (re.compile(r"\bcore\b|\babs\b", re.I), "core"),
    (re.compile(r"\binversion", re.I), "inversion"),
    (re.compile(r"\bstrength|\bpower", re.I), "strength"),
]


def parse_intent_heuristic(prompt: str) -> FlowIntent:
    text = prompt.strip()
    if not text:
        raise ValueError("Prompt is empty.")

    duration = _extract_duration(text)
    focus_tags = _extract_focus_tags(text)
    difficulty_max = _extract_difficulty(text)

    # Gentle/restorative practices without a named focus still get restorative tag
    if not focus_tags and re.search(r"\b(gentle|recover|restorative)\b", text, re.I):
        focus_tags = ["restorative"]

    include_warmup = duration >= 15 and not re.search(r"\bwarm[\s-]?up only\b", text, re.I)
    include_cooldown = not re.search(r"\bno cool[\s-]?down\b", text, re.I)

    return FlowIntent(
        target_duration_minutes=duration,
        focus_tags=focus_tags,
        difficulty_max=difficulty_max,
        include_warmup=include_warmup,
        include_cooldown=include_cooldown,
    )


def _extract_duration(text: str) -> int:
    minute_match = re.search(r"\b(\d+)\s*(?:minutes?|mins?)\b", text, re.I)
    if minute_match:
        return max(1, int(minute_match.group(1)))

    hour_match = re.search(r"\b(\d+(?:\.\d+)?)\s*(?:hours?|hrs?|hr)\b", text, re.I)
    if hour_match:
        return max(1, int(float(hour_match.group(1)) * 60))

    short_h = re.search(r"\b(\d+)\s*h\b", text, re.I)
    if short_h:
        return max(1, int(short_h.group(1)) * 60)

    short_m = re.search(r"\b(\d+)\s*m\b", text, re.I)
    if short_m:
        return max(1, int(short_m.group(1)))

    return 30


def _extract_focus_tags(text: str) -> list[str]:
    tags: list[str] = []
    for pattern, tag in FOCUS_PATTERNS:
        if pattern.search(text) and tag not in tags:
            tags.append(tag)
    return tags


def _extract_difficulty(text: str) -> int:
    if re.search(r"\b(beginner|gentle|easy|morning)\b", text, re.I):
        return 2
    if re.search(r"\b(advanced|challenging|intense)\b", text, re.I):
        return 4
    if re.search(r"\bintermediate\b", text, re.I):
        return 3
    return 3
