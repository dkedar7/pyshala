"""Home page - displays all available modules."""

import reflex as rx

from ..components.navbar import navbar
from ..state.app_state import AppState, IssueInfo, ModuleInfo


def module_card(module: ModuleInfo) -> rx.Component:
    """Create a module card component.

    Args:
        module: ModuleInfo object.

    Returns:
        Module card component.
    """
    return rx.link(
        rx.box(
            rx.vstack(
                rx.hstack(
                    rx.cond(
                        (module.completed_count == module.lesson_count) & (module.lesson_count > 0),
                        rx.icon("circle-check", size=20, color="#10b981"),
                        rx.icon("book-open", size=20, color="#3b82f6"),
                    ),
                    rx.spacer(),
                    rx.badge(
                        module.completed_count.to_string() + " / " + module.lesson_count.to_string() + " lessons",
                        color_scheme=rx.cond(
                            (module.completed_count == module.lesson_count) & (module.lesson_count > 0),
                            "green",
                            "blue",
                        ),
                        size="1",
                    ),
                    width="100%",
                ),
                rx.heading(
                    module.name,
                    size="4",
                    color=rx.cond(AppState.dark_mode, "#f3f4f6", "#1f2937"),
                    margin_top="0.375rem",
                ),
                rx.text(
                    module.description,
                    color=rx.cond(AppState.dark_mode, "#9ca3af", "#6b7280"),
                    font_size="0.8rem",
                    line_height="1.5",
                    min_height="2.5rem",
                ),
                rx.spacer(),
                rx.progress(
                    value=rx.cond(
                        module.lesson_count > 0,
                        module.completed_count * 100 / module.lesson_count,
                        0,
                    ),
                    size="1",
                    color_scheme=rx.cond(module.completed_count == module.lesson_count, "green", "blue"),
                    width="100%",
                ),
                rx.text(
                    rx.cond(
                        module.completed_count == 0,
                        "Start",
                        rx.cond(module.completed_count == module.lesson_count, "Review", "Continue"),
                    ),
                    " →",
                    font_size="0.8rem",
                    font_weight="600",
                    color="#3b82f6",
                ),
                width="100%",
                height="100%",
                spacing="2",
                align="start",
            ),
            padding="1rem",
            background=rx.cond(AppState.dark_mode, "#1e293b", "white"),
            border_radius="0.5rem",
            border=rx.cond(AppState.dark_mode, "1px solid #374151", "none"),
            box_shadow="0 1px 2px rgba(0, 0, 0, 0.08)",
            _hover={
                "box_shadow": "0 4px 12px rgba(0, 0, 0, 0.15)",
                "transform": "translateY(-2px)",
            },
            transition="all 0.2s ease",
            height="100%",
            min_height="150px",
        ),
        href="/lesson/" + module.id + "/" + module.continue_lesson_id,
        class_name="pyshala-module-card",
        _hover={"text_decoration": "none"},
        width="100%",
    )


def empty_state() -> rx.Component:
    """Display when no modules are available."""
    return rx.center(
        rx.vstack(
            rx.icon(
                "folder-open",
                size=48,
                color=rx.cond(AppState.dark_mode, "#6b7280", "#9ca3af"),
            ),
            rx.heading(
                "No Lessons Yet",
                size="5",
                color=rx.cond(AppState.dark_mode, "#e5e7eb", "#374151"),
            ),
            rx.text(
                "Lessons will appear here once they're configured.",
                color=rx.cond(AppState.dark_mode, "#9ca3af", "#6b7280"),
                font_size="0.85rem",
                text_align="center",
            ),
            rx.text(
                "Add lessons as lessons/<module>/<lesson>.yaml, or run `pyshala new my-course` for a working example.",
                color=rx.cond(AppState.dark_mode, "#6b7280", "#9ca3af"),
                font_size="0.8rem",
                text_align="center",
            ),
            spacing="2",
            align="center",
            padding="2rem",
        ),
        width="100%",
        min_height="300px",
    )


def _issue_row(issue: IssueInfo) -> rx.Component:
    return rx.text(
        rx.text.strong(issue.file),
        rx.cond(issue.location != "", " [" + issue.location + "]", ""),
        ": ",
        issue.message,
        font_size="0.75rem",
        font_family="ui-monospace, Menlo, Consolas, monospace",
    )


def course_issues_banner() -> rx.Component:
    """Shown to course authors (not in prod) when lesson files have problems."""
    return rx.cond(
        AppState.course_issues.length() > 0,
        rx.callout.root(
            rx.callout.icon(rx.icon("triangle-alert")),
            rx.vstack(
                rx.text(
                    AppState.course_issues.length().to_string(),
                    " problem(s) in your lesson files. Fix them and refresh; ",
                    "run ",
                    rx.code("pyshala validate"),
                    " for details. Only visible in dev mode.",
                    font_size="0.8rem",
                    font_weight="500",
                ),
                rx.foreach(AppState.course_issues, _issue_row),
                spacing="1",
                align="start",
            ),
            color_scheme="orange",
            size="1",
            width="100%",
            id="pyshala-course-issues",
        ),
    )


def record_dialog() -> rx.Component:
    """Ask for a name, then download the completion record."""
    return rx.dialog.root(
        rx.dialog.trigger(
            rx.button("Download record", variant="ghost", size="1", id="pyshala-record"),
        ),
        rx.dialog.content(
            rx.dialog.title("Download your completion record"),
            rx.dialog.description(
                "A file with the lessons you've completed and the answers that passed. "
                "Send it to your teacher, who can check it.",
                size="2",
            ),
            rx.form(
                rx.vstack(
                    rx.text("Your name", as_="label", html_for="pyshala-record-name", size="2"),
                    rx.input(
                        id="pyshala-record-name",
                        name="name",
                        required=True,
                        max_length=100,
                        width="100%",
                    ),
                    rx.hstack(
                        rx.dialog.close(
                            rx.button("Cancel", type="button", variant="soft", color_scheme="gray"),
                        ),
                        rx.button("Download", type="submit", id="pyshala-record-download"),
                        spacing="3",
                        justify="end",
                        width="100%",
                    ),
                    spacing="3",
                    margin_top="1rem",
                ),
                on_submit=AppState.download_record,
            ),
            max_width="440px",
        ),
    )


def progress_summary() -> rx.Component:
    return rx.cond(
        AppState.total_completed > 0,
        rx.hstack(
            rx.text(
                "You've completed ",
                rx.text.strong(AppState.total_completed.to_string()),
                " of ",
                AppState.total_lessons.to_string(),
                " lessons.",
                font_size="0.85rem",
                color=rx.cond(AppState.dark_mode, "#9ca3af", "#6b7280"),
            ),
            record_dialog(),
            rx.alert_dialog.root(
                rx.alert_dialog.trigger(
                    rx.button("Reset progress", variant="ghost", color_scheme="gray", size="1"),
                ),
                rx.alert_dialog.content(
                    rx.alert_dialog.title("Reset your progress?"),
                    rx.alert_dialog.description(
                        "This forgets completed lessons and saved code in this browser. Download your record first if your teacher needs it. It can't be undone.",
                        size="2",
                    ),
                    rx.hstack(
                        rx.alert_dialog.cancel(rx.button("Cancel", variant="soft", color_scheme="gray")),
                        rx.alert_dialog.action(
                            rx.button("Reset", color_scheme="red", on_click=AppState.reset_progress),
                        ),
                        spacing="3",
                        justify="end",
                        margin_top="1rem",
                    ),
                ),
            ),
            spacing="3",
            align="center",
            justify="center",
            width="100%",
        ),
    )


def index() -> rx.Component:
    """Home page component displaying all modules.

    Returns:
        Home page component.
    """
    return rx.box(
        navbar(),
        rx.box(
            rx.vstack(
                # Hero section
                rx.box(
                    rx.vstack(
                        rx.heading(
                            AppState.app_subtitle,
                            size="6",
                            color=rx.cond(AppState.dark_mode, "#f3f4f6", "#1f2937"),
                            text_align="center",
                        ),
                        rx.text(
                            AppState.app_description,
                            color=rx.cond(AppState.dark_mode, "#9ca3af", "#6b7280"),
                            font_size="0.9rem",
                            text_align="center",
                            max_width="600px",
                        ),
                        progress_summary(),
                        spacing="2",
                        align="center",
                        padding_y="1.25rem",
                    ),
                    width="100%",
                ),
                course_issues_banner(),
                # Modules grid
                rx.cond(
                    AppState.modules.length() > 0,
                    rx.box(
                        rx.grid(
                            rx.foreach(
                                AppState.modules,
                                module_card,
                            ),
                            columns=rx.breakpoints(initial="1", sm="2", md="3"),
                            spacing="4",
                            width="100%",
                        ),
                        width="100%",
                    ),
                    empty_state(),
                ),
                width="100%",
                max_width="1200px",
                margin="0 auto",
                padding=rx.breakpoints(initial="1rem", md="1.5rem"),
                spacing="3",
            ),
            width="100%",
            min_height="calc(100vh - 44px)",
            background=rx.cond(AppState.dark_mode, "#0f172a", "#f9fafb"),
        ),
        on_mount=[AppState.load_config, AppState.load_modules],
        width="100%",
    )
