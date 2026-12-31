"""Record the README demo: from a notebook to a student solving the lesson.

Usage (with the imported course already being served):
    python scripts/record_demo.py NOTEBOOK IMPORT_OUTPUT BASE_URL OUT.gif

NOTEBOOK is the notebook that was imported and IMPORT_OUTPUT a text file with
what `pyshala import` printed, so the recording shows real files and output.
"""

import html
import io
import json
import re
import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

SIZE = {"width": 1200, "height": 700}
CAPTION_HEIGHT = 56
COMMAND = "pyshala import weather.ipynb --output my-course"
PAGE = """<body style="margin:0;padding:28px 48px;background:{bg};color:{fg};
font:17px/1.5 system-ui,sans-serif">{body}</body>"""


class Recorder:
    def __init__(self, page):
        self.page = page
        self.frames: list[Image.Image] = []
        self.durations: list[int] = []

    def show(self, caption: str, seconds: float) -> None:
        shot = Image.open(io.BytesIO(self.page.screenshot())).convert("RGB")
        frame = Image.new("RGB", (shot.width, shot.height + CAPTION_HEIGHT), "#4f46e5")
        frame.paste(shot, (0, CAPTION_HEIGHT))
        ImageDraw.Draw(frame).text(
            (28, CAPTION_HEIGHT // 2), caption, "white", ImageFont.load_default(26), anchor="lm"
        )
        self.frames.append(frame)
        self.durations.append(int(seconds * 1000))

    def save(self, out: Path) -> None:
        # One palette for every frame, so colors don't flicker.
        sample = Image.new("RGB", (self.frames[0].width, self.frames[0].height * 3))
        for i, frame in enumerate((self.frames[0], self.frames[len(self.frames) // 2], self.frames[-1])):
            sample.paste(frame, (0, i * frame.height))
        palette = sample.quantize(255)
        frames = [f.quantize(palette=palette, dither=Image.Dither.NONE) for f in self.frames]
        out.parent.mkdir(parents=True, exist_ok=True)
        frames[0].save(
            out, save_all=True, append_images=frames[1:], duration=self.durations, loop=0, optimize=True
        )


def notebook_html(path: Path) -> str:
    cells = []
    for cell in json.loads(path.read_text(encoding="utf-8"))["cells"][1:4]:
        source = html.escape("".join(cell["source"]))
        if cell["cell_type"] == "code":
            cells.append(
                '<div style="display:flex;margin:14px 0"><span style="width:60px;color:#64748b;'
                'font:15px monospace;padding-top:13px">[ ]:</span><pre style="flex:1;margin:0;'
                "padding:12px 16px;background:#f5f5f5;border:1px solid #d4d4d4;"
                f'font:16px/1.5 monospace">{source}</pre></div>'
            )
        else:
            heading, _, text = source.partition("\n")
            text = re.sub("`(.+?)`", r"<code>\1</code>", text)
            cells.append(f'<div style="margin-left:60px"><h2>{heading.strip("# ")}</h2>{text}</div>')
    title = f'<div style="color:#64748b;font:15px monospace">{path.name}</div>'
    return PAGE.format(bg="#fff", fg="#111", body=title + "".join(cells))


def terminal_html(text: str) -> str:
    body = f'<pre style="font:19px/1.6 monospace;margin:0">{html.escape(text)}</pre>'
    return PAGE.format(bg="#0f172a", fg="#e2e8f0", body=body)


def main(notebook: str, import_output: str, base_url: str, out: str) -> None:
    from playwright.sync_api import expect, sync_playwright

    output = Path(import_output).read_text(encoding="utf-8")
    with sync_playwright() as p:
        browser = p.chromium.launch()
        page = browser.new_page(viewport=SIZE)
        page.set_default_timeout(60_000)
        rec = Recorder(page)

        page.set_content(notebook_html(Path(notebook)))
        rec.show("1. Start with a Jupyter notebook: an answer, then assert tests", 4)

        caption = "2. Import it as a course"
        for end in (0, 14, 28, len(COMMAND)):
            page.set_content(terminal_html(f"$ {COMMAND[:end]}\u2588"))
            rec.show(caption, 0.35)
        page.set_content(terminal_html(f"$ {COMMAND}\n{output}\n$ \u2588"))
        rec.show(caption, 3.5)

        # The lesson the import created, in the running app
        page.goto(base_url)
        page.wait_for_load_state("networkidle")
        page.locator(".pyshala-module-card").first.wait_for()
        page.goto(f"{base_url}/lesson/01_weather/01_celsius_to_fahrenheit")
        page.wait_for_load_state("networkidle")
        expect(page.locator("#pyshala-submit")).to_be_enabled()
        page.wait_for_function("() => window.monaco && window.monaco.editor.getModels().length > 0")

        def edit(old: str, new: str) -> None:
            page.evaluate(
                "([a, b]) => { const m = window.monaco.editor.getModels()[0];"
                " m.setValue(m.getValue().replace(a, b)); }",
                [old, new],
            )
            page.wait_for_timeout(400)

        caption = "3. Students write code in the browser; the answer is gone"
        rec.show(caption, 3)
        edit("# Write your code here\n    pass", "return c")
        rec.show(caption, 0.5)
        edit("return c", "return c * 9 / 5")
        rec.show(caption, 1)

        page.locator("#pyshala-submit").click()
        failure = page.get_by_text("100 °C is 212 °F, but got 180.0").first
        failure.wait_for()
        failure.scroll_into_view_if_needed()
        page.wait_for_timeout(500)
        rec.show("4. Your asserts tell them what went wrong", 4)

        edit("return c * 9 / 5", "return c * 9 / 5 + 32")
        rec.show("5. They fix it", 1.2)
        page.locator("#pyshala-submit").click()
        page.locator("#pyshala-success").wait_for()
        page.wait_for_timeout(500)
        rec.show("5. They fix it, and move on", 4)
        browser.close()

    rec.save(Path(out))
    print(f"{out}: {len(rec.frames)} frames, {Path(out).stat().st_size // 1024} KB")


if __name__ == "__main__":
    if len(sys.argv) != 5:
        raise SystemExit(__doc__)
    main(*sys.argv[1:])
