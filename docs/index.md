---
title: "PyShala: host your own interactive Python course"
description: Write Python lessons in YAML. Students write code in the browser and get instant feedback from your tests. Open source, with no accounts or database.
hide:
  - navigation
---

# PyShala

**Self-host an interactive Python course in minutes.** Write lessons in YAML;
students write code in the browser and get instant, automated feedback.

```bash
pip install pyshala
pyshala new my-course
pyshala my-course
```

Open <http://localhost:3000>. That's a working course you can edit.

<figure markdown="span">
  ![A PyShala lesson: instructions on the left, editor and test results on the right](assets/screenshots/test-failure.png){ loading=lazy }
  <figcaption>Students see exactly where their output differs from what's expected.</figcaption>
</figure>

## Why PyShala

<div class="grid cards" markdown>

-   :material-file-code-outline: **Lessons are plain YAML**

    ---

    Instructions in Markdown, starter code, tests. Keep a course in Git,
    review changes in pull requests, reuse lessons across cohorts.
    [Writing lessons →](lessons/overview.md)

-   :material-check-decagram-outline: **Tests that teach**

    ---

    Compare printed output exactly or loosely, or test functions directly with
    `assert`. Failures say *where* the output differs. Hidden tests stay on
    the server. [Code lessons →](lessons/code-lessons.md)

-   :material-lightbulb-on-outline: **Built for learners**

    ---

    Run code with custom input before submitting, reveal hints one at a time,
    unlock a solution after a real attempt. Progress and code are saved in the
    browser. [What students see →](student-experience.md)

-   :material-shield-check-outline: **Safe defaults**

    ---

    Time, memory and output limits on every run; student code never sees
    your server's environment. [Security →](deployment/security.md)

-   :material-clipboard-check-outline: **Catch mistakes before students do**

    ---

    `pyshala validate --check-solutions` checks every lesson file and proves
    each one is solvable. Lessons reload as you edit them.
    [Validating →](lessons/validating.md)

-   :material-server-outline: **Yours to run**

    ---

    One `pip install`. No accounts, no database, no cloud service. Runs on a
    laptop for a workshop or in Docker for a class.
    [Deployment →](deployment/docker.md)

</div>

## See it in action

Browse the [example gallery](gallery/index.md): complete courses on functions
and testing, data files, text processing, algorithms and quizzes, each
runnable with one command.

## What's in a lesson

```yaml title="first_steps/02_functions.yaml"
title: "Your First Function"
instructions: |
  # Functions
  Write `add(a, b)` that returns the sum of `a` and `b`.

starter_code: |
  def add(a, b):
      pass

solution: |
  def add(a, b):
      return a + b

hints:
  - "Use the return keyword to send a value back."

test_cases:
  - description: "add(2, 3) is 5"
    check: |
      assert add(2, 3) == 5, f"add(2, 3) returned {add(2, 3)!r}, expected 5"
  - description: "Hidden edge cases"
    hidden: true
    check: |
      assert add(0, 0) == 0
```
