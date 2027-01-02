# PyShala

**Run your own interactive Python course.** Write lessons as YAML files; students
code in the browser and get instant, specific feedback from your tests.

[![Tests](https://github.com/dkedar7/pyshala/actions/workflows/tests.yml/badge.svg)](https://github.com/dkedar7/pyshala/actions/workflows/tests.yml)
[![PyPI](https://img.shields.io/pypi/v/pyshala)](https://pypi.org/project/pyshala/)
[![Python](https://img.shields.io/pypi/pyversions/pyshala)](https://pypi.org/project/pyshala/)

![A Jupyter notebook is imported as a course, and a student solves one of its exercises in the browser](https://dkedar7.github.io/pyshala/assets/demo/demo.gif)

*From a notebook to a graded exercise. [Try it with this notebook](https://dkedar7.github.io/pyshala/lessons/notebooks/#try-it).*

**[Documentation](https://dkedar7.github.io/pyshala/)** ·
**[Example gallery](https://dkedar7.github.io/pyshala/gallery/)** ·
**[YAML reference](https://dkedar7.github.io/pyshala/lessons/reference/)**

## Quick start

```bash
pip install pyshala
pyshala new my-course      # a starter course to edit
pyshala my-course          # open http://localhost:3000
```

Or start from a complete example:

```bash
pyshala new my-course --example algorithms
```

Already teach from Jupyter? Turn a notebook into a course
(new in 0.5.0):

```bash
pyshala import lab.ipynb --output my-course
```

Each code cell followed by `assert` tests becomes a lesson; nbgrader notebooks
work as they are. [How it works](https://dkedar7.github.io/pyshala/lessons/notebooks/)

Requires Python 3.10+. The first start downloads the web front end's packages
(a minute or two, online); later starts take seconds.

## A lesson

```yaml
title: "Your first function"
instructions: |
  Write `add(a, b)` that returns the sum of two numbers.
starter_code: |
  def add(a, b):
      pass
solution: |
  def add(a, b):
      return a + b
hints:
  - "Use the + operator."
test_cases:
  - description: "Adds two numbers"
    check: "assert add(2, 3) == 5, f'add(2, 3) returned {add(2, 3)!r}'"
  - description: "Works with negatives"
    check: "assert add(-4, 1) == -3"
    hidden: true
```

## What you get

**For students**
- Editor with **Run** (try code, with input) and **Submit** (run the tests)
- Failures that say *where* the output differs, not just "wrong"
- Hints one at a time, and solutions after an attempt (you choose)
- Progress and code saved automatically; works on phones; dark mode

**For authors**
- Tests on printed output (`exact`, `contains`, `regex`, ignoring case or
  whitespace) or **`check:` assertions** that call the student's functions
- Hidden tests, data files, per-lesson time limits, quizzes
- `pyshala results` checks the completion records students hand in, without
  accounts (new in 0.5.0;
  [how it works](https://dkedar7.github.io/pyshala/results/))
- `pyshala validate --check-solutions` finds mistakes and proves every lesson
  is solvable; lessons reload as you save

**For hosting**
- One command locally; one container for servers (single port, non-root)
- Runs in a classroom without internet: nothing loads from a CDN (new in
  0.5.0; [how](https://dkedar7.github.io/pyshala/getting-started/installation/#without-the-internet))
- Student code runs in a separate process with time, memory and output
  limits (and a process cap on Windows, or via the container on Linux), and hidden tests never reach the browser. See
  [Security](https://dkedar7.github.io/pyshala/deployment/security/) for
  what that does and doesn't protect.

## Share with a class

```bash
pyshala my-course --api-url http://<your-ip>:8000     # same network
docker run -p 8080:8080 --pids-limit 512 -v "$PWD/my-course:/lessons:ro" \
  -e PUBLIC_URL=https://python.example.edu ghcr.io/dkedar7/pyshala   # a server
```

See [Docker](https://dkedar7.github.io/pyshala/deployment/docker/) and
[Cloud hosting](https://dkedar7.github.io/pyshala/deployment/cloud/).

## Development

```bash
git clone https://github.com/dkedar7/pyshala.git && cd pyshala
uv sync --extra dev
uv run pytest
uv run pyshala validate examples/algorithms --check-solutions
```

Built with [Reflex](https://reflex.dev) and the Monaco editor. MIT licensed.
