"""Tests for core.library: settings, scan, import/export, delete, create."""

from __future__ import annotations

import json
from pathlib import Path

import pytest
from helpers import choice_question
from helpers import quiz as build_quiz

from pubquizzer.core.errors import PubquizzerError
from pubquizzer.core.library import (
    KIND_QUIZ,
    KIND_RUN,
    Settings,
    SettingsStore,
    config_dir,
    create_quiz,
    delete_file,
    export_file,
    import_file,
    scan_library,
    slugify,
    start_run,
    unique_path,
)
from pubquizzer.core.models import QuizRun, Team
from pubquizzer.core.quiz_io import (
    load_quiz,
    load_run,
    save_quiz,
    save_run,
)


# --------------------------------------------------------------------------
# settings
# --------------------------------------------------------------------------
def test_settings_round_trip(tmp_path):
    store = SettingsStore(tmp_path / "cfg")
    assert store.load() == Settings()  # defaults when file is missing
    store.save(Settings(library_folder=tmp_path / "library", language="de"))
    loaded = store.load()
    assert loaded.library_folder == tmp_path / "library"
    assert loaded.language == "de"


def test_settings_presenter_options_round_trip(tmp_path):
    store = SettingsStore(tmp_path)
    store.save(Settings(presenter_style="grid", presenter_font_pt=28))
    loaded = store.load()
    assert loaded.presenter_style == "grid"
    assert loaded.presenter_font_pt == 28


def test_settings_presenter_options_are_sanitised(tmp_path):
    settings = Settings(presenter_style="bogus", presenter_font_pt=13)
    assert settings.presenter_style == "classic"
    assert settings.presenter_font_pt == 14  # nearest allowed size
    # unknown values in an old/edited file fall back too
    store = SettingsStore(tmp_path)
    store.path.write_text(
        '{"presenter_style": "weird", "presenter_font_pt": "huge"}', encoding="utf-8"
    )
    loaded = store.load()
    assert loaded.presenter_style == "classic"
    assert loaded.presenter_font_pt == 20


def test_settings_infinite_font_falls_back(tmp_path):
    # audit F1: python's json parses the bare literal `Infinity`; loading
    # must not crash the app at startup
    store = SettingsStore(tmp_path)
    store.path.write_text('{"presenter_font_pt": Infinity}', encoding="utf-8")
    loaded = store.load()
    assert loaded.presenter_font_pt == 20


def test_settings_corrupt_file_falls_back(tmp_path):
    store = SettingsStore(tmp_path)
    store.path.write_text("{not json", encoding="utf-8")
    assert store.load() == Settings()


def test_settings_unknown_language_is_reset():
    settings = Settings(language="fr")
    assert settings.language == "en"


def test_config_dir_points_at_app_name(tmp_path, monkeypatch):
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path))
    assert config_dir().parent == tmp_path
    assert config_dir().name == "pubquizzer"


# --------------------------------------------------------------------------
# scanning
# --------------------------------------------------------------------------
def test_scan_without_folder():
    scan = scan_library(None)
    assert scan.folder is None and scan.entries == ()


def test_scan_missing_folder(tmp_path):
    scan = scan_library(tmp_path / "nope")
    assert scan.quizzes == () and scan.runs == ()


def test_scan_ignores_other_files(tmp_path):
    (tmp_path / "readme.txt").write_text("hi", encoding="utf-8")
    (tmp_path / "old.pubquiz.json.bak").write_text("{}", encoding="utf-8")
    (tmp_path / "assets").mkdir()
    scan = scan_library(tmp_path)
    assert scan.entries == ()


def test_scan_sections_and_sorting(tmp_path):
    quiz_a = build_quiz(title="A quiz", quiz_id="qa")
    quiz_b = build_quiz(title="b quiz", quiz_id="qb")
    save_quiz(quiz_a, tmp_path / "a.pubquiz.json")
    save_quiz(quiz_b, tmp_path / "b.pubquiz.json")
    run = QuizRun.from_template(quiz_a, [Team(id="t1", name="Team 1")])
    save_run(run, tmp_path / "run.pubquizrun.json")

    scan = scan_library(tmp_path)
    assert [entry.title for entry in scan.quizzes] == ["A quiz", "b quiz"]
    assert [entry.kind for entry in scan.quizzes] == [KIND_QUIZ, KIND_QUIZ]
    assert len(scan.runs) == 1 and scan.runs[0].kind == KIND_RUN
    entry = scan.entry(tmp_path / "a.pubquiz.json")
    assert entry is not None and entry.readable
    assert entry.question_count == quiz_a.question_count()


def test_scan_marks_broken_files(tmp_path):
    (tmp_path / "broken.pubquiz.json").write_text("{oops", encoding="utf-8")
    (tmp_path / "wrong.pubquiz.json").write_text(
        json.dumps({"kind": "other", "schema_version": 1}), encoding="utf-8"
    )
    scan = scan_library(tmp_path)
    assert len(scan.entries) == 2
    assert all(not entry.readable for entry in scan.entries)
    assert all(entry.error for entry in scan.entries)


# --------------------------------------------------------------------------
# name helpers
# --------------------------------------------------------------------------
def test_slugify():
    assert slugify("Beispiel-Quiz!") == "beispiel-quiz"
    assert slugify("  ") == "quiz"
    assert slugify("Süß") == "s-ss"  # casefold maps ß to ss, ü is stripped


def test_unique_path_compound_extension(tmp_path):
    first = unique_path(tmp_path, "quiz.pubquiz.json")
    assert first == tmp_path / "quiz.pubquiz.json"
    first.write_text("{}", encoding="utf-8")
    second = unique_path(tmp_path, "quiz.pubquiz.json")
    assert second.name == "quiz (2).pubquiz.json"
    second.write_text("{}", encoding="utf-8")
    assert unique_path(tmp_path, "quiz.pubquiz.json").name == "quiz (3).pubquiz.json"


def test_unique_path_plain_suffix(tmp_path):
    (tmp_path / "notes.txt").write_text("x", encoding="utf-8")
    assert unique_path(tmp_path, "notes.txt").name == "notes (2).txt"


# --------------------------------------------------------------------------
# import / export / delete / create
# --------------------------------------------------------------------------
def _source_with_media(tmp_path: Path) -> Path:
    quiz = build_quiz(choice_question(), title="Media quiz", quiz_id="qm")
    source = tmp_path / "source"
    source.mkdir()
    path = save_quiz(quiz, source / "media-quiz.pubquiz.json")
    assets = source / "assets"
    assets.mkdir()
    (assets / "pic.png").write_bytes(b"\x89PNG")
    data = json.loads(path.read_text(encoding="utf-8"))
    data["rounds"][0]["questions"][0]["media"] = {"kind": "image", "path": "assets/pic.png"}
    path.write_text(json.dumps(data), encoding="utf-8")
    return path


def test_import_copies_file_and_media(tmp_path):
    source_file = _source_with_media(tmp_path)
    library = tmp_path / "library"
    result = import_file(source_file, library)
    assert result.path == library / "media-quiz.pubquiz.json"
    assert result.media_copied == ("assets/pic.png",)
    assert result.media_missing == ()
    assert (library / "assets" / "pic.png").exists()
    assert load_quiz(result.path).title == "Media quiz"


def test_import_reports_missing_media(tmp_path):
    quiz = build_quiz(choice_question(), title="No media", quiz_id="qn")
    source = tmp_path / "source"
    source.mkdir()
    path = save_quiz(quiz, source / "nomedia.pubquiz.json")
    data = json.loads(path.read_text(encoding="utf-8"))
    data["rounds"][0]["questions"][0]["media"] = {"kind": "image", "path": "assets/gone.png"}
    path.write_text(json.dumps(data), encoding="utf-8")
    result = import_file(path, tmp_path / "library")
    assert result.media_missing == ("assets/gone.png",)


def test_import_collision_gets_number(tmp_path):
    quiz = build_quiz(choice_question(), title="Dup", quiz_id="qd")
    source = tmp_path / "source"
    source.mkdir()
    library = tmp_path / "library"
    library.mkdir()
    save_quiz(quiz, source / "dup.pubquiz.json")
    (library / "dup.pubquiz.json").write_text("old", encoding="utf-8")
    result = import_file(source / "dup.pubquiz.json", library)
    assert result.path.name == "dup (2).pubquiz.json"
    assert (library / "dup.pubquiz.json").read_text(encoding="utf-8") == "old"


def test_import_rejects_foreign_file(tmp_path):
    foreign = tmp_path / "other.json"
    foreign.write_text(json.dumps({"kind": "nope"}), encoding="utf-8")
    with pytest.raises(PubquizzerError):
        import_file(foreign, tmp_path / "library")
    assert not (tmp_path / "library" / "other.json").exists()


def test_import_and_export_run(tmp_path):
    quiz = build_quiz(choice_question(), title="Run quiz", quiz_id="qr")
    run = QuizRun.from_template(quiz, [Team(id="t1", name="Solo")], started=True)
    run.set_score(quiz.question_ids()[0], "t1", 1.0)
    source = tmp_path / "source"
    run_path = save_run(run, source / "live.pubquizrun.json")

    imported = import_file(run_path, tmp_path / "library")
    assert imported.path.name == "live.pubquizrun.json"
    loaded = load_run(imported.path)
    assert loaded.quiz.title == "Run quiz"

    exported = export_file(imported.path, tmp_path / "out")
    assert exported.path == tmp_path / "out" / "live.pubquizrun.json"
    assert load_run(exported.path).team_total("t1") == 1.0


def test_import_rejects_missing_source(tmp_path):
    with pytest.raises(PubquizzerError):
        import_file(tmp_path / "ghost.pubquiz.json", tmp_path)


def test_delete_file(tmp_path):
    quiz = build_quiz(choice_question(), title="Gone", quiz_id="qg")
    path = save_quiz(quiz, tmp_path / "gone.pubquiz.json")
    delete_file(path)
    assert not path.exists()
    delete_file(path)  # missing_ok, no error


def test_create_quiz_in_library(tmp_path):
    library = tmp_path / "library"
    first = create_quiz(library, "Abendquiz")
    assert first.parent == library
    template = load_quiz(first)
    assert template.title == "Abendquiz"
    assert template.question_count() == 0
    second = create_quiz(library, "Abendquiz")
    assert second.name != first.name
    assert load_quiz(second).title == "Abendquiz"


def test_create_quiz_slug_filename(tmp_path):
    path = create_quiz(tmp_path, "Rock & Pop!")
    assert path.name == "rock-pop.pubquiz.json"


# --------------------------------------------------------------------------
# starting runs (step 4, Q5)
# --------------------------------------------------------------------------
def test_start_run_snapshots_template_with_teams(tmp_path):
    template_path = create_quiz(tmp_path / "library", "Kneipenquiz")
    run_path = start_run(tmp_path / "library", template_path, ["Foo", "Bar"])
    assert run_path.name == "kneipenquiz.pubquizrun.json"
    run = load_run(run_path)
    assert run.template_title == "Kneipenquiz"
    assert [team.name for team in run.teams] == ["Foo", "Bar"]
    assert len({team.id for team in run.teams}) == 2
    assert run.started_at and run.finished_at is None
    # the run is independent from the template
    template = load_quiz(template_path)
    template.title = "Edited later"
    save_quiz(template, template_path)
    assert load_run(run_path).template_title == "Kneipenquiz"


def test_start_run_needs_unique_named_teams(tmp_path):
    template_path = create_quiz(tmp_path / "library", "Quiz")
    with pytest.raises(PubquizzerError):
        start_run(tmp_path / "library", template_path, [])
    with pytest.raises(PubquizzerError):
        start_run(tmp_path / "library", template_path, ["Foo", " foo "])


def test_start_run_collision_gets_suffix(tmp_path):
    template_path = create_quiz(tmp_path / "library", "Quiz")
    start_run(tmp_path / "library", template_path, ["A"])
    second = start_run(tmp_path / "library", template_path, ["B"])
    assert second.name == "quiz (2).pubquizrun.json"


def test_run_add_team_mid_run(tmp_path):
    from pubquizzer.core.models import ValidationError

    template_path = create_quiz(tmp_path, "Quiz")
    run = QuizRun.from_template(load_quiz(template_path), [Team(id="t1", name="Alpha")])
    team = run.add_team(" Beta ")
    assert team.name == "Beta" and team.id
    assert [t.name for t in run.teams] == ["Alpha", "Beta"]
    with pytest.raises(ValidationError):
        run.add_team("alpha")  # case-insensitive duplicate
    with pytest.raises(ValidationError):
        run.add_team("  ")
