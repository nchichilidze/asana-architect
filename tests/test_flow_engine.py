from asana_architect.flow_engine import (
    END_SLUG,
    START_SLUG,
    build_flow,
    load_graph,
    validate_sequence,
)
from asana_architect.schemas import FlowIntent


def test_build_flow_starts_and_ends_correctly(db_session):
    intent = FlowIntent(target_duration_minutes=15)
    steps = build_flow(db_session, intent)

    assert steps[0].slug == START_SLUG
    assert steps[-1].slug == END_SLUG


def test_build_flow_edges_are_valid(db_session):
    intent = FlowIntent(target_duration_minutes=20, focus_tags=["balance"])
    steps = build_flow(db_session, intent)
    graph = load_graph(db_session)
    validate_sequence(graph, steps)  # raises on invalid


def test_build_flow_duration_within_ten_percent(db_session):
    intent = FlowIntent(target_duration_minutes=30)
    steps = build_flow(db_session, intent)
    total_seconds = sum(step.hold_seconds for step in steps)
    target = 30 * 60
    assert abs(total_seconds - target) <= target * 0.10


def test_build_flow_respects_focus_backbend(db_session):
    intent = FlowIntent(target_duration_minutes=30, focus_tags=["backbend"])
    steps = build_flow(db_session, intent)
    slugs = {step.slug for step in steps}
    backbend_poses = {"cobra", "locust", "bridge", "upward_dog"}
    assert slugs & backbend_poses, f"Expected a backbend pose, got {sorted(slugs)}"


def test_build_flow_respects_focus_balance(db_session):
    intent = FlowIntent(target_duration_minutes=20, focus_tags=["balance"])
    steps = build_flow(db_session, intent)
    slugs = {step.slug for step in steps}
    balance_poses = {"tree_pose", "warrior_3"}
    assert slugs & balance_poses, f"Expected a balance pose, got {sorted(slugs)}"


def test_build_flow_is_deterministic(db_session):
    intent = FlowIntent(target_duration_minutes=15, focus_tags=["hip_opener"])
    first = build_flow(db_session, intent)
    second = build_flow(db_session, intent)
    assert [(s.slug, s.hold_seconds) for s in first] == [
        (s.slug, s.hold_seconds) for s in second
    ]
