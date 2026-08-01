from asana_architect.formatter import format_duration, format_sequence
from asana_architect.schemas import FlowStep


def test_format_duration_minutes():
    assert format_duration(60) == "1m"
    assert format_duration(180) == "3m"


def test_format_duration_seconds():
    assert format_duration(30) == "30s"
    assert format_duration(45) == "45s"


def test_single_pose():
    steps = [FlowStep(slug="mountain_pose", hold_seconds=60)]
    assert format_sequence(steps) == "mountain_pose (1m)"


def test_repeat_collapse():
    steps = [FlowStep(slug="tree_pose", hold_seconds=60)] * 3
    assert format_sequence(steps) == "tree_pose (x3, 1m each)"


def test_mixed_durations_no_collapse():
    steps = [
        FlowStep(slug="tree_pose", hold_seconds=60),
        FlowStep(slug="tree_pose", hold_seconds=120),
    ]
    assert format_sequence(steps) == "tree_pose (1m) -> tree_pose (2m)"


def test_full_example_string_match():
    steps = (
        [FlowStep(slug="mountain_pose", hold_seconds=60)]
        + [FlowStep(slug="tree_pose", hold_seconds=60)] * 3
        + [FlowStep(slug="savasana", hold_seconds=180)]
    )
    assert (
        format_sequence(steps)
        == "mountain_pose (1m) -> tree_pose (x3, 1m each) -> savasana (3m)"
    )


def test_include_total():
    steps = [
        FlowStep(slug="mountain_pose", hold_seconds=60),
        FlowStep(slug="savasana", hold_seconds=180),
    ]
    result = format_sequence(steps, include_total=True)
    assert result == "mountain_pose (1m) -> savasana (3m)\nTotal: 4m"


def test_empty_sequence():
    assert format_sequence([]) == ""
