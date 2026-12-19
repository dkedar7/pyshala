"""Hints (revealed one at a time) and the optional solution."""

import reflex as rx

from ..state.app_state import AppState


def _hint_item(hint: rx.Var[str], index: rx.Var[int]) -> rx.Component:
    return rx.hstack(
        rx.badge((index + 1).to_string(), color_scheme="amber", size="1", variant="soft"),
        rx.text(hint, font_size="0.8rem", color=rx.cond(AppState.dark_mode, "#fde68a", "#78350f")),
        align="start",
        spacing="2",
        width="100%",
    )


def help_panel() -> rx.Component:
    """Hint and solution controls for code lessons."""
    hint_label = rx.cond(
        AppState.hints_shown == 0,
        "Show a hint",
        "Next hint",
    )
    return rx.cond(
        (AppState.current_hints.length() > 0) | AppState.solution_available,
        rx.vstack(
            rx.cond(
                AppState.hints_shown > 0,
                rx.vstack(
                    rx.foreach(AppState.visible_hints, _hint_item),
                    id="pyshala-hints",
                    width="100%",
                    spacing="1",
                    padding="0.5rem",
                    border_radius="0.375rem",
                    background=rx.cond(AppState.dark_mode, "rgba(245, 158, 11, 0.12)", "#fffbeb"),
                    border=rx.cond(AppState.dark_mode, "1px solid rgba(245, 158, 11, 0.3)", "1px solid #fde68a"),
                ),
            ),
            rx.hstack(
                rx.cond(
                    AppState.has_more_hints,
                    rx.button(
                        rx.icon("lightbulb", size=14),
                        hint_label,
                        rx.text(
                            "(", AppState.hints_shown + 1, "/", AppState.current_hints.length(), ")",
                            font_size="0.7rem",
                            opacity="0.7",
                        ),
                        id="pyshala-hint",
                        on_click=AppState.show_next_hint,
                        variant="soft",
                        color_scheme="amber",
                        size="1",
                    ),
                ),
                rx.cond(
                    AppState.solution_available & (AppState.solution_mode != "never"),
                    rx.cond(
                        AppState.revealed_solution != "",
                        rx.button(
                            rx.icon("eye-off", size=14),
                            "Hide solution",
                            on_click=AppState.hide_solution,
                            variant="ghost",
                            color_scheme="gray",
                            size="1",
                        ),
                        rx.tooltip(
                            rx.button(
                                rx.icon("key-round", size=14),
                                "Show solution",
                                id="pyshala-solution",
                                on_click=AppState.reveal_solution,
                                disabled=~AppState.can_reveal_solution,
                                variant="ghost",
                                color_scheme="gray",
                                size="1",
                            ),
                            content=rx.cond(
                                AppState.can_reveal_solution,
                                "See one way to solve it",
                                "Available after you submit once",
                            ),
                        ),
                    ),
                ),
                spacing="2",
                width="100%",
                flex_wrap="wrap",
            ),
            rx.cond(
                AppState.revealed_solution != "",
                rx.box(
                    rx.code_block(
                        AppState.revealed_solution,
                        language="python",
                        show_line_numbers=True,
                        can_copy=True,
                        width="100%",
                        font_size="0.8rem",
                        theme=rx.cond(AppState.dark_mode, rx.code_block.themes.one_dark, rx.code_block.themes.one_light),
                    ),
                    id="pyshala-solution-code",
                    width="100%",
                ),
            ),
            width="100%",
            spacing="2",
        ),
    )
