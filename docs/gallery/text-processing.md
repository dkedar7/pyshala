---
title: "Example course: strings and regular expressions"
description: Students practice Python string methods and regular expressions, with tests only as strict as they need to be.
---

# Text processing

String methods and regular expressions, where each lesson's tests are only as strict as they need to be and the instructions say why.

```bash
pyshala new my-course --example text-processing
pyshala my-course
```

<div class="grid" markdown>

![Home page of the Text processing example](../assets/gallery/text-processing-home.png){ loading=lazy }

![A lesson from the Text processing example, solved](../assets/gallery/text-processing-lesson.png){ loading=lazy }

</div>

## What it shows

- **`match: exact`** when every character matters (URL slugs)
- **`ignore_whitespace`** so students can line up columns however they like
- **`match: contains`** so extra headings in the output are fine
- **`match: regex`** with **`ignore_case`** so the wording of an error message is free
- A hidden test that catches a `#` inside a web address being counted as a hashtag

## Lesson files

=== "02_word_frequency.yaml"

    ```yaml
    --8<-- "examples/text-processing/01_string_methods/02_word_frequency.yaml"
    ```

=== "02_usernames.yaml"

    ```yaml
    --8<-- "examples/text-processing/02_regular_expressions/02_usernames.yaml"
    ```

[Browse the whole course on GitHub](https://github.com/dkedar7/pyshala/tree/main/examples/text-processing){ .md-button }
