"""Idempotent seed loader for the pose transition graph."""

from __future__ import annotations

from sqlalchemy import delete
from sqlalchemy.orm import Session

from asana_architect.models import Pose, Transition
from asana_architect.seed.data import POSES, TRANSITIONS


def seed_database(session: Session) -> tuple[int, int]:
    """Clear and reload poses/transitions. Returns (pose_count, transition_count)."""
    session.execute(delete(Transition))
    session.execute(delete(Pose))
    session.flush()

    poses_by_slug: dict[str, Pose] = {}
    for slug, name, tags, difficulty, hold_seconds in POSES:
        pose = Pose(
            slug=slug,
            name=name,
            tags=tags,
            difficulty=difficulty,
            default_hold_seconds=hold_seconds,
        )
        session.add(pose)
        poses_by_slug[slug] = pose

    session.flush()

    for from_slug, to_slug in TRANSITIONS:
        from_pose = poses_by_slug[from_slug]
        to_pose = poses_by_slug[to_slug]
        session.add(
            Transition(from_pose_id=from_pose.id, to_pose_id=to_pose.id)
        )

    session.commit()
    return len(POSES), len(TRANSITIONS)
