"""Lesson loader service for parsing YAML lesson files."""

import os
import time
from pathlib import Path
from typing import Optional

from ..models.lesson import DataFile, Lesson, Question, TestCase, _text, _text_list, as_items
from ..models.module import Module
from .validation import Issue, load_yaml, validate_course

# How often (seconds) to check the lessons folder for edits.
_RELOAD_CHECK_INTERVAL = 1.0


class LessonLoader:
    """Service to load and cache lessons from YAML files."""

    def __init__(self, lessons_path: Optional[str] = None):
        """Initialize the lesson loader.

        Args:
            lessons_path: Path to the lessons directory.
                         Defaults to LESSONS_PATH env var or ./lessons
        """
        self.lessons_path = Path(
            lessons_path or os.getenv("LESSONS_PATH", "./lessons")
        )
        self._modules_cache: dict[str, Module] = {}
        self._lessons_cache: dict[str, Lesson] = {}
        self.issues: list[Issue] = []
        self.revision = 0  # bumped on every (re)load
        self._fingerprint: tuple = ()
        self._last_check = 0.0

    def _compute_fingerprint(self) -> tuple:
        """Cheap summary of the lessons folder: paths, sizes, mtimes."""
        entries = []
        try:
            for path in self.lessons_path.rglob("*"):
                if path.is_file():
                    st = path.stat()
                    entries.append((str(path), st.st_size, st.st_mtime_ns))
        except OSError:
            pass
        return tuple(sorted(entries))

    def reload_if_changed(self) -> bool:
        """Reload lessons if any file in the lessons folder changed.

        Lets authors edit YAML and refresh the browser without restarting.
        Checks at most once per second.
        """
        now = time.monotonic()
        if now - self._last_check < _RELOAD_CHECK_INTERVAL:
            return False
        self._last_check = now
        if self._compute_fingerprint() != self._fingerprint:
            self.load_all()
            return True
        return False

    def load_all(self) -> list[Module]:
        """Load all modules and lessons from the lessons directory.

        Returns:
            List of Module objects with their lessons populated.
        """
        self._modules_cache.clear()
        self._lessons_cache.clear()
        self._fingerprint = self._compute_fingerprint()
        self._last_check = time.monotonic()
        self.issues = validate_course(self.lessons_path)
        self.revision += 1

        modules = []

        if not self.lessons_path.exists():
            return modules

        # Each subdirectory is a module
        for module_dir in sorted(self.lessons_path.iterdir()):
            if not module_dir.is_dir():
                continue
            if module_dir.name.startswith("."):
                continue

            module = self._load_module(module_dir)
            if module:
                modules.append(module)
                self._modules_cache[module.id] = module

        # Sort modules by order
        modules.sort(key=lambda m: m.order)

        return modules

    def _load_module(self, module_dir: Path) -> Optional[Module]:
        """Load a single module from a directory.

        Args:
            module_dir: Path to the module directory.

        Returns:
            Module object or None if invalid.
        """
        module_file = module_dir / "module.yaml"
        module_id = module_dir.name

        data = None
        if module_file.exists():
            data, _errors = load_yaml(module_file, str(module_file))
        if isinstance(data, dict):
            lessons = data.get("lessons")
            if isinstance(lessons, str) and lessons:
                lessons = [lessons]
            if not isinstance(lessons, list):
                lessons = []
            data = {**data, "lessons": lessons}
            module = Module.from_dict(data, module_id=module_id)
            module.name = _text(module.name)
            module.description = _text(module.description)
        else:
            # Create module from directory name
            module = Module(
                id=module_id,
                name=module_id.replace("_", " ").replace("-", " ").title(),
            )

        # Load lessons
        module.lessons = self._load_module_lessons(module_dir, module)

        return module

    def _load_module_lessons(
        self, module_dir: Path, module: Module
    ) -> list[Lesson]:
        """Load all lessons for a module.

        Args:
            module_dir: Path to the module directory.
            module: The parent module.

        Returns:
            List of Lesson objects.
        """
        lessons = []

        # If module.yaml specifies lesson files, use that order
        if module.lesson_files:
            for i, filename in enumerate(module.lesson_files):
                lesson_path = module_dir / filename
                if lesson_path.exists():
                    lesson = self._load_lesson(lesson_path, module.id, order=i)
                    if lesson:
                        lessons.append(lesson)
                        self._lessons_cache[f"{module.id}/{lesson.id}"] = lesson
        else:
            # Auto-discover YAML files (excluding module.yaml)
            yaml_files = sorted(
                [
                    f
                    for f in module_dir.glob("*.yaml")
                    if f.name != "module.yaml"
                ]
            )
            for i, lesson_path in enumerate(yaml_files):
                lesson = self._load_lesson(lesson_path, module.id, order=i)
                if lesson:
                    lessons.append(lesson)
                    self._lessons_cache[f"{module.id}/{lesson.id}"] = lesson

        # Sort by order
        lessons.sort(key=lambda l: l.order)

        return lessons

    def _load_lesson(
        self, lesson_path: Path, module_id: str, order: int = 0
    ) -> Optional[Lesson]:
        """Load a single lesson from a YAML file.

        Args:
            lesson_path: Path to the lesson YAML file.
            module_id: ID of the parent module.
            order: Default order if not specified in YAML.

        Returns:
            Lesson object or None if invalid.
        """
        data, errors = load_yaml(lesson_path, str(lesson_path))
        if errors or not isinstance(data, dict):
            # Reported through self.issues (see validation.py).
            return None

        # Generate lesson ID from filename
        lesson_id = lesson_path.stem

        # Parse test cases
        as_list = as_items  # a single test or file written without "- " still counts

        test_cases = [
            TestCase.from_dict(tc) for tc in as_list(data.get("test_cases")) if isinstance(tc, dict)
        ]

        # Parse data files
        data_files = []
        for df_data in as_list(data.get("data_files")):
            if isinstance(df_data, str) and df_data:
                df_data = {"name": df_data, "path": df_data}
            if not isinstance(df_data, dict):
                continue
            df = DataFile.from_dict(df_data)
            # Load file content
            file_path = lesson_path.parent / df.path
            if file_path.exists():
                try:
                    with open(file_path, "rb") as f:
                        df.content = f.read()
                except OSError:
                    pass
            data_files.append(df)

        # Check for external instructions file
        instructions = data.get("instructions", "")
        instructions_file = data.get("instructions_file")
        if instructions_file:
            instructions_path = lesson_path.parent / instructions_file
            if instructions_path.exists():
                try:
                    instructions = instructions_path.read_text(encoding="utf-8")
                except (OSError, UnicodeDecodeError):
                    pass

        # Parse questions for quiz lessons
        questions = []
        for i, q_data in enumerate(as_list(data.get("questions"))):
            if isinstance(q_data, dict):
                q = Question.from_dict(q_data, i)
                q.options = [o for o in q.options if o.id]
                questions.append(q)

        timeout = data.get("timeout")
        if not isinstance(timeout, (int, float)) or isinstance(timeout, bool) or timeout <= 0:
            timeout = None
        order_value = data.get("order", order)
        if not isinstance(order_value, (int, float)) or isinstance(order_value, bool):
            order_value = order

        # Determine lesson type (default to "code" for backward compatibility)
        lesson_type = data.get("type", "code")

        lesson = Lesson(
            id=lesson_id,
            title=_text(data.get("title")) or lesson_id.replace("_", " ").title(),
            description=_text(data.get("description", "")),
            instructions=_text(instructions),
            starter_code=_text(data.get("starter_code", "")),
            order=order_value,
            module_id=module_id,
            lesson_type=lesson_type,
            test_cases=test_cases,
            data_files=data_files,
            questions=questions,
            hints=[h for h in _text_list(data.get("hints")) if h],
            solution=_text(data.get("solution", "")),
            timeout=float(timeout) if timeout else None,
        )

        return lesson

    def get_module(self, module_id: str) -> Optional[Module]:
        """Get a module by ID.

        Args:
            module_id: The module identifier.

        Returns:
            Module object or None if not found.
        """
        if not self._modules_cache:
            self.load_all()
        return self._modules_cache.get(module_id)

    def get_lesson(self, module_id: str, lesson_id: str) -> Optional[Lesson]:
        """Get a lesson by module and lesson ID.

        Args:
            module_id: The module identifier.
            lesson_id: The lesson identifier.

        Returns:
            Lesson object or None if not found.
        """
        if not self._lessons_cache:
            self.load_all()
        return self._lessons_cache.get(f"{module_id}/{lesson_id}")

    def get_all_modules(self) -> list[Module]:
        """Get all loaded modules.

        Returns:
            List of Module objects.
        """
        if not self._modules_cache:
            self.load_all()
        return list(self._modules_cache.values())

    def get_next_lesson(
        self, module_id: str, lesson_id: str
    ) -> Optional[Lesson]:
        """Get the next lesson after the given one.

        Args:
            module_id: Current module ID.
            lesson_id: Current lesson ID.

        Returns:
            Next Lesson object or None if at the end.
        """
        module = self.get_module(module_id)
        if not module:
            return None

        current_idx = None
        for i, lesson in enumerate(module.lessons):
            if lesson.id == lesson_id:
                current_idx = i
                break

        if current_idx is None or current_idx >= len(module.lessons) - 1:
            return None

        return module.lessons[current_idx + 1]

    def get_previous_lesson(
        self, module_id: str, lesson_id: str
    ) -> Optional[Lesson]:
        """Get the previous lesson before the given one.

        Args:
            module_id: Current module ID.
            lesson_id: Current lesson ID.

        Returns:
            Previous Lesson object or None if at the beginning.
        """
        module = self.get_module(module_id)
        if not module:
            return None

        current_idx = None
        for i, lesson in enumerate(module.lessons):
            if lesson.id == lesson_id:
                current_idx = i
                break

        if current_idx is None or current_idx <= 0:
            return None

        return module.lessons[current_idx - 1]


# Global instance
_loader: Optional[LessonLoader] = None


def get_lesson_loader() -> LessonLoader:
    """Get the global lesson loader instance."""
    global _loader
    if _loader is None:
        _loader = LessonLoader()
        _loader.load_all()
    else:
        _loader.reload_if_changed()
    return _loader
