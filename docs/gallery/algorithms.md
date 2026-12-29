---
title: "Example course: algorithms in Python"
description: "Loops, recursion and performance: lessons where only the efficient solution passes in time."
---

# Algorithms

Loops and recursion, then performance: here the efficient solution is the one that passes.

```bash
pyshala new my-course --example algorithms
pyshala my-course
```

<div class="grid" markdown>

![Home page of the Algorithms example](../assets/gallery/algorithms-home.png){ loading=lazy }

![A lesson from the Algorithms example, solved](../assets/gallery/algorithms-lesson.png){ loading=lazy }

</div>

## What it shows

- **`timeout: 3`** on one lesson: the slow recursive Fibonacci starter times out; memoization passes
- A binary-search test that **counts how many items the code reads**, so a linear scan fails
- Clear errors when the student uses `in` or `.index()` instead of searching
- Recursion on nested lists with edge cases (empty and deeply nested)

## Lesson files

=== "01_memoization.yaml"

    ```yaml
    --8<-- "examples/algorithms/02_performance/01_memoization.yaml"
    ```

=== "02_binary_search.yaml"

    ```yaml
    --8<-- "examples/algorithms/02_performance/02_binary_search.yaml"
    ```

[Browse the whole course on GitHub](https://github.com/dkedar7/pyshala/tree/main/examples/algorithms){ .md-button }
