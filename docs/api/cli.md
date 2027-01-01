---
title: Command-line reference
description: Every option of pyshala, pyshala new, pyshala import, pyshala validate and pyshala results.
---

# Command-line reference

## pyshala

Serve a course.

```bash
pyshala [LESSONS_PATH] [options]
```

`LESSONS_PATH` defaults to `./lessons`; if that doesn't exist, the bundled
sample course is served.

| Option | Default | Description |
|---|---|---|
| `--port`, `-p` | `3000` | Web interface port. If 3000 is busy and you didn't pass `--port`, the next free port is used and printed |
| `--backend-port` | `8000` | Backend API port. Moves to a free port the same way, unless you pass it or `--api-url` |
| `--host` | `0.0.0.0` | Address the backend binds to |
| `--api-url` | `http://localhost:BACKEND_PORT` | Address browsers use to reach the backend. Set it when students connect from other machines, e.g. `http://192.168.1.20:8000` |
| `--max-execution-time` | `10.0` | Seconds per run (a lesson's `timeout:` overrides it) |
| `--python-path` | PyShala's interpreter | Python used to run student code |
| `--app-name` | `config.yaml` title | Course name in the navbar and browser tab |
| `--app-description` | `config.yaml` description | Text on the home page |
| `--loglevel` | `info` | `debug`, `info`, `warning`, `error` |
| `--env` | `dev` | `dev` or `prod` |
| `--version`, `-v` | | Print the version and exit |

Problems in lesson files are printed before the server starts.

```bash
pyshala my-course --port 8080 --max-execution-time 5
```

## pyshala new

Create a starter course.

```bash
pyshala new PATH
```

`PATH` must not exist or must be empty. The course has a printed-output
lesson, a function lesson with `check` tests, hints and solutions, and a
quiz.

## pyshala import

Make lessons from Jupyter notebooks. New in 0.5.0.

```bash
pyshala import NOTEBOOK... [--output PATH]
```

| Option | Description |
|---|---|
| `--output`, `-o` | Course to create, or an existing course to add modules to. Defaults to a new folder named after the first notebook |

Each notebook becomes a module. Its code is never run, and files already in the
course are kept. See [From a Jupyter notebook](../lessons/notebooks.md).

## pyshala validate

Check a course for mistakes.

```bash
pyshala validate [LESSONS_PATH] [--check-solutions] [--strict]
```

| Option | Description |
|---|---|
| `--check-solutions` | Run each lesson's `solution:` against its tests |
| `--strict` | Treat warnings as errors |

Exit status is `0` when the course is fine and `1` otherwise. See
[Validating a course](../lessons/validating.md).

## pyshala results

Check the completion records students downloaded. New in 0.5.0.

```bash
pyshala results LESSONS_PATH RECORD... [--csv FILE]
```

`RECORD` is a record file or a folder of them. Each student's work is graded
again against the course.

| Option | Description |
|---|---|
| `--csv` | Also write a spreadsheet with one row per student and one column per lesson |

Exit status is `1` if a file couldn't be read. See
[Checking results](../results.md).
