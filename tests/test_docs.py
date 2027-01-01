"""Keep the docs honest: flags they mention must exist, examples must work."""

import re
from pathlib import Path

import pytest

from pyshala.cli import main

ROOT = Path(__file__).resolve().parent.parent
DOC_FILES = [
    ROOT / "README.md",
    ROOT / "LESSONS.md",
    *sorted((ROOT / "docs").rglob("*.md")),
    *sorted((ROOT / "docs").rglob("*.txt")),
]
OTHER_TOOLS = re.compile(r"^\s*(\$ )?(docker|pip|uv|git|curl|python|pipx|mkdocs|reflex|gh)\b")


def _help(argv, capsys) -> str:
    with pytest.raises(SystemExit):
        main(argv)
    return capsys.readouterr().out


def test_documented_cli_flags_exist(capsys):
    known = set()
    for argv in (["--help"], ["validate", "--help"], ["new", "--help"], ["import", "--help"], ["results", "--help"]):
        known |= set(re.findall(r"--[a-z][a-z-]*", _help(argv, capsys)))

    bad = []
    for path in DOC_FILES:
        for lineno, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
            # Command lines (`pyshala ...`) and option tables (| `--flag` |)
            invokes = re.search(r"(^|[\s\"'`/])pyshala[\"']?(,|\s|$)", line) and not OTHER_TOOLS.match(line)
            if invokes or re.match(r"\s*\|\s*`--", line):
                for flag in re.findall(r"(?<![\w-])--[a-z][a-z-]*", line):
                    if flag not in known:
                        bad.append(f"{path.relative_to(ROOT)}:{lineno}: {flag}")
    assert bad == [], "Docs mention CLI flags that don't exist:\n" + "\n".join(bad)


def test_screenshots_referenced_by_docs_are_generated():
    """Every docs screenshot must be produced by the browser tests or gallery script."""
    produced = set(re.findall(r'shots / "([\w.-]+\.png)"', (ROOT / "tests/e2e/test_student_flow.py").read_text()))
    gallery_script = ROOT / "scripts" / "gallery_screenshots.py"
    gallery_text = gallery_script.read_text() if gallery_script.exists() else ""
    missing = []
    for path in DOC_FILES:
        for name in re.findall(r"assets/screenshots/([\w.-]+\.png)", path.read_text(encoding="utf-8")):
            if name not in produced:
                missing.append(f"{path.relative_to(ROOT)}: screenshots/{name}")
        for name in re.findall(r"assets/gallery/([\w.-]+)-(?:home|lesson)\.png", path.read_text(encoding="utf-8")):
            if f'"{name}"' not in gallery_text:
                missing.append(f"{path.relative_to(ROOT)}: gallery/{name}")
    assert missing == []


LESSON_FIELDS = {"test_cases", "questions", "starter_code", "instructions", "solution"}


def _yaml_blocks(path: Path):
    """Yield (line, text) for each ```yaml fence, de-indented (works inside tabs)."""
    lines = path.read_text(encoding="utf-8").splitlines()
    i = 0
    while i < len(lines):
        m = re.match(r"^(\s*)```ya?ml\b", lines[i])
        if m:
            indent, start = m.group(1), i + 1
            j = start
            while j < len(lines) and lines[j].strip() != "```":
                j += 1
            yield start + 1, "\n".join(line[len(indent):] for line in lines[start:j])
            i = j
        i += 1


def _lesson_blocks():
    import yaml

    for path in DOC_FILES:
        for line, text in _yaml_blocks(path):
            data = yaml.safe_load(text)
            if isinstance(data, dict) and LESSON_FIELDS & set(data):
                yield pytest.param(text, data, id=f"{path.relative_to(ROOT).as_posix()}:{line}")


@pytest.mark.parametrize(("text", "data"), list(_lesson_blocks()))
def test_documented_lesson_yaml_is_valid(text, data, tmp_path):
    """A lesson snippet in the docs must have no errors, and its solution must pass."""
    import asyncio

    from pyshala.cli import _check_solutions
    from pyshala.services.validation import validate_course

    lesson = tmp_path / "course" / "mod" / "01_lesson.yaml"
    lesson.parent.mkdir(parents=True)
    lesson.write_text(text, encoding="utf-8")
    # A snippet can't ship the files it points to; stand them in.
    referenced = [data.get("instructions_file")] + [
        f.get("path") for f in data.get("data_files") or [] if isinstance(f, dict)
    ]
    for name in filter(None, referenced):
        (lesson.parent / name).parent.mkdir(parents=True, exist_ok=True)
        (lesson.parent / name).write_text("placeholder\n", encoding="utf-8")
    errors = [i for i in validate_course(lesson.parent.parent) if i.severity == "error"]
    assert not errors, errors
    if data.get("solution") and data.get("test_cases") and data.get("type", "code") == "code":
        failures = asyncio.run(_check_solutions(str(lesson.parent.parent)))
        assert not [i for i in failures if i.severity == "error"], failures


def test_docs_contain_lesson_examples():
    assert len(list(_lesson_blocks())) >= 5
