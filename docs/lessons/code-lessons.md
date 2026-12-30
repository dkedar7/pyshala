---
title: Grade student Python code automatically
description: Test what a student's code prints, or call their functions directly. Hidden tests, data files, time limits and hints.
---

# Code lessons

Students write Python in the editor. **Run** executes it with input they
type; **Submit** runs it against your tests. The lesson is complete when
every test passes.

```yaml
title: "Greeting"
description: "Read a name and greet the user"

instructions: |
  # Greeting
  Read a name with `input()` and print `Welcome, <name>!`

starter_code: |
  name = input()

solution: |
  name = input()
  print(f"Welcome, {name}!")

hints:
  - "An f-string puts a variable inside text: f\"Hi {name}\""

test_cases:
  - description: "Greets Alice"
    stdin: "Alice"
    expected_output: "Welcome, Alice!"
  - description: "Greets a two-word name"
    stdin: "Mary Jane"
    expected_output: "Welcome, Mary Jane!"
```

Every test runs the student's program from scratch in a fresh process.

## Testing printed output

`expected_output` is compared with what the program prints. By default the
comparison is **exact**, apart from line endings and trailing whitespace at
the very end.

`stdin` is the program's input; each line answers one `input()` call:

```yaml
  - description: "Adds two numbers"
    stdin: "5\n3"           # or use a | block, one value per line
    expected_output: "8"
```

!!! tip "Quote values that look like numbers"
    `expected_output: 42` is fine (it becomes the text `42`), but
    `expected_output: 3.10` becomes `3.1` in YAML. Quote it: `"3.10"`.
    `pyshala validate` warns about unquoted numbers.

### Looser matching

When exact output is too strict, say so per test:

| Field | Effect | Use it when |
|---|---|---|
| `match: contains` | Passes if `expected_output` appears anywhere in the output | Only one line matters; students may print extra explanation |
| `match: regex` | `expected_output` is a regular expression that must match the **whole** output (add `.*` for "anything") | Numbers may be formatted differently: `Total: 3\.14\d*` |
| `ignore_case: true` | Upper/lower case doesn't matter | Wording, not capitalization, is being taught |
| `ignore_whitespace: true` | Extra spaces, indentation and blank lines don't matter | Layout isn't the point of the exercise |

```yaml
  - description: "Mentions the total"
    expected_output: "Total: 150"
    match: contains
    ignore_case: true
```

Prefer exact matching when the format *is* the lesson (beginners learning
`print`), and loosen it once it isn't.

## Testing functions with `check`

`check` is Python that runs **after** the student's code, in the same
process, so it can call their functions and inspect their variables. The test
passes if the check finishes without an error. Use `assert`, and give it a
message: students see it when the test fails.

```yaml
starter_code: |
  def is_even(n):
      pass

test_cases:
  - description: "is_even(4) is True"
    check: |
      assert is_even(4) is True, f"is_even(4) returned {is_even(4)!r}, expected True"

  - description: "Odd and negative numbers"
    check: |
      for n, want in [(3, False), (-2, True), (0, True)]:
          got = is_even(n)
          assert got == want, f"is_even({n}) returned {got!r}, expected {want}"
```

A student who returns `None` sees: *Check failed: is_even(4) returned None,
expected True.* If the student's own code raises an error, they see that
error instead.

A test with both `check` and `expected_output` passes only if the check
succeeds **and** the printed output matches. That's useful for "call your
function and print the result" exercises.

## Hidden tests

```yaml
  - description: "Edge cases"
    hidden: true
    check: |
      assert is_even(10**12) is True
```

Students see that a hidden test passed or failed, but not its input,
expected output or code. Hidden tests are never sent to the browser.

## Data files

Give student code files to read:

```yaml
data_files:
  - name: sales.csv         # the name student code opens
    path: data/q1.csv       # where the file is, relative to this lesson
```

```python
import csv
with open("sales.csv") as f:
    rows = list(csv.DictReader(f))
```

When the file sits next to the lesson under the name student code opens,
the file name alone is enough (from 0.5.0):

```yaml
data_files: [sales.csv]
```

Files are copied fresh into the working directory for every run, so student
code can't change them for the next run.

## Time limits

Each run gets 10 seconds by default (set with `--max-execution-time`). A
lesson can set its own limit, for example to require an efficient solution:

```yaml
timeout: 2   # seconds
```

When a run takes too long, the program and anything it started are stopped,
and the student sees *Execution timed out after 2 seconds*.

## Hints and solutions

See [Hints and solutions](hints-solutions.md).

## All fields

See the [YAML reference](reference.md).
