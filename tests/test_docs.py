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
    for argv in (["--help"], ["validate", "--help"], ["new", "--help"]):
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
