"""The Reflex app must compile with the installed Reflex version.

Runs in a subprocess so Reflex's global app state does not leak into other
tests. Catches invalid component props and Var type errors that unit tests
of the services would miss.
"""

import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

SCRIPT = """
import pyshala.pyshala as m
m.app._compile(dry_run=True)
print("COMPILED")
"""


def test_app_compiles(tmp_path):
    env = {**os.environ, "LESSONS_PATH": str(ROOT / "lessons"), "REFLEX_TELEMETRY_ENABLED": "false"}
    result = subprocess.run(
        [sys.executable, "-c", SCRIPT],
        cwd=ROOT,
        env=env,
        capture_output=True,
        text=True,
        timeout=300,
    )
    assert "COMPILED" in result.stdout, result.stdout[-3000:] + result.stderr[-3000:]
