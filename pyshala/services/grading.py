"""Compare program output with a test's expected output."""

from __future__ import annotations

import re

CHECK_SEPARATOR = "\n\n# --- PyShala check (added by the lesson) ---\n"


def _normalize(text: str, ignore_whitespace: bool) -> str:
    text = text.replace("\r\n", "\n")
    if ignore_whitespace:
        lines = (" ".join(line.split()) for line in text.split("\n"))
        return "\n".join(line for line in lines if line)
    return text.rstrip()


def outputs_match(
    actual: str,
    expected: str,
    match: str = "exact",
    ignore_case: bool = False,
    ignore_whitespace: bool = False,
) -> bool:
    """Return True if ``actual`` output satisfies ``expected``.

    - ``exact``: equal after normalizing line endings and trailing whitespace.
    - ``contains``: ``expected`` appears somewhere in the output.
    - ``regex``: ``expected`` is a regular expression that must match the
      whole output (use ``.*`` to allow anything around it).
    """
    if match == "regex":
        flags = re.DOTALL | (re.IGNORECASE if ignore_case else 0)
        return re.fullmatch(expected.strip(), _normalize(actual, ignore_whitespace).strip(), flags) is not None

    a = _normalize(actual, ignore_whitespace)
    e = _normalize(expected, ignore_whitespace)
    if ignore_case:
        a, e = a.casefold(), e.casefold()
    if match == "contains":
        return e in a
    return a == e


def answer_is_correct(question, answer: list[str]) -> bool:
    """Grade one quiz answer: option ids, or the text a student typed."""
    if question.type == "mcq":
        return set(answer) == set(question.correct)
    typed = " ".join(answer[0].split()).casefold() if answer else ""
    return typed in [" ".join(a.split()).casefold() for a in question.correct]


def with_check(source_code: str, check: str) -> str:
    """Append a lesson's check code to the student's code."""
    if not check:
        return source_code
    return source_code.rstrip("\n") + CHECK_SEPARATOR + check


def error_hint(stderr: str, stdin: str) -> str:
    """A plain-language hint for errors beginners can't decode, or ""."""
    lines = [l for l in stderr.strip().splitlines() if l.strip()]
    if not lines or not lines[-1].startswith("EOFError"):
        return ""
    given = len(stdin.splitlines())
    if given == 0:
        return "Hint: input() was called, but there was no input to read."
    return (
        f"Hint: input() was called more times than there are lines of input "
        f"({given} line{'s' if given != 1 else ''} given)."
    )


def describe_check_failure(stderr: str) -> str:
    """Turn a failed check's traceback into a short message for students."""
    lines = [l for l in stderr.strip().splitlines() if l.strip()]
    if not lines:
        return "The check failed."
    last = lines[-1]
    if last.startswith("AssertionError"):
        detail = last[len("AssertionError"):].lstrip(": ").strip()
        if not detail:
            # A bare ``assert`` has no message: name the line that failed.
            for line in reversed(lines[:-1]):
                code = line.strip()
                if code and set(code) - set("^~ "):
                    if not code.startswith(("File ", "Traceback")):
                        detail = code
                    break
        return f"Check failed: {detail}" if detail else "Check failed."
    return "\n".join(lines[-6:])


def _show(line: str) -> str:
    return repr(line) if line.strip() != line or not line else f"'{line}'"


def explain_mismatch(actual: str, expected: str) -> str:
    """One sentence pointing at the first difference between two outputs.

    Students compare outputs by eye and miss a trailing space, a capital
    letter or a missing line; this says where to look.
    """
    a_lines = actual.replace("\r\n", "\n").rstrip("\n").split("\n") if actual.strip() else []
    e_lines = expected.replace("\r\n", "\n").rstrip("\n").split("\n") if expected.strip() else []
    if not a_lines and e_lines:
        return "Your program printed nothing."
    if a_lines and not e_lines:
        return "This test expects no output."
    for i, (a, e) in enumerate(zip(a_lines, e_lines), start=1):
        if a == e:
            continue
        where = f"Line {i}" if len(e_lines) > 1 or len(a_lines) > 1 else "The output"
        if a.strip() == e.strip():
            return f"{where} has extra or missing spaces at the start or end."
        if " ".join(a.split()) == " ".join(e.split()):
            return f"{where} has different spacing between words."
        if a.casefold() == e.casefold():
            return f"{where} differs only in upper/lower case: expected {_show(e)}, got {_show(a)}."
        return f"{where} differs: expected {_show(e)}, got {_show(a)}."
    if len(a_lines) < len(e_lines):
        missing = len(e_lines) - len(a_lines)
        return (
            f"Your output stops early: {missing} line(s) missing, starting with "
            f"{_show(e_lines[len(a_lines)])}."
        )
    if len(a_lines) > len(e_lines):
        return f"Your output has {len(a_lines) - len(e_lines)} extra line(s), starting with {_show(a_lines[len(e_lines)])}."
    return ""
