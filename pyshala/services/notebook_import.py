"""Turn Jupyter notebooks into PyShala lessons.

An exercise in a notebook is a code cell followed by a cell of ``assert``
tests. nbgrader notebooks mark both kinds of cell; in any other notebook they
are recognized by the asserts. Everything is worked out from the source text:
the notebook's code is never run.
"""

import ast
import builtins
import json
import re
import shutil
import sys
import textwrap
from dataclasses import dataclass, field
from pathlib import Path, PurePosixPath
from typing import Any, Iterable, Optional

import yaml

YOUR_CODE = "# Write your code here"
# Each test is a fresh process, so a long list of asserts stays one test.
MAX_TESTS_PER_CELL = 8
MUTATORS = {
    "append", "extend", "insert", "add", "update", "setdefault", "sort",
    "reverse", "remove", "discard", "pop", "clear", "seed",
}
_SOLUTION_REGION = re.compile(
    r"^([ \t]*)#+ *BEGIN SOLUTION\b.*?^[ \t]*#+ *END SOLUTION\b[^\n]*", re.M | re.S
)
_SOLUTION_MARK = re.compile(r"^[ \t]*#+ *(BEGIN|END) SOLUTION\b[^\n]*\n?", re.M)
_HIDDEN_REGION = re.compile(
    r"^[ \t]*#+ *BEGIN HIDDEN TESTS\b.*?^[ \t]*#+ *END HIDDEN TESTS\b", re.M | re.S
)
_PLACEHOLDER = re.compile(r"your (code|answer) here|raise NotImplementedError", re.I)
_HEADING = re.compile(r"^ {0,3}(#{1,6})[ \t]+(.+?)[ \t#]*$", re.M)
_LOCAL_IMAGE = re.compile(r"!\[[^\]]*\]\((?!https?:|data:)|<img[^>]+src=[\"'](?!https?:|data:)", re.I)
_FENCE = re.compile(r"^ {0,3}(```|~~~).*?^ {0,3}\1", re.M | re.S)
_FUNCTIONS = (ast.FunctionDef, ast.AsyncFunctionDef)
_DEFINITIONS = (*_FUNCTIONS, ast.ClassDef)
_IMPORTS = (ast.Import, ast.ImportFrom)


class NotebookError(ValueError):
    """The notebook can't be imported; the message says why."""


class NoExercisesError(NotebookError):
    """A readable notebook with nothing in it to grade."""


@dataclass
class ImportedLesson:
    title: str
    data: dict[str, Any]
    files: dict[str, Path] = field(default_factory=dict)


@dataclass
class ImportedModule:
    name: str
    slug: str
    lessons: list[ImportedLesson] = field(default_factory=list)
    notes: list[str] = field(default_factory=list)


@dataclass
class _Code:
    """A code cell that parses as Python."""

    source: str
    tree: ast.Module
    is_solution: bool = False  # marked by nbgrader
    from_exercise: bool = False

    @property
    def body(self) -> list[ast.stmt]:
        return self.tree.body


@dataclass
class _Exercise:
    instructions: list[str]
    solution: _Code
    prelude: str
    tests: list[dict[str, Any]] = field(default_factory=list)
    test_names: set[str] = field(default_factory=set)


# --- Reading Python source -------------------------------------------------

def _is_text(stmt: ast.AST) -> bool:
    """A docstring, or a string on a line of its own."""
    return (
        isinstance(stmt, ast.Expr)
        and isinstance(stmt.value, ast.Constant)
        and isinstance(stmt.value.value, str)
    )


def _without_text(source: str) -> str:
    tree = ast.parse(source)
    for node in ast.walk(tree):
        if isinstance(getattr(node, "body", None), list):
            node.body = [s for s in node.body if not _is_text(s)]
    return ast.dump(tree)


def _tidy(source: str) -> str:
    """Drop trailing spaces, unless a string the code uses would change."""
    tidy = "\n".join(line.rstrip() for line in source.split("\n"))
    return tidy if _without_text(tidy) == _without_text(source) else source

def _source_of(stmt: ast.stmt, source: str) -> str:
    if getattr(stmt, "decorator_list", None):
        first = min(d.lineno for d in stmt.decorator_list)
        return "\n".join(source.splitlines()[first - 1:stmt.end_lineno])
    return ast.get_source_segment(source, stmt) or ast.unparse(stmt)


def _loads(node: ast.AST) -> set[str]:
    return {
        n.id for n in ast.walk(node)
        if isinstance(n, ast.Name) and isinstance(n.ctx, ast.Load)
    }


def _outer_nodes(stmt: ast.stmt) -> Iterable[ast.AST]:
    """Walk a statement without entering function or class bodies."""
    todo: list[ast.AST] = [stmt]
    while todo:
        node = todo.pop()
        yield node
        if not isinstance(node, (*_DEFINITIONS, ast.Lambda)):
            todo.extend(ast.iter_child_nodes(node))


def _binds(stmt: ast.stmt) -> set[str]:
    """Names a top-level statement defines."""
    names = set()
    for node in _outer_nodes(stmt):
        if isinstance(node, _DEFINITIONS):
            names.add(node.name)
        elif isinstance(node, _IMPORTS):
            names |= {(a.asname or a.name).split(".")[0] for a in node.names}
        elif isinstance(node, ast.Name) and isinstance(node.ctx, ast.Store):
            names.add(node.id)
    return names


def _root(node: ast.AST) -> str:
    while isinstance(node, (ast.Attribute, ast.Subscript, ast.Call)):
        node = node.func if isinstance(node, ast.Call) else node.value
    return node.id if isinstance(node, ast.Name) else ""


def _changes(stmt: ast.stmt) -> set[str]:
    """Names whose value a statement changes in place: d["a"] = 1, xs.append(2)."""
    names = set()
    for node in _outer_nodes(stmt):
        if isinstance(node, (ast.Attribute, ast.Subscript)) and isinstance(node.ctx, ast.Store):
            names.add(_root(node))
        elif isinstance(node, ast.AugAssign):
            names.add(_root(node.target))
        elif (
            isinstance(node, ast.Call)
            and isinstance(node.func, ast.Attribute)
            and node.func.attr in MUTATORS
        ):
            names.add(_root(node.func))
    return names - {""}


def _defined(code: _Code) -> set[str]:
    return set().union(*(_binds(s) for s in code.body)) if code.body else set()


def _call_name(node: ast.AST) -> str:
    if not isinstance(node, ast.Call):
        return ""
    func = node.func
    return func.attr if isinstance(func, ast.Attribute) else getattr(func, "id", "")


def _is_test_statement(stmt: ast.stmt) -> bool:
    if isinstance(stmt, _DEFINITIONS):
        return False
    if isinstance(stmt, ast.Expr) and _call_name(stmt.value).startswith("test_"):
        return True
    return any(
        isinstance(n, ast.Assert)
        or (isinstance(n, ast.Expr) and _call_name(n.value).startswith("assert"))
        for n in _outer_nodes(stmt)
    )


def _is_print(stmt: ast.stmt) -> bool:
    return isinstance(stmt, ast.Expr) and _call_name(stmt.value) in ("print", "display")


# --- Building one lesson ---------------------------------------------------

def _needed_code(
    needed: set[str], earlier: list[_Code]
) -> tuple[str, bool]:
    """The earlier statements that define `needed`, and what those rely on."""
    needed = needed - set(dir(builtins))
    picked: list[str] = []
    reveals = False
    for code in reversed(earlier):
        for stmt in reversed(code.body):
            star = isinstance(stmt, ast.ImportFrom) and stmt.names[0].name == "*"
            binds, changes = _binds(stmt), _changes(stmt)
            if not (star or needed & (binds | changes)):
                continue
            picked.append(_source_of(stmt, code.source))
            reveals = reveals or (code.from_exercise and not isinstance(stmt, _IMPORTS))
            needed = (needed - (binds - changes)) | (_loads(stmt) - set(dir(builtins)))
    return "\n".join(reversed(picked)), reveals


def _stub(func: ast.AST, source: str) -> str:
    """A function with its signature and docstring, and an empty body."""
    lines = source.splitlines()
    first = min([func.lineno, *(d.lineno for d in func.decorator_list)])
    body = func.body
    indent = " " * func.col_offset
    if body[0].lineno == func.lineno:  # def f(x): return x
        args = ast.unparse(func.args)
        returns = f" -> {ast.unparse(func.returns)}" if func.returns else ""
        keyword = "async def" if isinstance(func, ast.AsyncFunctionDef) else "def"
        head = lines[first - 1:func.lineno - 1]
        head.append(f"{indent}{keyword} {func.name}({args}){returns}:")
        inner = indent + "    "
    else:
        has_doc = ast.get_docstring(func, clean=False) is not None
        end = body[0].end_lineno if has_doc else body[0].lineno - 1
        head = lines[first - 1:end]
        while not has_doc and head and (not head[-1].strip() or head[-1].lstrip().startswith("#")):
            head.pop()  # comments above the first line may give it away
        inner = " " * body[0].col_offset
    return "\n".join([*head, inner + YOUR_CODE, inner + "pass"])


def _starter_code(code: _Code, test_names: set[str]) -> str:
    """The exercise cell with its answer removed."""
    if _SOLUTION_REGION.search(code.source):
        return _SOLUTION_REGION.sub(rf"\g<1>{YOUR_CODE}\n\g<1>pass", code.source)

    if any(isinstance(s, _DEFINITIONS) for s in code.body):
        parts = []
        for stmt in code.body:
            if isinstance(stmt, _FUNCTIONS):
                parts.append("\n" + _stub(stmt, code.source) + "\n")
            elif isinstance(stmt, ast.ClassDef):
                lines = code.source.splitlines()
                methods = [m for m in stmt.body if isinstance(m, _FUNCTIONS)]
                for method in reversed(methods):
                    first = min([method.lineno, *(d.lineno for d in method.decorator_list)])
                    lines[first - 1:method.end_lineno] = _stub(method, code.source).splitlines()
                removed = len(code.source.splitlines()) - len(lines)
                first = min([stmt.lineno, *(d.lineno for d in stmt.decorator_list)])
                parts.append("\n" + "\n".join(lines[first - 1:stmt.end_lineno - removed]) + "\n")
            else:
                parts.append(_source_of(stmt, code.source))
        return re.sub(r"\n{3,}", "\n\n\n", "\n".join(parts)).strip("\n")

    # Plain statements: keep imports, blank out the variables the tests read.
    lines = [_source_of(s, code.source) for s in code.body if isinstance(s, _IMPORTS)]
    imported = set().union(*(_binds(s) for s in code.body if isinstance(s, _IMPORTS)), set())
    lines.append(YOUR_CODE)
    seen: list[str] = []
    for stmt in code.body:
        seen += [n for n in sorted(_binds(stmt) & test_names - imported) if n not in seen]
    return "\n".join([*lines, *(f"{name} = None" for name in seen)])


def _tests_from(code: _Code) -> list[dict[str, Any]]:
    """One test per top-level assert, each with the setup lines above it."""
    hidden_lines: set[int] = set()
    for region in _HIDDEN_REGION.finditer(code.source):
        start = code.source.count("\n", 0, region.start()) + 1
        hidden_lines |= set(range(start, start + region.group().count("\n") + 1))

    def is_hidden(stmt: ast.stmt) -> bool:
        return stmt.lineno in hidden_lines

    about = next((s.value.value for s in code.body if _is_text(s)), "")
    about = " ".join(about.split()).rstrip(".")
    if not about or len(about) > 100:
        about = "All checks pass"
    body = [s for s in code.body if not _is_print(s) and not _is_text(s)]
    checks = [s for s in body if _is_test_statement(s)]
    if not checks or len(checks) > MAX_TESTS_PER_CELL:
        tests = []
        shown = [s for s in body if not is_hidden(s)]
        if shown:
            tests.append({
                "description": about,
                "check": "\n".join(_source_of(s, code.source) for s in shown),
            })
        if len(shown) < len(body):
            setup = [s for s in shown if s not in checks]
            hidden = [s for s in body if is_hidden(s)]
            tests.append({
                "description": "Hidden checks",
                "hidden": True,
                "check": "\n".join(_source_of(s, code.source) for s in setup + hidden),
            })
        return tests

    tests, setup = [], []
    for stmt in body:
        text = _source_of(stmt, code.source)
        if stmt not in checks:
            setup.append(text)
            continue
        if is_hidden(stmt):
            test: dict[str, Any] = {"description": "Hidden test", "hidden": True}
        elif isinstance(stmt, ast.Assert):
            label = " ".join(ast.unparse(stmt.test).split())
            test = {"description": label if len(label) <= 80 else label[:77] + "..."}
        else:
            test = {"description": f"Test {len(tests) + 1}"}
        test["check"] = "\n".join([*setup, text])
        tests.append(test)
    return tests


def _join(*parts: str) -> str:
    return "\n\n".join(p.strip("\n") for p in parts if p.strip()) + "\n"


def _title(instructions: str, code: _Code, number: int, test_names: set[str]) -> str:
    headings = _HEADING.findall(_FENCE.sub("", instructions))
    if headings:
        return re.sub(r"[*_`]", "", headings[-1][1]).strip()
    named = [s.name for s in code.body if isinstance(s, _DEFINITIONS)]
    named = [n for n in named if n in test_names] or named
    return f"Write {named[0]}" if named else f"Exercise {number}"


def _data_files(code: str, folder: Path) -> dict[str, Path]:
    """Files next to the notebook that the code names in a string."""
    found = {}
    for node in ast.walk(ast.parse(code)):
        if not (isinstance(node, ast.Constant) and isinstance(node.value, str)):
            continue
        text = node.value
        if not text or len(text) > 200 or "\n" in text or "\0" in text or "\\" in text:
            continue
        name = PurePosixPath(text)
        if name.is_absolute() or ".." in name.parts or ":" in text:
            continue
        path = folder / text
        try:
            inside = path.resolve().is_relative_to(folder.resolve())
            if inside and path.is_file():
                found[name.as_posix()] = path
        except OSError:
            continue
    return found


def _build_lesson(ex: _Exercise, number: int, folder: Path) -> ImportedLesson:
    instructions = "\n\n".join(p.strip("\n") for p in ex.instructions if p.strip())
    solved = not _PLACEHOLDER.search(_SOLUTION_MARK.sub("", ex.solution.source))
    solution = _SOLUTION_MARK.sub("", ex.solution.source)
    title = _title(instructions, ex.solution, number, ex.test_names)
    starter = _starter_code(ex.solution, ex.test_names) if solved else ex.solution.source
    data: dict[str, Any] = {
        "title": title,
        "instructions": (instructions or f"# {title}\n\nMake every test pass.") + "\n",
        "starter_code": _join(ex.prelude, starter),
    }
    if solved:
        data["solution"] = _join(ex.prelude, solution)
    everything = "\n\n".join([ex.prelude, solution, *(t["check"] for t in ex.tests)])
    files = _data_files(everything, folder)
    if files:
        data["data_files"] = sorted(files)
    data["test_cases"] = ex.tests
    return ImportedLesson(title, data, files)


# --- Reading the notebook --------------------------------------------------

def _load_cells(path: Path) -> list[dict[str, Any]]:
    try:
        notebook = json.loads(path.read_text(encoding="utf-8-sig"))
    except OSError as e:
        raise NotebookError(f"{path}: can't read the file ({e.strerror or e}).") from e
    except ValueError as e:
        raise NotebookError(f"{path}: not a Jupyter notebook (it isn't valid JSON).") from e
    if isinstance(notebook, dict) and "worksheets" in notebook:
        raise NotebookError(
            f"{path}: saved in an old notebook format. Open it in Jupyter and save it again."
        )
    if not isinstance(notebook, dict) or not isinstance(notebook.get("cells"), list):
        raise NotebookError(f"{path}: not a Jupyter notebook (it has no cells).")
    meta = notebook.get("metadata") or {}
    language = (
        (meta.get("kernelspec") or {}).get("language")
        or (meta.get("language_info") or {}).get("name")
        or "python"
    )
    if language.lower() not in ("python", "ipython"):
        raise NotebookError(f"{path}: this is a {language} notebook; PyShala runs Python.")
    return [c for c in notebook["cells"] if isinstance(c, dict)]


def _cell_source(cell: dict[str, Any]) -> str:
    source = cell.get("source", "")
    text = "".join(map(str, source)) if isinstance(source, list) else str(source)
    return text.replace("\r\n", "\n")


def _fenced(source: str) -> str:
    fence = "````" if "```" in source else "```"
    return f"{fence}python\n{source.strip()}\n{fence}"


def slugify(text: str, fallback: str) -> str:
    slug = re.sub(r"[^a-z0-9]+", "_", text.lower()).strip("_")
    return slug[:40].strip("_") or fallback


def read_notebook(path: str | Path) -> ImportedModule:
    """Read a notebook's exercises as lessons. Doesn't run or write anything."""
    path = Path(path)
    cells = _load_cells(path)
    name = path.stem.replace("_", " ").replace("-", " ").strip() or "Notebook"
    module = ImportedModule(name=name[:1].upper() + name[1:], slug=slugify(path.stem, "notebook"))

    exercises: list[_Exercise] = []
    earlier: list[_Code] = []      # code before the current exercise
    text: list[tuple[str, Optional[_Code]]] = []  # what's been read since the last exercise
    magics = images = unparsed = 0

    for index, cell in enumerate(cells):
        source = _cell_source(cell)
        if not source.strip():
            continue
        if cell.get("cell_type") == "markdown":
            if index == 0:
                heading = _HEADING.match(source)
                if heading:
                    module.name = re.sub(r"[*_`]", "", heading[2]).strip()
            images += bool(_LOCAL_IMAGE.search(source))
            source = "\n".join(
                s if s.endswith("  ") and s.strip() else s.rstrip() for s in source.split("\n")
            )
            text.append((source, None))
            continue
        if cell.get("cell_type") != "code":
            continue

        cleaned = source
        if not source.lstrip().startswith("%%"):
            cleaned = re.sub(r"^[ \t]*[%!].*\n?", "", source, flags=re.M)
            magics += cleaned != source
        if not cleaned.strip():
            continue
        try:
            cleaned = _tidy(cleaned)
            code = _Code(cleaned, ast.parse(cleaned))
        except (SyntaxError, ValueError):
            unparsed += 1
            text.append((_fenced(source), None))
            continue
        if not code.body and not _PLACEHOLDER.search(cleaned):
            continue

        meta = (cell.get("metadata") or {}).get("nbgrader") or {}
        code.is_solution = bool(meta.get("solution"))
        is_test = (
            bool(meta.get("grade")) and not code.is_solution
            if meta.get("grade") or code.is_solution
            else any(_is_test_statement(s) for s in code.body)
        )
        if not is_test:
            text.append((cleaned, code))
            continue

        waiting = [c for _, c in text if c is not None]
        used = _loads(code.tree)
        first_check = next(
            (i for i, s in enumerate(code.body) if _is_test_statement(s)), len(code.body)
        )
        # Definitions before the asserts are the answer; what follows them is test setup.
        split = max(
            (i for i, s in enumerate(code.body[:first_check], 1) if isinstance(s, _DEFINITIONS)),
            default=0,
        )
        own = {s.name for s in code.body[:split] if isinstance(s, _DEFINITIONS)} & set().union(
            *(_loads(s) for s in code.body[split:]), set()
        )
        if not meta and own and split < len(code.body) and not any(_defined(c) & used for c in waiting):
            # The answer and its asserts share one cell.
            lines = cleaned.splitlines()
            cut = code.body[split].lineno - 1
            answer, checks = "\n".join(lines[:cut]), "\n".join(lines[cut:])
            solution = _Code(answer, ast.parse(answer))
            code = _Code(checks, ast.parse(checks))
            chosen = []
        else:
            chosen = [c for c in waiting if c.is_solution]
            if not chosen:
                matches = [c for c in waiting if _defined(c) & used]
                chosen = (matches or waiting)[-1:]
            if not chosen:
                if exercises:  # more tests for the exercise above
                    exercises[-1].instructions += [t for t, _ in text]
                    exercises[-1].tests += _tests_from(code)
                    text = []
                else:
                    text.append((cleaned, code))
                continue
            joined = "\n\n".join(c.source.strip("\n") for c in chosen)
            solution = _Code(joined, ast.parse(joined))

        tests = _tests_from(code)
        if not tests:
            continue
        earlier += [c for c in waiting if c not in chosen]
        test_names = _loads(code.tree)
        needed = (_loads(solution.tree) | test_names) - (
            _defined(solution) - set().union(*(_changes(s) for s in solution.body), set())
        )
        prelude, reveals = _needed_code(needed - _defined(code), earlier)
        ex = _Exercise(
            instructions=[
                t if c is None else _fenced(t) for t, c in text if c is None or c not in chosen
            ],
            solution=solution,
            prelude=prelude,
            tests=tests,
            test_names=test_names,
        )
        exercises.append(ex)
        if reveals:
            module.notes.append(
                f"Exercise {len(exercises)} builds on an earlier exercise, so its starter "
                "code includes that answer."
            )
        given = _SOLUTION_MARK.sub("", solution.source)
        earlier.append(_Code(given, ast.parse(given), from_exercise=True))
        text = []

    if not exercises:
        raise NoExercisesError(
            f"{path}: no exercises found. An exercise is a code cell followed by a cell "
            "with `assert` tests (or cells marked with nbgrader)."
        )
    module.lessons = [
        _build_lesson(ex, i, path.parent) for i, ex in enumerate(exercises, 1)
    ]

    unsolved = sum("solution" not in lesson.data for lesson in module.lessons)
    if unsolved:
        module.notes.append(
            f"{unsolved} exercise(s) have no answer in the notebook. Import the instructor "
            "version, or add `solution:` yourself."
        )
    if text:
        module.notes.append(
            f"{len(text)} cell(s) after the last tested exercise were left out."
        )
    if magics:
        module.notes.append(f"Removed `%` and `!` lines from {magics} cell(s).")
    if unparsed:
        module.notes.append(
            f"{unparsed} cell(s) aren't plain Python and were copied into the instructions."
        )
    if images:
        module.notes.append(
            f"{images} cell(s) show images stored with the notebook, which lessons can't. "
            "Use a web address for them."
        )
    packages = sorted(_packages(module) - set(sys.stdlib_module_names))
    if packages:
        module.notes.append(
            f"Lessons import {', '.join(packages)}: install it next to PyShala "
            "(see --python-path)."
        )
    return module


def _packages(module: ImportedModule) -> set[str]:
    names = set()
    for lesson in module.lessons:
        parts = [lesson.data["starter_code"], lesson.data.get("solution", "")]
        parts += [t["check"] for t in lesson.data["test_cases"]]
        for part in parts:
            for node in ast.walk(ast.parse(part)):
                if isinstance(node, ast.Import):
                    names |= {a.name.split(".")[0] for a in node.names}
                elif isinstance(node, ast.ImportFrom) and node.module and not node.level:
                    names.add(node.module.split(".")[0])
    return names


# --- Writing the course ----------------------------------------------------

class _Dumper(yaml.SafeDumper):
    """Write multi-line text as readable `|` blocks."""

    def increase_indent(self, flow=False, indentless=False):
        return super().increase_indent(flow, False)


def _represent_text(dumper: yaml.SafeDumper, text: str) -> yaml.Node:
    style = "|" if "\n" in text else None
    return dumper.represent_scalar("tag:yaml.org,2002:str", text, style=style)


_Dumper.add_representer(str, _represent_text)


def _dump(data: dict[str, Any]) -> str:
    return yaml.dump(data, Dumper=_Dumper, sort_keys=False, allow_unicode=True, width=1000)


def _write(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8", newline="\n")


def is_course(folder: Path) -> bool:
    return (folder / "config.yaml").is_file() or any(folder.glob("*/*.yaml"))


def write_modules(modules: list[ImportedModule], course: str | Path) -> list[Path]:
    """Add each module to a course as a new folder. Existing files are kept."""
    course = Path(course)
    if course.exists() and not course.is_dir():
        raise NotebookError(f"{course} is a file, not a folder.")
    if course.is_dir() and any(course.iterdir()) and not is_course(course):
        raise NotebookError(f"{course} has other files in it and isn't a PyShala course.")

    course.mkdir(parents=True, exist_ok=True)
    if not (course / "config.yaml").exists():
        _write(course / "config.yaml", _dump({"title": modules[0].name}))
    numbers = [
        int(m[0]) for d in course.iterdir() if d.is_dir() and (m := re.match(r"\d+", d.name))
    ]
    number = max(numbers, default=0)

    folders = []
    for module in modules:
        number += 1
        folder = course / f"{number:02d}_{module.slug}"
        names = []
        for i, lesson in enumerate(module.lessons, 1):
            names.append(f"{i:02d}_{slugify(lesson.title, 'exercise')}.yaml")
            _write(folder / names[-1], _dump(lesson.data))
            for name, source in lesson.files.items():
                (folder / name).parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(source, folder / name)
        _write(
            folder / "module.yaml",
            _dump({"name": module.name, "order": number, "lessons": names}),
        )
        folders.append(folder)
    return folders
