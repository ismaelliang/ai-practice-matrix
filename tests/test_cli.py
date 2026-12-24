import subprocess
import sys
from pathlib import Path

from matrix.cli import main

REPO_ROOT = Path(__file__).resolve().parent.parent
FIXTURES = Path(__file__).parent / "fixtures"
MINIMAL = FIXTURES / "minimal"
STATUS_LINE = "OK: 1 sources, 1 claims, 1 methods"


def test_validate_minimal(capsys):
    rc = main(["validate", "--data", str(MINIMAL)])
    captured = capsys.readouterr()
    assert rc == 0
    assert captured.out.splitlines() == [STATUS_LINE]
    assert captured.err == ""


def test_validate_invalid_fixture(capsys):
    rc = main(["validate", "--data", str(FIXTURES / "invalid" / "bad-url")])
    captured = capsys.readouterr()
    assert rc == 1
    assert captured.out == ""
    assert "source-bad-url" in captured.err
    assert "url" in captured.err
    assert str(FIXTURES / "invalid" / "bad-url") in captured.err


def test_show_existing_method(capsys):
    rc = main(["show", "align-goal-before-building", "--data", str(MINIMAL)])
    captured = capsys.readouterr()
    assert rc == 0
    out = captured.out
    assert "Agent 不清楚要做什么，容易直接写偏。" in out
    assert "先对齐目标再动手" in out
    assert "示例来源" in out
    assert "https://example.com/example-article" in out
    assert "先写清验收条件，再让 Agent 动手。" in out
    assert "动手前先定义可验收的目标。" in out
    assert "任务目标模糊、容易写偏时。" in out
    assert "目标本身不清楚时，先与需求方对齐。" in out


def test_show_paraphrase_claim(capsys):
    rc = main(["show", "verify-inside-loop", "--data", str(FIXTURES / "paraphrase")])
    captured = capsys.readouterr()
    assert rc == 0
    assert "转述" in captured.out
    assert "交付前自己跑测试并修正失败。" in captured.out


def test_show_unknown_method(capsys):
    rc = main(["show", "no-such-method", "--data", str(MINIMAL)])
    captured = capsys.readouterr()
    assert rc == 1
    assert captured.out == ""
    assert "no-such-method" in captured.err


def test_validate_missing_data_dir(capsys):
    rc = main(["validate", "--data", str(FIXTURES / "does-not-exist")])
    captured = capsys.readouterr()
    assert rc == 1
    assert captured.out == ""
    assert captured.err != ""


def test_module_entry_point_from_repo_root():
    proc = subprocess.run(
        [sys.executable, "-m", "matrix", "validate", "--data", str(MINIMAL)],
        cwd=str(REPO_ROOT),
        capture_output=True,
        text=True,
    )
    assert proc.returncode == 0
    assert proc.stdout.splitlines() == [STATUS_LINE]
