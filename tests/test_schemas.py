from asana_architect.schemas import FlowIntent


def test_focus_tags_filter_unknown_and_alias():
    intent = FlowIntent(
        target_duration_minutes=20,
        focus_tags=["hip openers", "gentle", "backbends", "balance"],
    )
    assert intent.focus_tags == ["hip_opener", "backbend", "balance"]
