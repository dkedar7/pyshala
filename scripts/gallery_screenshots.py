"""Screenshot an example course for the docs gallery.

Usage (with the course already being served):
    python scripts/gallery_screenshots.py EXAMPLE_NAME BASE_URL OUT_DIR

Writes OUT_DIR/<name>-home.png and OUT_DIR/<name>-lesson.png. The lesson shot
shows the first code lesson solved with its own `solution:`, tests passing.
Run from the repository root with pyshala importable.
"""

import sys
from pathlib import Path



from pyshala.services.lesson_loader import LessonLoader

EXAMPLES = ["functions-and-testing", "working-with-data", "text-processing", "algorithms", "quiz-showcase"]


def first_solvable_lesson(course: Path):
    modules = LessonLoader(str(course)).load_all()
    for module in modules:
        for lesson in module.lessons:
            if lesson.lesson_type == "code" and lesson.solution:
                return module.id, lesson
    for module in modules:  # quiz-only course
        if module.lessons:
            return module.id, module.lessons[0]
    raise SystemExit(f"{course} has no lessons")


def main(name: str, base_url: str, out_dir: str) -> None:
    from playwright.sync_api import expect, sync_playwright

    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    module_id, lesson = first_solvable_lesson(Path("examples") / name)

    with sync_playwright() as p:
        browser = p.chromium.launch()
        page = browser.new_page(viewport={"width": 1366, "height": 860}, device_scale_factor=1.5)
        page.set_default_timeout(60_000)

        page.goto(base_url)
        page.wait_for_load_state("networkidle")
        expect(page.locator(".pyshala-module-card").first).to_be_visible()
        page.screenshot(path=out / f"{name}-home.png")

        page.goto(f"{base_url}/lesson/{module_id}/{lesson.id}")
        page.wait_for_load_state("networkidle")
        expect(page.locator("#pyshala-submit, #pyshala-quiz-submit").first).to_be_enabled()
        if lesson.lesson_type == "code":
            page.wait_for_function("() => window.monaco && window.monaco.editor.getModels().length > 0")
            page.evaluate("(c) => window.monaco.editor.getModels()[0].setValue(c)", lesson.solution)
            page.wait_for_timeout(300)
            page.locator("#pyshala-submit").click()
            expect(page.locator("#pyshala-success")).to_be_visible()
        page.screenshot(path=out / f"{name}-lesson.png")
        browser.close()


if __name__ == "__main__":
    main(*sys.argv[1:4])
