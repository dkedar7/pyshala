"""Tests for authoring features (M2): validation, grading modes, checks, CLI."""

import time
from pathlib import Path

import pytest

from pyshala.cli import main
from pyshala.services.grading import outputs_match
from pyshala.services.lesson_loader import LessonLoader
from pyshala.services.local_executor import LocalExecutor
from pyshala.services.validation import validate_course

TEMPLATE = Path(__file__).resolve().parent.parent / "pyshala" / "templates" / "starter"
EXAMPLE = Path(__file__).resolve().parent.parent / "lessons"


def write(path: Path, text: str) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")
    return path


def course(tmp_path: Path, lesson_yaml: str, name: str = "01_lesson.yaml") -> Path:
    write(tmp_path / "course" / "mod" / name, lesson_yaml)
    return tmp_path / "course"


# --- grading -------------------------------------------------------------

@pytest.mark.parametrize(
    "actual,expected,kwargs,ok",
    [
        ("Hello\n", "Hello", {}, True),
        ("Hello \r\n", "Hello", {}, True),
        ("hello", "Hello", {}, False),
        ("hello", "Hello", {"ignore_case": True}, True),
        ("a   b\n\n c ", "a b\nc", {"ignore_whitespace": True}, True),
        ("Total: 42 items", "42", {"match": "contains"}, True),
        ("Total: 41 items", "42", {"match": "contains"}, False),
        ("Result: 3.14159", r"Result: 3\.14\d*", {"match": "regex"}, True),
        ("Result: 2.7", r"Result: 3\.14\d*", {"match": "regex"}, False),
        ("line1\nline2\n", r"line1.*", {"match": "regex"}, True),
        ("ABC", "abc", {"match": "regex", "ignore_case": True}, True),
    ],
)
def test_outputs_match(actual, expected, kwargs, ok):
    assert outputs_match(actual, expected, **kwargs) is ok


# --- check tests -----------------------------------------------------------

async def test_check_test_passes_and_fails_with_message():
    ex = LocalExecutor(timeout=10)
    tests = [
        {"description": "ok", "check": "assert add(2, 3) == 5"},
        {"description": "msg", "check": "assert add(1, 1) == 3, 'add(1, 1) should be 3'"},
    ]
    results = await ex.run_tests("def add(a, b):\n    return a + b\n", tests)
    assert results.test_results[0].passed
    assert not results.test_results[1].passed
    assert results.test_results[1].error_message == "Check failed: add(1, 1) should be 3"


async def test_check_with_expected_output_compares_both():
    ex = LocalExecutor(timeout=10)
    tests = [{"check": "greet('Ada')", "expected_output": "Hi Ada"}]
    ok = await ex.run_tests("def greet(n):\n    print('Hi', n)\n", tests)
    bad = await ex.run_tests("def greet(n):\n    print('Hello', n)\n", tests)
    assert ok.all_passed
    assert not bad.all_passed


async def test_student_error_reported_in_check_test():
    ex = LocalExecutor(timeout=10)
    results = await ex.run_tests("def add(a, b):\n    return a + c\n", [{"check": "assert add(1, 2) == 3"}])
    assert not results.all_passed
    assert "NameError" in results.test_results[0].error_message


async def test_legacy_test_without_expected_output_requires_no_output():
    ex = LocalExecutor(timeout=10)
    quiet = await ex.run_tests("x = 1", [{"description": "quiet"}])
    loud = await ex.run_tests("print('x')", [{"description": "quiet"}])
    assert quiet.all_passed
    assert not loud.all_passed


async def test_per_run_timeout_override():
    ex = LocalExecutor(timeout=30)
    start = time.monotonic()
    result = await ex.execute("while True: pass", timeout=1)
    assert result.timed_out
    assert time.monotonic() - start < 6


# --- loader coercion and reload -----------------------------------------------

def test_numeric_expected_output_and_string_correct_are_coerced(tmp_path):
    root = course(tmp_path, "title: T\ninstructions: x\ntest_cases:\n  - expected_output: 42\n")
    write(root / "mod" / "02_quiz.yaml",
          "type: quiz\ninstructions: q\nquestions:\n  - id: q1\n    type: text\n    text: Capital?\n    correct: Paris\n")
    loader = LessonLoader(str(root))
    loader.load_all()
    assert loader.get_lesson("mod", "01_lesson").test_cases[0].expected_output == "42"
    assert loader.get_lesson("mod", "02_quiz").questions[0].correct == ["Paris"]


def test_utf8_lessons_load_on_every_platform(tmp_path):
    root = course(tmp_path, "title: “Curly” नमस्ते ✓\ninstructions: é\ntest_cases:\n  - expected_output: ✓\n")
    loader = LessonLoader(str(root))
    loader.load_all()
    assert loader.get_lesson("mod", "01_lesson").title == "“Curly” नमस्ते ✓"


def test_new_fields_are_loaded(tmp_path):
    root = course(tmp_path, (
        "title: T\ninstructions: x\ntimeout: 3\nsolution: |\n  print(1)\n"
        "hints:\n  - first\n  - second\ntest_cases:\n  - expected_output: '1'\n"
        "    match: contains\n    ignore_case: true\n"
    ))
    loader = LessonLoader(str(root))
    loader.load_all()
    lesson = loader.get_lesson("mod", "01_lesson")
    assert lesson.hints == ["first", "second"]
    assert lesson.solution.strip() == "print(1)"
    assert lesson.timeout == 3.0
    assert lesson.test_cases[0].match == "contains"
    assert lesson.test_cases[0].ignore_case


def test_lessons_reload_when_files_change(tmp_path, monkeypatch):
    import pyshala.services.lesson_loader as ll

    monkeypatch.setattr(ll, "_RELOAD_CHECK_INTERVAL", 0)
    root = course(tmp_path, "title: Before\ninstructions: x\n")
    loader = LessonLoader(str(root))
    loader.load_all()
    assert loader.get_lesson("mod", "01_lesson").title == "Before"
    time.sleep(0.05)
    write(root / "mod" / "01_lesson.yaml", "title: After edit\ninstructions: x\n")
    assert loader.reload_if_changed()
    assert loader.get_lesson("mod", "01_lesson").title == "After edit"


def test_broken_yaml_is_reported_not_crashing(tmp_path):
    root = course(tmp_path, "title: ok\ninstructions: x\n")
    write(root / "mod" / "02_bad.yaml", "title: bad\n  instructions: [unclosed\n")
    loader = LessonLoader(str(root))
    modules = loader.load_all()
    assert [l.id for l in modules[0].lessons] == ["01_lesson"]
    assert any("02_bad.yaml" in i.file and "line" in i.location for i in loader.issues)


# --- validation -----------------------------------------------------------------

def messages(issues):
    return [f"{i.severity}:{i.location}:{i.message}" for i in issues]


def test_shipped_courses_are_clean():
    for path in (TEMPLATE, EXAMPLE):
        errors = [i for i in validate_course(path) if i.severity == "error"]
        assert errors == [], messages(errors)


def test_validation_catches_common_mistakes(tmp_path):
    root = course(tmp_path, (
        "titel: Typo\ninstructions: x\n"
        "test_cases:\n"
        "  - expected_output: 'a'\n    match: fuzzy\n"
        "  - expected_output: '('\n    match: regex\n"
        "  - check: 'assert ('\n"
        "  - description: no expectation\n    stdin: '1'\n    hidden: true\n    check: ''\n"
        "data_files:\n  - name: ../x.csv\n    path: missing.csv\n"
    ))
    issues = messages(validate_course(root))
    joined = "\n".join(issues)
    assert "Did you mean 'title'" in joined
    assert "match must be one of" in joined
    assert "not a valid regex" in joined
    assert "check has a syntax error" in joined
    assert "relative path inside the lesson" in joined
    assert "'missing.csv' not found" in joined


def test_quiz_validation(tmp_path):
    root = course(tmp_path, (
        "type: quiz\ninstructions: x\nquestions:\n"
        "  - id: q1\n    text: Pick\n    multi_select: false\n    options:\n      - {id: a, text: A}\n      - {id: b, text: B}\n    correct: [a, b]\n"
        "  - id: q1\n    text: Again\n    options:\n      - {id: a, text: A}\n      - {id: b, text: B}\n    correct: z\n"
    ))
    joined = "\n".join(messages(validate_course(root)))
    assert "multi_select is false" in joined
    assert "Duplicate question id 'q1'" in joined
    assert "unknown option(s): z" in joined



SHORT_QUIZ = """\
type: quiz
instructions: Answer both.
questions:
  - text: "What does print(2 + 3) show?"
    type: multiple_choice
    options: ["2 + 3", "5", 23]
    correct: "5"
  - text: Which are falsy?
    options: ["0", "''", "'0'"]
    correct: [a, "''"]
  - text: Keyword that sends a value back?
    correct: return
"""


def test_short_quiz_form_is_valid(tmp_path):
    root = course(tmp_path, SHORT_QUIZ, "01_quiz.yaml")
    assert [i for i in validate_course(root) if i.severity == "error"] == []


def test_short_quiz_form_loads_with_filled_in_defaults(tmp_path):
    root = course(tmp_path, SHORT_QUIZ, "01_quiz.yaml")
    loader = LessonLoader(str(root))
    loader.load_all()
    q1, q2, q3 = loader.get_lesson("mod", "01_quiz").questions
    # Distinct ids, so answers to different questions never collide.
    assert [q.id for q in (q1, q2, q3)] == ["q1", "q2", "q3"]
    assert q1.type == "mcq"
    assert [(o.id, o.text) for o in q1.options] == [("a", "2 + 3"), ("b", "5"), ("c", "23")]
    assert q1.correct == ["b"] and not q1.multi_select
    assert q2.type == "mcq" and q2.correct == ["a", "b"] and q2.multi_select
    assert q3.type == "text" and q3.options == [] and q3.correct == ["return"]


def test_full_quiz_form_is_unchanged_by_defaults():
    from pyshala.models.lesson import normalize_question

    full = {"id": "x", "type": "mcq", "text": "T", "multi_select": False,
            "options": [{"id": "a", "text": "b"}, {"id": "b", "text": "a"}], "correct": "a"}
    # An option id wins over another option's text.
    assert normalize_question(full, 4) == full

def test_module_lists_missing_and_unlisted_files(tmp_path):
    root = course(tmp_path, "title: x\ninstructions: x\n")
    write(root / "mod" / "module.yaml", "name: M\nlessons:\n  - 99_missing.yaml\n")
    joined = "\n".join(messages(validate_course(root)))
    assert "'99_missing.yaml' not found" in joined
    assert "01_lesson.yaml is not listed" in joined


def test_empty_course_explains_layout(tmp_path):
    (tmp_path / "empty").mkdir()
    joined = "\n".join(messages(validate_course(tmp_path / "empty")))
    assert "No lessons found" in joined and "pyshala new" in joined



def test_validating_a_module_folder_points_to_the_course(tmp_path):
    root = course(tmp_path, "title: x\ninstructions: x\n")
    joined = "\n".join(messages(validate_course(root / "mod")))
    assert "looks like a module folder" in joined
    assert f"pyshala validate {root.resolve()}" in joined

def test_unreadable_lesson_is_not_reported_as_no_lessons(tmp_path):
    root = course(tmp_path, "title: x\ninstructions: a: b\n")
    joined = "\n".join(messages(validate_course(root)))
    assert "Invalid YAML" in joined
    assert "No lessons found" not in joined


def test_unknown_field_suggests_the_real_name(tmp_path):
    root = course(tmp_path, (
        "type: quiz\ninstructions: x\nquestions:\n"
        "  - id: q1\n    question: Pick\n    choices:\n      - {id: a, text: A}\n"
        "      - {id: b, text: B}\n    answer: a\n"
    ))
    joined = "\n".join(messages(validate_course(root)))
    assert "Unknown field 'question' is ignored. Did you mean 'text'?" in joined
    assert "Unknown field 'choices' is ignored. Did you mean 'options'?" in joined
    assert "Unknown field 'answer' is ignored. Did you mean 'correct'?" in joined

    root = course(tmp_path / "b", (
        "title: x\ninstructions: x\ntest_cases:\n  - input: '1'\n    output: '1'\n"
    ))
    joined = "\n".join(messages(validate_course(root)))
    assert "Did you mean 'stdin'?" in joined
    assert "Did you mean 'expected_output'?" in joined

# --- CLI ------------------------------------------------------------------------

def test_new_creates_valid_course(tmp_path, capsys):
    target = tmp_path / "my-course"
    assert main(["new", str(target)]) == 0
    assert (target / "01_first_steps" / "02_functions.yaml").is_file()
    assert main(["validate", str(target), "--check-solutions", "--strict"]) == 0
    out = capsys.readouterr().out
    assert "Checked 2 solution(s)" in out
    assert "OK: 0 error(s), 0 warning(s)" in out


def test_new_refuses_non_empty_dir(tmp_path, capsys):
    (tmp_path / "x").mkdir()
    (tmp_path / "x" / "f").write_text("hi")
    assert main(["new", str(tmp_path / "x")]) == 1


def test_validate_fails_on_wrong_solution(tmp_path, capsys):
    root = course(tmp_path, (
        "title: T\ninstructions: x\nsolution: |\n  print('nope')\n"
        "test_cases:\n  - description: greets\n    expected_output: hi\n"
    ))
    assert main(["validate", str(root), "--check-solutions"]) == 1
    out = capsys.readouterr().out
    assert "Solution fails test 'greets'" in out
    assert "FAILED" in out


def test_validate_exit_code_on_errors(tmp_path, capsys):
    root = course(tmp_path, "type: lecture\n")
    assert main(["validate", str(root)]) == 1


async def test_hidden_check_failure_does_not_reveal_its_code():
    ex = LocalExecutor(timeout=10)
    results = await ex.run_tests(
        "def add(a, b):\n    return a + b\n",
        [{"hidden": True, "check": "secret_value = 12345\nassert add('x', 1) == secret_value"}],
    )
    msg = results.test_results[0].error_message
    assert not results.all_passed
    assert "secret_value" not in msg and "12345" not in msg
    assert msg == "A hidden test failed (TypeError)."


def test_new_from_example(tmp_path, capsys):
    from pyshala.cli import example_names

    assert "algorithms" in example_names()
    target = tmp_path / "algo"
    assert main(["new", str(target), "--example", "algorithms"]) == 0
    assert (target / "config.yaml").is_file()
    assert main(["validate", str(target), "--strict"]) == 0
    assert main(["new", str(tmp_path / "x"), "--example", "nope"]) == 1
    assert "Choose from" in capsys.readouterr().err


# --- forgiving shapes: single items and quoted true/false ---------------------

def test_single_test_written_without_dash_still_grades(tmp_path):
    # Dropping it would leave no tests, and any submission would complete.
    root = course(tmp_path, "title: T\ninstructions: x\nsolution: print(1)\n"
                            "test_cases:\n  expected_output: '1'\n")
    loader = LessonLoader(str(root))
    loader.load_all()
    assert [tc.expected_output for tc in loader.get_lesson("mod", "01_lesson").test_cases] == ["1"]
    issues = validate_course(root)
    assert [i for i in issues if i.severity == "error"] == []
    assert any("test_cases should be a list" in i.message for i in issues)


@pytest.mark.parametrize("value,hidden", [("'false'", False), ("'no'", False), ("'yes'", True), ("true", True)])
def test_quoted_booleans_mean_what_they_say(tmp_path, value, hidden):
    root = course(tmp_path, f"title: T\ninstructions: x\ntest_cases:\n"
                            f"  - expected_output: '1'\n    hidden: {value}\n    ignore_case: 'off'\n")
    loader = LessonLoader(str(root))
    loader.load_all()
    tc = loader.get_lesson("mod", "01_lesson").test_cases[0]
    assert tc.hidden is hidden and tc.ignore_case is False


def test_unreadable_boolean_is_an_error(tmp_path):
    root = course(tmp_path, "title: T\ninstructions: x\ntest_cases:\n"
                            "  - expected_output: '1'\n    hidden: sometimes\n")
    joined = "\n".join(messages(validate_course(root)))
    assert "hidden must be true or false, not 'sometimes'" in joined


def test_data_file_short_form(tmp_path):
    root = course(tmp_path, "title: T\ninstructions: x\ndata_files: [scores.csv]\n"
                            "test_cases:\n  - expected_output: '1'\n")
    (root / "mod" / "scores.csv").write_bytes(b"a,b\n")
    assert [i for i in validate_course(root) if i.severity == "error"] == []
    loader = LessonLoader(str(root))
    loader.load_all()
    [df] = loader.get_lesson("mod", "01_lesson").data_files
    assert df.name == "scores.csv" and df.content == b"a,b\n"


def test_module_lessons_as_one_name(tmp_path):
    root = course(tmp_path, "title: A\ninstructions: x\n")
    write(root / "mod" / "02_b.yaml", "title: B\ninstructions: x\n")
    write(root / "mod" / "module.yaml", "name: M\nlessons: 01_lesson.yaml\n")
    loader = LessonLoader(str(root))
    [module] = loader.load_all()
    assert [l.id for l in module.lessons] == ["01_lesson"]


def test_bare_assert_failure_names_the_line():
    from pyshala.services.grading import describe_check_failure

    stderr = (
        'Traceback (most recent call last):\n'
        '  File "C:\\tmp\\script.py", line 4, in <module>\n'
        '    assert f(1) == 2\n'
        '           ^^^^^^^^^\n'
        'AssertionError\n'
    )
    assert describe_check_failure(stderr) == "Check failed: assert f(1) == 2"
    assert describe_check_failure(stderr.replace("AssertionError\n", "AssertionError: f(1) should be 2\n")) \
        == "Check failed: f(1) should be 2"
