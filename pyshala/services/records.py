"""Completion records: a student's passing work in a file a teacher can check.

Progress lives in the student's browser, where it can be edited, so a record
isn't trusted. It carries the work itself, and `pyshala results` grades that
again against the course.
"""

import asyncio
import csv
import json
import re
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterable, Optional

from ..models.lesson import Lesson
from ..models.module import Module
from .grading import answer_is_correct
from .local_executor import LocalExecutor

VERSION_KEY = "pyshala_record"
MAX_RECORD_BYTES = 10_000_000

PASSED = "passed"
FAILED = "failed"
NO_WORK = "no saved work"


class RecordError(ValueError):
    """The file isn't a usable record; the message says why."""


@dataclass
class Result:
    """One student's record after grading it again."""

    name: str
    file: str
    statuses: dict[str, str] = field(default_factory=dict)  # lesson id -> status
    details: dict[str, str] = field(default_factory=dict)
    unknown: list[str] = field(default_factory=list)  # lessons not in this course

    @property
    def passed(self) -> int:
        return sum(s == PASSED for s in self.statuses.values())


def clean_name(name: Any) -> str:
    """A name that is safe to print: one line, no control characters."""
    text = "".join(c if c.isprintable() else " " for c in str(name or ""))
    return " ".join(text.split())[:100]


def record_filename(name: str) -> str:
    slug = re.sub(r"[^\w-]+", "-", clean_name(name).lower()).strip("-_")
    return f"{slug or 'student'}-record.json"


def build_record(
    name: str,
    course: str,
    completed: Iterable[str],
    submissions: dict[str, Any],
    drafts: dict[str, Any],
) -> str:
    """The record a student downloads, as JSON text."""
    lessons: dict[str, Any] = {}
    for lesson_id in completed:
        work = submissions.get(lesson_id)
        if not isinstance(work, dict):
            # Completed before passing work was kept: the saved code is the best we have.
            draft = drafts.get(lesson_id)
            work = {"code": draft} if isinstance(draft, str) else {}
        lessons[lesson_id] = work
    return json.dumps(
        {
            VERSION_KEY: 1,
            "name": clean_name(name),
            "course": course,
            "created": datetime.now(timezone.utc).isoformat(timespec="seconds"),
            "lessons": lessons,
        },
        indent=2,
        ensure_ascii=False,
    )


def find_records(paths: Iterable[str | Path]) -> list[Path]:
    """The record files named, and the .json files in any folder named."""
    files: list[Path] = []
    for path in map(Path, paths):
        if path.is_dir():
            files += sorted(path.glob("*.json"))
        else:
            files.append(path)
    return list(dict.fromkeys(files))


def read_record(path: Path) -> dict[str, Any]:
    try:
        if path.stat().st_size > MAX_RECORD_BYTES:
            raise RecordError("too large to be a record")
        data = json.loads(path.read_text(encoding="utf-8-sig"))
    except OSError as e:
        raise RecordError(f"can't read the file ({e.strerror or e})") from e
    except (ValueError, RecursionError) as e:
        if isinstance(e, RecordError):
            raise
        raise RecordError("not a PyShala record (it isn't valid JSON)") from e
    if not isinstance(data, dict) or VERSION_KEY not in data:
        raise RecordError("not a PyShala record")
    if data[VERSION_KEY] != 1:
        raise RecordError("made by a newer PyShala; upgrade to read it")
    if not isinstance(data.get("lessons"), dict):
        raise RecordError("not a PyShala record (it has no lessons)")
    return data


async def _grade(lesson: Lesson, work: Any, executor: LocalExecutor) -> tuple[str, str]:
    work = work if isinstance(work, dict) else {}
    if lesson.lesson_type == "quiz":
        answers = work.get("answers")
        if not isinstance(answers, dict):
            return NO_WORK, ""
        wrong = [
            q.id for q in lesson.questions
            if not answer_is_correct(q, _texts(answers.get(q.id)))
        ]
        return (FAILED, f"wrong answer to {', '.join(wrong)}") if wrong else (PASSED, "")

    code = work.get("code")
    if not isinstance(code, str):
        return NO_WORK, ""
    try:
        results = await executor.run_tests(
            code,
            [tc.to_dict() for tc in lesson.test_cases],
            data_files=lesson.data_files,
            timeout=lesson.timeout,
        )
    except (OSError, ValueError) as e:
        return FAILED, f"could not run: {e}"
    if results.all_passed:
        return PASSED, ""
    first = next(t for t in results.test_results if not t.passed)
    return FAILED, f"fails the test '{first.description}'"


def _texts(value: Any) -> list[str]:
    return [v for v in value if isinstance(v, str)] if isinstance(value, list) else []


async def grade_records(
    records: list[tuple[Path, dict[str, Any]]],
    modules: list[Module],
    executor: Optional[LocalExecutor] = None,
    at_once: int = 4,
) -> list[Result]:
    """Grade every record's work against the course."""
    executor = executor or LocalExecutor()
    lessons = {f"{m.id}/{lesson.id}": lesson for m in modules for lesson in m.lessons}
    limit = asyncio.Semaphore(at_once)

    async def grade(result: Result, lesson_id: str, work: Any) -> None:
        async with limit:
            status, detail = await _grade(lessons[lesson_id], work, executor)
        result.statuses[lesson_id] = status
        if detail:
            result.details[lesson_id] = detail

    results, jobs = [], []
    for path, data in records:
        result = Result(clean_name(data.get("name")) or "(no name)", path.name)
        results.append(result)
        for lesson_id, work in data["lessons"].items():
            if lesson_id in lessons:
                jobs.append(grade(result, lesson_id, work))
            else:
                result.unknown.append(clean_name(lesson_id))
    await asyncio.gather(*jobs)
    return results


def _cell(text: str) -> str:
    """Stop a spreadsheet from running a student's name as a formula."""
    return "'" + text if text[:1] in ("=", "+", "-", "@") else text


def write_csv(path: Path, results: list[Result], modules: list[Module]) -> None:
    lesson_ids = [f"{m.id}/{lesson.id}" for m in modules for lesson in m.lessons]
    # utf-8-sig, so Excel shows accented names correctly
    with open(path, "w", encoding="utf-8-sig", newline="") as f:
        writer = csv.writer(f)
        writer.writerow(["name", "file", "passed", "lessons", *lesson_ids])
        for r in results:
            writer.writerow([
                _cell(r.name), _cell(r.file), r.passed, len(lesson_ids),
                *(r.statuses.get(i, "") for i in lesson_ids),
            ])
