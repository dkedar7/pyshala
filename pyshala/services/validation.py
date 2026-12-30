"""Validate lesson YAML and report problems authors can act on.

The loader is lenient (a broken lesson should not take a course down), so
everything it would silently skip or coerce is reported here instead, with
the file, the field and what to do about it.
"""

from __future__ import annotations

import difflib
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Optional

import yaml

from ..models.lesson import FALSE_WORDS, MATCH_MODES, TRUE_WORDS, as_flag, as_items, normalize_question

LESSON_KEYS = {
    "title", "description", "order", "type", "instructions",
    "instructions_file", "starter_code", "test_cases", "data_files",
    "questions", "hints", "solution", "timeout", "id",
}
TEST_CASE_KEYS = {
    "description", "stdin", "expected_output", "hidden", "match",
    "ignore_case", "ignore_whitespace", "check",
}
QUESTION_KEYS = {"id", "type", "text", "options", "multi_select", "correct"}
OPTION_KEYS = {"id", "text"}
DATA_FILE_KEYS = {"name", "path"}
MODULE_KEYS = {"name", "description", "order", "lessons", "id"}
# Field names authors often reach for, mapped to the real ones. Used only to
# suggest a fix; the alias itself is still ignored.
FIELD_ALIASES = {
    "question": "text", "prompt": "text",
    "answer": "correct", "answers": "correct", "correct_answer": "correct",
    "correct_answers": "correct", "solution_index": "correct",
    "choices": "options",
    "input": "stdin", "inputs": "stdin",
    "output": "expected_output", "expected": "expected_output",
    "stdout": "expected_output",
    "tests": "test_cases", "cases": "test_cases",
    "name": "title",
    "starter": "starter_code", "template": "starter_code", "code": "starter_code",
    "hint": "hints",
    "time_limit": "timeout",
    "files": "data_files",
}
CONFIG_KEYS = {
    "title", "subtitle", "description", "about_url", "about_text", "icon",
    "show_solutions",
}


@dataclass(frozen=True)
class Issue:
    """A problem found in a course."""

    file: str
    message: str
    severity: str = "error"  # "error" or "warning"
    location: str = ""  # field path ("test_cases[2].match") or "line 12"

    def format(self) -> str:
        where = f" ({self.location})" if self.location else ""
        return f"{self.severity}: {self.file}{where}: {self.message}"


class _Collector:
    def __init__(self, file: str) -> None:
        self.file = file
        self.issues: list[Issue] = []

    def error(self, message: str, location: str = "") -> None:
        self.issues.append(Issue(self.file, message, "error", location))

    def warn(self, message: str, location: str = "") -> None:
        self.issues.append(Issue(self.file, message, "warning", location))

    def unknown_keys(self, data: dict, allowed: set[str], location: str = "") -> None:
        for key in data:
            if key in allowed:
                continue
            alias = FIELD_ALIASES.get(str(key).lower())
            close = (
                [alias] if alias in allowed
                else difflib.get_close_matches(str(key), sorted(allowed), n=1)
            )
            hint = f" Did you mean '{close[0]}'?" if close else ""
            where = f"{location}.{key}" if location else str(key)
            self.warn(f"Unknown field '{key}' is ignored.{hint}", where)


def load_yaml(path: Path, display: str) -> tuple[Any, list[Issue]]:
    """Parse a YAML file, turning syntax errors into issues with a line number."""
    try:
        text = path.read_text(encoding="utf-8")
    except UnicodeDecodeError:
        return None, [Issue(display, "File is not valid UTF-8 text.")]
    except OSError as e:
        return None, [Issue(display, f"Cannot read file: {e.strerror or e}")]
    try:
        return yaml.safe_load(text), []
    except yaml.YAMLError as e:
        mark = getattr(e, "problem_mark", None)
        location = f"line {mark.line + 1}, column {mark.column + 1}" if mark else ""
        problem = getattr(e, "problem", None) or str(e)
        hint = ""
        if "mapping values are not allowed" in str(problem):
            hint = (
                " A value contains ': '; quote it, or use a block (|) for "
                "multi-line text."
            )
        elif "found character '\\t'" in str(problem):
            hint = " YAML does not allow tabs for indentation; use spaces."
        return None, [Issue(display, f"Invalid YAML: {problem}.{hint}", "error", location)]


def _is_text(value: Any) -> bool:
    return isinstance(value, str)


def validate_lesson_data(data: Any, lesson_path: Path, display: str) -> list[Issue]:
    """Validate a parsed lesson file."""
    c = _Collector(display)
    if data is None:
        c.error("Lesson file is empty.")
        return c.issues
    if not isinstance(data, dict):
        c.error("A lesson must be a mapping of fields (title:, instructions:, ...).")
        return c.issues

    c.unknown_keys(data, LESSON_KEYS)

    lesson_type = data.get("type", "code")
    if lesson_type not in ("code", "quiz"):
        c.error(f"type must be 'code' or 'quiz', not {lesson_type!r}.", "type")
        return c.issues

    if not data.get("title"):
        c.warn("No title; the file name will be used.", "title")
    if "order" in data and not isinstance(data["order"], (int, float)):
        c.error("order must be a number.", "order")
    if "timeout" in data:
        t = data["timeout"]
        if not isinstance(t, (int, float)) or isinstance(t, bool) or t <= 0:
            c.error("timeout must be a positive number of seconds.", "timeout")

    instructions_file = data.get("instructions_file")
    if instructions_file:
        if not (lesson_path.parent / str(instructions_file)).is_file():
            c.error(f"instructions_file '{instructions_file}' not found.", "instructions_file")
    elif not data.get("instructions"):
        c.warn("No instructions; students will see an empty lesson.", "instructions")

    hints = data.get("hints")
    if hints is not None and not (
        isinstance(hints, list) and all(_is_text(h) for h in hints)
    ):
        c.error("hints must be a list of text items.", "hints")

    for key in ("starter_code", "solution"):
        if key in data and data[key] is not None and not _is_text(data[key]):
            c.error(f"{key} must be text (use a | block).", key)

    data_files = _listed(data, "data_files", c, "file") or []
    if not isinstance(data_files, list):
        c.error("data_files must be a list.", "data_files")
    else:
        for i, df in enumerate(data_files):
            loc = f"data_files[{i}]"
            if isinstance(df, str) and df:
                df = {"name": df, "path": df}  # short form: same name and path
            if not isinstance(df, dict):
                c.error("Each data file is a file name, or a mapping with name: and path:.", loc)
                continue
            c.unknown_keys(df, DATA_FILE_KEYS, loc)
            if not df.get("name"):
                c.error("Missing name (the file name student code opens).", f"{loc}.name")
            elif ".." in Path(str(df["name"])).parts or Path(str(df["name"])).is_absolute():
                c.error("name must be a relative path inside the lesson.", f"{loc}.name")
            if not df.get("path"):
                c.error("Missing path (where the file is, relative to this lesson).", f"{loc}.path")
            elif not (lesson_path.parent / str(df["path"])).is_file():
                c.error(f"Data file '{df['path']}' not found.", f"{loc}.path")

    if lesson_type == "code":
        _validate_code_lesson(data, c)
    else:
        _validate_quiz_lesson(data, c)
    return c.issues


def _listed(data: dict, key: str, c: _Collector, item: str) -> Any:
    """Return data[key] as a list, warning when a single item lacks its "- "."""
    value = data.get(key)
    if value is None or isinstance(value, list):
        return value
    if isinstance(value, (dict, str)):
        c.warn(
            f"{key} should be a list. This is read as one {item}; "
            f"start it with '- ' to make that explicit.",
            key,
        )
        return [value]
    return value


def _check_flags(data: dict, keys: tuple, c: _Collector, loc: str) -> None:
    """true/false fields: quoted words work but say so; anything else is wrong."""
    for key in keys:
        value = data.get(key)
        if value is None or isinstance(value, bool):
            continue
        where = f"{loc}.{key}" if loc else key
        word = value.strip().lower() if isinstance(value, str) else None
        if word in TRUE_WORDS or word in FALSE_WORDS:
            meaning = "true" if word in TRUE_WORDS else "false"
            c.warn(f"{key} is the text {value!r}, read as {meaning}. Write {meaning} without quotes.", where)
        elif isinstance(value, (int, float)) and value in (0, 1):
            continue
        else:
            c.error(f"{key} must be true or false, not {value!r}.", where)


def _validate_code_lesson(data: dict, c: _Collector) -> None:
    if data.get("questions"):
        c.warn("questions are only used by quiz lessons (add type: quiz).", "questions")
    tests = _listed(data, "test_cases", c, "test")
    if tests is None:
        tests = []
    if not isinstance(tests, list):
        c.error("test_cases must be a list.", "test_cases")
        return
    if not tests:
        c.warn("No test_cases; any submission completes this lesson.", "test_cases")
    for i, tc in enumerate(tests):
        loc = f"test_cases[{i}]"
        if not isinstance(tc, dict):
            c.error("Each test case must be a mapping (expected_output:, stdin:, ...).", loc)
            continue
        c.unknown_keys(tc, TEST_CASE_KEYS, loc)
        _check_flags(tc, ("hidden", "ignore_case", "ignore_whitespace"), c, loc)
        if "expected_output" not in tc and not tc.get("check"):
            c.error("A test needs expected_output, check, or both.", loc)
        for key in ("expected_output", "stdin"):
            value = tc.get(key)
            if value is not None and not _is_text(value):
                c.warn(
                    f"{key} is {type(value).__name__} {value!r}; it is compared as "
                    f"the text {str(value)!r}. Quote it to make that explicit.",
                    f"{loc}.{key}",
                )
        if tc.get("check") is not None and not _is_text(tc.get("check")):
            c.error("check must be Python code as text.", f"{loc}.check")
        elif tc.get("check"):
            try:
                compile(tc["check"], f"{loc}.check", "exec")
            except SyntaxError as e:
                c.error(f"check has a syntax error: {e.msg} (line {e.lineno}).", f"{loc}.check")
        match = str(tc.get("match", "exact")).lower()
        if match not in MATCH_MODES:
            c.error(
                f"match must be one of {', '.join(MATCH_MODES)}, not {tc.get('match')!r}.",
                f"{loc}.match",
            )
        elif match == "regex":
            try:
                re.compile(str(tc.get("expected_output", "")))
            except re.error as e:
                c.error(f"expected_output is not a valid regex: {e}.", f"{loc}.expected_output")


def _validate_quiz_lesson(data: dict, c: _Collector) -> None:
    if data.get("test_cases"):
        c.warn("test_cases are ignored in quiz lessons.", "test_cases")
    questions = _listed(data, "questions", c, "question")
    if not isinstance(questions, list) or not questions:
        c.error("A quiz needs a non-empty questions list.", "questions")
        return
    seen: set[str] = set()
    for i, q in enumerate(questions):
        loc = f"questions[{i}]"
        if not isinstance(q, dict):
            c.error("Each question must be a mapping (id:, type:, text:, ...).", loc)
            continue
        c.unknown_keys(q, QUESTION_KEYS, loc)
        _check_flags(q, ("multi_select",), c, loc)
        q = normalize_question(q, i)
        qid = str(q["id"])
        if qid in seen:
            c.error(f"Duplicate question id '{qid}'.", f"{loc}.id")
        seen.add(qid)
        if not q.get("text"):
            c.error("Missing text (the question itself).", f"{loc}.text")
        qtype = q["type"]
        correct = q.get("correct")
        correct_list = correct if isinstance(correct, list) else ([] if correct is None else [correct])
        if not correct_list:
            c.error("Missing correct answer(s).", f"{loc}.correct")
        if qtype == "mcq":
            options = q.get("options")
            if not isinstance(options, list) or len(options) < 2:
                c.error("An mcq question needs at least two options.", f"{loc}.options")
                continue
            ids = []
            for j, opt in enumerate(options):
                if not isinstance(opt, dict) or "id" not in opt:
                    c.error(
                        "Each option is either plain text or a mapping with id: and text:.",
                        f"{loc}.options[{j}]",
                    )
                    continue
                c.unknown_keys(opt, OPTION_KEYS, f"{loc}.options[{j}]")
                ids.append(str(opt["id"]))
            dupes = {x for x in ids if ids.count(x) > 1}
            if dupes:
                c.error(f"Duplicate option ids: {', '.join(sorted(dupes))}.", f"{loc}.options")
            missing = [str(x) for x in correct_list if str(x) not in ids]
            if missing:
                c.error(
                    f"correct refers to unknown option(s): {', '.join(missing)}. "
                    f"Use an option's id ({', '.join(ids)}) or its exact text.",
                    f"{loc}.correct",
                )
            if len(correct_list) > 1 and not as_flag(q.get("multi_select")):
                c.error(
                    "Several correct options but multi_select is false; "
                    "students could never answer this. Remove multi_select: false.",
                    f"{loc}.multi_select",
                )
        elif qtype == "text":
            if q.get("options"):
                c.warn("options are ignored for text questions.", f"{loc}.options")
        else:
            c.error(
                f"Question type must be 'mcq' (multiple choice) or 'text', not {q.get('type')!r}.",
                f"{loc}.type",
            )


def validate_module_data(data: Any, module_dir: Path, display: str) -> list[Issue]:
    c = _Collector(display)
    if data is None:
        return c.issues
    if not isinstance(data, dict):
        c.error("module.yaml must be a mapping (name:, description:, lessons:).")
        return c.issues
    c.unknown_keys(data, MODULE_KEYS)
    lessons = _listed(data, "lessons", c, "lesson file")
    if lessons is not None:
        if not isinstance(lessons, list):
            c.error("lessons must be a list of lesson file names.", "lessons")
        else:
            for i, name in enumerate(lessons):
                if not (module_dir / str(name)).is_file():
                    c.error(f"Lesson file '{name}' not found.", f"lessons[{i}]")
            listed = {str(n) for n in lessons}
            for f in sorted(module_dir.glob("*.yaml")):
                if f.name != "module.yaml" and f.name not in listed:
                    c.warn(
                        f"{f.name} is not listed in lessons, so it is not shown.",
                        "lessons",
                    )
    return c.issues


def validate_course(lessons_path: str | Path) -> list[Issue]:
    """Validate a whole course directory."""
    root = Path(lessons_path)
    issues: list[Issue] = []

    def rel(p: Path) -> str:
        try:
            return p.relative_to(root).as_posix()
        except ValueError:
            return str(p)

    if not root.is_dir():
        return [Issue(str(root), "Lessons folder not found.")]

    config = root / "config.yaml"
    if config.is_file():
        data, errs = load_yaml(config, rel(config))
        issues += errs
        if isinstance(data, dict):
            c = _Collector(rel(config))
            c.unknown_keys(data, CONFIG_KEYS)
            issues += c.issues

    module_dirs = [
        d for d in sorted(root.iterdir()) if d.is_dir() and not d.name.startswith(".")
    ]
    stray = [f for f in root.glob("*.yaml") if f.name != "config.yaml"]
    for f in stray:
        issues.append(Issue(
            rel(f),
            "Lesson files must be inside a module folder "
            "(lessons/<module>/<lesson>.yaml); this one is not shown.",
            "warning",
        ))

    lesson_count = 0
    unreadable = 0
    for module_dir in module_dirs:
        module_file = module_dir / "module.yaml"
        listed: Optional[list] = None
        if module_file.is_file():
            data, errs = load_yaml(module_file, rel(module_file))
            issues += errs
            if not errs:
                issues += validate_module_data(data, module_dir, rel(module_file))
                if isinstance(data, dict) and isinstance(data.get("lessons"), (list, str)):
                    listed = as_items(data["lessons"])
        if listed is not None:
            files = [module_dir / str(n) for n in listed if (module_dir / str(n)).is_file()]
        else:
            files = sorted(f for f in module_dir.glob("*.yaml") if f.name != "module.yaml")
        yml = sorted(module_dir.glob("*.yml"))
        for f in yml:
            issues.append(Issue(rel(f), "Use the .yaml extension; .yml files are not loaded.", "warning"))
        for f in files:
            data, errs = load_yaml(f, rel(f))
            issues += errs
            if not errs:
                issues += validate_lesson_data(data, f, rel(f))
                lesson_count += 1
            else:
                unreadable += 1
    if lesson_count == 0 and unreadable == 0:
        if stray or (root / "module.yaml").is_file():
            issues.append(Issue(
                str(root),
                "This looks like a module folder, not a course. Pass the folder "
                f"that contains it: `pyshala validate {root.resolve().parent}`.",
            ))
        else:
            issues.append(Issue(
                str(root),
                "No lessons found. Expected lessons/<module>/<lesson>.yaml "
                "(run `pyshala new <folder>` for a working example).",
            ))
    return issues
