---
title: Check a course before students see it
description: Find mistakes in your lesson files and prove that every lesson can be solved, on your machine or in CI.
---

# Validating a course

```bash
pyshala validate my-course
```

`validate` reads every file the way PyShala does and reports what would go
wrong for a student, with the file, the field and how to fix it:

```text
  01_basics/02_variables.yaml
    warning [titel]: Unknown field 'titel' is ignored. Did you mean 'title'?
    error [test_cases[1].match]: match must be one of exact, contains, regex, not 'fuzzy'.
  01_basics/03_input.yaml
    error [line 14, column 5]: Invalid YAML: mapping values are not allowed here. A value contains ': '; quote it, or use a block (|) for multi-line text.
  02_data/01_csv.yaml
    error [data_files[0].path]: Data file 'sales.csv' not found.
FAILED: 3 error(s), 1 warning(s)
```

Among other things, it checks for:

- YAML syntax errors, with line and column
- misspelled or unknown fields, with a suggestion
- missing data files and `instructions_file`s, and lesson files listed in
  `module.yaml` that don't exist (or exist but aren't listed)
- invalid `match` modes and regular expressions, and syntax errors in `check`
  code
- quiz questions whose `correct` answer isn't an option, duplicate ids, and
  several correct answers with `multi_select: false`
- unquoted numbers in `expected_output`

## Prove every lesson is solvable

```bash
pyshala validate my-course --check-solutions
```

Runs each lesson's `solution:` against all its tests and reports any that
fail. Lessons without a solution get a warning.

## In CI

Fail the build on any problem, warnings included:

```yaml title=".github/workflows/course.yml"
name: Check course
on: [push, pull_request]
jobs:
  validate:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-python@v5
        with:
          python-version: "3.12"
      - run: pip install pyshala
      - run: pyshala validate my-course --check-solutions --strict
```

`validate` exits with status 1 when there are errors (or warnings, with
`--strict`).

## At startup

`pyshala my-course` prints the same problems before it starts, and in dev
mode the home page lists them until they're fixed.
