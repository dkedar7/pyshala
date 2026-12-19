"""App configuration model."""

import os
from dataclasses import dataclass, field

SOLUTION_MODES = ("after_attempt", "always", "never")


@dataclass
class AppConfig:
    """Application configuration loaded from config.yaml."""

    # App identity
    title: str = "PyShala"
    subtitle: str = "Learn Python, One Lesson at a Time"
    description: str = "Interactive lessons with hands-on coding exercises and instant feedback"

    # Navigation
    about_url: str = "https://github.com/dkedar7/pyshala"
    about_text: str = "About"

    # Branding (optional)
    icon: str = "graduation-cap"

    # When students may reveal a lesson's solution: after their first failed
    # submission (default), always, or never.
    show_solutions: str = "after_attempt"

    def to_dict(self) -> dict:
        """Convert to dictionary for serialization."""
        return {
            "title": self.title,
            "subtitle": self.subtitle,
            "description": self.description,
            "about_url": self.about_url,
            "about_text": self.about_text,
            "icon": self.icon,
            "show_solutions": self.show_solutions,
        }

    @classmethod
    def from_dict(cls, data: dict) -> "AppConfig":
        """Create from dictionary."""
        def text(key: str, default: str) -> str:
            value = data.get(key)
            return default if value is None else str(value)

        mode = text("show_solutions", "after_attempt").lower()
        config = cls(
            title=text("title", "PyShala"),
            subtitle=text("subtitle", "Learn Python, One Lesson at a Time"),
            description=text("description", "Interactive lessons with hands-on coding exercises and instant feedback"),
            about_url=text("about_url", "https://github.com/dkedar7/pyshala"),
            about_text=text("about_text", "About"),
            icon=text("icon", "graduation-cap"),
            show_solutions=mode if mode in SOLUTION_MODES else "after_attempt",
        )
        # Command-line flags (`--app-name`, `--app-description`) win over
        # config.yaml; PyShala exports them only when given.
        if os.getenv("APP_NAME"):
            config.title = os.environ["APP_NAME"]
        if os.getenv("APP_DESCRIPTION"):
            config.description = os.environ["APP_DESCRIPTION"]
        return config
