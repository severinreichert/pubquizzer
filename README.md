# Pubquizzer

Desktop application to **create, present and score pub quizzes** - open source, runs on
Windows and Linux.

> Status: **Step 7 of 7 implemented** (domain core, library view, creator view, scorer view, presenter window, design pass, packaged binaries).

## What it does

| Feature | Status |
|---|---|
| Library of quizzes in a user-chosen folder, shareable as human readable JSON files | done |
| Picker: browse quizzes and running quizzes, import/export/delete | done |
| Creator: edit quizzes, rounds, questions and themes with strict validation | done |
| Scorer: teams, host-entered scores with suggestions, autosave, live leaderboard | done |
| Presenter: separate dual-monitor window (question, options, timer, answer reveal) | done |
| Question types: single choice, multiple choice, free text, estimation | done |
| Rounds with theme, fixed question order, optional per-round timer | done |
| English and German interface | done |
| Pastel design: preset palettes, presentation styles (classic/grid/compact), font sizes | done |

## Tech stack

* **Python 3.11+**, **PySide6 (Qt for Python, LGPL)** for the UI - one language for logic and
  interface, real separate windows and multi-monitor support for the Presenter view.
* **pytest** for unit tests, **ruff** for linting, **GitHub Actions** for CI.
* **PyInstaller** for packaged binaries (Windows 11, Linux).
* Licence: **MIT**. Everything used is free/open source.

## Quick start (development)

```bash
git clone https://github.com/severinreichert/pubquizzer && cd pubquizzer
python -m venv .venv && source .venv/bin/activate      # Windows: .venv\Scripts\activate
python -m pip install -e ".[ui,dev]"
python -m pubquizzer                                  # start the desktop app
pytest                                                # 200+ unit tests
ruff check .
```

The library folder is chosen in the app (settings are stored in the platform
config directory, e.g. `~/.config/pubquizzer/settings.json`). For headless
environments the Qt tests run with `QT_QPA_PLATFORM=offscreen`.

Inspect a quiz file without any UI:

```bash
python -m pubquizzer info examples/beispiel-quiz.pubquiz.json
python -m pubquizzer types
```

## Project layout

```
src/pubquizzer/
  __main__.py        CLI + desktop app entry point (default: GUI)
  i18n.py            lightweight EN/DE translation layer
  core/              pure logic, no Qt imports - fully unit tested
    errors.py          custom exceptions
    media.py           image/audio/video references next to the quiz file
    question_types.py  pluggable question types + answer payloads
    text.py            answer normalisation and similarity
    models.py          QuizTemplate, Round, Question, Team, QuizRun
    scoring.py         scoring rules, automatic suggestions, leaderboard
    rounding.py        half-up score rounding to two decimals
    quiz_io.py         JSON import/export (templates and runs)
    library.py         library folder: scan, import/export, delete, settings
    themes.py          pastel theme presets + presentation style options
  ui/                thin Qt views, no quiz logic
    app.py             main window + view stack (QStackedWidget)
    library_page.py    picker: sections for quizzes and running quizzes
    detail_dialog.py   read-only quiz/run details
    creator_page.py    quiz editor (tree + detail panel, strict validation)
    question_editors.py per-type editors for the four question types
    scorer_page.py     score a running quiz (rounds x teams, leaderboard)
    team_dialog.py     team names when starting a run
    settings_dialog.py library folder + language
    presenter_window.py presentation window (styles, timer, reveal)
    styles.py          soft pastel stylesheet for the app shell
tests/                one test module per core module (+ helpers.py)
scripts/              make_example.py regenerates the example quiz
docs/quiz-format.md   documentation of the quiz file format
examples/             sample quiz + assets folder
```

Rule of thumb: `core/` never imports Qt, `ui/` (later) never contains scoring logic.

## Quiz files

A quiz is a plain, hand-editable JSON file (`*.pubquiz.json`), media lives in an `assets/`
folder next to it. See [docs/quiz-format.md](docs/quiz-format.md) and the example in
[`examples/`](examples/beispiel-quiz.pubquiz.json).

A **running quiz** (`*.pubquizrun.json`) stores its own snapshot of the template plus teams
and scores, so it can be corrected, resumed and re-scored later without touching the library
entry.

## Packaging

Packaged binaries are built with PyInstaller in two layouts (onedir and
onefile) for Windows and Linux; Linux additionally ships an AppImage. Every
release artifact is smoke-tested (`--version`, headless) in CI before it is
attached to the GitHub Release.

```bash
python -m pip install -e ".[ui,packaging]"
# onedir (recommended for local use)
pyinstaller packaging/pubquizzer.spec --distpath dist/onedir --workpath build
# onefile
PUBQUIZZER_ONEFILE=1 pyinstaller packaging/pubquizzer.spec \
    --distpath dist/onefile --workpath build-onefile      # Windows: $env:PUBQUIZZER_ONEFILE="1"
```

The binaries are windowed (no console); the `info`/`types` CLI stays
available via `python -m pubquizzer` from a source checkout. Release builds
run automatically on `v*` tags (`.github/workflows/release.yml`); the shared
build workflow can also be triggered manually or runs when packaging files
change. Windows installers and further backlog items are collected in
[`docs/v2-backlog.md`](docs/v2-backlog.md).

## Roadmap

- [x] **Step 1** - repository boilerplate, domain model, JSON schema, unit tests
- [x] **Step 2** - library view (open/save/delete/import/export, user chosen folder)
- [x] **Step 3** - creator view (quizzes, rounds, questions)
- [x] **Step 4** - scorer view (teams, host-entered scores with automatic suggestions,
      autosave, results)
- [x] **Step 5** - presenter window (question display, answer reveal, dual monitor,
      per-round timer with time-up signal)
- [x] **Step 6** - design pass: pastel theme presets, presentation styles, app styling
- [x] **Step 7** - packaging (Windows/Linux binaries, onedir + onefile + AppImage) and
      v2 backlog (`docs/v2-backlog.md`)

## Licence

MIT - see [LICENSE](LICENSE).
