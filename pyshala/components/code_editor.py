"""Code editor component using Monaco editor."""

import json

import reflex as rx
from reflex.config import get_config
from reflex_monaco.monaco import MonacoEditor

from ..state.app_state import AppState

# Where the web front end serves assets/monaco/vs (see scripts/vendor_monaco.py).
MONACO_PATH = "/monaco/vs"


class LocalMonacoEditor(MonacoEditor):
    """The Monaco editor, loaded from PyShala instead of a public CDN.

    Classrooms with no internet, or with the CDN blocked, get a working editor.
    """

    def add_imports(self) -> dict:
        """Import the loader that decides where Monaco comes from."""
        return {self.library: ["loader"]}

    def add_custom_code(self) -> list[str]:
        """Point the loader at our copy before any editor mounts."""
        path = get_config().prepend_frontend_path(MONACO_PATH)
        return [f"loader.config({{ paths: {{ vs: {json.dumps(path)} }} }});"]


monaco = LocalMonacoEditor.create


def code_editor(
    code: str,
    on_change: rx.EventHandler,
    height: str = "400px",
    editor_key: str = "",
) -> rx.Component:
    """Create a code editor component.

    Args:
        code: Current code content.
        on_change: Event handler for code changes.
        height: Editor height.
        editor_key: Unique key to force re-mount on lesson change.

    Returns:
        Code editor component.
    """
    return rx.box(
        monaco(
            key=editor_key,
            default_value=code,
            default_language="python",
            theme=rx.cond(AppState.dark_mode, "vs-dark", "vs-light"),
            # Update state on every keystroke (so Submit grades what is on
            # screen) and save a draft to browser storage once typing pauses.
            on_change=[on_change, AppState.save_draft.debounce(800)],
            options={
                "minimap": {"enabled": False},
                "fontSize": 14,
                "scrollBeyondLastLine": False,
                "automaticLayout": True,
                "tabSize": 4,
            },
            height=height,
            width="100%",
        ),
        width="100%",
        border_radius="0.375rem",
        overflow="hidden",
        box_shadow="0 1px 2px rgba(0, 0, 0, 0.08)",
    )


# Ctrl/Cmd+Enter submits, Ctrl/Cmd+Shift+Enter runs. Listen in the capture
# phase so the shortcut works while the Monaco editor has focus.
KEYBOARD_SHORTCUTS_JS = """
if (!window.__pyshalaShortcuts) {
  window.__pyshalaShortcuts = true;
  document.addEventListener('keydown', function (e) {
    if ((e.ctrlKey || e.metaKey) && e.key === 'Enter') {
      var id = e.shiftKey ? 'pyshala-run' : 'pyshala-submit';
      var btn = document.getElementById(id);
      if (btn && !btn.disabled) { e.preventDefault(); e.stopPropagation(); btn.click(); }
    }
  }, true);
}
"""


def keyboard_shortcuts() -> rx.Component:
    """Register editor keyboard shortcuts once per page load."""
    return rx.script(KEYBOARD_SHORTCUTS_JS)


def _muted() -> rx.Var:
    return rx.cond(AppState.dark_mode, "#9ca3af", "#6b7280")


def editor_toolbar(
    on_run: rx.EventHandler,
    on_reset: rx.EventHandler,
    is_running: rx.Var[bool],
) -> rx.Component:
    """Create the editor toolbar: Run, Submit, input toggle and Reset.

    Args:
        on_run: Event handler for the Submit button (grades the code).
        on_reset: Event handler for reset button.
        is_running: Whether code is currently being executed.

    Returns:
        Toolbar component.
    """
    return rx.vstack(
        rx.hstack(
            rx.tooltip(
                rx.button(
                    rx.icon("play", size=14),
                    rx.text("Run", font_size="0.8rem"),
                    id="pyshala-run",
                    on_click=AppState.run_scratch,
                    disabled=is_running,
                    variant="soft",
                    color_scheme="blue",
                    size="2",
                ),
                content="Run your code without grading (Ctrl+Shift+Enter)",
            ),
            rx.tooltip(
                rx.button(
                    rx.cond(
                        is_running,
                        rx.spinner(size="1"),
                        rx.icon("send", size=14),
                    ),
                    rx.text(rx.cond(is_running, "Running...", "Submit"), font_size="0.8rem"),
                    id="pyshala-submit",
                    on_click=on_run,
                    disabled=is_running,
                    color_scheme="green",
                    size="2",
                ),
                content="Check your code against the tests (Ctrl+Enter)",
            ),
            rx.button(
                rx.icon("keyboard", size=14),
                rx.text("Input", font_size="0.8rem"),
                on_click=AppState.toggle_stdin,
                variant=rx.cond(AppState.show_stdin, "solid", "ghost"),
                color_scheme="gray",
                size="2",
                title="Type input for your program's input() calls when you press Run",
            ),
            rx.spacer(),
            rx.button(
                rx.icon("rotate-ccw", size=14),
                rx.text("Reset", font_size="0.8rem"),
                on_click=on_reset,
                disabled=is_running,
                variant="ghost",
                color_scheme="gray",
                size="2",
                title="Replace your code with the starter code",
            ),
            spacing="2",
            width="100%",
            align="center",
            flex_wrap="wrap",
        ),
        rx.cond(
            AppState.show_stdin,
            rx.text_area(
                value=AppState.run_stdin,
                on_change=AppState.set_run_stdin,
                placeholder="Input for Run: one line per input() call",
                font_family="monospace",
                font_size="0.8rem",
                rows="3",
                width="100%",
            ),
        ),
        width="100%",
        spacing="2",
        padding_y="0.25rem",
    )


def run_output() -> rx.Component:
    """Output of the last Run (not graded)."""
    status_text = rx.match(
        AppState.run_status,
        ("ok", "Finished"),
        ("error", "Error"),
        ("timeout", "Timed out"),
        ("limit", "Output limit"),
        "",
    )
    status_color = rx.match(
        AppState.run_status,
        ("ok", "green"),
        ("timeout", "orange"),
        ("limit", "orange"),
        "red",
    )
    return rx.cond(
        AppState.run_status != "",
        rx.box(
            rx.hstack(
                rx.icon("terminal", size=14, color=_muted()),
                rx.text("Output", font_size="0.75rem", font_weight="600", color=_muted()),
                rx.badge(status_text, color_scheme=status_color, size="1"),
                rx.spacer(),
                rx.icon_button(
                    rx.icon("x", size=12),
                    on_click=AppState.clear_run_output,
                    variant="ghost",
                    size="1",
                    color_scheme="gray",
                    aria_label="Close output",
                ),
                width="100%",
                align="center",
            ),
            rx.el.pre(
                rx.cond(
                    (AppState.run_stdout == "") & (AppState.run_stderr == "") & (AppState.run_message == ""),
                    "(no output)",
                    AppState.run_stdout,
                ),
                rx.cond(
                    AppState.run_stderr != "",
                    rx.el.span(AppState.run_stderr, color=rx.cond(AppState.dark_mode, "#fca5a5", "#b91c1c")),
                ),
                rx.cond(
                    AppState.run_message != "",
                    rx.el.span(AppState.run_message, color=rx.cond(AppState.dark_mode, "#fdba74", "#c2410c")),
                ),
                id="pyshala-run-output",
                white_space="pre-wrap",
                word_break="break-word",
                font_family="ui-monospace, SFMono-Regular, Menlo, Consolas, monospace",
                font_size="0.8rem",
                max_height="240px",
                overflow_y="auto",
                margin="0",
                padding="0.5rem",
                border_radius="0.25rem",
                background=rx.cond(AppState.dark_mode, "#0f172a", "#111827"),
                color="#e5e7eb",
            ),
            width="100%",
            padding="0.5rem",
            border_radius="0.375rem",
            border=rx.cond(AppState.dark_mode, "1px solid #334155", "1px solid #e5e7eb"),
            background=rx.cond(AppState.dark_mode, "#1e293b", "white"),
        ),
    )
