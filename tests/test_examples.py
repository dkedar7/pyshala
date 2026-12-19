"""Every course shipped in the repo must be valid and solvable."""

from pathlib import Path

import pytest

from pyshala.cli import main

ROOT = Path(__file__).resolve().parent.parent
COURSES = sorted(p for p in (ROOT / "examples").iterdir() if p.is_dir()) if (ROOT / "examples").is_dir() else []
COURSES += [ROOT / "lessons", ROOT / "pyshala" / "templates" / "starter"]


@pytest.mark.parametrize("course", COURSES, ids=lambda p: p.name)
def test_course_validates_strictly(course, capsys):
    code = main(["validate", str(course), "--check-solutions", "--strict"])
    out = capsys.readouterr().out
    assert code == 0, out
