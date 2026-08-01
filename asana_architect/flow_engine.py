"""Deterministic greedy flow builder over the pose transition graph."""

from __future__ import annotations

from collections import deque
from dataclasses import dataclass

from sqlalchemy import select
from sqlalchemy.orm import Session

from asana_architect.models import Pose, Transition
from asana_architect.schemas import FlowIntent, FlowStep

START_SLUG = "mountain_pose"
END_SLUG = "savasana"

WARMUP_TAGS = frozenset({"warmup", "centering", "standing", "forward_fold"})
COOLDOWN_TAGS = frozenset({"restorative", "forward_fold", "seated"})


class FlowBuildError(Exception):
    """Raised when a valid flow cannot be constructed."""


@dataclass(frozen=True)
class PoseNode:
    slug: str
    tags: tuple[str, ...]
    difficulty: int
    default_hold_seconds: int

    def has_any_tag(self, tags: set[str] | frozenset[str]) -> bool:
        return any(tag in tags for tag in self.tags)


@dataclass
class PoseGraph:
    poses: dict[str, PoseNode]
    adjacency: dict[str, list[str]]

    def neighbors(self, slug: str) -> list[str]:
        return self.adjacency.get(slug, [])

    def has_edge(self, from_slug: str, to_slug: str) -> bool:
        return to_slug in self.adjacency.get(from_slug, [])

    def shortest_path(self, start: str, goal: str) -> list[str] | None:
        if start == goal:
            return [start]
        queue: deque[str] = deque([start])
        parent: dict[str, str | None] = {start: None}
        while queue:
            current = queue.popleft()
            for nxt in self.neighbors(current):
                if nxt in parent:
                    continue
                parent[nxt] = current
                if nxt == goal:
                    path = [goal]
                    cursor: str | None = current
                    while cursor is not None:
                        path.append(cursor)
                        cursor = parent[cursor]
                    path.reverse()
                    return path
                queue.append(nxt)
        return None


def load_graph(session: Session) -> PoseGraph:
    poses_rows = session.scalars(select(Pose)).all()
    if not poses_rows:
        raise FlowBuildError("No poses in database. Run `asana-architect seed` first.")

    poses = {
        pose.slug: PoseNode(
            slug=pose.slug,
            tags=tuple(pose.tags or []),
            difficulty=pose.difficulty,
            default_hold_seconds=pose.default_hold_seconds,
        )
        for pose in poses_rows
    }

    transitions = session.scalars(select(Transition)).all()
    id_to_slug = {pose.id: pose.slug for pose in poses_rows}
    adjacency: dict[str, list[str]] = {slug: [] for slug in poses}
    for edge in transitions:
        from_slug = id_to_slug[edge.from_pose_id]
        to_slug = id_to_slug[edge.to_pose_id]
        adjacency[from_slug].append(to_slug)

    for slug in adjacency:
        adjacency[slug] = sorted(set(adjacency[slug]))

    return PoseGraph(poses=poses, adjacency=adjacency)


def validate_sequence(graph: PoseGraph, steps: list[FlowStep]) -> None:
    if not steps:
        raise FlowBuildError("Flow is empty.")
    if steps[0].slug != START_SLUG:
        raise FlowBuildError(f"Flow must start with {START_SLUG}.")
    if steps[-1].slug != END_SLUG:
        raise FlowBuildError(f"Flow must end with {END_SLUG}.")

    for prev, curr in zip(steps, steps[1:]):
        if prev.slug == curr.slug:
            continue  # repeated hold of the same pose
        if not graph.has_edge(prev.slug, curr.slug):
            raise FlowBuildError(f"Invalid transition: {prev.slug} -> {curr.slug}")


def build_flow(session: Session, intent: FlowIntent) -> list[FlowStep]:
    graph = load_graph(session)
    steps = _generate_steps(graph, intent)
    validate_sequence(graph, steps)
    return steps


def _generate_steps(graph: PoseGraph, intent: FlowIntent) -> list[FlowStep]:
    if START_SLUG not in graph.poses or END_SLUG not in graph.poses:
        raise FlowBuildError(f"Graph must include {START_SLUG} and {END_SLUG}.")

    target_seconds = intent.target_duration_minutes * 60
    warmup_budget = int(target_seconds * 0.15) if intent.include_warmup else 0
    cooldown_budget = int(target_seconds * 0.15) if intent.include_cooldown else 0
    main_budget = max(target_seconds - warmup_budget - cooldown_budget, target_seconds // 2)

    focus_tags = set(intent.focus_tags)
    steps: list[FlowStep] = [
        FlowStep(
            slug=START_SLUG,
            hold_seconds=graph.poses[START_SLUG].default_hold_seconds,
        )
    ]

    if intent.include_warmup:
        _walk_segment(
            graph=graph,
            steps=steps,
            intent=intent,
            prefer_tags=WARMUP_TAGS,
            focus_tags=set(),
            budget_seconds=warmup_budget,
            allow_end=False,
        )

    _walk_segment(
        graph=graph,
        steps=steps,
        intent=intent,
        prefer_tags=focus_tags or WARMUP_TAGS,
        focus_tags=focus_tags,
        budget_seconds=main_budget,
        allow_end=False,
        boost_repeats=bool(focus_tags),
    )

    if intent.include_cooldown:
        _walk_segment(
            graph=graph,
            steps=steps,
            intent=intent,
            prefer_tags=COOLDOWN_TAGS,
            focus_tags=set(),
            budget_seconds=cooldown_budget,
            allow_end=True,
        )

    _finish_at_savasana(graph, steps)
    _nudge_duration(steps, target_seconds)
    return steps


def _walk_segment(
    *,
    graph: PoseGraph,
    steps: list[FlowStep],
    intent: FlowIntent,
    prefer_tags: set[str] | frozenset[str],
    focus_tags: set[str],
    budget_seconds: int,
    allow_end: bool,
    boost_repeats: bool = False,
) -> None:
    if budget_seconds <= 0:
        return

    segment_start = sum(s.hold_seconds for s in steps)
    current = steps[-1].slug
    focus_hits = 0
    max_focus_hits = max(2, budget_seconds // 120)  # roughly one focus block per 2 minutes

    for _ in range(500):
        spent = sum(s.hold_seconds for s in steps) - segment_start
        if spent >= budget_seconds:
            break

        remaining = budget_seconds - spent
        if remaining <= 20:
            break

        previous = steps[-2].slug if len(steps) >= 2 else None
        recent_list = [s.slug for s in steps[-6:]]
        visit_counts = _count_visits(steps)

        candidates = _candidate_neighbors(
            graph=graph,
            current=current,
            previous=previous,
            intent=intent,
            allow_end=allow_end,
            visit_counts=visit_counts,
        )
        if not candidates:
            # Relax visit cap if stuck
            candidates = _candidate_neighbors(
                graph=graph,
                current=current,
                previous=previous,
                intent=intent,
                allow_end=allow_end,
                visit_counts=None,
            )
        if not candidates:
            break

        end_hold = graph.poses[END_SLUG].default_hold_seconds
        if allow_end and END_SLUG in candidates and remaining <= end_hold + 30:
            chosen = END_SLUG
        else:
            # After enough focus poses, stop preferring focus tags so the flow can diversify
            active_focus = focus_tags if focus_hits < max_focus_hits else set()
            steered = None
            if active_focus and focus_hits < max(1, max_focus_hits // 2):
                steered = _steer_toward_focus(
                    graph=graph,
                    current=current,
                    candidates=candidates,
                    focus_tags=active_focus,
                    intent=intent,
                )
            chosen = steered or _pick_next(
                graph=graph,
                candidates=candidates,
                prefer_tags=prefer_tags,
                focus_tags=active_focus,
                recent=set(recent_list),
                visit_counts=visit_counts,
            )

        hold = graph.poses[chosen].default_hold_seconds
        is_focus = bool(focus_tags and graph.poses[chosen].has_any_tag(focus_tags))

        # At most one consecutive repeat for a focus pose
        if (
            boost_repeats
            and is_focus
            and focus_hits < max_focus_hits
            and chosen != END_SLUG
            and remaining > hold * 2
            and (not steps or steps[-1].slug != chosen)
        ):
            steps.append(FlowStep(slug=chosen, hold_seconds=hold))
            steps.append(FlowStep(slug=chosen, hold_seconds=hold))
            focus_hits += 2
            current = chosen
            continue

        steps.append(FlowStep(slug=chosen, hold_seconds=min(hold, max(15, remaining))))
        if is_focus:
            focus_hits += 1
        current = chosen
        if chosen == END_SLUG:
            break


def _count_visits(steps: list[FlowStep]) -> dict[str, int]:
    counts: dict[str, int] = {}
    for step in steps:
        counts[step.slug] = counts.get(step.slug, 0) + 1
    return counts


def _candidate_neighbors(
    *,
    graph: PoseGraph,
    current: str,
    previous: str | None,
    intent: FlowIntent,
    allow_end: bool,
    visit_counts: dict[str, int] | None,
) -> list[str]:
    neighbors = [
        slug
        for slug in graph.neighbors(current)
        if graph.poses[slug].difficulty <= intent.difficulty_max or slug == END_SLUG
    ]
    if not allow_end:
        neighbors = [slug for slug in neighbors if slug != END_SLUG]

    if previous is not None:
        without_backtrack = [slug for slug in neighbors if slug != previous]
        if without_backtrack:
            neighbors = without_backtrack

    if visit_counts is not None:
        capped = [slug for slug in neighbors if visit_counts.get(slug, 0) < 3]
        if capped:
            neighbors = capped

    return neighbors


def _steer_toward_focus(
    *,
    graph: PoseGraph,
    current: str,
    candidates: list[str],
    focus_tags: set[str],
    intent: FlowIntent,
) -> str | None:
    """If a focus pose is reachable, take the next step on the shortest path to one."""
    targets = sorted(
        slug
        for slug, node in graph.poses.items()
        if node.has_any_tag(focus_tags) and node.difficulty <= intent.difficulty_max
    )
    best_next: str | None = None
    best_len = 10**9
    for target in targets:
        path = graph.shortest_path(current, target)
        if path is None or len(path) < 2:
            continue
        nxt = path[1]
        if nxt in candidates and len(path) < best_len:
            best_len = len(path)
            best_next = nxt
    return best_next


def _pick_next(
    *,
    graph: PoseGraph,
    candidates: list[str],
    prefer_tags: set[str] | frozenset[str],
    focus_tags: set[str],
    recent: set[str],
    visit_counts: dict[str, int],
) -> str:
    def score(slug: str) -> tuple:
        node = graph.poses[slug]
        value = 0
        if focus_tags and node.has_any_tag(focus_tags):
            value += 80
        if prefer_tags and node.has_any_tag(prefer_tags):
            value += 30
        if slug not in recent:
            value += 25
        value -= visit_counts.get(slug, 0) * 20
        # Higher score first; alphabetical for determinism
        return (-value, slug)

    return min(candidates, key=score)


def _finish_at_savasana(graph: PoseGraph, steps: list[FlowStep]) -> None:
    if steps[-1].slug == END_SLUG:
        return

    path = graph.shortest_path(steps[-1].slug, END_SLUG)
    if path is None:
        raise FlowBuildError(f"No path from {steps[-1].slug} to {END_SLUG}.")

    for slug in path[1:]:
        steps.append(
            FlowStep(slug=slug, hold_seconds=graph.poses[slug].default_hold_seconds)
        )


def _nudge_duration(steps: list[FlowStep], target_seconds: int) -> None:
    total = sum(s.hold_seconds for s in steps)
    if total == target_seconds or len(steps) < 2:
        return

    delta = target_seconds - total
    adjustable = list(range(0, len(steps) - 1))
    idx = 0
    guard = 0
    while delta != 0 and guard < abs(delta) + 20:
        guard += 1
        i = adjustable[idx % len(adjustable)]
        step = steps[i]
        if delta > 0:
            steps[i] = FlowStep(slug=step.slug, hold_seconds=step.hold_seconds + 5)
            delta -= 5
        else:
            if step.hold_seconds <= 15:
                idx += 1
                if idx > len(adjustable) * 3:
                    break
                continue
            shrink = min(5, step.hold_seconds - 15, -delta)
            steps[i] = FlowStep(slug=step.slug, hold_seconds=step.hold_seconds - shrink)
            delta += shrink
        idx += 1
