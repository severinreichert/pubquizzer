from __future__ import annotations

from pathlib import Path

from pubquizzer.__main__ import main, quiz_report

SAMPLE = Path(__file__).resolve().parents[1] / "examples" / "beispiel-quiz.pubquiz.json"


def test_info_command_prints_summary(capsys):
    assert main(["info", str(SAMPLE)]) == 0
    out = capsys.readouterr().out
    assert "Abendfüllend" in out
    assert "questions: 8" in out
    assert "Runde 1" in out


def test_info_command_reports_missing_file(capsys, tmp_path):
    assert main(["info", str(tmp_path / "nope.json")]) == 2
    assert "not found" in capsys.readouterr().err


def test_info_command_reports_broken_file(capsys, tmp_path):
    broken = tmp_path / "broken.pubquiz.json"
    broken.write_text("{", encoding="utf-8")
    assert main(["info", str(broken)]) == 1
    assert "SchemaError" in capsys.readouterr().err


def test_types_command_lists_scorers(capsys):
    assert main(["types"]) == 0
    assert "single_choice" in capsys.readouterr().out


def test_quiz_report_is_plain_text():
    report = quiz_report(SAMPLE)
    assert isinstance(report, str)
    assert report.count("\n") >= 8
