---
title: Turn a Jupyter notebook into an interactive course
description: Import Jupyter and nbgrader notebooks as auto-graded Python lessons. Answers are removed from the starter code and asserts become tests.
---

# From a Jupyter notebook

If your exercises are already in notebooks, import them:

```bash
pyshala import lab1.ipynb lab2.ipynb --output my-course
pyshala validate my-course --check-solutions
pyshala my-course
```

!!! note "New in 0.5.0"
    Before that version is on PyPI, install from GitHub:
    `pip install git+https://github.com/dkedar7/pyshala`

Each notebook becomes a module. With `--output` pointing at an existing course,
the modules are added to it and nothing already there changes.

The importer reads the notebook as text and never runs it. The second command
does run the answers, to prove that each one passes its tests.

## Try it

![A Jupyter notebook is imported as a course, and a student solves one of its exercises in the browser](../assets/demo/demo.gif)

Download [weather.ipynb](../assets/demo/weather.ipynb), the notebook in this
recording, and import it:

```bash
pyshala import weather.ipynb --output my-course
pyshala my-course
```

## What becomes a lesson

A code cell followed by a cell of `assert` tests:

| In the notebook | In the lesson |
|---|---|
| Text and example code above the exercise | Instructions |
| The last heading above it | Title |
| The answer cell | `solution`, and `starter_code` with the answer removed |
| Each `assert` in the test cell | A test, with the lines above it as setup |
| Imports, data and functions from earlier cells that the exercise uses | Given at the top of the starter code |
| Files next to the notebook that the code opens | Copied, and listed in `data_files` |

For example, these two cells:

```python
def add(a, b):
    """Return the sum."""
    return a + b
```

```python
assert add(2, 3) == 5
assert add(-1, 1) == 0
```

give students this starter code, and two tests:

```python
def add(a, b):
    """Return the sum."""
    # Write your code here
    pass
```

A test cell with more than 8 asserts stays one test, so grading stays fast.

## nbgrader notebooks

Import the instructor version. Cells marked as solutions and tests are used as
marked, only the part between `### BEGIN SOLUTION` and `### END SOLUTION` is
removed, and tests between `### BEGIN HIDDEN TESTS` and
`### END HIDDEN TESTS` become [hidden tests](code-lessons.md#hidden-tests).
Points and manually graded cells are not imported.

## What to check afterwards

The command prints a note for anything it couldn't carry over:

- **An exercise that uses an earlier answer.** Every lesson runs on its own, so
  that earlier answer is given in the starter code, where students can see it.
- **Images stored with the notebook.** Use a web address instead.
- **`%` magics and `!` commands.** They are removed.
- **Packages** such as NumPy must be installed where student code runs. See
  `--python-path` in the [command-line reference](../api/cli.md).
- **Exercises without asserts** are left out. Add a test cell and import
  again, or [write the lesson](code-lessons.md) yourself.
