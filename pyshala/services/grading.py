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


def with_check(source_code: str, check: str) -> str:
    """Append a lesson's check code to the student's code."""
    if not check:
        return source_code
    return source_code.rstrip("\n") + CHECK_SEPARATOR + check


def describe_check_failure(stderr: str) -> str:
    """Turn a failed check's traceback into a short message for students."""
    lines = [l for l in stderr.strip().splitlines() if l.strip()]
    if not lines:
        return "The check failed."
    last = lines[-1]
    if last.startswith("AssertionError"):
        detail = last[len("AssertionError"):].lstrip(": ").strip()
        return f"Check failed: {detail}" if detail else "Check failed."
    return "\n".join(lines[-6:])
