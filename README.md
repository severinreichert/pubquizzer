# Pubquizzer

Desktop application to **create, present and score pub quizzes** - open source, runs on
Windows and Linux.

> Status: **Step 1 of 7 implemented** (project skeleton + domain core). No UI yet.

## What it will do

| Feature | Spec | Status |
|---|---|---|
| Library of quizzes, shareable as a single human readable file | 2.1, 2.2 | core done |
| Views: Picker, Creator, Scorer, Presenter (separate window) | 3.1-3.4 | planned |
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
git clone https://github.com/<you>/pubquizzer && cd pubquizzer
python -m venv .venv && source .venv/bin/activate      # Windows: .venv\Scripts\activate
python -m pip install -e ".[dev]"
pytest                                                # 100+ unit tests
ruff check .
```

Inspect a quiz file without any UI:

```bash
python -m pubquizzer info examples/beispiel-quiz.pubquiz.json
python -m pubquizzer types
```

## Project layout

```
src/pubquizzer/
  __main__.py        CLI (interim; the Qt app comes in step 3)
  core/              pure logic, no Qt imports - fully unit tested
    errors.py          custom exceptions
    media.py           image/audio/video references next to the quiz file
    question_types.py  pluggable question types + answer payloads
    text.py            answer normalisation and similarity
    models.py          QuizTemplate, Round, Question, Team, QuizRun
    scoring.py         scoring rules, automatic suggestions, leaderboard
    quiz_io.py         JSON import/export (templates and runs)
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
- [ ] **Step 2** - library view (open/save/delete/import/export, user chosen folder)
- [ ] **Step 3** - creator view (quizzes, rounds, questions)
- [ ] **Step 4** - scorer view (teams, host-entered scores with automatic suggestions,
      autosave, results)
- [ ] **Step 5** - presenter window (question display, answer reveal, dual monitor,
      per-round timer with time-up signal)
- [ ] **Step 6** - design pass: pastel themes, presentation styles, icons
- [ ] **Step 7** - packaging (Windows/Linux binaries) and v2 backlog (more question types,
      media UI, i18n polish)

## Recorded decisions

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

## Licence

MIT - see [LICENSE](LICENSE).
