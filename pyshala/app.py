"""PyShala application class for programmatic usage."""

import os
import secrets
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Optional

DEFAULT_LESSONS_DIR = "./lessons"


def bundled_lessons_path() -> Optional[Path]:
    """Return the sample course shipped inside the package, if present."""
    path = Path(__file__).parent / "sample_lessons"
    if path.is_dir():
        return path
    # A source checkout (editable install): the sample course is the repo's lessons/.
    repo = Path(__file__).parent.parent
    if (repo / "pyproject.toml").is_file() and (repo / "lessons").is_dir():
        return repo / "lessons"
    return None


def pyshala_home() -> Path:
    """Directory where PyShala keeps its Reflex workspace and data.

    Override with the ``PYSHALA_HOME`` environment variable.
    """
    return Path(os.getenv("PYSHALA_HOME") or Path.home() / ".pyshala")


SECRET_KEY_FILE = "secret_key"


def persistent_secret_key(home: Optional[Path] = None) -> Optional[str]:
    """A secret key for Reflex sessions, created once and kept in PYSHALA_HOME.

    Without one, Reflex makes a new key at every start, prints a warning, and
    every open browser session is rejected after a restart. Returns None if
    the key can't be stored; Reflex then falls back to its temporary key.
    """
    path = (home or pyshala_home()) / SECRET_KEY_FILE
    try:
        key = path.read_text(encoding="ascii").strip()
        if len(key) >= 64:
            return key
    except (OSError, UnicodeDecodeError):
        pass
    key = secrets.token_hex(32)
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        tmp = path.with_name(f"{SECRET_KEY_FILE}.{os.getpid()}.tmp")
        fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
        with os.fdopen(fd, "w", encoding="ascii") as f:
            f.write(key)
        os.replace(tmp, path)
    except OSError:
        return None
    return key



def _looks_like_module_folder(path: Path) -> bool:
    """True if lesson files sit directly in ``path`` and no module folders do."""
    lessons = [
        f for f in path.glob("*.yaml") if f.name not in ("config.yaml", "module.yaml")
    ]
    if not lessons and not (path / "module.yaml").is_file():
        return False
    has_modules = any(
        d.is_dir() and not d.name.startswith(".") and any(d.glob("*.yaml"))
        for d in path.iterdir()
    )
    return not has_modules


DEFAULT_PORT = 3000
DEFAULT_BACKEND_PORT = 8000


def port_in_use(host: str, port: int) -> bool:
    """True if something is listening on ``port`` or it can't be bound on ``host``."""
    import socket

    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as probe:
        probe.settimeout(0.3)
        if probe.connect_ex(("127.0.0.1", port)) == 0:
            return True
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        if os.name != "nt":
            # Servers set SO_REUSEADDR, so a port left in TIME_WAIT by a server
            # that just stopped is free to them; probe the same way. (On
            # Windows this option would let us bind a port in active use.)
            sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        try:
            sock.bind((host if host not in ("", "localhost") else "127.0.0.1", port))
        except OSError:
            return True
    return False

class PyShala:
    """PyShala application for running interactive Python lessons.

    Example usage:
        ```python
        from pyshala import PyShala

        app = PyShala(lessons_path="./my_lessons")
        app.run()
        ```
    """

    def __init__(
        self,
        lessons_path: Optional[str] = None,
        host: str = "0.0.0.0",
        port: Optional[int] = None,
        backend_port: Optional[int] = None,
        max_execution_time: float = 10.0,
        python_path: Optional[str] = None,
        loglevel: str = "info",
        app_name: Optional[str] = None,
        app_description: Optional[str] = None,
        api_url: Optional[str] = None,
    ):
        """Initialize the PyShala application.

        Args:
            lessons_path: Path to the directory containing lesson YAML files.
                Defaults to ``./lessons`` if it exists, otherwise the sample
                course bundled with PyShala.
            host: Host address to bind the frontend server.
            port: Port for the frontend server (default 3000; if that is
                busy and no port was given, the next free one is used).
            backend_port: Port for the backend API server (default 8000, moved
                the same way unless ``api_url`` is set).
            max_execution_time: Maximum time in seconds for code execution.
            python_path: Path to Python interpreter for code execution.
                        Defaults to the current Python interpreter.
            loglevel: Logging level (debug, info, warning, error).
            app_name: Application name shown in the navbar and browser tab.
                Overrides ``title`` in config.yaml (default: "PyShala").
            app_description: Description shown on the home page. Overrides
                ``description`` in config.yaml.
            api_url: Address browsers use to reach the backend, e.g.
                ``http://192.168.1.20:8000``. Needed when students connect
                from other machines (default: ``http://localhost:<backend_port>``).
        """
        self.using_sample_lessons = False
        if lessons_path is None:
            lessons_path = DEFAULT_LESSONS_DIR
            sample = bundled_lessons_path()
            if not Path(lessons_path).exists() and sample is not None:
                lessons_path = str(sample)
                self.using_sample_lessons = True

        self.lessons_path = str(Path(lessons_path).resolve())
        self.host = host
        self.port = port or DEFAULT_PORT
        self.backend_port = backend_port or DEFAULT_BACKEND_PORT
        self._port_given = port is not None
        self._backend_port_given = backend_port is not None
        self.max_execution_time = max_execution_time
        self.python_path = python_path or sys.executable
        self.loglevel = loglevel
        self.app_name = app_name
        self.app_description = app_description
        self.api_url = api_url.rstrip("/") if api_url else None

        # Validate lessons path
        if not Path(self.lessons_path).exists():
            raise ValueError(
                f"Lessons path does not exist: {self.lessons_path}\n"
                "Pass the folder that holds your lesson modules, e.g. "
                "`pyshala ./my_lessons`, or run `pyshala` with no path to "
                "start the bundled sample course."
            )
        path = Path(self.lessons_path)
        if not path.is_dir():
            course = path.parent if path.name == "config.yaml" else path.parent.parent
            if path.suffix in (".yaml", ".yml") and path.name != "config.yaml" and (
                path.parent / "config.yaml"
            ).is_file():
                course = path.parent
            raise ValueError(
                f"Lessons path is a file, not a directory: {self.lessons_path}\n"
                f"Pass the course folder instead: `pyshala {course}`"
            )
        if _looks_like_module_folder(path):
            raise ValueError(
                f"{path} looks like a module folder (lesson files directly "
                "inside it), not a course.\n"
                f"Pass the course folder that contains it: `pyshala {path.parent}`\n"
                "A course is laid out as <course>/<module>/<lesson>.yaml."
            )

    def _setup_environment(self) -> dict:
        """Set up environment variables for the app."""
        env = os.environ.copy()
        env["LESSONS_PATH"] = self.lessons_path
        env["MAX_EXECUTION_TIME"] = str(self.max_execution_time)
        env["PYTHON_PATH"] = self.python_path
        if self.api_url:
            env["PYSHALA_API_URL"] = self.api_url
        env["PYSHALA_ENV"] = getattr(self, "_env_mode", None) or "dev"
        if not env.get("REFLEX_SECRET_KEY", "").strip():
            key = persistent_secret_key()
            if key:
                env["REFLEX_SECRET_KEY"] = key
        if self.app_name:
            env["APP_NAME"] = self.app_name
        else:
            env.pop("APP_NAME", None)
        if self.app_description:
            env["APP_DESCRIPTION"] = self.app_description
        else:
            env.pop("APP_DESCRIPTION", None)
        return env

    def _get_pyshala_dir(self) -> Path:
        """Get the pyshala package directory."""
        return Path(__file__).parent

    def _prepare_workspace(self) -> Path:
        """Return the directory to run Reflex from, creating it if needed.

        From a source checkout this is the repository root (where
        ``rxconfig.py`` lives). From an installed package it is
        ``$PYSHALA_HOME/app``, populated with the ``rxconfig.py`` and assets
        shipped inside the wheel; Reflex keeps its build cache there, so
        later starts are faster.
        """
        pkg_dir = self._get_pyshala_dir()
        template = pkg_dir / "_app"
        if not template.is_dir():
            repo_root = pkg_dir.parent
            if (repo_root / "rxconfig.py").is_file():
                return repo_root
            raise RuntimeError(
                "PyShala installation is incomplete: rxconfig.py not found. "
                "Reinstall with `pip install --force-reinstall pyshala`."
            )

        workspace = pyshala_home() / "app"
        workspace.mkdir(parents=True, exist_ok=True)
        shutil.copy2(template / "rxconfig.py", workspace / "rxconfig.py")
        if (template / "assets").is_dir():
            shutil.copytree(
                template / "assets", workspace / "assets", dirs_exist_ok=True
            )
        return workspace

    def _choose_ports(self) -> None:
        """Fail early, and clearly, if a port is taken.

        A default port that is busy moves to the next free one. A port the
        caller chose is never moved; neither is the backend port when an
        ``api_url`` (which names that port) was given.
        """
        if self.port == self.backend_port:
            raise RuntimeError(
                f"The frontend and backend can't share port {self.port}. "
                "Pick different values for --port and --backend-port."
            )
        taken = {self.backend_port}
        self.port = self._free_port(
            "Frontend", self.port, "--port", movable=not self._port_given, avoid=taken
        )
        self.backend_port = self._free_port(
            "Backend",
            self.backend_port,
            "--backend-port",
            movable=not self._backend_port_given and not self.api_url,
            avoid={self.port},
        )

    def _free_port(
        self, name: str, port: int, flag: str, movable: bool, avoid: set
    ) -> int:
        if not port_in_use(self.host, port):
            return port
        if movable:
            for candidate in range(port + 1, port + 100):
                if candidate not in avoid and not port_in_use(self.host, candidate):
                    print(f"Port {port} is busy, so the {name.lower()} uses {candidate}.")
                    return candidate
        suggestion = next(
            (c for c in range(port + 1, port + 100)
             if c not in avoid and not port_in_use(self.host, c)),
            None,
        )
        hint = f" or pick a free one: {flag} {suggestion}" if suggestion else ""
        raise RuntimeError(
            f"{name} port {port} is already in use (another PyShala, or another "
            f"program). Stop that program{hint}."
        )

    def run(self, env: Optional[str] = None) -> int:
        """Run the PyShala application.

        This starts the Reflex development server. For production deployments,
        use the `export` method followed by running the exported app.

        Args:
            env: Environment mode ('dev' or 'prod'). Defaults to 'dev'.

        Returns:
            The Reflex server's exit code (non-zero if it failed to start).
        """
        self._env_mode = env or "dev"
        self._choose_ports()
        env_vars = self._setup_environment()
        workspace = self._prepare_workspace()

        cmd = [
            sys.executable, "-m", "reflex", "run",
            "--frontend-port", str(self.port),
            "--backend-port", str(self.backend_port),
            "--backend-host", self.host,
            "--loglevel", self.loglevel,
        ]

        if env == "prod":
            cmd.append("--env")
            cmd.append("prod")

        print(f"Starting {self.app_name or 'PyShala'}...")
        print(f"  Lessons: {self.lessons_path}")
        if self.using_sample_lessons:
            print(
                "  (No ./lessons folder here, so serving the bundled sample "
                "course. Run `pyshala <path>` to serve your own.)"
            )
        print(f"  Open: http://localhost:{self.port}")
        if self.api_url:
            print(f"  Backend (as browsers see it): {self.api_url}")
        else:
            print(
                "  Other machines can't connect yet: add "
                f"--api-url http://<this-machine's-address>:{self.backend_port}"
            )
        # Flush so the banner precedes Reflex's output even when stdout is
        # a pipe or log file (block-buffered).
        print(flush=True)

        completed = subprocess.run(
            cmd,
            cwd=workspace,
            env=env_vars,
        )
        return completed.returncode

    def export(self, output_dir: str = "./build") -> None:
        """Export the application for production deployment.

        Args:
            output_dir: Directory to export the built application to.
        """
        env_vars = self._setup_environment()
        workspace = self._prepare_workspace()

        cmd = [
            sys.executable, "-m", "reflex", "export",
            "--no-zip",
        ]

        print(f"Exporting PyShala to {output_dir}...")

        subprocess.run(
            cmd,
            cwd=workspace,
            env=env_vars,
        )

        print(f"Export complete. Files are in {output_dir}")


def create_app(
    lessons_path: Optional[str] = None,
    **kwargs,
) -> PyShala:
    """Create a PyShala application instance.

    This is a convenience function for creating a PyShala instance.

    Args:
        lessons_path: Path to the lessons directory.
        **kwargs: Additional arguments passed to PyShala constructor.

    Returns:
        PyShala application instance.

    Example:
        ```python
        from pyshala import create_app

        app = create_app(lessons_path="./my_lessons", port=8080)
        app.run()
        ```
    """
    return PyShala(lessons_path=lessons_path, **kwargs)
