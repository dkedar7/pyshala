---
title: Configuration
description: Set your course's title, icon and solution policy, and the options and environment variables PyShala reads.
---

# Configuration

Everything is optional. A course with no `config.yaml` works with sensible
defaults.

## config.yaml

Put `config.yaml` at the top of your course folder:

```yaml title="my-course/config.yaml"
title: "Intro to Python"                 # navbar and browser tab
subtitle: "Learn by doing"               # home page heading
description: "Twelve short lessons with instant feedback."
icon: "graduation-cap"                   # any Lucide icon: https://lucide.dev/icons
about_url: "https://example.edu/python"  # navbar link
about_text: "Course page"
show_solutions: after_attempt            # after_attempt | always | never
```

| Field | Default | What it does |
|---|---|---|
| `title` | `PyShala` | Name in the navbar and browser tab |
| `subtitle` | `Learn Python, One Lesson at a Time` | Home page heading |
| `description` | `Interactive lessons with hands-on coding exercises and instant feedback` | Text under the heading |
| `icon` | `graduation-cap` | [Lucide](https://lucide.dev/icons) icon next to the title |
| `about_url` | the PyShala repository | Link in the navbar |
| `about_text` | `About` | Text of that link |
| `show_solutions` | `after_attempt` | When students may reveal a lesson's `solution:`: after their first failed submission, `always`, or `never` |

Edits to `config.yaml` apply on the next page refresh.

## Command-line options

```bash
pyshala [LESSONS_PATH] [options]
```

| Option | Default | Description |
|---|---|---|
| `LESSONS_PATH` | `./lessons`, else the bundled sample course | Course folder to serve |
| `--port`, `-p` | `3000` | Port for the web interface |
| `--backend-port` | `8000` | Port for the backend API |
| `--host` | `0.0.0.0` | Address the backend binds to |
| `--max-execution-time` | `10.0` | Time limit per run, in seconds |
| `--python-path` | PyShala's interpreter | Python that runs student code |
| `--app-name` | from `config.yaml` | Overrides `title` |
| `--app-description` | from `config.yaml` | Overrides `description` |
| `--loglevel` | `info` | `debug`, `info`, `warning` or `error` |
| `--env` | `dev` | `prod` hides author-only messages and runs Reflex in production mode |
| `--version`, `-v` | | Print the version |

See the [CLI reference](../api/cli.md) for `pyshala new` and
`pyshala validate`.

## Environment variables

Limits and paths for the code runner can also be set with environment
variables (useful in Docker):

| Variable | Default | Description |
|---|---|---|
| `LESSONS_PATH` | `./lessons` | Course folder (the CLI argument sets this) |
| `MAX_EXECUTION_TIME` | `10` | Time limit per run, seconds |
| `MAX_MEMORY_MB` | `1024` | Memory limit per run; `0` disables it |
| `MAX_OUTPUT_BYTES` | `1000000` | Output captured per stream; more stops the program |
| `MAX_CONCURRENT_RUNS` | number of CPUs | Runs at the same time; others wait their turn |
| `PYTHON_PATH` | PyShala's interpreter | Python that runs student code |
| `PYSHALA_CONFIG` | `<course>/config.yaml` | Use a config file from somewhere else |
| `PYSHALA_HOME` | `~/.pyshala` | Where PyShala keeps its web app build cache and session key |
| `REFLEX_SECRET_KEY` | kept in `PYSHALA_HOME/secret_key` | Signs browser sessions. PyShala creates one on first start and reuses it, so open pages survive a restart. Set it yourself (64+ random characters) to share one key across several servers |
| `PYSHALA_SHOW_ISSUES` | `1` | Set to `0` to hide the lesson-problems banner in dev mode |

A single lesson can raise its own time limit with `timeout:`; see
[Code lessons](../lessons/code-lessons.md#time-limits).

## Where student progress is stored

In each student's browser (`localStorage`): completed lessons, the code they
were writing in each lesson, and their light/dark choice. Nothing is stored on
the server and there are no accounts. Students can clear it with **Reset
progress** on the home page. Progress doesn't follow a student to another
browser or device.
