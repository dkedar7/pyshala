"""Lesson viewer page - displays lesson content and code editor."""

import reflex as rx

from ..components.code_editor import code_editor, editor_toolbar, keyboard_shortcuts, run_output
from ..components.help_panel import help_panel
from ..components.lesson_content import lesson_content, lesson_header
from ..components.navbar import navbar
from ..components.quiz_form import quiz_form, quiz_results_summary
from ..components.quiz_toolbar import quiz_toolbar
from ..components.sidebar import sidebar
from ..components.test_results import test_results
from ..state.app_state import AppState


def lesson_navigation() -> rx.Component:
    """Create the lesson navigation buttons.

    Returns:
        Navigation component.
    """
    return rx.hstack(
        rx.cond(
            AppState.has_previous_lesson,
            rx.link(
                rx.button(
                    rx.hstack(
                        rx.icon("arrow-left", size=14),
                        rx.text("Previous", font_size="0.8rem"),
                        spacing="1",
                    ),
                    variant="outline",
                    color_scheme="gray",
                    size="1",
                ),
                href=AppState.previous_lesson_url,
            ),
            rx.box(),
        ),
        rx.spacer(),
        rx.cond(
            AppState.has_next_lesson,
            rx.cond(
                AppState.lesson_completed,
                rx.link(
                    rx.button(
                        rx.text("Next lesson", font_size="0.8rem"),
                        rx.icon("arrow-right", size=14),
                        id="pyshala-next",
                        color_scheme="green",
                        size="2",
                    ),
                    href=AppState.next_lesson_url,
                ),
                rx.tooltip(
                    rx.button(
                        rx.text("Next lesson", font_size="0.8rem"),
                        rx.icon("arrow-right", size=14),
                        variant="outline",
                        color_scheme="gray",
                        size="2",
                        disabled=True,
                    ),
                    content="Complete this lesson to unlock the next one (or pick any lesson in the sidebar)",
                ),
            ),
            rx.cond(
                AppState.lesson_completed,
                rx.link(
                    rx.button(
                        rx.icon("trophy", size=14),
                        rx.text("Module complete: back to all modules", font_size="0.8rem"),
                        id="pyshala-module-done",
                        color_scheme="green",
                        size="2",
                    ),
                    href="/",
                ),
                rx.box(),
            ),
        ),
        width="100%",
        padding_y="0.5rem",
    )


PANE_HEIGHT = rx.breakpoints(initial="auto", md="calc(100vh - 44px)")
PANE_WIDTH = rx.breakpoints(initial="100%", md="50%")


def lesson_page() -> rx.Component:
    """Lesson viewer page component.

    Two panes side by side on wide screens (instructions | editor), stacked
    on phones and narrow windows.

    Returns:
        Lesson page component.
    """
    return rx.box(
        keyboard_shortcuts(),
        navbar(),
        rx.hstack(
            # Sidebar (hidden on narrow screens; use Previous/Next there)
            rx.box(
                sidebar(
                    module_name=AppState.current_module_name,
                    lessons=AppState.current_module_lessons,
                    module_id=AppState.current_module_id,
                    current_lesson_id=AppState.current_lesson_id,
                    completed_lessons=AppState.completed_lessons,
                ),
                display=rx.breakpoints(initial="none", md="block"),
                height="100%",
            ),
            # Main content area
            rx.box(
                rx.flex(
                    # Instructions
                    rx.box(
                        rx.vstack(
                            lesson_header(
                                title=AppState.current_lesson_title,
                                description=AppState.current_lesson_description,
                                lesson_number=AppState.lesson_number,
                                total_lessons=AppState.current_lesson_total,
                            ),
                            lesson_content(AppState.current_lesson_instructions),
                            width="100%",
                            spacing="2",
                            align="start",
                        ),
                        id="pyshala-instructions",
                        width=PANE_WIDTH,
                        padding="1rem",
                        overflow_y="auto",
                        height=PANE_HEIGHT,
                        background=rx.cond(AppState.dark_mode, "#0f172a", "white"),
                    ),
                    # Editor or quiz, and results
                    rx.box(
                        rx.cond(
                            AppState.current_lesson_type == "quiz",
                            rx.vstack(
                                quiz_toolbar(),
                                quiz_form(),
                                quiz_results_summary(),
                                lesson_navigation(),
                                width="100%",
                                spacing="2",
                                align="start",
                            ),
                            rx.vstack(
                                editor_toolbar(
                                    on_run=AppState.run_code,
                                    on_reset=AppState.reset_code,
                                    is_running=AppState.is_running,
                                ),
                                code_editor(
                                    code=AppState.current_code,
                                    on_change=AppState.set_code,
                                    height="320px",
                                    editor_key=AppState.editor_key,
                                ),
                                run_output(),
                                help_panel(),
                                test_results(
                                    results=AppState.test_results,
                                    is_running=AppState.is_running,
                                    all_passed=AppState.tests_all_passed,
                                    passed_count=AppState.tests_passed_count,
                                    total_count=AppState.tests_total_count,
                                ),
                                lesson_navigation(),
                                width="100%",
                                spacing="2",
                                align="start",
                            ),
                        ),
                        width=PANE_WIDTH,
                        padding="1rem",
                        overflow_y="auto",
                        height=PANE_HEIGHT,
                        background=rx.cond(AppState.dark_mode, "#1e293b", "#f9fafb"),
                    ),
                    direction=rx.breakpoints(initial="column", md="row"),
                    width="100%",
                    spacing="0",
                    align="start",
                ),
                flex="1",
                min_width="0",
                width="100%",
            ),
            width="100%",
            spacing="0",
            align="start",
        ),
        width="100%",
        min_height="100vh",
        height=rx.breakpoints(initial="auto", md="100vh"),
        overflow=rx.breakpoints(initial="visible", md="hidden"),
        background=rx.cond(AppState.dark_mode, "#0f172a", "white"),
    )
