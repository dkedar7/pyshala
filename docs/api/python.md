---
title: Python API
description: Run a course, validate it, or grade student code from Python.
---

# Python API

## Run a course from Python

```python
from pyshala import PyShala

app = PyShala(lessons_path="./my-course", port=8080, max_execution_time=5)
app.run()            # blocks until the server stops; returns its exit code
```

`PyShala()` takes the same settings as the [command line](cli.md).
`lessons_path` defaults to `./lessons`, or the bundled sample course if that
doesn't exist.

::: pyshala.app.PyShala
    options:
      show_source: false
      members: [__init__, run]
      heading_level: 3

## Validate a course

```python
from pyshala.services.validation import validate_course

for issue in validate_course("my-course"):
    print(issue.format())
    # error: 01_basics/02_vars.yaml (test_cases[0].match): match must be one of ...
```

::: pyshala.services.validation.validate_course
    options:
      show_source: false
      heading_level: 3

::: pyshala.services.validation.Issue
    options:
      show_source: false
      heading_level: 3

## Grade code without the web interface

The same runner the app uses: limits, isolation and all. Useful for batch
grading or your own tooling.

```python
import asyncio
from pyshala.services.lesson_loader import LessonLoader
from pyshala.services.local_executor import LocalExecutor

loader = LessonLoader("my-course")
loader.load_all()
lesson = loader.get_lesson("01_basics", "02_functions")

results = asyncio.run(
    LocalExecutor(timeout=5).run_tests(
        source_code=open("student_submission.py").read(),
        test_cases=[tc.to_dict() for tc in lesson.test_cases],
        data_files=lesson.data_files,
        timeout=lesson.timeout,
    )
)
print(f"{results.passed_count}/{results.total_tests} passed")
for r in results.test_results:
    if not r.passed:
        print(r.description, "->", r.error_message or r.actual_output)
```

::: pyshala.services.local_executor.LocalExecutor
    options:
      show_source: false
      members: [__init__, execute, run_tests]
      heading_level: 3
