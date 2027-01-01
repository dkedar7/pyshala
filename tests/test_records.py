"""Completion records: what a student downloads, a teacher can check."""

import csv
import json

import pytest

from pyshala.cli import main
from pyshala.services.records import build_record, clean_name, record_filename

HELLO = "01_first_steps/01_hello"
FUNCTIONS = "01_first_steps/02_functions"
QUIZ = "01_first_steps/03_quiz"
GOOD = {"code": 'print("Hello, World!")'}


@pytest.fixture
def course(tmp_path):
    assert main(["new", str(tmp_path / "course")]) == 0
    return tmp_path / "course"


def quiz_answers(course):
    from pyshala.services.lesson_loader import LessonLoader

    lesson = LessonLoader(str(course)).get_lesson("01_first_steps", "03_quiz")
    return {"answers": {q.id: list(q.correct) if q.type == "mcq" else q.correct[:1] for q in lesson.questions}}


def save(folder, name, work, drafts=None, completed=None):
    folder.mkdir(exist_ok=True)
    path = folder / record_filename(name)
    path.write_text(
        build_record(name, "Course", completed or list(work), work, drafts or {}), encoding="utf-8"
    )
    return path


def test_work_is_graded_again(course, tmp_path, capsys):
    records = tmp_path / "records"
    save(records, "Zoë", {HELLO: GOOD, QUIZ: quiz_answers(course)})
    save(records, "Eve", {HELLO: {"code": "print('hi')"}, QUIZ: {"answers": {"q1": ["a", 3]}}})
    sheet = tmp_path / "out.csv"
    capsys.readouterr()
    assert main(["results", str(course), str(records), "--csv", str(sheet)]) == 0
    out = capsys.readouterr().out
    assert "Zoë  2 of 3 lessons" in out and "Eve  0 of 3 lessons" in out
    assert f"{HELLO}: fails the test" in out and f"{QUIZ}: wrong answer to" in out
    eve, zoe = csv.DictReader(sheet.open(encoding="utf-8-sig", newline=""))
    assert (zoe["name"], zoe["passed"], zoe[HELLO], zoe[FUNCTIONS]) == ("Zoë", "2", "passed", "")
    assert eve[HELLO] == "failed"


def test_claims_without_work_do_not_count(course, tmp_path, capsys):
    """Editing the browser's list of completed lessons earns nothing."""
    path = save(tmp_path / "r", "Mal", {}, completed=[HELLO, QUIZ, "99_other/01_x"])
    assert main(["results", str(course), str(path)]) == 0
    out = capsys.readouterr().out
    assert "0 of 3" in out and f"{HELLO}: no saved work" in out
    assert "Not in this course: 99_other/01_x" in out


def test_work_from_before_records_uses_the_saved_code(course, tmp_path, capsys):
    path = save(tmp_path / "r", "Old", {}, drafts={HELLO: GOOD["code"]}, completed=[HELLO])
    assert main(["results", str(course), str(path)]) == 0
    assert "1 of 3" in capsys.readouterr().out


@pytest.mark.parametrize(("content", "message"), [
    ("oops", "isn't valid JSON"),
    ("[" * 100_000, "isn't valid JSON"),
    ('{"a": 1}', "not a PyShala record"),
    ('{"pyshala_record": 2, "lessons": {}}', "newer PyShala"),
    ('{"pyshala_record": 1, "lessons": []}', "no lessons"),
], ids=["not-json", "deep", "other", "newer", "no-lessons"])
def test_bad_files_are_skipped(course, tmp_path, capsys, content, message):
    good = save(tmp_path / "r", "Ada", {HELLO: GOOD})
    bad = tmp_path / "bad.json"
    bad.write_text(content)
    assert main(["results", str(course), str(bad), str(good)]) == 1
    captured = capsys.readouterr()
    assert message in captured.err and "Ada  1 of 3" in captured.out


def test_odd_values_in_a_record_are_harmless(course, tmp_path, capsys):
    path = tmp_path / "odd.json"
    path.write_text(json.dumps({
        "pyshala_record": 1, "name": "=1+1\x1b[2J\nx", "lessons": {HELLO: 5, FUNCTIONS: {"code": "\0"}, QUIZ: {"answers": []}},
    }))
    sheet = tmp_path / "o.csv"
    assert main(["results", str(course), str(path), "--csv", str(sheet)]) == 0
    assert "\x1b" not in capsys.readouterr().out
    assert sheet.read_text(encoding="utf-8-sig").splitlines()[1].startswith("'=1+1")


def test_missing_course_or_records(course, tmp_path, capsys):
    assert main(["results", str(tmp_path / "nope"), "x.json"]) == 1
    assert "course folder not found" in capsys.readouterr().err
    assert main(["results", str(course), str(tmp_path / "x.json")]) == 1
    assert "no records to check" in capsys.readouterr().err


def test_names():
    assert clean_name("  Ada\n Lovelace ") == "Ada Lovelace"
    assert record_filename("../../Ada L.") == "ada-l-record.json"
    assert record_filename("李雷") == "李雷-record.json"
    assert record_filename("") == "student-record.json"
