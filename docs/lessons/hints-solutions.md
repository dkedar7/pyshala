---
title: Hints and solutions
description: Give students hints one at a time, and unlock a solution after a real attempt.
---

# Hints and solutions

## Hints

```yaml
hints:
  - "Which keyword sends a value back from a function?"
  - "Use return, not print."
  - "return a + b"
```

Students reveal hints one at a time, so order them from a gentle nudge to
nearly the answer. Hints are sent to the browser with the lesson.

## Solutions

```yaml
solution: |
  def add(a, b):
      return a + b
```

A solution does two jobs:

1. **It proves the lesson is solvable.** `pyshala validate --check-solutions`
   runs every solution against its lesson's tests, hidden ones included.
   That catches a typo in an `expected_output` before a student spends twenty
   minutes on it.
2. **It can be shown to students.** When they may see it is set course-wide
   in `config.yaml`:

```yaml
show_solutions: after_attempt   # default: after one failed submission
# show_solutions: always        # whenever they want
# show_solutions: never         # only used by validate
```

The solution stays on the server until a student asks for it and the policy
allows it.

<figure markdown="span">
  ![Hints and a revealed solution under the editor](../assets/screenshots/hints-solution.png){ loading=lazy }
</figure>
