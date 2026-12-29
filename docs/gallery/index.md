---
title: Example Python courses
description: "Five complete Python courses to start from: functions and testing, data files, text processing, algorithms and quizzes."
---

# Example gallery

Five complete courses, each built to show off different features. Every one
is checked in CI: all lessons are valid and every solution passes its tests.
The screenshots are taken from the running app on every docs build.

Start from any of them:

```bash
pip install pyshala
pyshala new my-course --example algorithms
pyshala my-course
```

<div class="grid cards" markdown>

-   ![Functions and testing](../assets/gallery/functions-and-testing-lesson.png){ loading=lazy }

    **[Functions and testing](functions-and-testing.md)**

    Students write small functions, and every exercise is graded by `check:` tests that call their code directly. Failed asserts explain the mistake in plain words.

-   ![Working with data](../assets/gallery/working-with-data-lesson.png){ loading=lazy }

    **[Working with data](working-with-data.md)**

    Read, summarize and write CSV and JSON files with the standard library. Each lesson ships its data files next to the student's code.

-   ![Text processing](../assets/gallery/text-processing-lesson.png){ loading=lazy }

    **[Text processing](text-processing.md)**

    String methods and regular expressions, where each lesson's tests are only as strict as they need to be and the instructions say why.

-   ![Algorithms](../assets/gallery/algorithms-lesson.png){ loading=lazy }

    **[Algorithms](algorithms.md)**

    Loops and recursion, then performance: here the efficient solution is the one that passes.

-   ![Quiz showcase](../assets/gallery/quiz-showcase-lesson.png){ loading=lazy }

    **[Quiz showcase](quiz-showcase.md)**

    Two quizzes, no coding. Questions and options use inline code and bold; text answers accept common variants.

</div>

Want just the basics? `pyshala new my-course` (no `--example`) creates a
three-lesson starter.
