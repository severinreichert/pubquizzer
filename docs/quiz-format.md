# Quiz file format

Version: **schema_version 1** · kind: `pubquizzer.quiz_template`

A quiz is a single UTF-8 JSON file, conventionally named `my-quiz.pubquiz.json`.
It is meant to be readable, diffable and editable by hand - and to be shared as one file.

```json
{
  "kind": "pubquizzer.quiz_template",
  "schema_version": 1,
  "id": "beispiel-abendfuellend",
  "title": "Abendfüllend: Bier, Musik & Weltwissen",
  "author": "Pubquizzer",
  "description": "Beispielquiz mit zwei Runden.",
  "theme": {
    "background": "#FDF6EC",
    "foreground": "#3B3B3B",
    "accent": "#A8D5BA"
  },
  "rounds": [
    {
      "id": "r-1",
      "title": "Runde 1: Stammisches Basiswissen",
      "duration_seconds": 300,
      "theme": { "accent": "#F6C6C0" },
      "questions": [
        {
          "id": "q-1-1",
          "type": "single_choice",
          "prompt": "Welches Bier ist das typische Kölner Bier?",
          "points": 1,
          "weight": 1,
          "data": {
            "options": [
              { "id": "a", "text": "Kölsch" },
              { "id": "b", "text": "Altbier" },
              { "id": "c", "text": "Bockbier" }
            ],
            "correct": ["a"],
            "multiple_correct": false,
            "scoring": "all_or_nothing"
          }
        }
      ]
    }
  ]
}
```

## Top level

| Key | Type | Meaning |
|---|---|---|
| `kind` | string | always `pubquizzer.quiz_template` |
| `schema_version` | int | format version; other versions are rejected with a clear error |
| `id`, `title` | string | required, unique within the library |
| `author`, `description` | string | optional |
| `theme` | object | pastel colours used as the default for all rounds |
| `rounds` | array | question rounds, played in the given order |

## Round

| Key | Type | Meaning |
|---|---|---|
| `id`, `title` | string | `id` required and unique |
| `duration_seconds` | int or null | optional per-round timer (time-up signal) |
| `theme` | object | overrides of the quiz theme; empty values are inherited |
| `questions` | array | played in the written order (no shuffling) |

## Question

| Key | Type | Meaning |
|---|---|---|
| `id` | string | required, unique within the quiz |
| `type` | string | `single_choice`, `free_text`, `estimation` |
| `prompt` | string | the question as shown to the teams |
| `points` | number | base value, must be > 0 |
| `weight` | number | multiplier for this instance; max points = `points * weight` |
| `media` | object | optional `{ "kind": "image|audio|video", "path": "assets/x.png" }` |
| `notes` | string | private hint for the host, never shown in the presenter |
| `data` | object | type specific data, see below |

Media paths are **relative to the quiz file**, must not contain `..` and should use a
known extension. Copy the `assets/` folder when sharing a quiz; a single-file export for
distribution is planned on top of this format (decision Q1).

All point values are rounded half-up to two decimals (decision Q2).

### `single_choice`

```json
{
  "options": [
    { "id": "a", "text": "Köln" },
    { "id": "b", "text": "Wien" },
    { "id": "c", "text": "Basel", "media": { "kind": "image", "path": "assets/basel.png" } }
  ],
  "correct": ["a", "c"],
  "multiple_correct": true,
  "scoring": "partial"
}
```

* at least two options, unique `id`s, `correct` must reference existing options
* `multiple_correct: true` allows several correct options
* `scoring`: `all_or_nothing` (default) or `partial` (only meaningful with several
  correct options: `(hits - wrong) / correct`)

### `free_text`

```json
{
  "accepted_answers": ["München", "Muenchen"],
  "scoring": "partial",
  "fuzzy_threshold": 0.8
}
```

| Key | Default | Meaning |
|---|---|---|
| `accepted_answers` | `[]` | matching answers; empty means "host decides" |
| `case_sensitive` | `false` | compare case sensitively |
| `ignore_punctuation` | `true` | strip punctuation before comparing |
| `fold_accents` | `true` | `Müller` → `Mueller`, `Café` → `Cafe` |
| `fuzzy_threshold` | `null` | similarity in `(0, 1]`; the best match is returned as partial credit |

The automatic result is only a **suggestion** - the host can always change it.

### `estimation`

```json
{
  "target": 8849,
  "unit": "m",
  "tolerance_kind": "absolute",
  "tolerance": 250,
  "scoring": "closest_wins"
}
```

| Key | Values | Meaning |
|---|---|---|
| `target` | number | the correct value (required) |
| `unit` | string | displayed next to the input field |
| `tolerance_kind` | `relative` \| `absolute` | percent of the target, or a fixed amount |
| `tolerance` | number > 0 | size of the tolerance |
| `scoring` | `tolerance_band` (default) \| `linear_decay` \| `closest_wins` | see below |
| `decay_distance` | number > 0 | required for `linear_decay` |

* `tolerance_band`: inside the tolerance → full points, otherwise 0
* `linear_decay`: points fall linearly from 1 to 0 over `decay_distance`
* `closest_wins`: only the closest team (or a tie) gets full points

## Running quiz files

`*.pubquizrun.json` uses `kind: pubquizzer.quiz_run` and contains two parts:

```json
{
  "kind": "pubquizzer.quiz_run",
  "schema_version": 1,
  "run": {
    "template_id": "beispiel-abendfuellend",
    "template_title": "Abendfüllend",
    "teams": [{ "id": "t1", "name": "Die Kölner", "color": "#A8D5BA" }],
    "records": [{ "question_id": "q-1-1", "scores": { "t1": 1 }, "notes": "" }],
    "current_question_id": "q-1-2",
    "started_at": "2026-12-21T19:03:00+00:00",
    "updated_at": "2026-12-21T19:40:12+00:00",
    "finished_at": null
  },
  "quiz": { "...": "complete copy of the template" }
}
```

The run keeps its **own copy** of the quiz, so editing the library entry later never
breaks a running or finished quiz - and the run itself stays editable.

## Adding a new question type

1. Add a payload dataclass with `to_dict()` / `from_dict()` in `core/question_types.py`.
2. Register it: `registry.register(QuestionType("anagram", "Anagram", AnagramPayload))`.
3. Register an automatic scorer (optional) in `core/scoring.py`.

No change to `models.py` or `quiz_io.py` is required; unknown types in a file raise a
clear `UnknownQuestionType` error listing the known types.

## Versioning

Files carry `schema_version`. A file with a different version is rejected with an
explicit error instead of being interpreted incorrectly. Future changes therefore bump
the version and add a migration in `core/quiz_io.py`.
