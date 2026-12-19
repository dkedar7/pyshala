"""PyShala command-line interface.

    pyshala [PATH] [options]          serve a course (default)
    pyshala new PATH                  create a starter course
    pyshala validate PATH [--check-solutions]
"""

import argparse
import asyncio
import shutil
import sys
from pathlib import Path
from typing import Optional

from .app import PyShala

SUBCOMMANDS = ("new", "validate")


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


def cmd_new(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(
        prog="pyshala new",
        description="Create a starter course you can edit.",
    )
    parser.add_argument("path", help="Folder to create (must not exist or be empty)")
    args = parser.parse_args(argv)

    target = Path(args.path)
    if target.exists() and any(target.iterdir()):
        print(f"Error: {target} already exists and is not empty.", file=sys.stderr)
        return 1
    template = Path(__file__).parent / "templates" / "starter"
    shutil.copytree(template, target, dirs_exist_ok=True)
    print(f"Created a starter course in {target}")
    print()
    print("Next steps:")
    print(f"  pyshala {args.path}                      # open it in the browser")
    print(f"  pyshala validate {args.path} --check-solutions   # check lessons")
    return 0


def main(argv: Optional[list[str]] = None) -> int:
    """Main entry point for the PyShala CLI."""
    argv = sys.argv[1:] if argv is None else argv
    if argv and argv[0] in SUBCOMMANDS:
        command = {"new": cmd_new, "validate": cmd_validate}[argv[0]]
        return command(argv[1:])

    parser = argparse.ArgumentParser(
        prog="pyshala",
        description="PyShala - A self-hosted interactive Python training platform",
        epilog=(
            "commands:\n"
            "  pyshala new PATH          create a starter course\n"
            "  pyshala validate PATH     check lessons for mistakes "
            "(--check-solutions runs each solution)"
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
        "--port", "-p",
        type=int,
        default=3000,
        help="Frontend port (default: 3000)",
    )

    parser.add_argument(
        "--backend-port",
        type=int,
        default=8000,
        help="Backend API port (default: 8000)",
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
        default="Learn Python",
        help="Application name displayed in the UI (default: Learn Python)",
    )

    parser.add_argument(
        "--app-description",
        default="Interactive lessons with hands-on coding exercises and instant feedback",
        help="Application description displayed on the home page",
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
