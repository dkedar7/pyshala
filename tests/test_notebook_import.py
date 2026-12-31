"""`pyshala import`: Jupyter notebooks become lessons that work."""

import asyncio
import json
from pathlib import Path

import pytest
import yaml

from pyshala.cli import main
from pyshala.services.lesson_loader import LessonLoader
from pyshala.services.local_executor import LocalExecutor


def md(text):
    return {"cell_type": "markdown", "metadata": {}, "source": text}


def code(text, **nbgrader):
    meta = {"nbgrader": nbgrader} if nbgrader else {}
    # Jupyter stores the source as a list of lines.
    return {"cell_type": "code", "metadata": meta, "source": text.splitlines(keepends=True)}


def write(path, *cells, language="python"):
    path.write_text(json.dumps({
        "cells": list(cells), "nbformat": 4, "nbformat_minor": 5,
        "metadata": {"kernelspec": {"language": language, "name": "x"}},
    }), encoding="utf-8")
    return str(path)


def import_course(tmp_path, *cells):
    course = tmp_path / "course"
    assert main(["import", write(tmp_path / "lab.ipynb", *cells), "-o", str(course)]) == 0
    return course


def lessons_of(course):
    return [lesson for module in LessonLoader(str(course)).load_all() for lesson in module.lessons]


def grade(source, lesson):
    return asyncio.run(LocalExecutor().run_tests(
        source, [t.to_dict() for t in lesson.test_cases], data_files=lesson.data_files,
    ))


def assert_gradable(course):
    """Every answer passes, and no starter does."""
    assert main(["validate", str(course), "--check-solutions", "--strict"]) == 0
    for lesson in lessons_of(course):
        if lesson.lesson_type != "code":
            continue
        assert not grade(lesson.starter_code, lesson).all_passed, lesson.title


def test_plain_notebook(tmp_path):
    course = import_course(
        tmp_path,
        md("# Week 1: Functions"),
        md("Functions take values and return one."),
        code("def double(x):\n    return 2 * x\n\ndouble(4)"),
        md("## Add two numbers\nWrite `add`."),
        code('def add(a, b):\n    """Return the sum."""\n    # the trick is +\n    return a + b'),
        code("assert add(2, 3) == 5\nassert add(-1, 1) == 0, 'negatives'\nprint('ok')"),
        md("## Biggest\nSet `biggest`."),
        code("import math\nnums = [3, 9, 2]\nbiggest = max(nums)"),
        code("assert biggest == 9"),
    )
    add, biggest = lessons_of(course)
    assert yaml.safe_load((course / "config.yaml").read_text())["title"] == "Week 1: Functions"
    assert (add.title, biggest.title) == ("Add two numbers", "Biggest")
    assert "```python\ndef double(x):" in add.instructions
    assert "return a + b" not in add.instructions + add.starter_code
    assert '"""Return the sum."""' in add.starter_code and "trick" not in add.starter_code
    assert [t.description for t in add.test_cases] == ["add(2, 3) == 5", "add(-1, 1) == 0"]
    assert "max(" not in biggest.starter_code and "biggest = None" in biggest.starter_code
    assert_gradable(course)


def test_nbgrader_notebook(tmp_path):
    course = import_course(
        tmp_path,
        md("## Squares"),
        code(
            "def squares(n):\n    ### BEGIN SOLUTION\n    return [i * i for i in range(n)]\n    ### END SOLUTION",
            grade=False, solution=True, grade_id="squares",
        ),
        code(
            "assert squares(2) == [0, 1]\n### BEGIN HIDDEN TESTS\nassert squares(0) == []\n### END HIDDEN TESTS",
            grade=True, solution=False, points=1, grade_id="t",
        ),
    )
    (lesson,) = lessons_of(course)
    assert "range(n)" not in lesson.starter_code and "SOLUTION" not in lesson.solution
    assert [t.hidden for t in lesson.test_cases] == [False, True]
    assert "squares(0)" not in lesson.test_cases[1].description
    assert_gradable(course)


def test_released_nbgrader_notebook_has_no_solution(tmp_path, capsys):
    course = import_course(
        tmp_path,
        code("def f():\n    # YOUR CODE HERE\n    raise NotImplementedError()", solution=True, grade=False),
        code("assert f() == 1", grade=True, solution=False),
    )
    (lesson,) = lessons_of(course)
    assert not lesson.solution and "YOUR CODE HERE" in lesson.starter_code
    assert "no answer in the notebook" in capsys.readouterr().out


def test_code_an_exercise_needs_is_given(tmp_path, capsys):
    (tmp_path / "data").mkdir()
    (tmp_path / "data" / "sales.csv").write_bytes(b"1\n2\n")
    course = import_course(
        tmp_path,
        code("%matplotlib inline\nimport csv, random\nfrom math import floor"),
        code("unused = 1\nwith open('data/sales.csv') as f:\n    rows = [int(r) for r in f]\nrows.append(3)"),
        code("def total():\n    return sum(rows)"),
        code("assert total() == 6"),
        code("def twice():\n    return floor(total() * 2)"),
        code("expected = 12\nassert twice() == expected"),
    )
    total, twice = lessons_of(course)
    assert "rows.append(3)" in total.starter_code and "unused" not in total.starter_code
    assert (course / "01_lab" / "data" / "sales.csv").read_bytes() == b"1\n2\n"
    assert "from math import floor" in twice.starter_code
    out = capsys.readouterr().out
    assert "includes that answer" in out and "Removed `%`" in out
    assert_gradable(course)


def test_answer_and_asserts_in_one_cell(tmp_path):
    course = import_course(
        tmp_path,
        code("class Stack:\n    size = 0\n\n    def push(self, x): self.size += 1\n\n"
             "    @property\n    def empty(self):\n        return self.size == 0\n\n"
             "s = Stack()\ns.push(1)\nassert not s.empty\nassert s.size == 1"),
    )
    (lesson,) = lessons_of(course)
    assert "size += 1" not in lesson.starter_code and "@property" in lesson.starter_code
    assert_gradable(course)


def test_more_tests_and_long_test_cells(tmp_path):
    many = "\n".join(f"assert inc({i}) == {i + 1}" for i in range(20))
    course = import_course(
        tmp_path,
        code("def inc(x): return x + 1"),
        code("assert inc(1) == 2"),
        md("And more:"),
        code(many),
    )
    (lesson,) = lessons_of(course)
    assert len(lesson.test_cases) == 2 and "And more:" in lesson.instructions
    assert_gradable(course)


def test_lessons_are_readable_yaml(tmp_path, capsys):
    course = import_course(
        tmp_path,
        md("## Sum\n![](plot.png)"),
        code('def f():   \n    """Doc.   \n    """\n    ### BEGIN SOLUTION\n    return 1   ', solution=True),
        code('"""f returns one."""\ntry:\n    assert_one = f()\nfinally:\n    pass', grade=True),
        code('def g():\n    return f() + 1 + len("""a  \nb""")', solution=True),
        code("assert g() == 7", grade=True),
    )
    f, g = lessons_of(course)
    assert "starter_code: |" in next(course.glob("*/01_*.yaml")).read_text()
    assert f.test_cases[0].description == "f returns one"
    assert "SOLUTION" not in g.starter_code
    assert grade(g.solution, g).all_passed  # spaces inside a used string are kept
    assert "Use a web address" in capsys.readouterr().out


def test_importing_never_runs_the_notebook(tmp_path):
    marker = tmp_path / "ran"
    import_course(
        tmp_path,
        code(f"open({str(marker)!r}, 'w').close()\ndef f(): return 1"),
        code("assert f() == 1"),
    )
    assert not marker.exists()


def test_files_outside_the_notebook_folder_are_not_copied(tmp_path):
    (tmp_path / "secret.txt").write_text("x")
    (tmp_path / "nb").mkdir()
    path = write(
        tmp_path / "nb" / "lab.ipynb",
        code(f"def f():\n    return open('../secret.txt').read() + {str(tmp_path / 'secret.txt')!r}"),
        code("assert f()"),
    )
    assert main(["import", path, "-o", str(tmp_path / "course")]) == 0
    assert not list((tmp_path / "course").rglob("secret.txt"))


def test_adding_to_a_course_keeps_what_is_there(tmp_path):
    course = tmp_path / "course"
    assert main(["new", str(course)]) == 0
    before = {p: p.read_bytes() for p in course.rglob("*") if p.is_file()}
    a = write(tmp_path / "a.ipynb", code("def f(): return 1"), code("assert f() == 1"))
    assert main(["import", a, a, "--output", str(course)]) == 0
    assert {p: p.read_bytes() for p in before} == before
    assert (course / "02_a").is_dir() and (course / "03_a").is_dir()
    assert_gradable(course)


@pytest.mark.parametrize(("content", "message"), [
    ("not json", "isn't valid JSON"),
    ("[]", "has no cells"),
    ('{"worksheets": []}', "old notebook format"),
    ('{"cells": []}', "no exercises found"),
    ('{"cells": [], "metadata": {"kernelspec": {"language": "R"}}}', "R notebook"),
])
def test_unusable_notebooks_are_explained(tmp_path, capsys, content, message):
    path = tmp_path / "x.ipynb"
    path.write_text(content)
    assert main(["import", str(path), "-o", str(tmp_path / "out")]) == 1
    assert message in capsys.readouterr().err
    assert not (tmp_path / "out").exists()


def test_a_notebook_without_exercises_is_skipped_in_a_batch(tmp_path, capsys):
    empty = write(tmp_path / "essay.ipynb", md("Write an essay."))
    good = write(tmp_path / "a.ipynb", code("def f(): return 1"), code("assert f() == 1"))
    assert main(["import", empty, good, "-o", str(tmp_path / "course")]) == 0
    assert "Skipped" in capsys.readouterr().err
    assert [d.name for d in (tmp_path / "course").iterdir() if d.is_dir()] == ["01_a"]
    assert main(["import", empty, empty, "-o", str(tmp_path / "none")]) == 1


def test_other_folders_are_refused(tmp_path, capsys):
    (tmp_path / "work").mkdir()
    (tmp_path / "work" / "notes.txt").write_text("mine")
    path = write(tmp_path / "a.ipynb", code("def f(): return 1"), code("assert f() == 1"))
    assert main(["import", path, "-o", str(tmp_path / "work")]) == 1
    assert "isn't a PyShala course" in capsys.readouterr().err
    assert main(["import", str(tmp_path / "missing.ipynb")]) == 1
    assert "can't read the file" in capsys.readouterr().err


def test_the_demo_notebook_imports_cleanly(tmp_path, capsys):
    """The README recording and the docs page use this notebook."""
    notebook = Path(__file__).parent.parent / "docs" / "assets" / "demo" / "weather.ipynb"
    course = tmp_path / "course"
    assert main(["import", str(notebook), "-o", str(course)]) == 0
    assert "Note:" not in capsys.readouterr().out
    assert [lesson.id for lesson in lessons_of(course)] == [
        "01_celsius_to_fahrenheit", "02_the_warmest_day",
    ]
    assert_gradable(course)
