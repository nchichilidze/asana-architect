"""Shared generate pipeline used by CLI and web API."""

from __future__ import annotations

from dataclasses import dataclass

from sqlalchemy import func, select

from asana_architect.db import get_session_factory, init_db
from asana_architect.flow_engine import FlowBuildError, build_flow
from asana_architect.formatter import format_sequence
from asana_architect.llm.intent import IntentParseError, parse_prompt_to_intent
from asana_architect.models import Pose
from asana_architect.schemas import FlowIntent, FlowStep
from asana_architect.seed.loader import seed_database


@dataclass(frozen=True)
class GenerateResult:
    provider: str
    intent: FlowIntent
    steps: list[FlowStep]
    sequence: str


class GenerateError(Exception):
    """Raised when prompt parsing or flow building fails."""


def ensure_seeded() -> None:
    """Create tables and load seed data when the pose table is empty."""
    init_db()
    session = get_session_factory()()
    try:
        count = session.scalar(select(func.count()).select_from(Pose)) or 0
        if count == 0:
            seed_database(session)
    finally:
        session.close()


def generate_from_prompt(prompt: str) -> GenerateResult:
    """Parse a natural-language prompt and build a formatted flow sequence."""
    text = prompt.strip()
    if not text:
        raise GenerateError("Prompt is empty.")

    try:
        parsed = parse_prompt_to_intent(text)
    except (IntentParseError, ValueError) as exc:
        raise GenerateError(f"Could not parse prompt: {exc}") from exc

    ensure_seeded()
    session = get_session_factory()()
    try:
        steps = build_flow(session, parsed.intent)
    except FlowBuildError as exc:
        raise GenerateError(f"Could not build flow: {exc}") from exc
    finally:
        session.close()

    return GenerateResult(
        provider=parsed.provider,
        intent=parsed.intent,
        steps=steps,
        sequence=format_sequence(steps, include_total=True),
    )
