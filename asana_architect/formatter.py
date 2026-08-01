"""Format flow steps into a human-readable sequence string."""

from __future__ import annotations

from asana_architect.schemas import FlowStep


def format_duration(seconds: int) -> str:
    """Format hold duration as minutes (`1m`) or seconds (`30s`)."""
    if seconds <= 0:
        raise ValueError("seconds must be positive")
    if seconds % 60 == 0:
        return f"{seconds // 60}m"
    return f"{seconds}s"


def _format_group(slug: str, hold_seconds: int, count: int) -> str:
    duration = format_duration(hold_seconds)
    if count == 1:
        return f"{slug} ({duration})"
    return f"{slug} (x{count}, {duration} each)"


def format_sequence(steps: list[FlowStep], *, include_total: bool = False) -> str:
    """
    Format steps as `slug (1m) -> slug (x3, 1m each) -> ...`.

    Consecutive steps with the same slug and hold_seconds are collapsed.
    """
    if not steps:
        return ""

    groups: list[tuple[str, int, int]] = []  # slug, hold_seconds, count
    for step in steps:
        if (
            groups
            and groups[-1][0] == step.slug
            and groups[-1][1] == step.hold_seconds
        ):
            slug, hold, count = groups[-1]
            groups[-1] = (slug, hold, count + 1)
        else:
            groups.append((step.slug, step.hold_seconds, 1))

    sequence = " -> ".join(
        _format_group(slug, hold, count) for slug, hold, count in groups
    )

    if not include_total:
        return sequence

    total_seconds = sum(step.hold_seconds for step in steps)
    if total_seconds % 60 == 0:
        total_label = f"{total_seconds // 60}m"
    else:
        total_minutes = round(total_seconds / 60)
        total_label = f"~{total_minutes}m" if total_minutes > 0 else f"{total_seconds}s"

    return f"{sequence}\nTotal: {total_label}"
