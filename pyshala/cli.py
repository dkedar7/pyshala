"""PyShala command-line interface.

    pyshala [PATH] [options]          serve a course (default)
    pyshala new PATH                  create a starter course
    pyshala import NOTEBOOK...        make lessons from Jupyter notebooks
    pyshala validate PATH [--check-solutions]
    pyshala results PATH RECORD...    check students' completion records
"""

import argparse
import asyncio
import shutil
import sys
from pathlib import Path
from typing import Optional

from .app import PyShala

SUBCOMMANDS = ("new", "import", "validate", "results")
# Words people try first, mapped to what PyShala calls them.
COMMAND_ALIASES = {
    "init": "new", "create": "new", "start": None, "serve": None, "run": None,
    "convert": "import", "check": "validate", "lint": "validate", "test": "validate",
    "grade": "results", "report": "results", "progress": "results",
}


def _mistyped_command(word: str) -> Optional[str]:
    """Explain a first argument that looks like a command rather than a path."""
    import difflib

    if word.startswith("-") or Path(word).exists() or any(c in word for c in "/\\."):
        return None
    if word.lower() in COMMAND_ALIASES:
        target = COMMAND_ALIASES[word.lower()]
    else:
        close = difflib.get_close_matches(word.lower(), SUBCOMMANDS, n=1, cutoff=0.6)
        if not close:
            return None
        target = close[0]
    if target is None:
        return (
            f"'{word}' is not a command. To start a course, pass its folder: "
            "`pyshala ./my-course` (or `pyshala` alone for the sample course)."
        )
    return f"'{word}' is not a command. Did you mean `pyshala {target}`?"


def _print_issues(issues, stream=sys.stderr) -> None:
    by_file: dict[str, list] = {}
    for issue in issues:
        by_file.setdefault(issue.file, []).append(issue)
    for file, items in by_file.items():
        print(f"  {file}", file=stream)
        for issue in items:
            where = f" [{issue.location}]" if issue.location else ""
            print(f"    {issue.severity}{where}: {issue.message}", file=stream)


async def _check_solutions(lessons_path: str) -> list:
    """Run every lesson's solution against its tests; return failures as issues."""
    from .services.lesson_loader import LessonLoader
    from .services.local_executor import LocalExecutor
    from .services.validation import Issue

    loader = LessonLoader(lessons_path)
    executor = LocalExecutor()
    issues = []
    checked = 0
    for module in loader.load_all():
        for lesson in module.lessons:
            if lesson.lesson_type != "code" or not lesson.test_cases:
                continue
            file = f"{module.id}/{lesson.id}.yaml"
            if not lesson.solution:
                issues.append(Issue(file, "No solution; add one to test that the lesson is solvable.", "warning", "solution"))
                continue
            checked += 1
            results = await executor.run_tests(
                lesson.solution,
                [tc.to_dict() for tc in lesson.test_cases],
                data_files=lesson.data_files,
                timeout=lesson.timeout,
            )
            for tr in results.test_results:
                if not tr.passed:
                    detail = tr.error_message.strip().splitlines()[-1] if tr.error_message.strip() else (
                        f"expected {tr.expected_output!r}, got {tr.actual_output.rstrip()!r}"
                    )
                    issues.append(Issue(
                        file,
                        f"Solution fails test '{tr.description}': {detail}",
                        "error",
                        f"test_cases[{tr.test_index}]",
                    ))
    print(f"Checked {checked} solution(s).")
    return issues


def cmd_validate(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(
        prog="pyshala validate",
        description="Check a course for mistakes before students see them.",
    )
    parser.add_argument("lessons_path", nargs="?", default="./lessons")
    parser.add_argument(
        "--check-solutions",
        action="store_true",
        help="Run each lesson's solution: against its tests.",
    )
    parser.add_argument(
        "--strict", action="store_true", help="Treat warnings as errors."
    )
    args = parser.parse_args(argv)

    from .services.validation import validate_course

    issues = validate_course(args.lessons_path)
    if args.check_solutions and Path(args.lessons_path).is_dir():
        issues += asyncio.run(_check_solutions(args.lessons_path))

    errors = [i for i in issues if i.severity == "error"]
    warnings = [i for i in issues if i.severity == "warning"]
    if issues:
        _print_issues(issues, stream=sys.stdout)
    failed = bool(errors) or (args.strict and bool(warnings))
    summary = f"{len(errors)} error(s), {len(warnings)} warning(s)"
    print(("FAILED: " if failed else "OK: ") + summary)
    return 1 if failed else 0


def examples_dir() -> Path:
    """Example courses: inside the installed package, or the repo's examples/."""
    packaged = Path(__file__).parent / "examples"
    return packaged if packaged.is_dir() else Path(__file__).parent.parent / "examples"


def example_names() -> list[str]:
    root = examples_dir()
    return sorted(p.name for p in root.iterdir() if (p / "config.yaml").is_file()) if root.is_dir() else []


def cmd_new(argv: list[str]) -> int:
    names = example_names()
    parser = argparse.ArgumentParser(
        prog="pyshala new",
        description="Create a course you can edit: a small starter, or a copy of an example.",
        epilog="Examples: " + ", ".join(names) if names else None,
    )
    parser.add_argument("path", help="Folder to create (must not exist or be empty)")
    parser.add_argument(
        "--example",
        metavar="NAME",
        help="Copy this example course instead of the starter (see the list below)",
    )
    args = parser.parse_args(argv)

    if args.example:
        if args.example not in names:
            print(
                f"Error: no example named {args.example!r}. "
                f"Choose from: {', '.join(names)}",
                file=sys.stderr,
            )
            return 1
        template = examples_dir() / args.example
        kind = f"the {args.example!r} example"
    else:
        template = Path(__file__).parent / "templates" / "starter"
        kind = "a starter course"

    target = Path(args.path)
    if target.exists() and any(target.iterdir()):
        print(f"Error: {target} already exists and is not empty.", file=sys.stderr)
        return 1
    shutil.copytree(template, target, dirs_exist_ok=True)
    print(f"Created {kind} in {target}")
    print()
    print("Next steps:")
    print(f"  pyshala {args.path}                      # open it in the browser")
    print(f"  pyshala validate {args.path} --check-solutions   # check lessons")
    return 0


def _count(n: int, word: str) -> str:
    return f"{n} {word}" + ("" if n == 1 else "s")


def cmd_import(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(
        prog="pyshala import",
        description=(
            "Make lessons from Jupyter notebooks. Each code cell followed by a cell of "
            "assert tests becomes a lesson; nbgrader notebooks work as they are."
        ),
    )
    parser.add_argument("notebooks", nargs="+", metavar="NOTEBOOK", help="An .ipynb file")
    parser.add_argument(
        "--output", "-o",
        metavar="PATH",
        help="Course to create or add to (default: a new folder named after the notebook)",
    )
    args = parser.parse_args(argv)

    from .services.notebook_import import (
        NoExercisesError, NotebookError, read_notebook, write_modules,
    )
    from .services.validation import validate_course

    course = Path(args.output or Path(args.notebooks[0]).stem)
    if not args.output and course.exists():
        print(
            f"Error: {course} already exists. Pass --output to choose the course.",
            file=sys.stderr,
        )
        return 1
    try:
        modules = []
        for path in args.notebooks:
            try:
                modules.append(read_notebook(path))
            except NoExercisesError as e:
                if len(args.notebooks) == 1:
                    raise
                print(f"Skipped {e}", file=sys.stderr)
        if not modules:
            raise NotebookError("nothing to import.")
        folders = write_modules(modules, course)
    except (NotebookError, OSError) as e:
        print(f"Error: {e}", file=sys.stderr)
        return 1

    for module, folder in zip(modules, folders):
        print(f"Created {_count(len(module.lessons), 'lesson')} in {folder}")
        for lesson in module.lessons:
            print(f"  {lesson.title} ({_count(len(lesson.data['test_cases']), 'test')})")
        for note in module.notes:
            print(f"  Note: {note}")
    issues = [
        i for i in validate_course(course)
        if any(i.file.startswith(f"{folder.name}/") for folder in folders)
    ]
    if issues:
        print("\nTo fix:")
        _print_issues(issues, stream=sys.stdout)
    print()
    print("Next steps:")
    check = f"pyshala validate {course} --check-solutions"
    print(f"  {check}   # run every answer against its tests")
    print(f"  {f'pyshala {course}'.ljust(len(check))}   # open it in the browser")
    return 0


def cmd_results(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(
        prog="pyshala results",
        description=(
            "Check the completion records students downloaded: their work is graded "
            "again against your course."
        ),
    )
    parser.add_argument("lessons_path", help="The course the students took")
    parser.add_argument(
        "records", nargs="+", metavar="RECORD", help="A record file, or a folder of them"
    )
    parser.add_argument("--csv", metavar="FILE", help="Also write a spreadsheet with every lesson")
    args = parser.parse_args(argv)

    from .services.lesson_loader import LessonLoader
    from .services.records import (
        PASSED, RecordError, find_records, grade_records, read_record, write_csv,
    )

    if not Path(args.lessons_path).is_dir():
        print(f"Error: course folder not found: {args.lessons_path}", file=sys.stderr)
        return 1
    modules = LessonLoader(args.lessons_path).load_all()
    total = sum(len(m.lessons) for m in modules)
    if not total:
        print(f"Error: no lessons in {args.lessons_path}", file=sys.stderr)
        return 1

    records, skipped = [], 0
    for path in find_records(args.records):
        try:
            records.append((path, read_record(path)))
        except RecordError as e:
            skipped += 1
            print(f"Skipped {path}: {e}", file=sys.stderr)
    if not records:
        print("Error: no records to check.", file=sys.stderr)
        return 1

    results = sorted(asyncio.run(grade_records(records, modules)), key=lambda r: r.name.casefold())
    width = max(len(r.name) for r in results)
    for r in results:
        print(f"{r.name.ljust(width)}  {r.passed} of {total} lessons  ({r.file})")
        for lesson_id, status in sorted(r.statuses.items()):
            if status != PASSED:
                print(f"    {lesson_id}: {r.details.get(lesson_id) or status}")
        if r.unknown:
            print(f"    Not in this course: {', '.join(sorted(r.unknown))}")
    if args.csv:
        try:
            write_csv(Path(args.csv), results, modules)
        except OSError as e:
            print(f"Error: can't write {args.csv} ({e.strerror or e})", file=sys.stderr)
            return 1
        print(f"Wrote {args.csv}")
    return 1 if skipped else 0


def main(argv: Optional[list[str]] = None) -> int:
    """Main entry point for the PyShala CLI."""
    argv = sys.argv[1:] if argv is None else argv
    if argv and argv[0] in SUBCOMMANDS:
        command = {
            "new": cmd_new, "import": cmd_import, "validate": cmd_validate,
            "results": cmd_results,
        }[argv[0]]
        return command(argv[1:])
    if argv:
        hint = _mistyped_command(argv[0])
        if hint:
            print(f"Error: {hint}", file=sys.stderr)
            print("Commands: new, import, validate, results. Run `pyshala --help` for options.", file=sys.stderr)
            return 2

    parser = argparse.ArgumentParser(
        prog="pyshala",
        description="PyShala - A self-hosted interactive Python training platform",
        epilog=(
            "commands:\n"
            "  pyshala new PATH          create a starter course\n"
            "  pyshala import NOTEBOOK   make lessons from Jupyter notebooks\n"
            "  pyshala validate PATH     check lessons for mistakes "
            "(--check-solutions runs each solution)\n"
            "  pyshala results PATH FILE check students' completion records"
        ),
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )

    parser.add_argument(
        "lessons_path",
        nargs="?",
        default=None,
        help=(
            "Path to the lessons directory (default: ./lessons, or the "
            "bundled sample course if ./lessons does not exist)"
        ),
    )

    parser.add_argument(
        "--host",
        default="0.0.0.0",
        help="Host address to bind (default: 0.0.0.0)",
    )

    parser.add_argument(
        "--api-url",
        default=None,
        metavar="URL",
        help=(
            "Address browsers use to reach the backend, needed when students "
            "connect from other machines, e.g. http://192.168.1.20:8000 "
            "(default: http://localhost:BACKEND_PORT)"
        ),
    )

    parser.add_argument(
        "--port", "-p",
        type=int,
        default=None,
        help="Frontend port (default: 3000, or the next free one if it's busy)",
    )

    parser.add_argument(
        "--backend-port",
        type=int,
        default=None,
        help="Backend API port (default: 8000, or the next free one if it's busy)",
    )

    parser.add_argument(
        "--max-execution-time",
        type=float,
        default=10.0,
        help="Maximum code execution time in seconds (default: 10.0)",
    )

    parser.add_argument(
        "--python-path",
        default=None,
        help="Python interpreter path for code execution (default: current interpreter)",
    )

    parser.add_argument(
        "--loglevel",
        choices=["debug", "info", "warning", "error"],
        default="info",
        help="Logging level (default: info)",
    )

    parser.add_argument(
        "--app-name",
        default=None,
        help="Application name shown in the UI (overrides title in config.yaml)",
    )

    parser.add_argument(
        "--app-description",
        default=None,
        help="Description shown on the home page (overrides config.yaml)",
    )

    parser.add_argument(
        "--env",
        choices=["dev", "prod"],
        default=None,
        help="Environment mode (default: dev)",
    )

    parser.add_argument(
        "--version", "-v",
        action="store_true",
        help="Show version and exit",
    )

    args = parser.parse_args(argv)

    if args.version:
        from . import __version__
        print(f"pyshala {__version__}")
        return 0

    try:
        app = PyShala(
            lessons_path=args.lessons_path,
            host=args.host,
            port=args.port,
            backend_port=args.backend_port,
            max_execution_time=args.max_execution_time,
            python_path=args.python_path,
            loglevel=args.loglevel,
            app_name=args.app_name,
            app_description=args.app_description,
            api_url=args.api_url,
        )
        from .services.validation import validate_course

        issues = validate_course(app.lessons_path)
        if issues:
            errors = sum(1 for i in issues if i.severity == "error")
            print(
                f"Found {errors} error(s) and {len(issues) - errors} warning(s) "
                "in your lessons (affected lessons may be missing or broken):",
                file=sys.stderr,
            )
            _print_issues(issues)
            print(file=sys.stderr, flush=True)
        code = app.run(env=args.env)
        return code if isinstance(code, int) else 0
    except (ValueError, RuntimeError) as e:
        print(f"Error: {e}", file=sys.stderr)
        return 1
    except KeyboardInterrupt:
        print("\nShutting down...")
        return 0


if __name__ == "__main__":
    sys.exit(main())
