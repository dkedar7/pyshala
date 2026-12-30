---
title: Lesson file reference
description: Every field PyShala reads in a lesson, a module and a course file, with its type and default.
---

# YAML reference

Every field PyShala reads. Anything else is ignored, and
`pyshala validate` warns about it.

## Lesson file

| Field | Type | Default | Description |
|---|---|---|---|
| `title` | text | file name | Lesson title |
| `description` | text | | One line under the title |
| `type` | `code` or `quiz` | `code` | Kind of lesson |
| `order` | number | position in folder | Sort order when `module.yaml` has no `lessons:` list |
| `instructions` | Markdown | | What students read |
| `instructions_file` | path | | Markdown file with the instructions (instead of `instructions`) |
| `starter_code` | text | | Initial editor content (code lessons) |
| `solution` | text | | Reference solution: checked by `validate --check-solutions`, revealable per `show_solutions` |
| `hints` | list of text | | Revealed one at a time |
| `test_cases` | list | | Tests for code lessons (below) |
| `data_files` | list | | Files copied next to student code (below) |
| `timeout` | seconds | `--max-execution-time` | Time limit for this lesson's runs |
| `questions` | list | | Questions for quiz lessons ([Quiz lessons](quiz-lessons.md)) |

## Test case

| Field | Type | Default | Description |
|---|---|---|---|
| `description` | text | `Test N` | What the student sees |
| `stdin` | text | | Program input, one line per `input()` |
| `expected_output` | text | | Expected printed output. Without `check`, a missing value means "prints nothing" |
| `match` | `exact`, `contains`, `regex` | `exact` | How output is compared |
| `ignore_case` | bool | `false` | Case-insensitive comparison. Write `true`/`false` unquoted |
| `ignore_whitespace` | bool | `false` | Ignore spacing, indentation and blank lines |
| `check` | Python | | Runs after the student's code; passes if it doesn't raise |
| `hidden` | bool | `false` | Hide input, expected output and check from students |

## Data file

| Field | Description |
|---|---|
| `name` | File name student code opens (may include a sub-folder, e.g. `data/a.csv`) |
| `path` | Where the file is, relative to the lesson YAML |

A plain file name, `data_files: [sales.csv]`, means the same `name` and `path`.

## Quiz question

| Field | Description |
|---|---|
| `id` | Unique within the lesson (default `q1`, `q2`... by position) |
| `type` | `mcq` or `text` (default: `mcq` with options, `text` without) |
| `text` | Question (Markdown) |
| `options` | `mcq`: list of `{id, text}`, or plain text (ids `a`, `b`, ...) |
| `multi_select` | `mcq`: allow several answers (default: true when several are correct) |
| `correct` | Option id(s) or exact option text, or accepted text answers |

## module.yaml

| Field | Description |
|---|---|
| `name` | Module title (default: folder name) |
| `description` | Shown on the home page |
| `order` | Position on the home page |
| `lessons` | Lesson files in order; unlisted files are hidden |

## config.yaml

See [Configuration](../getting-started/configuration.md#configyaml).
