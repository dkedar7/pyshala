"""Regression tests for execution isolation and grading integrity (M1)."""

import asyncio
import os
import sys
import time

import pytest

from pyshala.models.lesson import DataFile
from pyshala.services.local_executor import LocalExecutor


async def test_server_secrets_are_not_visible(monkeypatch):
    monkeypatch.setenv("PYSHALA_TEST_SECRET", "hunter2")
    executor = LocalExecutor(timeout=10)
    result = await executor.execute(
        "import os; print(os.environ.get('PYSHALA_TEST_SECRET', 'absent'))"
    )
    assert result.is_success, result.stderr
    assert result.stdout.strip() == "absent"


async def test_home_and_temp_point_at_workdir():
    executor = LocalExecutor(timeout=10)
    result = await executor.execute(
        "import os, tempfile; "
        "print(os.path.realpath(os.getcwd()) == "
        "os.path.realpath(os.path.expanduser('~')) == "
        "os.path.realpath(tempfile.gettempdir()))"
    )
    assert result.is_success, result.stderr
    assert result.stdout.strip() == "True"


async def test_memory_limit_is_enforced():
    executor = LocalExecutor(timeout=20, max_memory_mb=200)
    result = await executor.execute("x = bytearray(600 * 1024 * 1024)\nprint('allocated')")
    assert not result.is_success
    assert "allocated" not in result.stdout


async def test_memory_limit_allows_normal_code():
    executor = LocalExecutor(timeout=20, max_memory_mb=200)
    result = await executor.execute("x = bytearray(20 * 1024 * 1024)\nprint(len(x))")
    assert result.is_success, result.stderr


async def test_concurrent_runs_are_capped():
    executor = LocalExecutor(timeout=20, max_concurrent=1)
    start = time.monotonic()
    results = await asyncio.gather(
        executor.execute("import time; time.sleep(1)"),
        executor.execute("import time; time.sleep(1)"),
    )
    assert all(r.is_success for r in results)
    assert time.monotonic() - start >= 1.9


async def test_data_file_cannot_escape_workdir(tmp_path):
    executor = LocalExecutor(timeout=10)
    df = DataFile(name="../escape.txt", path="x", content=b"pwned")
    result = await executor.execute("print('hi')", data_files=[df])
    assert not result.is_success
    assert "outside" in result.stderr


async def test_nested_data_file_still_works():
    executor = LocalExecutor(timeout=10)
    df = DataFile(name="data/in.txt", path="x", content=b"hello")
    result = await executor.execute(
        "print(open('data/in.txt').read())", data_files=[df]
    )
    assert result.is_success, result.stderr
    assert result.stdout.strip() == "hello"


def test_hidden_tests_not_in_client_state():
    """Test inputs/outputs must not be Reflex state (synced to the browser)."""
    from pyshala.state.app_state import AppState

    fields = set(AppState.get_fields())
    assert "current_lesson_test_cases" not in fields
    # Flags only; revealed_solution is filled on request, when allowed.
    allowed = {"solution_mode", "solution_available", "revealed_solution"}
    leaky = [
        name for name in fields - allowed
        if "expected" in name or name.endswith("_test_cases") or "solution" in name
    ]
    assert leaky == []


SPAWN_MANY = """
import subprocess, sys
started = 0
children = []
for _ in range(30):
    try:
        children.append(subprocess.Popen([sys.executable, '-c', 'import time; time.sleep(3)']))
        started += 1
    except OSError:
        break
print('started', started)
"""


@pytest.mark.skipif(
    sys.platform == "darwin" or (hasattr(os, "getuid") and os.getuid() == 0),
    reason="process limit is enforced on Windows and on Linux for non-root users",
)
async def test_process_limit_stops_fork_bombs():
    """Regression: student code could start processes without limit."""
    executor = LocalExecutor(timeout=20, max_processes=5)
    result = await executor.execute(SPAWN_MANY)
    started = int(result.stdout.split()[-1])
    assert 1 <= started <= 5, result.stdout + result.stderr


async def test_process_limit_allows_a_few_children():
    executor = LocalExecutor(timeout=20)
    result = await executor.execute(
        "import subprocess, sys\n"
        "print(subprocess.run([sys.executable, '-c', 'print(42)'], "
        "capture_output=True, text=True).stdout.strip())"
    )
    assert result.is_success, result.stderr
    assert result.stdout.strip() == "42"


def test_process_limit_setting(monkeypatch):
    monkeypatch.setenv("MAX_PROCESSES", "7")
    assert LocalExecutor().max_processes == 7
    assert LocalExecutor(max_processes=0).max_processes == 0


async def test_numeric_thread_pools_default_to_one_thread():
    executor = LocalExecutor(timeout=10)
    result = await executor.execute("import os; print(os.environ['OPENBLAS_NUM_THREADS'], os.environ['OMP_NUM_THREADS'])")
    assert result.stdout.split() == ["1", "1"], result.stderr
