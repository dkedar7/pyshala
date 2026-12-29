---
title: "Example course: Python functions and testing"
description: Students write small Python functions, and tests call their code directly and explain each mistake.
---

# Functions and testing

Students write small functions, and every exercise is graded by `check:` tests that call their code directly. Failed asserts explain the mistake in plain words.

```bash
pyshala new my-course --example functions-and-testing
pyshala my-course
```

<div class="grid" markdown>

![Home page of the Functions and testing example](../assets/gallery/functions-and-testing-home.png){ loading=lazy }

![A lesson from the Functions and testing example, solved](../assets/gallery/functions-and-testing-lesson.png){ loading=lazy }

</div>

## What it shows

- **`check:` tests**: assertions with messages like *“returned None. Did you print the answer instead of returning it?”*
- A **hidden test** in every lesson, so hard-coding answers doesn't pass
- Catching a missing parameter (`TypeError`) and turning it into a hint
- A test that the student's function **doesn't modify its input**
- A quiz with single-answer, multiple-answer and text questions
- `show_solutions: after_attempt`: solutions unlock after one failed try

## Lesson files

=== "01_return_values.yaml"

    ```yaml
    --8<-- "examples/functions-and-testing/01_writing_functions/01_return_values.yaml"
    ```

=== "02_running_totals.yaml"

    ```yaml
    --8<-- "examples/functions-and-testing/02_edge_cases/02_running_totals.yaml"
    ```

[Browse the whole course on GitHub](https://github.com/dkedar7/pyshala/tree/main/examples/functions-and-testing){ .md-button }
