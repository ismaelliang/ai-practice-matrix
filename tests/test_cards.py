import re
import shutil
import subprocess
import sys
from pathlib import Path

import pytest
import yaml

from matrix.cards import (
    CardStatus,
    CardsError,
    ComparisonDimension,
    EntryKind,
    load_cards,
    validate_cards,
)
from matrix.cli import main
from matrix.model import Claim, Dataset, Method, QuoteKind

REPO_ROOT = Path(__file__).resolve().parent.parent
FIXTURES = Path(__file__).parent / "fixtures"
CARDS_FIXTURES = FIXTURES / "cards"
VALID = CARDS_FIXTURES / "valid"
INVALID = CARDS_FIXTURES / "invalid"
VALID_STATUS_LINE = "OK: 1 cards, 4 entries, 3 sources, 2 comparisons"
EMPTY_STATUS_LINE = "OK: 0 cards, 0 entries, 0 sources, 0 comparisons"


def test_valid_fixture_loads():
    cards = load_cards(str(VALID))
    assert len(cards) == 1
    card = cards[0]
    assert card.schema_version == 1
    assert card.method_id == "verify-inside-loop"
    assert card.status is CardStatus.DRAFT
    assert card.path == str(VALID / "method_cards" / "card.yaml")
    assert card.source_ids == ("card-source-a", "card-source-b", "card-source-c")
    assert [entry.id for entry in card.entries] == [
        "entry-step-a",
        "entry-prompt-b",
        "entry-check-c",
        "entry-failure-a",
    ]
    assert [entry.kind for entry in card.entries] == [
        EntryKind.STEP,
        EntryKind.PROMPT,
        EntryKind.CHECK,
        EntryKind.FAILURE_SIGNAL,
    ]
    assert card.entries[0].claim_id == "card-claim-a"
    assert card.entries[0].text == "先写下可验证的量化目标。"
    assert len(card.shared_points) == 1
    assert card.shared_points[0].claim_ids == ("card-claim-a", "card-claim-b")
    assert [comparison.dimension for comparison in card.comparisons] == [
        ComparisonDimension.COMPLETION_JUDGE,
        ComparisonDimension.LOOP_MECHANISM,
    ]
    candidate = card.nstack_candidate
    assert candidate.target_path == "skills/principle-prove-it-works/SKILL.md"
    assert candidate.change
    assert candidate.snippet
    assert candidate.verification


def test_cards_dir_absent_or_empty_returns_zero_cards(tmp_path):
    assert load_cards(str(FIXTURES / "minimal")) == ()
    data_dir = tmp_path / "data"
    shutil.copytree(FIXTURES / "minimal", data_dir)
    (data_dir / "method_cards").mkdir()
    assert load_cards(str(data_dir)) == ()


def write_yaml(tmp_path, relative_path, data):
    path = tmp_path / relative_path
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", encoding="utf-8") as handle:
        yaml.safe_dump(data, handle, allow_unicode=True, sort_keys=False)
    return path


INVALID_CASES = [
    ("source-count-below-three", "method_cards/card.yaml", "verify-inside-loop", "source_ids"),
    ("entry-missing-claim", "method_cards/card.yaml", "entry-missing", "claim_id"),
    ("entry-other-method-claim", "method_cards/card.yaml", "entry-other", "claim_id"),
    ("entry-paraphrase-claim", "method_cards/card.yaml", "entry-paraphrase", "claim_id"),
    ("claim-missing-locator", "claims/claims.yaml", "claim-no-locator", "locator"),
    ("empty-entry-text", "method_cards/card.yaml", "entry-step-a", "text"),
    ("duplicate-entry-id", "method_cards/card.yaml", "entry-step-a", "id"),
    ("shared-point-empty-claim-ids", "method_cards/card.yaml", "<shared_point 1>", "claim_ids"),
    ("shared-point-unknown-claim-id", "method_cards/card.yaml", "<shared_point 1>", "claim_ids"),
    ("shared-point-paraphrase-claim", "method_cards/card.yaml", "<shared_point 1>", "claim_ids"),
    ("shared-point-duplicate-claim-id", "method_cards/card.yaml", "<shared_point 1>", "claim_ids"),
    ("empty-shared-point-text", "method_cards/card.yaml", "<shared_point 1>", "text"),
    ("comparison-empty-claim-ids", "method_cards/card.yaml", "<comparison 1>", "claim_ids"),
    ("comparison-unknown-claim-id", "method_cards/card.yaml", "<comparison 1>", "claim_ids"),
    ("comparison-other-method-claim", "method_cards/card.yaml", "<comparison 1>", "claim_ids"),
    ("comparison-duplicate-claim-id", "method_cards/card.yaml", "<comparison 1>", "claim_ids"),
    ("empty-comparison-text", "method_cards/card.yaml", "<comparison 1>", "text"),
    ("invalid-dimension", "method_cards/card.yaml", "<comparison 1>", "dimension"),
    ("invalid-kind", "method_cards/card.yaml", "entry-step-a", "kind"),
    ("unknown-top-level-field", "method_cards/card.yaml", "verify-inside-loop", "extra"),
    ("nstack-candidate-missing-field", "method_cards/card.yaml", "verify-inside-loop", "nstack_candidate.verification"),
    ("wrong-schema-version", "method_cards/card.yaml", "verify-inside-loop", "schema_version"),
    ("unknown-method-id", "method_cards/card.yaml", "no-such-method", "method_id"),
    ("invalid-status", "method_cards/card.yaml", "verify-inside-loop", "status"),
    ("empty-entries", "method_cards/card.yaml", "verify-inside-loop", "entries"),
    ("empty-shared-points", "method_cards/card.yaml", "verify-inside-loop", "shared_points"),
    ("empty-comparisons", "method_cards/card.yaml", "verify-inside-loop", "comparisons"),
    ("duplicate-method-card", "method_cards/b.yaml", "verify-inside-loop", "method_id"),
]


@pytest.mark.parametrize("case,relative_path,record_id,field", INVALID_CASES)
def test_invalid_fixture_reports_exactly_one_error(case, relative_path, record_id, field):
    with pytest.raises(CardsError) as excinfo:
        load_cards(str(INVALID / case))
    errors = excinfo.value.errors
    assert len(errors) == 1
    error = errors[0]
    assert error.record_id == record_id
    assert error.field == field
    assert error.path == str(INVALID / case / relative_path)


def test_multiple_errors_are_collected_per_card():
    with pytest.raises(CardsError) as excinfo:
        load_cards(str(INVALID / "multiple-errors"))
    errors = excinfo.value.errors
    assert len(errors) == 2
    assert [(error.record_id, error.field) for error in errors] == [
        ("entry-step-a", "text"),
        ("entry-prompt-b", "kind"),
    ]
    assert all(error.path == str(INVALID / "multiple-errors" / "method_cards" / "card.yaml") for error in errors)


def test_unknown_messages_name_the_bad_value():
    with pytest.raises(CardsError) as excinfo:
        load_cards(str(INVALID / "invalid-kind"))
    message = excinfo.value.errors[0].message
    assert "step" in message
    assert "failure_signal" in message
    with pytest.raises(CardsError) as excinfo:
        load_cards(str(INVALID / "invalid-dimension"))
    message = excinfo.value.errors[0].message
    assert "completion_judge" in message
    assert "evidence_grade" in message
    with pytest.raises(CardsError) as excinfo:
        load_cards(str(INVALID / "source-count-below-three"))
    message = excinfo.value.errors[0].message
    assert "3" in message
    assert "2" in message


def test_direct_claim_empty_quote_or_locator_is_rejected_by_card_validator(tmp_path):
    methods = (Method("m-one", "共同问题。", "某个方法。"),)
    claims = (
        Claim("c-one", "s-one", "m-one", "  ", QuoteKind.DIRECT, None, "第 1 节", "含义。", "条件。", "代价。"),
        Claim("c-two", "s-two", "m-one", "原文。", QuoteKind.DIRECT, None, None, "含义。", "条件。", "代价。"),
        Claim("c-three", "s-three", "m-one", "原文。", QuoteKind.DIRECT, None, "第 3 节", "含义。", "条件。", "代价。"),
        Claim("c-four", "s-one", "m-one", "原文。", QuoteKind.DIRECT, None, "第 4 节", "含义。", "条件。", "代价。"),
        Claim("c-five", "s-two", "m-one", "原文。", QuoteKind.DIRECT, None, "第 5 节", "含义。", "条件。", "代价。"),
    )
    dataset = Dataset(methods=methods, sources=(), claims=claims)
    card = {
        "schema_version": 1,
        "method_id": "m-one",
        "status": "draft",
        "nstack_candidate": {
            "target_path": "skills/example/SKILL.md",
            "change": "改动。",
            "snippet": "片段。",
            "verification": "检查。",
        },
        "entries": [
            {"id": "e-one", "claim_id": "c-one", "kind": "step", "text": "文本。"},
            {"id": "e-two", "claim_id": "c-two", "kind": "step", "text": "文本。"},
            {"id": "e-three", "claim_id": "c-three", "kind": "step", "text": "文本。"},
            {"id": "e-four", "claim_id": "c-four", "kind": "step", "text": "文本。"},
            {"id": "e-five", "claim_id": "c-five", "kind": "step", "text": "文本。"},
        ],
        "shared_points": [{"text": "共同点。", "claim_ids": ["c-three"]}],
        "comparisons": [{"dimension": "completion_judge", "text": "差异。", "claim_ids": ["c-three"]}],
    }
    write_yaml(tmp_path, "method_cards/card.yaml", card)
    with pytest.raises(CardsError) as excinfo:
        validate_cards(dataset, str(tmp_path / "method_cards"))
    errors = excinfo.value.errors
    assert [(error.record_id, error.field) for error in errors] == [
        ("e-one", "claim_id"),
        ("e-two", "claim_id"),
    ]
    assert "quote" in errors[0].message
    assert "locator" in errors[1].message


def test_non_mapping_card_file_fails(tmp_path):
    data_dir = tmp_path / "data"
    shutil.copytree(VALID, data_dir)
    write_yaml(data_dir, "method_cards/card.yaml", [{"not": "a card"}])
    with pytest.raises(CardsError) as excinfo:
        load_cards(str(data_dir))
    error = excinfo.value.errors[0]
    assert error.record_id == "<card>"
    assert error.field == "<root>"
    assert error.path == str(data_dir / "method_cards" / "card.yaml")


def test_cards_validate_valid_fixture(capsys):
    rc = main(["cards", "validate", "--data", str(VALID)])
    captured = capsys.readouterr()
    assert rc == 0
    assert captured.out.splitlines() == [VALID_STATUS_LINE]
    assert captured.err == ""


def test_cards_validate_without_method_cards(capsys):
    rc = main(["cards", "validate", "--data", str(FIXTURES / "minimal")])
    captured = capsys.readouterr()
    assert rc == 0
    assert captured.out.splitlines() == [EMPTY_STATUS_LINE]
    assert captured.err == ""


def test_cards_validate_invalid_fixture(capsys):
    case_dir = INVALID / "entry-missing-claim"
    rc = main(["cards", "validate", "--data", str(case_dir)])
    captured = capsys.readouterr()
    assert rc == 1
    assert captured.out == ""
    stderr = captured.err
    assert str(case_dir / "method_cards" / "card.yaml") in stderr
    assert "entry-missing" in stderr
    assert "claim_id" in stderr
    assert "claim-does-not-exist" in stderr


def test_cards_validate_prints_all_errors(capsys):
    case_dir = INVALID / "multiple-errors"
    rc = main(["cards", "validate", "--data", str(case_dir)])
    captured = capsys.readouterr()
    assert rc == 1
    assert captured.out == ""
    lines = captured.err.splitlines()
    assert len(lines) == 2
    assert any("entry-step-a" in line and ".text:" in line for line in lines)
    assert any("entry-prompt-b" in line and ".kind:" in line for line in lines)


def test_cards_validate_enum_error_lists_allowed_values(capsys):
    rc = main(["cards", "validate", "--data", str(INVALID / "invalid-dimension")])
    captured = capsys.readouterr()
    assert rc == 1
    assert "dimension" in captured.err
    assert "completion_judge" in captured.err
    assert "evidence_grade" in captured.err


def test_cards_validate_missing_data_dir(capsys):
    rc = main(["cards", "validate", "--data", str(FIXTURES / "does-not-exist")])
    captured = capsys.readouterr()
    assert rc == 1
    assert captured.out == ""
    assert captured.err != ""


def test_cards_validate_repo_data(capsys):
    rc = main(["cards", "validate", "--data", str(REPO_ROOT / "data")])
    captured = capsys.readouterr()
    assert rc == 0
    assert re.fullmatch(r"OK: \d+ cards, \d+ entries, \d+ sources, \d+ comparisons\n", captured.out)
    assert captured.err == ""


def test_module_entry_point_cards_validate_from_repo_root():
    proc = subprocess.run(
        [sys.executable, "-m", "matrix", "cards", "validate", "--data", str(VALID)],
        cwd=str(REPO_ROOT),
        capture_output=True,
        text=True,
    )
    assert proc.returncode == 0
    assert proc.stdout.splitlines() == [VALID_STATUS_LINE]
    assert proc.stderr == ""
