"""Local Python code executor - simpler alternative to Judge0."""

import asyncio
import os
import signal
import subprocess
import sys
import tempfile
from dataclasses import dataclass, field
from typing import Optional

from ..models.lesson import DataFile
from .grading import describe_check_failure, outputs_match, with_check

# Default cap on captured stdout/stderr per stream. Student code that prints
# more than this is stopped, so a runaway print loop cannot exhaust server
# memory before the time limit kicks in.
DEFAULT_MAX_OUTPUT_BYTES = 1_000_000

# Default memory cap for student code (MB). Generous enough for numpy/pandas
# imports, small enough that one submission cannot take the server down.
DEFAULT_MAX_MEMORY_MB = 1024
# Extra processes student code may start (the run itself not counted).
DEFAULT_MAX_PROCESSES = 64

# Largest file student code may write (bytes, POSIX only).
_MAX_FILE_BYTES = 64 * 1024 * 1024

# Environment variables passed through to student code. Everything else,
# including any secrets in the server's environment, is withheld.
_ENV_ALLOWLIST = (
    "PATH", "LANG", "LC_ALL", "LC_CTYPE", "TZ",
    # Windows: needed for the interpreter, sockets and temp files to work.
    "SYSTEMROOT", "SYSTEMDRIVE", "WINDIR", "COMSPEC", "PATHEXT",
    "NUMBER_OF_PROCESSORS", "PROCESSOR_ARCHITECTURE",
)

# How long to keep draining pipes after the student process exits. Leftover
# background processes may hold the pipes open; they are killed afterwards.
_DRAIN_GRACE_SECONDS = 2.0


@dataclass
class ExecutionResult:
    """Result of code execution."""

    stdout: str = ""
    stderr: str = ""
    return_code: int = 0
    timed_out: bool = False
    output_limit_exceeded: bool = False
    timeout_seconds: Optional[float] = None
    output_limit_bytes: Optional[int] = None

    @property
    def is_success(self) -> bool:
        """Check if execution was successful."""
        return (
            self.return_code == 0
            and not self.timed_out
            and not self.output_limit_exceeded
        )

    @property
    def error_message(self) -> str:
        """Get error message if any."""
        if self.timed_out:
            if self.timeout_seconds is not None:
                return (
                    f"Execution timed out after {self.timeout_seconds:g} seconds"
                )
            return "Execution timed out"
        if self.output_limit_exceeded:
            limit = (
                f" ({self.output_limit_bytes:,} bytes)"
                if self.output_limit_bytes
                else ""
            )
            return (
                f"Output limit exceeded{limit}. "
                "Check for an infinite loop that prints."
            )
        if self.stderr:
            return self.stderr
        if self.return_code != 0:
            return f"Process exited with code {self.return_code}"
        return ""


@dataclass
class TestResult:
    """Result of running code against a single test case."""

    test_index: int
    description: str
    passed: bool
    stdin: str = ""
    expected_output: str = ""
    actual_output: str = ""
    error_message: str = ""
    hidden: bool = False


@dataclass
class TestRunResults:
    """Results of running code against all test cases."""

    test_results: list[TestResult] = field(default_factory=list)
    all_passed: bool = False
    total_tests: int = 0
    passed_count: int = 0


def _decode(data: bytes) -> str:
    """Decode process output, normalizing Windows line endings to ``\\n``."""
    return data.decode("utf-8", errors="replace").replace("\r\n", "\n")


def _user_task_count(uid: int) -> Optional[int]:
    """Processes plus threads owned by ``uid`` (Linux), or None if unknown."""
    proc = "/proc"
    if not os.path.isdir(os.path.join(proc, "self", "task")):
        return None
    total = 0
    for entry in os.listdir(proc):
        if not entry.isdigit():
            continue
        try:
            with open(os.path.join(proc, entry, "status"), encoding="ascii", errors="replace") as f:
                owner, threads = None, 1
                for line in f:
                    if line.startswith("Uid:"):
                        owner = int(line.split()[1])
                    elif line.startswith("Threads:"):
                        threads = int(line.split()[1])
        except (OSError, ValueError, IndexError):
            continue
        if owner == uid:
            total += threads
    return total


async def _wait_exit(process: asyncio.subprocess.Process) -> None:
    """Wait until the direct child exits.

    ``Process.wait()`` also waits for the pipes to close (Python 3.12+), which
    never happens while a leftover background process holds them, so poll the
    return code instead.
    """
    while process.returncode is None:
        await asyncio.sleep(0.02)


async def _read_capped(
    stream: asyncio.StreamReader,
    buf: bytearray,
    limit: int,
    overflow: asyncio.Event,
) -> None:
    """Read a stream into ``buf``, stopping once ``limit`` bytes are exceeded."""
    while True:
        chunk = await stream.read(65536)
        if not chunk:
            return
        room = limit - len(buf)
        if room > 0:
            buf += chunk[:room]
        if len(chunk) > room:
            overflow.set()
            return


class _WindowsJob:
    """A Windows Job Object that owns a student process and all its children.

    Processes started inside a job stay in it, so terminating the job reaches
    background processes even after the direct child has exited (which
    ``taskkill /T`` cannot). Best effort: if any call fails, ``create``
    returns None and the caller falls back to ``taskkill``.
    """

    def __init__(self, handle: int, kernel32) -> None:
        self._handle = handle
        self._k32 = kernel32

    @classmethod
    def create(
        cls, pid: int, memory_limit_bytes: int = 0, process_limit: int = 0
    ) -> Optional["_WindowsJob"]:
        if os.name != "nt":
            return None
        try:
            import ctypes
            from ctypes import wintypes

            k32 = ctypes.WinDLL("kernel32", use_last_error=True)
            k32.CreateJobObjectW.restype = wintypes.HANDLE
            k32.CreateJobObjectW.argtypes = [ctypes.c_void_p, wintypes.LPCWSTR]
            k32.OpenProcess.restype = wintypes.HANDLE
            k32.OpenProcess.argtypes = [wintypes.DWORD, wintypes.BOOL, wintypes.DWORD]
            k32.AssignProcessToJobObject.argtypes = [wintypes.HANDLE, wintypes.HANDLE]
            k32.SetInformationJobObject.argtypes = [
                wintypes.HANDLE, ctypes.c_int, ctypes.c_void_p, wintypes.DWORD,
            ]
            k32.TerminateJobObject.argtypes = [wintypes.HANDLE, wintypes.UINT]
            k32.CloseHandle.argtypes = [wintypes.HANDLE]

            class _Basic(ctypes.Structure):
                _fields_ = [
                    ("PerProcessUserTimeLimit", ctypes.c_int64),
                    ("PerJobUserTimeLimit", ctypes.c_int64),
                    ("LimitFlags", wintypes.DWORD),
                    ("MinimumWorkingSetSize", ctypes.c_size_t),
                    ("MaximumWorkingSetSize", ctypes.c_size_t),
                    ("ActiveProcessLimit", wintypes.DWORD),
                    ("Affinity", ctypes.c_size_t),
                    ("PriorityClass", wintypes.DWORD),
                    ("SchedulingClass", wintypes.DWORD),
                ]

            class _IoCounters(ctypes.Structure):
                _fields_ = [
                    (name, ctypes.c_ulonglong)
                    for name in (
                        "ReadOperationCount", "WriteOperationCount",
                        "OtherOperationCount", "ReadTransferCount",
                        "WriteTransferCount", "OtherTransferCount",
                    )
                ]

            class _Extended(ctypes.Structure):
                _fields_ = [
                    ("BasicLimitInformation", _Basic),
                    ("IoInfo", _IoCounters),
                    ("ProcessMemoryLimit", ctypes.c_size_t),
                    ("JobMemoryLimit", ctypes.c_size_t),
                    ("PeakProcessMemoryUsed", ctypes.c_size_t),
                    ("PeakJobMemoryUsed", ctypes.c_size_t),
                ]

            job = k32.CreateJobObjectW(None, None)
            if not job:
                return None
            info = _Extended()
            flags = 0x2000  # JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE
            if memory_limit_bytes > 0:
                flags |= 0x0200  # JOB_OBJECT_LIMIT_JOB_MEMORY
                info.JobMemoryLimit = memory_limit_bytes
            if process_limit > 0:
                flags |= 0x0008  # JOB_OBJECT_LIMIT_ACTIVE_PROCESS
                info.BasicLimitInformation.ActiveProcessLimit = process_limit
            info.BasicLimitInformation.LimitFlags = flags
            ok = k32.SetInformationJobObject(
                job, 9, ctypes.byref(info), ctypes.sizeof(info)
            )
            proc = k32.OpenProcess(0x0101, False, pid)  # SET_QUOTA | TERMINATE
            if not ok or not proc:
                k32.CloseHandle(job)
                return None
            assigned = k32.AssignProcessToJobObject(job, proc)
            k32.CloseHandle(proc)
            if not assigned:
                k32.CloseHandle(job)
                return None
            return cls(job, k32)
        except Exception:
            return None

    def terminate(self) -> None:
        if self._handle:
            self._k32.TerminateJobObject(self._handle, 1)

    def close(self) -> None:
        if self._handle:
            self._k32.CloseHandle(self._handle)
            self._handle = 0


async def _kill_process_tree(
    process: asyncio.subprocess.Process, job: Optional[_WindowsJob] = None
) -> None:
    """Kill a student process and everything it spawned.

    Killing only the direct child is not enough: code under test can start
    subprocesses, and on Windows a venv's ``python.exe`` is a launcher whose
    child is the real interpreter running the student's code.
    """
    if os.name == "nt":
        if job is not None:
            job.terminate()
        if process.returncode is None:
            await asyncio.to_thread(
                subprocess.run,
                ["taskkill", "/F", "/T", "/PID", str(process.pid)],
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
            )
    else:
        # The process was started in its own session, so its pid is the
        # process-group id; this also reaches orphaned grandchildren.
        try:
            os.killpg(process.pid, signal.SIGKILL)
        except (ProcessLookupError, PermissionError, OSError):
            pass
    if process.returncode is None:
        try:
            process.kill()
        except ProcessLookupError:
            pass


class LocalExecutor:
    """Execute Python code locally using subprocess."""

    def __init__(
        self,
        timeout: float = 10.0,
        python_path: Optional[str] = None,
        max_output_bytes: Optional[int] = None,
        max_memory_mb: Optional[int] = None,
        max_concurrent: Optional[int] = None,
        max_processes: Optional[int] = None,
    ):
        """Initialize the local executor.

        Args:
            timeout: Maximum execution time in seconds.
            python_path: Path to Python interpreter. Defaults to the
                ``PYTHON_PATH`` environment variable, then the current
                interpreter.
            max_output_bytes: Maximum captured bytes per output stream.
                Defaults to ``MAX_OUTPUT_BYTES`` or 1,000,000.
            max_memory_mb: Memory cap for student code in MB; 0 disables it.
                Defaults to ``MAX_MEMORY_MB`` or 1024.
            max_concurrent: Most submissions run at once; the rest wait.
                Defaults to ``MAX_CONCURRENT_RUNS`` or the CPU count.
            max_processes: Most extra processes student code may start, which
                stops fork bombs; 0 disables it. Defaults to ``MAX_PROCESSES``
                or 64. Enforced on Windows and Linux (not for root).
        """
        self.timeout = float(os.getenv("MAX_EXECUTION_TIME", str(timeout)))
        self.python_path = (
            python_path or os.getenv("PYTHON_PATH") or sys.executable
        )
        if max_output_bytes is None:
            max_output_bytes = int(
                os.getenv("MAX_OUTPUT_BYTES", str(DEFAULT_MAX_OUTPUT_BYTES))
            )
        self.max_output_bytes = max_output_bytes
        if max_memory_mb is None:
            max_memory_mb = int(
                os.getenv("MAX_MEMORY_MB", str(DEFAULT_MAX_MEMORY_MB))
            )
        self.max_memory_mb = max_memory_mb
        if max_concurrent is None:
            max_concurrent = int(
                os.getenv("MAX_CONCURRENT_RUNS", str(os.cpu_count() or 2))
            )
        self.max_concurrent = max(1, max_concurrent)
        if max_processes is None:
            max_processes = int(
                os.getenv("MAX_PROCESSES", str(DEFAULT_MAX_PROCESSES))
            )
        self.max_processes = max(0, max_processes)
        self._semaphore: Optional[asyncio.Semaphore] = None
        self._semaphore_loop: Optional[asyncio.AbstractEventLoop] = None

    def _get_semaphore(self) -> asyncio.Semaphore:
        """Per-event-loop semaphore limiting concurrent runs."""
        loop = asyncio.get_running_loop()
        if self._semaphore is None or self._semaphore_loop is not loop:
            self._semaphore = asyncio.Semaphore(self.max_concurrent)
            self._semaphore_loop = loop
        return self._semaphore

    def _child_env(self, workdir: str) -> dict[str, str]:
        """Minimal environment for student code: no server secrets."""
        env = {k: os.environ[k] for k in _ENV_ALLOWLIST if k in os.environ}
        env.update(
            {
                "HOME": workdir,
                "USERPROFILE": workdir,
                "TMPDIR": workdir,
                "TEMP": workdir,
                "TMP": workdir,
                "PYTHONIOENCODING": "utf-8",
                "PYTHONDONTWRITEBYTECODE": "1",
                "PYTHONUNBUFFERED": "1",
                "MPLBACKEND": "Agg",
            }
        )
        # Numeric libraries otherwise start a thread per CPU on import, which
        # oversubscribes a shared grader and can hit the process limit.
        for name in (
            "OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS",
            "NUMEXPR_NUM_THREADS", "VECLIB_MAXIMUM_THREADS",
        ):
            env[name] = os.environ.get(name, "1")
        return env

    def _posix_limits(self):
        """Return a preexec function applying resource limits (POSIX)."""
        if os.name == "nt":
            return None
        memory_bytes = self.max_memory_mb * 1024 * 1024
        # RLIMIT_NPROC counts every process and thread of the user, the
        # server's included, so allow the current count plus the budget.
        nproc = 0
        if self.max_processes > 0 and hasattr(os, "getuid") and os.getuid() != 0:
            current = _user_task_count(os.getuid())
            if current is not None:
                nproc = current + self.max_processes

        def apply_limits() -> None:  # runs in the child before exec
            import resource

            def cap(which: int, value: int) -> None:
                try:
                    _soft, hard = resource.getrlimit(which)
                    if hard != resource.RLIM_INFINITY:
                        value = min(value, hard)
                    resource.setrlimit(which, (value, hard))
                except (ValueError, OSError):
                    pass

            if memory_bytes > 0:
                cap(resource.RLIMIT_AS, memory_bytes)
            cap(resource.RLIMIT_FSIZE, _MAX_FILE_BYTES)
            cap(resource.RLIMIT_CORE, 0)
            if nproc:
                cap(resource.RLIMIT_NPROC, nproc)

        return apply_limits

    async def execute(
        self,
        source_code: str,
        stdin: str = "",
        data_files: Optional[list[DataFile]] = None,
        timeout: Optional[float] = None,
    ) -> ExecutionResult:
        """Execute Python code and return the result.

        The time limit covers the whole process tree: on timeout the student
        process and any processes it started are killed.

        Args:
            source_code: Python source code to execute.
            stdin: Standard input for the program.
            data_files: Additional data files to make available.
            timeout: Time limit for this run; defaults to the executor's.

        Returns:
            ExecutionResult object.
        """
        # Create a temporary directory for execution
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmpdir:
            # Write the source code
            script_path = os.path.join(tmpdir, "script.py")
            with open(script_path, "w", encoding="utf-8") as f:
                f.write(source_code)

            # Write any data files
            if data_files:
                for df in data_files:
                    if df.content:
                        file_path = os.path.realpath(
                            os.path.join(tmpdir, df.name)
                        )
                        root = os.path.realpath(tmpdir)
                        if os.path.commonpath([root, file_path]) != root:
                            return ExecutionResult(
                                stderr=(
                                    f"Data file name {df.name!r} points "
                                    "outside the lesson's working directory."
                                ),
                                return_code=-1,
                            )
                        # Ensure parent directory exists (for nested paths like "data/file.csv")
                        file_dir = os.path.dirname(file_path)
                        if file_dir:
                            os.makedirs(file_dir, exist_ok=True)
                        # Write as binary since content is loaded as bytes
                        with open(file_path, "wb") as f:
                            f.write(df.content)

            try:
                async with self._get_semaphore():
                    return await self._run(
                        script_path, stdin, tmpdir, timeout or self.timeout
                    )
            except Exception as e:
                return ExecutionResult(
                    stderr=str(e),
                    return_code=-1,
                )

    async def _run(
        self, script_path: str, stdin: str, cwd: str, timeout: float
    ) -> ExecutionResult:
        """Run a script with a time limit and capped output."""
        group_kwargs: dict = {}
        if os.name == "nt":
            group_kwargs["creationflags"] = subprocess.CREATE_NEW_PROCESS_GROUP
        else:
            group_kwargs["start_new_session"] = True

        env = self._child_env(cwd)
        preexec = self._posix_limits()
        if preexec is not None:
            group_kwargs["preexec_fn"] = preexec

        process = await asyncio.create_subprocess_exec(
            self.python_path,
            script_path,
            stdin=asyncio.subprocess.PIPE,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE,
            cwd=cwd,
            env=env,
            **group_kwargs,
        )
        job = _WindowsJob.create(
            process.pid,
            memory_limit_bytes=self.max_memory_mb * 1024 * 1024,
            # The job also holds the run itself.
            process_limit=self.max_processes + 1 if self.max_processes > 0 else 0,
        )

        overflow = asyncio.Event()
        out_buf = bytearray()
        err_buf = bytearray()
        limit = self.max_output_bytes

        async def feed_stdin() -> None:
            assert process.stdin is not None
            try:
                if stdin:
                    process.stdin.write(stdin.encode("utf-8"))
                    await process.stdin.drain()
            except (BrokenPipeError, ConnectionResetError):
                pass
            finally:
                try:
                    process.stdin.close()
                except Exception:
                    pass

        assert process.stdout is not None and process.stderr is not None
        readers = [
            asyncio.ensure_future(
                _read_capped(process.stdout, out_buf, limit, overflow)
            ),
            asyncio.ensure_future(
                _read_capped(process.stderr, err_buf, limit, overflow)
            ),
        ]
        feeder = asyncio.ensure_future(feed_stdin())
        exited = asyncio.ensure_future(_wait_exit(process))
        overflowed = asyncio.ensure_future(overflow.wait())

        try:
            done, _ = await asyncio.wait(
                {exited, overflowed},
                timeout=timeout,
                return_when=asyncio.FIRST_COMPLETED,
            )
            timed_out = not done
            exceeded = overflow.is_set()

            if timed_out or exceeded:
                await _kill_process_tree(process, job)
                try:
                    await asyncio.wait_for(_wait_exit(process), timeout=5)
                except asyncio.TimeoutError:
                    pass

            # Drain what is left in the pipes, then clean up any background
            # processes the student code left behind.
            await asyncio.wait(readers, timeout=_DRAIN_GRACE_SECONDS)
            await _kill_process_tree(process, job)
            exceeded = overflow.is_set()
        finally:
            if job is not None:
                job.close()
            for task in (*readers, feeder, exited, overflowed):
                if not task.done():
                    task.cancel()
            await asyncio.gather(
                *readers, feeder, exited, overflowed, return_exceptions=True
            )

        return ExecutionResult(
            stdout=_decode(out_buf),
            stderr=_decode(err_buf),
            return_code=-1 if (timed_out or exceeded) else (process.returncode or 0),
            timed_out=timed_out,
            output_limit_exceeded=exceeded and not timed_out,
            timeout_seconds=timeout,
            output_limit_bytes=limit,
        )

    async def run_tests(
        self,
        source_code: str,
        test_cases: list[dict],
        data_files: Optional[list[DataFile]] = None,
        timeout: Optional[float] = None,
    ) -> TestRunResults:
        """Run code against multiple test cases.

        Args:
            source_code: Python source code to execute.
            test_cases: Test case dictionaries (see ``TestCase.to_dict``):
                stdin, expected_output, description, hidden, match,
                ignore_case, ignore_whitespace, check.
            data_files: Additional files to include.
            timeout: Per-run time limit; defaults to the executor's.

        Returns:
            TestRunResults object.
        """
        results = TestRunResults(total_tests=len(test_cases))

        for i, tc in enumerate(test_cases):
            stdin = tc.get("stdin", "") or ""
            expected = tc.get("expected_output", "") or ""
            description = tc.get("description") or f"Test {i + 1}"
            hidden = bool(tc.get("hidden", False))
            check = tc.get("check", "") or ""
            # Without a check, stdout is always compared (a missing
            # expected_output means "prints nothing", as before). With a
            # check, stdout is compared only if an expected_output is given.
            has_expected = not check or expected != ""

            exec_result = await self.execute(
                source_code=with_check(source_code, check),
                stdin=stdin,
                data_files=data_files,
                timeout=timeout,
            )

            output_ok = (not has_expected) or outputs_match(
                exec_result.stdout,
                expected,
                match=tc.get("match", "exact") or "exact",
                ignore_case=bool(tc.get("ignore_case", False)),
                ignore_whitespace=bool(tc.get("ignore_whitespace", False)),
            )
            passed = exec_result.is_success and output_ok

            error_message = ""
            if not passed:
                if (
                    check
                    and exec_result.return_code != 0
                    and not exec_result.timed_out
                    and not exec_result.output_limit_exceeded
                ):
                    error_message = describe_check_failure(exec_result.stderr)
                    if hidden:
                        # Don't reveal the hidden check's code or values.
                        last = exec_result.stderr.strip().splitlines()[-1:] or [""]
                        kind = last[0].split(":", 1)[0].strip() or "Error"
                        error_message = f"A hidden test failed ({kind})."
                else:
                    error_message = exec_result.error_message

            test_result = TestResult(
                test_index=i,
                description=description,
                passed=passed,
                stdin=stdin,
                expected_output=expected if has_expected else "",
                actual_output=exec_result.stdout,
                error_message=error_message,
                hidden=hidden,
            )

            results.test_results.append(test_result)
            if test_result.passed:
                results.passed_count += 1

        results.all_passed = results.passed_count == results.total_tests
        return results


# Global instance
_executor: Optional[LocalExecutor] = None


def get_local_executor() -> LocalExecutor:
    """Get the global local executor instance."""
    global _executor
    if _executor is None:
        _executor = LocalExecutor()
    return _executor
