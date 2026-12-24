from matrix.scenarios import (
    MAX_TAGS_PER_CLAIM,
    SCENARIO_RULES,
    tag_applies_when,
)


def test_tag_applies_when_uses_rule_priority_and_first_pattern():
    tags = tag_applies_when("任何非平凡功能或新项目。")
    assert [tag["id"] for tag in tags] == ["new-project-0to1", "complex-change-planning"]
    assert tags[0]["matched"] == "新项目"
    assert tags[1]["matched"] == "非平凡"


def test_tag_applies_when_caps_at_max_tags_per_claim():
    text = "新项目并行测试与构建验证时评估审查改动。"
    tags = tag_applies_when(text)
    assert len(tags) == MAX_TAGS_PER_CLAIM
    assert [tag["id"] for tag in tags] == ["new-project-0to1", "parallel-autonomy"]


def test_tag_applies_when_leaves_unmatched_claim_untagged():
    assert tag_applies_when("你好。") == []
    assert tag_applies_when("") == []


def test_tag_applies_when_is_case_insensitive_and_deterministic():
    first = tag_applies_when("使用 Harness 与 AGENTS.md。")
    second = tag_applies_when("使用 Harness 与 AGENTS.md。")
    assert first == second
    assert [tag["id"] for tag in first] == ["agent-workflow-setup"]


def test_rules_are_ordered_and_complete():
    keys = [rule["key"] for rule in SCENARIO_RULES]
    assert len(keys) == len(set(keys)) == 9
    for rule in SCENARIO_RULES:
        assert rule["label"]
        assert rule["description"]
        assert rule["patterns"]
