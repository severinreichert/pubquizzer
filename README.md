# Pubquizzer

Desktop application to **create, present and score pub quizzes** - open source, runs on
Windows and Linux.

> Status: **Step 4 of 7 implemented** (domain core, library view, creator view, scorer view).

## What it will do

| Feature | Spec | Status |
|---|---|---|
| Library of quizzes, shareable as a single human readable file | 2.1, 2.2 | core done |
| Views: Picker, Creator, Scorer, Presenter (separate window) | 3.1-3.4 | picker + creator done |
| Rounds with theme, fixed question order, per-round timer | 4, 10, 11 | core done |
| Question types: single choice, multiple choice, free text, estimation | 5.1 | core done |
| Extensible question types, per-instance weight and scoring mode | 5.2, 5.3 | core done |
| Pastel design + presentation style options | 6.1, 6.2 | planned |
| Modular code, logic separated from UI, unit tests per module | 7.1-7.3 | done (core) |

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
pytest                                                # 170+ unit tests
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
  i18n.py            lightweight EN/DE translation layer (D12)
  core/              pure logic, no Qt imports - fully unit tested
    errors.py          custom exceptions
    media.py           image/audio/video references next to the quiz file
    question_types.py  pluggable question types + answer payloads
    text.py            answer normalisation and similarity
    models.py          QuizTemplate, Round, Question, Team, QuizRun
    scoring.py         scoring rules, automatic suggestions, leaderboard
    quiz_io.py         JSON import/export (templates and runs)
    library.py         library folder: scan, import/export, delete, settings
  ui/                thin Qt views, no quiz logic
    app.py             main window + view stack (QStackedWidget)
    library_page.py    Pubquiz-Picker (3.1): sections for quizzes and runs
    detail_dialog.py   read-only quiz/run details
    settings_dialog.py library folder + language (D2, D12)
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

## Roadmap

- [x] **Step 1** - repository boilerplate, domain model, JSON schema, unit tests
- [x] **Step 2** - library view (open/save/delete/import/export, user chosen folder)
- [x] **Step 3** - creator view (quizzes, rounds, questions)
- [x] **Step 4** - scorer view (teams, host-entered scores with automatic suggestions,
      autosave, results)
- [ ] **Step 5** - presenter window (question display, answer reveal, dual monitor,
      per-round timer with time-up signal)
- [ ] **Step 6** - design pass: pastel themes, presentation styles, icons
- [ ] **Step 7** - packaging (Windows/Linux binaries) and v2 backlog (more question types,
      media UI, i18n polish)

## Recorded decisions

The project sheet (`Pubquizzer_requirements.md`) carries a matching "Agreed changes and
clarifications" section; both lists are kept in sync.

| # | Decision |
|---|---|
| D1 | Python + PySide6 + pytest |
| D2 | Library folder is chosen by the user (settings), not a fixed app-data dir |
| D3 | Image/audio/video support, stored next to the JSON file |
| D4 | Free text: automatic matching **and** host override |
| D5 | Estimation: relative or absolute tolerance, plus linear decay and closest-wins variants |
| D6 | Single choice: one or several correct options, partial credit optional |
| D7 | Additional question types are v2+, schema stays extensible |
| D8 | Host-entered scoring with automatic assistance, autosave, re-editable runs, teams only, shared ranks on ties |
| D9 | Presenter shows question + options + timer (plus answer reveal), dual-monitor capable |
| D10 | Per-round timer with time-up signal |
| D11 | Theme per round, fixed question order |
| D12 | English and German interface |
| D13 | Packaged binaries, Windows 11 target |
| D14 | MIT licence, public repository, CI enabled |
| D15 | Fresh-context review after every step, independent audit at milestones |
| Q1 | Working format stays JSON + `assets/` folder; single-file export later for distribution only |
| Q2 | Points are rounded half-up to two decimals (`core/rounding.py`) |
| Q3 | GitHub repository `severinreichert/pubquizzer`, default branch `main`, no coverage gate |
| D16 | Library logic stays Qt-free in `core/library.py`; UI is a thin shell, smoke-tested offscreen |
| D17 | i18n via small dict-based `tr()` layer (EN default, DE included), not QTranslator files |
| D18 | Creator is a view-stack page (tree + detail panel); library keeps the read-only detail view plus a separate "Edit…" action |
| D19 | Creator validates strictly: draft widgets in the UI, save blocked until fully valid, all problems listed at once |
| D20 | Explicit save (Ctrl+S, dirty title, leave-prompt) plus optional debounced autosave in settings (off by default) |
| D21 | Creator edits round titles, per-round timers and quiz/round theme colours; reordering via up/down + duplicate, position-indexed core logic so drag & drop can follow later |
| D22 | Dedicated editors for all four question types via an extensible per-type editor registry; unknown types fall back to raw JSON |
| Q4 | Scorer is a view-stack page (like the creator), not a dialog |
| Q5 | Runs start via a "Start quiz…" action on a template in the picker; a small dialog collects team names, then the `*.pubquizrun.json` is created |
| Q6 | Automatic score suggestion pre-fills the question's maximum points (weight); the host edits as needed |
| Q7 | Run autosave is always on (debounced); "End quiz" sets `finished_at` and makes the run read-only (reopenable); host may correct/delete past entries with live leaderboard recalculation |
| D23 | Scorer shows a bigger overview per round: round list on the left, a questions x teams table (every score editable in place) and a live leaderboard for the selected round |

## Licence

MIT - see [LICENSE](LICENSE).
