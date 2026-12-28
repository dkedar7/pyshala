"""Tests for the PyShala application class."""

import sys
import tempfile
from pathlib import Path

import pytest

from pyshala import PyShala, create_app, __version__


class TestPyShalaInit:
    """Tests for PyShala initialization."""

    def test_default_initialization(self, tmp_path):
        # Create a lessons directory
        lessons_dir = tmp_path / "lessons"
        lessons_dir.mkdir()

        app = PyShala(lessons_path=str(lessons_dir))

        assert app.lessons_path == str(lessons_dir)
        assert app.host == "0.0.0.0"
        assert app.port == 3000
        assert app.backend_port == 8000
        assert app.max_execution_time == 10.0
        assert app.python_path == sys.executable
        assert app.loglevel == "info"

    def test_custom_configuration(self, tmp_path):
        lessons_dir = tmp_path / "lessons"
        lessons_dir.mkdir()

        app = PyShala(
            lessons_path=str(lessons_dir),
            host="127.0.0.1",
            port=8080,
            backend_port=9000,
            max_execution_time=30.0,
            python_path="/custom/python",
            loglevel="debug",
        )

        assert app.host == "127.0.0.1"
        assert app.port == 8080
        assert app.backend_port == 9000
        assert app.max_execution_time == 30.0
        assert app.python_path == "/custom/python"
        assert app.loglevel == "debug"

    def test_lessons_path_resolved(self, tmp_path):
        lessons_dir = tmp_path / "lessons"
        lessons_dir.mkdir()

        # Use relative-style path
        app = PyShala(lessons_path=str(lessons_dir))

        # Should be resolved to absolute path
        assert Path(app.lessons_path).is_absolute()

    def test_invalid_lessons_path_raises(self):
        with pytest.raises(ValueError, match="does not exist"):
            PyShala(lessons_path="/nonexistent/path/to/lessons")


class TestCreateApp:
    """Tests for the create_app convenience function."""

    def test_create_app_default(self, tmp_path):
        lessons_dir = tmp_path / "lessons"
        lessons_dir.mkdir()

        app = create_app(lessons_path=str(lessons_dir))

        assert isinstance(app, PyShala)
        assert app.lessons_path == str(lessons_dir)

    def test_create_app_with_kwargs(self, tmp_path):
        lessons_dir = tmp_path / "lessons"
        lessons_dir.mkdir()

        app = create_app(
            lessons_path=str(lessons_dir),
            port=8080,
            max_execution_time=20.0,
        )

        assert app.port == 8080
        assert app.max_execution_time == 20.0


class TestEnvironmentSetup:
    """Tests for environment variable setup."""

    def test_setup_environment(self, tmp_path, monkeypatch):
        monkeypatch.setenv("PYSHALA_HOME", str(tmp_path / "home"))
        lessons_dir = tmp_path / "lessons"
        lessons_dir.mkdir()

        app = PyShala(
            lessons_path=str(lessons_dir),
            max_execution_time=15.0,
            python_path="/usr/bin/python3",
        )

        env = app._setup_environment()

        assert env["LESSONS_PATH"] == str(lessons_dir)
        assert env["MAX_EXECUTION_TIME"] == "15.0"
        assert env["PYTHON_PATH"] == "/usr/bin/python3"


class TestSecretKey:
    """Reflex sessions survive restarts: the key is kept, not regenerated."""

    def _env(self, tmp_path, monkeypatch, **extra):
        monkeypatch.setenv("PYSHALA_HOME", str(tmp_path / "home"))
        monkeypatch.delenv("REFLEX_SECRET_KEY", raising=False)
        for k, v in extra.items():
            monkeypatch.setenv(k, v)
        (tmp_path / "lessons").mkdir(exist_ok=True)
        return PyShala(lessons_path=str(tmp_path / "lessons"))._setup_environment()

    def test_key_is_created_once_and_reused(self, tmp_path, monkeypatch):
        first = self._env(tmp_path, monkeypatch)["REFLEX_SECRET_KEY"]
        second = self._env(tmp_path, monkeypatch)["REFLEX_SECRET_KEY"]
        assert len(first) == 64 and first == second
        key_file = tmp_path / "home" / "secret_key"
        assert key_file.read_text() == first
        if sys.platform != "win32":
            assert key_file.stat().st_mode & 0o077 == 0

    def test_explicit_key_wins_and_nothing_is_written(self, tmp_path, monkeypatch):
        mine = "k" * 40
        env = self._env(tmp_path, monkeypatch, REFLEX_SECRET_KEY=mine)
        assert env["REFLEX_SECRET_KEY"] == mine
        assert not (tmp_path / "home" / "secret_key").exists()

    def test_short_or_corrupt_key_file_is_replaced(self, tmp_path, monkeypatch):
        (tmp_path / "home").mkdir()
        (tmp_path / "home" / "secret_key").write_text("short")
        key = self._env(tmp_path, monkeypatch)["REFLEX_SECRET_KEY"]
        assert len(key) == 64

    def test_unwritable_home_falls_back_to_reflex(self, tmp_path, monkeypatch):
        blocker = tmp_path / "file"
        blocker.write_text("")
        monkeypatch.setenv("PYSHALA_HOME", str(blocker / "home"))  # parent is a file
        monkeypatch.delenv("REFLEX_SECRET_KEY", raising=False)
        (tmp_path / "lessons").mkdir()
        env = PyShala(lessons_path=str(tmp_path / "lessons"))._setup_environment()
        assert "REFLEX_SECRET_KEY" not in env


def test_sample_course_is_found_from_a_source_checkout():
    from pyshala.app import bundled_lessons_path

    sample = bundled_lessons_path()
    assert sample is not None and any(sample.glob("*/*.yaml"))


class TestVersion:
    """Tests for package version."""

    def test_version_defined(self):
        assert __version__ is not None
        assert isinstance(__version__, str)

    def test_version_format(self):
        # Should be semver-like format
        parts = __version__.split(".")
        assert len(parts) >= 2
        assert all(part.isdigit() for part in parts[:2])


class TestZeroConfig:
    """Regression tests: `pip install pyshala && pyshala` must work anywhere."""

    def test_falls_back_to_sample_lessons(self, tmp_path, monkeypatch):
        sample = tmp_path / "sample_lessons"
        sample.mkdir()
        monkeypatch.chdir(tmp_path)
        monkeypatch.setattr("pyshala.app.bundled_lessons_path", lambda: sample)

        app = PyShala()

        assert app.using_sample_lessons
        assert app.lessons_path == str(sample.resolve())

    def test_prefers_local_lessons_dir(self, tmp_path, monkeypatch):
        (tmp_path / "lessons").mkdir()
        sample = tmp_path / "sample_lessons"
        sample.mkdir()
        monkeypatch.chdir(tmp_path)
        monkeypatch.setattr("pyshala.app.bundled_lessons_path", lambda: sample)

        app = PyShala()

        assert not app.using_sample_lessons
        assert app.lessons_path == str((tmp_path / "lessons").resolve())

    def test_explicit_missing_path_still_errors(self, tmp_path, monkeypatch):
        monkeypatch.setattr(
            "pyshala.app.bundled_lessons_path", lambda: tmp_path
        )
        with pytest.raises(ValueError, match="does not exist"):
            PyShala(lessons_path=str(tmp_path / "missing"))

    def test_file_instead_of_directory_errors(self, tmp_path):
        f = tmp_path / "lesson.yaml"
        f.write_text("title: x")
        with pytest.raises(ValueError, match="not a directory"):
            PyShala(lessons_path=str(f))


    def test_lesson_file_points_to_course_folder(self, tmp_path):
        course = tmp_path / "course"
        (course / "mod").mkdir(parents=True)
        (course / "config.yaml").write_text("title: C")
        lesson = course / "mod" / "01.yaml"
        lesson.write_text("title: x")
        with pytest.raises(ValueError, match="not a directory") as e:
            PyShala(lessons_path=str(lesson))
        assert f"pyshala {course.resolve()}" in str(e.value)
        with pytest.raises(ValueError) as e:
            PyShala(lessons_path=str(course / "config.yaml"))
        assert f"pyshala {course.resolve()}" in str(e.value)

    def test_module_folder_points_to_course_folder(self, tmp_path):
        mod = tmp_path / "course" / "mod"
        mod.mkdir(parents=True)
        (mod / "01.yaml").write_text("title: x")
        with pytest.raises(ValueError, match="looks like a module folder") as e:
            PyShala(lessons_path=str(mod))
        assert f"pyshala {mod.parent.resolve()}" in str(e.value)
        # A real course (lessons inside module folders) is accepted.
        PyShala(lessons_path=str(mod.parent))

class TestWorkspace:
    """Regression tests: Reflex must run from a dir that has rxconfig.py."""

    def test_installed_package_gets_workspace(self, tmp_path, monkeypatch):
        pkg = tmp_path / "site-packages" / "pyshala"
        (pkg / "_app" / "assets").mkdir(parents=True)
        (pkg / "_app" / "rxconfig.py").write_text("config = None\n")
        (pkg / "_app" / "assets" / "favicon.ico").write_bytes(b"ico")
        home = tmp_path / "home"
        monkeypatch.setenv("PYSHALA_HOME", str(home))
        lessons = tmp_path / "lessons"
        lessons.mkdir()

        app = PyShala(lessons_path=str(lessons))
        monkeypatch.setattr(app, "_get_pyshala_dir", lambda: pkg)
        workspace = app._prepare_workspace()

        assert workspace == home / "app"
        assert (workspace / "rxconfig.py").read_text() == "config = None\n"
        assert (workspace / "assets" / "favicon.ico").read_bytes() == b"ico"
        # Idempotent: a second start reuses the workspace.
        assert app._prepare_workspace() == workspace

    def test_source_checkout_uses_repo_root(self, tmp_path):
        lessons = tmp_path / "lessons"
        lessons.mkdir()
        app = PyShala(lessons_path=str(lessons))
        repo_root = Path(__file__).resolve().parent.parent
        assert app._prepare_workspace() == repo_root

    def test_run_uses_workspace_as_cwd(self, tmp_path, monkeypatch):
        from unittest.mock import patch

        lessons = tmp_path / "lessons"
        lessons.mkdir()
        app = PyShala(lessons_path=str(lessons))
        monkeypatch.setattr(app, "_prepare_workspace", lambda: tmp_path)
        with patch("pyshala.app.subprocess.run") as run:
            app.run()
        assert run.call_args.kwargs["cwd"] == tmp_path
        assert run.call_args.args[0][1:4] == ["-m", "reflex", "run"]


class TestPackaging:
    """Regression tests for what the wheel needs to ship."""

    def test_version_matches_pyproject(self):
        try:
            import tomllib
        except ModuleNotFoundError:  # Python 3.10
            pytest.skip("tomllib needs Python 3.11+")
        root = Path(__file__).resolve().parent.parent
        data = tomllib.loads((root / "pyproject.toml").read_text())
        assert __version__ == data["project"]["version"]

    def test_wheel_force_includes_runtime_files(self):
        try:
            import tomllib
        except ModuleNotFoundError:
            pytest.skip("tomllib needs Python 3.11+")
        root = Path(__file__).resolve().parent.parent
        data = tomllib.loads((root / "pyproject.toml").read_text())
        wheel = data["tool"]["hatch"]["build"]["targets"]["wheel"]
        assert wheel["force-include"]["rxconfig.py"] == "pyshala/_app/rxconfig.py"
        assert wheel["force-include"]["lessons"] == "pyshala/sample_lessons"
        for src in wheel["force-include"]:
            assert (root / src).exists(), src


class TestRunExitCode:
    def test_run_returns_reflex_exit_code(self, tmp_path, monkeypatch):
        """Regression: a Reflex crash must not look like a clean exit."""
        from unittest.mock import MagicMock, patch

        lessons = tmp_path / "lessons"
        lessons.mkdir()
        app = PyShala(lessons_path=str(lessons))
        monkeypatch.setattr(app, "_prepare_workspace", lambda: tmp_path)
        with patch("pyshala.app.subprocess.run", return_value=MagicMock(returncode=3)):
            assert app.run() == 3

    def test_declared_dependencies_cover_imports(self):
        """Regression: pydantic was imported but not declared (fresh installs crashed)."""
        try:
            import tomllib
        except ModuleNotFoundError:
            pytest.skip("tomllib needs Python 3.11+")
        import ast
        import re
        import sys as _sys

        root = Path(__file__).resolve().parent.parent
        data = tomllib.loads((root / "pyproject.toml").read_text())
        declared = {
            re.split(r"[<>=!\[ ;]", dep, maxsplit=1)[0].lower().replace("-", "_")
            for dep in data["project"]["dependencies"]
        }
        import_names = {"pyyaml": "yaml"}
        provided = {import_names.get(d, d) for d in declared}
        third_party = set()
        for path in (root / "pyshala").rglob("*.py"):
            for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
                if isinstance(node, ast.Import):
                    names = [a.name for a in node.names]
                elif isinstance(node, ast.ImportFrom) and node.level == 0 and node.module:
                    names = [node.module]
                else:
                    continue
                for name in names:
                    top = name.split(".")[0]
                    if top not in _sys.stdlib_module_names and top != "pyshala":
                        third_party.add(top)
        assert third_party <= provided, third_party - provided


class TestPorts:
    """A busy port must give a clear message before the slow startup begins."""

    @staticmethod
    def _listen():
        import socket

        sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        sock.bind(("127.0.0.1", 0))
        sock.listen()
        return sock, sock.getsockname()[1]

    @staticmethod
    def _app(tmp_path, **kwargs):
        lessons = tmp_path / "lessons"
        lessons.mkdir(exist_ok=True)
        return PyShala(lessons_path=str(lessons), host="127.0.0.1", **kwargs)

    def test_busy_explicit_port_fails_with_a_suggestion(self, tmp_path):
        sock, port = self._listen()
        with sock:
            app = self._app(tmp_path, port=port, backend_port=port + 1000 if port < 60000 else port - 1000)
            with pytest.raises(RuntimeError, match=f"Frontend port {port} is already in use") as e:
                app._choose_ports()
            assert "--port " in str(e.value)

    def test_busy_default_port_moves_to_a_free_one(self, tmp_path, monkeypatch, capsys):
        import pyshala.app as app_module

        sock, port = self._listen()
        with sock:
            monkeypatch.setattr(app_module, "DEFAULT_PORT", port)
            app = self._app(tmp_path)
            app._choose_ports()
            assert app.port != port and not app_module.port_in_use("127.0.0.1", app.port)
            assert f"Port {port} is busy" in capsys.readouterr().out

    def test_backend_port_named_in_api_url_is_not_moved(self, tmp_path, monkeypatch):
        import pyshala.app as app_module

        sock, port = self._listen()
        with sock:
            monkeypatch.setattr(app_module, "DEFAULT_BACKEND_PORT", port)
            app = self._app(tmp_path, api_url=f"http://10.0.0.5:{port}")
            with pytest.raises(RuntimeError, match=f"Backend port {port} is already in use"):
                app._choose_ports()

    def test_same_port_for_both_is_refused(self, tmp_path):
        app = self._app(tmp_path, port=5005, backend_port=5005)
        with pytest.raises(RuntimeError, match="can't share port 5005"):
            app._choose_ports()

    def test_run_checks_ports_before_starting_reflex(self, tmp_path):
        from unittest.mock import patch

        sock, port = self._listen()
        with sock:
            app = self._app(tmp_path, port=port, backend_port=port - 1 if port > 2000 else port + 1)
            with patch("pyshala.app.subprocess.run") as run, pytest.raises(RuntimeError):
                app.run()
            run.assert_not_called()

    def test_defaults_are_unchanged(self, tmp_path):
        app = self._app(tmp_path)
        assert (app.port, app.backend_port) == (3000, 8000)

    def test_port_left_in_time_wait_counts_as_free(self):
        """Regression: restarting right after a stop must reuse the same port."""
        import socket

        import pyshala.app as app_module

        server = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        server.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        server.bind(("127.0.0.1", 0))
        server.listen()
        port = server.getsockname()[1]
        client = socket.create_connection(("127.0.0.1", port))
        conn, _ = server.accept()
        conn.close()  # the server side closes first, so it enters TIME_WAIT
        client.close()
        server.close()
        assert not app_module.port_in_use("127.0.0.1", port)
        assert not app_module.port_in_use("0.0.0.0", port)
