from asana_architect.llm.heuristic import parse_intent_heuristic
from asana_architect.llm.intent import parse_prompt_to_intent


def test_heuristic_hip_openers():
    intent = parse_intent_heuristic("20 minute gentle flow with hip openers")
    assert intent.target_duration_minutes == 20
    assert "hip_opener" in intent.focus_tags
    assert intent.difficulty_max == 2


def test_heuristic_backbends_intermediate():
    intent = parse_intent_heuristic("45 minute flow focused on backbends, intermediate")
    assert intent.target_duration_minutes == 45
    assert "backbend" in intent.focus_tags
    assert intent.difficulty_max == 3


def test_heuristic_balance_morning():
    intent = parse_intent_heuristic("10 minute morning balance practice")
    assert intent.target_duration_minutes == 10
    assert "balance" in intent.focus_tags
    assert intent.difficulty_max == 2
    assert intent.include_warmup is False  # short practice


def test_heuristic_one_hour():
    intent = parse_intent_heuristic("I want a 1 hour flow with focus on backbends")
    assert intent.target_duration_minutes == 60
    assert "backbend" in intent.focus_tags


def test_parse_prompt_auto_falls_back_without_ollama():
    parsed = parse_prompt_to_intent(
        "15 minute balance practice",
        prefer="auto",
    )
    assert parsed.provider in {"heuristic", "ollama"}
    assert parsed.intent.target_duration_minutes == 15
    assert "balance" in parsed.intent.focus_tags
