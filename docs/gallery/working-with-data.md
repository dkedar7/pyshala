---
title: "Example course: CSV and JSON files in Python"
description: Students read, summarize and write CSV and JSON files with Python's standard library.
---

# Working with data

Read, summarize and write CSV and JSON files with the standard library. Each lesson ships its data files next to the student's code.

```bash
pyshala new my-course --example working-with-data
pyshala my-course
```

<div class="grid" markdown>

![Home page of the Working with data example](../assets/gallery/working-with-data-home.png){ loading=lazy }

![A lesson from the Working with data example, solved](../assets/gallery/working-with-data-lesson.png){ loading=lazy }

</div>

## What it shows

- **`data_files:`**: a CSV of shop orders and a JSON product list, copied in for every run
- Exact-output tests for printed reports, mixed with `check:` tests on functions
- A hidden check that **writes its own CSV** to test the function on different data
- Checking a **file the student's code wrote** (`restock.json`)

## Lesson files

=== "02_grouping_rows.yaml"

    ```yaml
    --8<-- "examples/working-with-data/01_csv_files/02_grouping_rows.yaml"
    ```

=== "02_writing_json.yaml"

    ```yaml
    --8<-- "examples/working-with-data/02_json_files/02_writing_json.yaml"
    ```

[Browse the whole course on GitHub](https://github.com/dkedar7/pyshala/tree/main/examples/working-with-data){ .md-button }
