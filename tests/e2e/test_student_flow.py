"""A student works through the starter course (`pyshala new`) in a real browser."""

import json
import re
from pathlib import Path

from playwright.sync_api import Page, expect


def wait_ready(page: Page) -> None:
    page.wait_for_load_state("networkidle")
    expect(page.locator("#pyshala-submit, #pyshala-quiz-submit").first).to_be_enabled()


def set_code(page: Page, code: str) -> None:
    page.locator(".monaco-editor .view-line").first.wait_for()  # visible once it reports edits
    page.evaluate("(c) => window.monaco.editor.getModels()[0].setValue(c)", code)
    page.wait_for_timeout(300)


def editor_code(page: Page) -> str:
    page.locator(".monaco-editor .view-line").first.wait_for()  # visible once it reports edits
    return page.evaluate("() => window.monaco.editor.getModels()[0].getValue()")


def test_home_page(page: Page, base_url: str, shots):
    page.goto(base_url)
    expect(page.get_by_text("My Python Course").first).to_be_visible()
    expect(page.locator(".pyshala-module-card")).to_have_count(1)
    expect(page.get_by_text("0 / 3 lessons")).to_be_visible()
    page.screenshot(path=shots / "home.png")


def test_solve_lesson_end_to_end(page: Page, base_url: str, shots):
    page.goto(f"{base_url}/lesson/01_first_steps/01_hello")
    wait_ready(page)
    expect(page.locator("#pyshala-instructions")).to_contain_text("Hello, World")
    # Course title from config.yaml, even when opening a lesson link directly
    expect(page.get_by_text("My Python Course").first).to_be_visible()
    page.screenshot(path=shots / "lesson.png")

    # Run without grading
    set_code(page, 'print("hello world")')
    page.locator("#pyshala-run").click()
    expect(page.locator("#pyshala-run-output")).to_contain_text("hello world")
    page.screenshot(path=shots / "run-output.png")

    # Submit a wrong answer: the failure says where the output differs
    page.locator("#pyshala-submit").click()
    expect(page.locator(".pyshala-diff-hint").first).to_contain_text("expected 'Hello, World!'")
    page.screenshot(path=shots / "test-failure.png")

    # Hints, then the solution (unlocked by the failed attempt)
    page.locator("#pyshala-hint").click()
    expect(page.locator("#pyshala-hints")).to_contain_text("print()")
    page.locator("#pyshala-solution").click()
    expect(page.locator("#pyshala-solution-code")).to_contain_text('print("Hello, World!")')
    page.screenshot(path=shots / "hints-solution.png")

    # Correct answer via the keyboard shortcut
    set_code(page, 'print("Hello, World!")')
    page.locator(".monaco-editor").first.click()
    page.keyboard.press("Control+Enter")
    expect(page.locator("#pyshala-success")).to_be_visible()
    expect(page.locator("#pyshala-next")).to_be_visible()
    page.screenshot(path=shots / "test-success.png")

    # Progress and code survive a refresh
    page.reload()
    wait_ready(page)
    expect(page.locator("#pyshala-next")).to_be_visible()
    assert 'print("Hello, World!")' in editor_code(page)


def test_download_completion_record(page: Page, base_url: str, shots):
    page.goto(f"{base_url}/lesson/01_first_steps/01_hello")
    wait_ready(page)
    set_code(page, 'print("Hello, World!")')
    page.locator("#pyshala-submit").click()
    expect(page.locator("#pyshala-success")).to_be_visible()
    # The record holds the work that passed, not later edits.
    set_code(page, "broken =")
    page.wait_for_timeout(1500)

    page.goto(base_url)
    page.locator("#pyshala-record").click()
    page.locator("#pyshala-record-name").fill("Ada Lovelace")
    page.screenshot(path=shots / "record.png")
    with page.expect_download() as download:
        page.locator("#pyshala-record-download").click()
    assert download.value.suggested_filename == "ada-lovelace-record.json"
    record = json.loads(Path(download.value.path()).read_text(encoding="utf-8"))
    assert record["name"] == "Ada Lovelace"
    assert record["lessons"] == {"01_first_steps/01_hello": {"code": 'print("Hello, World!")'}}


def test_editor_works_without_the_internet(page: Page, base_url: str):
    """Every request stays on our server (the context fixture blocks the rest),
    and the trimmed Monaco copy still has highlighting and its worker."""
    problems: list[str] = []
    page.on("console", lambda m: problems.append(m.text) if "worker" in m.text.lower() else None)
    page.on("response", lambda r: problems.append(f"{r.status} {r.url}") if r.status >= 400 else None)
    with page.expect_worker(), page.expect_request(lambda r: "/monaco/vs/loader.js" in r.url):
        page.goto(f"{base_url}/lesson/01_first_steps/01_hello")
        wait_ready(page)
        set_code(page, "def greet(name):\n    return 'Hello'  # a comment\n")
    colours = "() => new Set([...document.querySelectorAll('.view-line span span')].map(e => getComputedStyle(e).color)).size"
    page.wait_for_function(f"() => ({colours})() >= 3")
    page.locator(".monaco-editor").first.click()
    page.keyboard.press("Control+F")
    expect(page.locator(".find-widget.visible")).to_be_visible()
    assert not problems, problems


def test_run_errors_are_readable(page: Page, base_url: str):
    page.goto(f"{base_url}/lesson/01_first_steps/02_functions")
    wait_ready(page)
    set_code(page, "name = input()")
    page.locator("#pyshala-run").click()
    output = page.locator("#pyshala-run-output")
    # The student's file is main.py, never the server's temp path ...
    expect(output).to_contain_text('File "main.py", line 1')
    expect(output).not_to_contain_text("script.py")
    # ... and an EOFError says what went wrong.
    expect(output).to_contain_text("Hint: input() was called, but there was no input to read.")

def test_check_tests_and_hidden_tests(page: Page, base_url: str):
    page.goto(f"{base_url}/lesson/01_first_steps/02_functions")
    wait_ready(page)
    page.locator("#pyshala-submit").click()
    expect(page.locator("#pyshala-results")).to_contain_text("add(2, 3) returned None, expected 5")

    set_code(page, "def add(a, b):\n    return a + b\n")
    page.locator("#pyshala-submit").click()
    expect(page.locator("#pyshala-success")).to_be_visible()

    # Hidden tests and unrevealed solutions never reach the browser.
    frames = "\n".join(page.ws_frames)  # type: ignore[attr-defined]
    assert "add(2.5, 0.5)" not in frames
    assert '"revealed_solution_rx_state_":"def' not in frames


def test_quiz(page: Page, base_url: str, shots):
    page.goto(f"{base_url}/lesson/01_first_steps/03_quiz")
    wait_ready(page)
    page.locator('[data-question="q1"] [data-option="b"]').click()
    page.locator('[data-question="q2"] [data-option="a"]').click()
    page.locator('[data-question="q2"] [data-option="c"]').click()
    page.locator('[data-question="q3"] input').fill("return")
    page.locator("#pyshala-quiz-submit").click()
    expect(page.get_by_text(re.compile(r"3\s*/\s*3"))).to_be_visible()
    page.screenshot(path=shots / "quiz.png")


def test_mobile_layout(browser, base_url: str, shots):
    ctx = browser.new_context(viewport={"width": 390, "height": 844}, device_scale_factor=2, is_mobile=True)
    page = ctx.new_page()
    page.goto(f"{base_url}/lesson/01_first_steps/01_hello")
    wait_ready(page)
    box = page.locator("#pyshala-instructions").bounding_box()
    assert box and box["width"] <= 390
    page.screenshot(path=shots / "mobile.png", full_page=True)
    ctx.close()


def test_dark_mode_is_remembered(page: Page, base_url: str, shots):
    page.goto(f"{base_url}/lesson/01_first_steps/01_hello")
    wait_ready(page)
    page.locator("#pyshala-theme").click()
    page.wait_for_timeout(500)
    page.reload()
    wait_ready(page)
    bg = page.evaluate("() => getComputedStyle(document.getElementById('pyshala-instructions')).backgroundColor")
    assert bg in ("rgb(15, 23, 42)",), bg
    page.screenshot(path=shots / "dark-mode.png")
