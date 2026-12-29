---
title: Write interactive Python lessons in YAML
description: "How a PyShala course is laid out: folders for modules, one YAML file for each lesson, and Markdown instructions."
---

# Writing lessons

A course is a folder of YAML files. Each module is a sub-folder; each lesson
is one file.

```text
my-course/
├── config.yaml              # optional: title, branding, solution policy
├── 01_basics/
│   ├── module.yaml          # optional: name, description, lesson order
│   ├── 01_hello.yaml
│   ├── 02_variables.yaml
│   └── data.csv             # files a lesson gives to student code
└── 02_control_flow/
    ├── module.yaml
    └── 01_if.yaml
```

Start from a working course with `pyshala new my-course`, or copy one from
the [example gallery](../gallery/index.md).

## Modules

`module.yaml` names the module and fixes the lesson order:

```yaml
name: "Python Basics"
description: "Printing, variables and input."
order: 1                 # position on the home page (lower first)
lessons:                 # shown in this order; unlisted files are hidden
  - 01_hello.yaml
  - 02_variables.yaml
```

Without `module.yaml`, the folder name becomes the module name
(`01_basics` → "01 Basics") and every `.yaml` file is a lesson, in file-name
order. `pyshala validate` warns about lesson files that exist but aren't
listed in `lessons:`.

## Lessons

There are two kinds of lesson:

- **Code lessons** (the default): students write code that's checked by
  tests. [Code lessons →](code-lessons.md)
- **Quiz lessons** (`type: quiz`): multiple-choice and short-answer
  questions. [Quiz lessons →](quiz-lessons.md)

A lesson's URL is `/lesson/<module folder>/<file name without .yaml>`, for
example `/lesson/01_basics/01_hello`. Renaming a file changes its URL and
resets students' saved progress for that lesson.

## Instructions are Markdown

```yaml
instructions: |
  # Lists

  A list holds several values in order:

  ```python
  colors = ["red", "green", "blue"]
  print(colors[0])   # red
  ```

  **Your task:** print the last color.
```

Headings, lists, bold and italics, tables, links, inline `code` and fenced
code blocks with syntax highlighting all work. Long instructions can live in
their own Markdown file next to the lesson:

```yaml
instructions_file: 03_lists.md
```

## While you write

- Run `pyshala my-course` and keep it open. Saved changes to lesson files
  and `config.yaml` show up when you refresh the browser.
- In dev mode, the home page lists problems in your lesson files.
- Before sharing, run `pyshala validate my-course --check-solutions`
  ([Validating a course](validating.md)).
