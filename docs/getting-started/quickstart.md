---
title: "Quick start: make a Python course"
description: Create an interactive Python course, edit a lesson, check it and share it with students on your network.
---

# Quick start

## 1. Try the sample course

```bash
pip install pyshala
pyshala
```

With no `./lessons` folder in the current directory, `pyshala` serves a
bundled sample course. Open <http://localhost:3000>.

## 2. Create your own course

```bash
pyshala new my-course
pyshala my-course
```

`pyshala new` writes a small, working course:

```text
my-course/
├── config.yaml                 # course title, subtitle, icon (optional)
└── 01_first_steps/             # a module: one folder per module
    ├── module.yaml             # module name and lesson order
    ├── 01_hello.yaml           # a lesson that checks printed output
    ├── 02_functions.yaml       # a lesson that tests a function with assert
    └── 03_quiz.yaml            # a quiz
```

## 3. Edit a lesson

Keep `pyshala my-course` running, open `my-course/01_first_steps/01_hello.yaml`
in your editor, change the instructions, save, and refresh the browser.
Lessons and `config.yaml` reload automatically.

A code lesson is a title, Markdown instructions, starter code, and tests:

```yaml
title: "Hello, World"
instructions: |
  # Hello, World
  Print exactly `Hello, World!`

starter_code: |
  # Write your code below

solution: |
  print("Hello, World!")

test_cases:
  - description: "Prints the greeting"
    expected_output: "Hello, World!"
```

See [Code lessons](../lessons/code-lessons.md) for everything a test can
check, and [Quiz lessons](../lessons/quiz-lessons.md) for quizzes.

## 4. Check the course

```bash
pyshala validate my-course --check-solutions
```

This reports problems with the file and field to fix (a misspelled field
name, a missing data file, a quiz answer that isn't one of the options), then
runs each lesson's `solution:` against its tests, so you know every lesson can
be completed. Add `--strict` in CI to fail on warnings too.

```text
  01_first_steps/02_functions.yaml
    error [test_cases[1]]: Solution fails test 'Works with negative numbers': Check failed: add(-4, 1) returned -5, expected -3
FAILED: 1 error(s), 0 warning(s)
```

## 5. Share it

**With a class on the same network:** tell PyShala the address students will
use for this machine:

```bash
pyshala my-course --api-url http://192.168.1.20:8000
```

Students open `http://192.168.1.20:3000`. Ports 3000 and 8000 must be open in
the firewall. (Find the address with `ipconfig` on Windows, or
`ipconfig getifaddr en0` / `hostname -I` on macOS / Linux.)

**On a server or in the cloud:** use [Docker](../deployment/docker.md). It
puts everything on one port, ready for HTTPS.

Either way, read [Security](../deployment/security.md) first: students' code
runs on that machine.

## Next

- [From a Jupyter notebook](../lessons/notebooks.md): reuse exercises you already have
- [Example gallery](../gallery/index.md): complete courses to copy from
- [Configuration](configuration.md): title, branding, limits
