---
title: "Example course: Python quizzes"
description: Two quizzes that show single-answer, multiple-answer and text questions.
---

# Quiz showcase

Two quizzes, no coding. Questions and options use inline code and bold; text answers accept common variants.

```bash
pyshala new my-course --example quiz-showcase
pyshala my-course
```

<div class="grid" markdown>

![Home page of the Quiz showcase example](../assets/gallery/quiz-showcase-home.png){ loading=lazy }

![A lesson from the Quiz showcase example, solved](../assets/gallery/quiz-showcase-lesson.png){ loading=lazy }

</div>

## What it shows

- Single-answer, **multiple-answer** and **text** questions
- Text answers accept variants such as `len` and `len()`
- Code snippets in the instructions that questions refer to
- `show_solutions: never`: results show right or wrong, never the answers

## Lesson files

=== "02_data_structures_quiz.yaml"

    ```yaml
    --8<-- "examples/quiz-showcase/01_python_quizzes/02_data_structures_quiz.yaml"
    ```

[Browse the whole course on GitHub](https://github.com/dkedar7/pyshala/tree/main/examples/quiz-showcase){ .md-button }
