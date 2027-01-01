"""Application state management.

Everything in ``AppState`` is synced to the browser. Keep secrets (hidden
test cases, solutions before they are revealed) out of state fields: read
them from the lesson loader inside event handlers instead.
"""

from __future__ import annotations

import json
import os

import reflex as rx
from pydantic import BaseModel

from ..services.config_loader import get_app_config
from ..services.grading import answer_is_correct, explain_mismatch
from ..services.lesson_loader import get_lesson_loader
from ..services.local_executor import get_local_executor
from ..services.records import build_record, record_filename

# Keep browser storage bounded.
_MAX_DRAFTS = 500


class ModuleInfo(BaseModel):
    """Module information for display."""
    id: str = ""
    name: str = ""
    description: str = ""
    order: int = 0
    lesson_count: int = 0
    first_lesson_id: str = ""
    lesson_ids: list[str] = []
    completed_count: int = 0
    continue_lesson_id: str = ""


class LessonInfo(BaseModel):
    """Lesson information for lists."""
    id: str = ""
    title: str = ""
    description: str = ""
    order: int = 0


class TestCaseInfo(BaseModel):
    """Test case information (kept for backward compatibility; not in state)."""
    stdin: str = ""
    expected_output: str = ""
    description: str = ""
    hidden: bool = False


class TestResultInfo(BaseModel):
    """Test result information."""
    test_index: int = 0
    description: str = ""
    passed: bool = False
    stdin: str = ""
    expected_output: str = ""
    actual_output: str = ""
    error_message: str = ""
    hint: str = ""  # where the output first differs
    hidden: bool = False


class QuestionOptionInfo(BaseModel):
    """Question option for display."""
    id: str = ""
    text: str = ""


class QuestionInfo(BaseModel):
    """Question information for display."""
    id: str = ""
    type: str = ""  # "mcq" or "text"
    text: str = ""
    options: list[QuestionOptionInfo] = []
    multi_select: bool = False


class QuestionResultInfo(BaseModel):
    """Result for a single question."""
    question_id: str = ""
    correct: bool = False
    user_answer: list[str] = []
    correct_answer: list[str] = []


class IssueInfo(BaseModel):
    """A lesson problem shown to course authors."""
    file: str = ""
    location: str = ""
    message: str = ""
    severity: str = "error"


def _loads(raw: str, default):
    try:
        value = json.loads(raw) if raw else default
    except (TypeError, ValueError):
        return default
    return value if isinstance(value, type(default)) else default


class AppState(rx.State):
    """Global application state."""

    # Browser storage: survives refreshes and restarts, no accounts needed.
    progress_store: str = rx.LocalStorage("[]", name="pyshala_progress", sync=True)
    drafts_store: str = rx.LocalStorage("{}", name="pyshala_drafts")
    # The latest passing work per lesson, for the completion record.
    submissions_store: str = rx.LocalStorage("{}", name="pyshala_submissions")
    theme_store: str = rx.LocalStorage("", name="pyshala_theme", sync=True)

    # Module list for home page
    modules: list[ModuleInfo] = []
    course_issues: list[IssueInfo] = []

    # Current module details
    current_module_id: str = ""
    current_module_name: str = ""
    current_module_description: str = ""
    current_module_lesson_count: int = 0
    current_module_lessons: list[LessonInfo] = []

    # Current lesson details
    current_lesson_id: str = ""
    current_lesson_title: str = ""
    current_lesson_description: str = ""
    current_lesson_instructions: str = ""
    current_lesson_order: int = 0
    current_lesson_index: int = 0
    current_lesson_total: int = 0
    # Only the count is client-visible: test inputs and expected outputs stay
    # on the server so hidden tests stay hidden.
    current_lesson_test_count: int = 0
    loaded_revision: int = 0

    # Code editor state
    current_code: str = ""
    starter_code: str = ""
    editor_reset_count: int = 0  # Increment to force editor re-mount on reset
    code_lesson_key: str = ""  # lesson the editor content belongs to

    # Test execution state
    is_running: bool = False
    test_results: list[TestResultInfo] = []
    tests_all_passed: bool = False
    tests_passed_count: int = 0
    tests_total_count: int = 0
    failed_attempts: int = 0

    # Free-form run (no grading)
    run_stdin: str = ""
    show_stdin: bool = False
    run_stdout: str = ""
    run_stderr: str = ""
    run_status: str = ""  # "", "ok", "error", "timeout", "limit"
    run_message: str = ""

    # Hints and solution
    current_hints: list[str] = []
    hints_shown: int = 0
    solution_available: bool = False
    revealed_solution: str = ""

    # Error handling
    error_message: str = ""

    # UI state
    sidebar_collapsed: bool = False

    # Quiz state
    current_lesson_type: str = "code"  # "code" or "quiz"
    current_questions: list[QuestionInfo] = []
    quiz_responses: dict[str, list[str]] = {}  # {question_id: [selected_answers]}
    quiz_results: dict[str, QuestionResultInfo] = {}  # {question_id: result}
    quiz_submitted: bool = False
    quiz_all_correct: bool = False
    quiz_correct_count: int = 0
    quiz_total_count: int = 0

    # App config (loaded from config.yaml)
    app_title: str = "PyShala"
    app_subtitle: str = "Learn Python, One Lesson at a Time"
    app_description: str = "Interactive lessons with hands-on coding exercises and instant feedback"
    app_about_url: str = "https://github.com/dkedar7/pyshala"
    app_about_text: str = "About"
    app_icon: str = "graduation-cap"
    solution_mode: str = "after_attempt"

    # ------------------------------------------------------------------
    # Persistence helpers

    @rx.var
    def completed_lessons(self) -> list[str]:
        """Lessons completed in this browser ("module/lesson")."""
        return [str(x) for x in _loads(self.progress_store, [])]

    @rx.var
    def dark_mode(self) -> bool:
        return self.theme_store == "dark"

    def _mark_completed(self, full_id: str, work: dict) -> None:
        submissions = _loads(self.submissions_store, {})
        submissions[full_id] = work
        self.submissions_store = json.dumps(submissions)
        done = self.completed_lessons
        if full_id not in done:
            self.progress_store = json.dumps(done + [full_id])

    def _drafts(self) -> dict:
        return _loads(self.drafts_store, {})

    def _write_draft(self, key: str, code: str) -> None:
        if not key:
            return
        drafts = self._drafts()
        if code == self.starter_code or not code.strip():
            if key not in drafts:
                return
            drafts.pop(key, None)
        else:
            drafts.pop(key, None)
            drafts[key] = code  # re-insert so the newest drafts are kept
            while len(drafts) > _MAX_DRAFTS:
                drafts.pop(next(iter(drafts)))
        self.drafts_store = json.dumps(drafts)

    def reset_progress(self) -> None:
        """Forget completed lessons and saved code in this browser."""
        self.progress_store = "[]"
        self.drafts_store = "{}"
        self.submissions_store = "{}"
        self.load_modules()

    def download_record(self, form: dict):
        """Give the student a file with their passing work, for their teacher."""
        name = str(form.get("name", ""))
        course = {f"{m.id}/{i}" for m in self.modules for i in m.lesson_ids}
        record = build_record(
            name=name,
            course=self.app_title,
            completed=[i for i in self.completed_lessons if i in course],
            submissions=_loads(self.submissions_store, {}),
            drafts=self._drafts(),
        )
        return rx.download(data=record, filename=record_filename(name))

    # ------------------------------------------------------------------
    # Loading

    def load_config(self) -> None:
        """Load app configuration from config.yaml."""
        config = get_app_config()
        self.app_title = config.title
        self.app_subtitle = config.subtitle
        self.app_description = config.description
        self.app_about_url = config.about_url
        self.app_about_text = config.about_text
        self.app_icon = config.icon
        self.solution_mode = config.show_solutions

    def toggle_theme(self) -> None:
        """Toggle between light and dark theme (remembered in the browser)."""
        self.theme_store = "light" if self.dark_mode else "dark"

    def load_modules(self) -> None:
        """Load all modules (with this browser's progress)."""
        loader = get_lesson_loader()
        done = set(self.completed_lessons)
        modules = []
        for m in loader.get_all_modules():
            ids = [lesson.id for lesson in m.lessons]
            completed = [i for i in ids if f"{m.id}/{i}" in done]
            next_up = next((i for i in ids if f"{m.id}/{i}" not in done), ids[0] if ids else "")
            modules.append(
                ModuleInfo(
                    id=m.id,
                    name=m.name,
                    description=m.description,
                    order=m.order,
                    lesson_count=len(ids),
                    first_lesson_id=ids[0] if ids else "",
                    lesson_ids=ids,
                    completed_count=len(completed),
                    continue_lesson_id=next_up,
                )
            )
        self.modules = modules

        show_issues = os.getenv("PYSHALA_ENV", "dev") != "prod" and os.getenv(
            "PYSHALA_SHOW_ISSUES", "1"
        ) != "0"
        self.course_issues = [
            IssueInfo(file=i.file, location=i.location, message=i.message, severity=i.severity)
            for i in loader.issues
        ] if show_issues else []

    def load_progress(self) -> None:
        """Kept for compatibility: progress now lives in browser storage."""
        _loads(self.progress_store, [])

    def _load_module(self, module_id: str) -> None:
        """Load a specific module by ID."""
        loader = get_lesson_loader()
        module = loader.get_module(module_id)

        if module:
            self.current_module_id = module.id
            self.current_module_name = module.name
            self.current_module_description = module.description
            self.current_module_lesson_count = len(module.lessons)
            self.current_module_lessons = [
                LessonInfo(
                    id=lesson.id,
                    title=lesson.title,
                    description=lesson.description,
                    order=lesson.order,
                )
                for lesson in module.lessons
            ]
        else:
            self.current_module_id = ""
            self.current_module_name = ""
            self.current_module_description = ""
            self.current_module_lesson_count = 0
            self.current_module_lessons = []
            self.error_message = f"Module not found: {module_id}"

    def load_lesson_from_route(self) -> None:
        """Load lesson based on URL parameters."""
        params = self.router.page.params
        module_id = params.get("module_id", "")
        lesson_id = params.get("lesson_id", "")
        if module_id and lesson_id:
            self._load_lesson(module_id, lesson_id)

    def _load_lesson(self, module_id: str, lesson_id: str) -> None:
        """Load a specific lesson by module and lesson ID."""
        loader = get_lesson_loader()
        # Keep the student's work when revisiting the same, unchanged lesson.
        if (
            self.current_module_id == module_id
            and self.current_lesson_id == lesson_id
            and self.loaded_revision == loader.revision
        ):
            return

        # Save what was typed in the previous lesson before switching.
        if self.code_lesson_key:
            self._write_draft(self.code_lesson_key, self.current_code)

        lesson = loader.get_lesson(module_id, lesson_id)
        module = loader.get_module(module_id)
        self.loaded_revision = loader.revision

        if not (lesson and module):
            self.current_lesson_id = ""
            self.current_lesson_title = ""
            self.error_message = f"Lesson not found: {module_id}/{lesson_id}"
            return

        lesson_index = next(
            (i for i, l in enumerate(module.lessons) if l.id == lesson_id), 0
        )
        full_id = f"{module.id}/{lesson.id}"

        self.error_message = ""
        self.current_lesson_id = lesson.id
        self.current_lesson_title = lesson.title
        self.current_lesson_description = lesson.description
        self.current_lesson_instructions = lesson.instructions
        self.current_lesson_order = lesson.order
        self.current_lesson_index = lesson_index
        self.current_lesson_total = len(module.lessons)
        self.current_lesson_test_count = len(lesson.test_cases)
        self._load_module(module_id)
        self.current_lesson_type = lesson.lesson_type

        # Editor: restore this browser's draft, else the starter code.
        self.starter_code = lesson.starter_code
        self.current_code = self._drafts().get(full_id, lesson.starter_code)
        self.code_lesson_key = full_id
        self.editor_reset_count = self.editor_reset_count + 1

        # Results and run output
        self.test_results = []
        self.tests_all_passed = False
        self.tests_passed_count = 0
        self.tests_total_count = 0
        self.failed_attempts = 0
        self.run_stdout = ""
        self.run_stderr = ""
        self.run_status = ""
        self.run_message = ""

        # Hints and solution (the solution itself is fetched on request)
        self.current_hints = list(lesson.hints)
        self.hints_shown = 0
        self.solution_available = bool(lesson.solution)
        self.revealed_solution = ""

        # Quiz
        self.current_questions = [
            QuestionInfo(
                id=q.id,
                type=q.type,
                text=q.text,
                options=[QuestionOptionInfo(id=o.id, text=o.text) for o in q.options],
                multi_select=q.multi_select,
            )
            for q in lesson.questions
        ]
        self.quiz_responses = {}
        self.quiz_results = {}
        self.quiz_submitted = False
        self.quiz_all_correct = False
        self.quiz_correct_count = 0
        self.quiz_total_count = 0

    # ------------------------------------------------------------------
    # Editor

    def set_code(self, code: str) -> None:
        """Update the current code in the editor."""
        self.current_code = code

    def save_draft(self, _code: str = "") -> None:
        """Persist the editor content (called debounced while typing)."""
        self._write_draft(self.code_lesson_key, self.current_code)

    def toggle_sidebar(self) -> None:
        """Toggle sidebar visibility."""
        self.sidebar_collapsed = not self.sidebar_collapsed

    def reset_code(self) -> None:
        """Reset code to starter code."""
        self.current_code = self.starter_code
        self._write_draft(self.code_lesson_key, self.starter_code)
        self.editor_reset_count = self.editor_reset_count + 1  # Force editor re-mount
        self.test_results = []
        self.tests_all_passed = False
        self.tests_passed_count = 0
        self.tests_total_count = 0
        self.run_status = ""
        self.run_stdout = ""
        self.run_stderr = ""
        self.run_message = ""

    def toggle_stdin(self) -> None:
        self.show_stdin = not self.show_stdin

    def set_run_stdin(self, value: str) -> None:
        self.run_stdin = value

    def clear_run_output(self) -> None:
        self.run_status = ""
        self.run_stdout = ""
        self.run_stderr = ""
        self.run_message = ""

    # ------------------------------------------------------------------
    # Hints and solution

    def show_next_hint(self) -> None:
        if self.hints_shown < len(self.current_hints):
            self.hints_shown = self.hints_shown + 1

    @rx.var
    def visible_hints(self) -> list[str]:
        return self.current_hints[: self.hints_shown]

    @rx.var
    def has_more_hints(self) -> bool:
        return self.hints_shown < len(self.current_hints)

    @rx.var
    def can_reveal_solution(self) -> bool:
        if not self.solution_available or self.solution_mode == "never":
            return False
        if self.solution_mode == "always":
            return True
        return self.failed_attempts > 0 or self.lesson_completed

    def reveal_solution(self) -> None:
        """Send the solution to the browser, only if the course allows it now."""
        if not self.can_reveal_solution:
            return
        lesson = get_lesson_loader().get_lesson(self.current_module_id, self.current_lesson_id)
        self.revealed_solution = lesson.solution if lesson else ""

    def hide_solution(self) -> None:
        self.revealed_solution = ""

    # ------------------------------------------------------------------
    # Quiz

    def set_mcq_response(self, question_id: str, option_id: str, multi_select: bool) -> None:
        """Handle MCQ option selection."""
        if multi_select:
            self.set_mcq_response_multi(question_id, option_id)
        else:
            self.set_mcq_response_single(question_id, option_id)

    def set_mcq_response_single(self, question_id: str, option_id: str) -> None:
        """Handle single-select MCQ option selection (radio buttons)."""
        if self.quiz_submitted:
            return
        self.quiz_responses = {**self.quiz_responses, question_id: [option_id]}

    def set_mcq_response_multi(self, question_id: str, option_id: str) -> None:
        """Handle multi-select MCQ option selection (checkboxes)."""
        if self.quiz_submitted:
            return
        current = self.quiz_responses.get(question_id, [])
        if option_id in current:
            current = [x for x in current if x != option_id]
        else:
            current = current + [option_id]
        self.quiz_responses = {**self.quiz_responses, question_id: current}

    def set_text_response(self, question_id: str, value: str) -> None:
        """Handle text input response."""
        if self.quiz_submitted:
            return
        self.quiz_responses = {**self.quiz_responses, question_id: [value]}

    def submit_quiz(self) -> None:
        """Grade quiz responses on the server and show results."""
        lesson = get_lesson_loader().get_lesson(self.current_module_id, self.current_lesson_id)
        if not lesson:
            return

        results = {}
        correct_count = 0
        reveal_answers = get_app_config().show_solutions != "never"
        for question in lesson.questions:
            user_answer = self.quiz_responses.get(question.id, [])
            is_correct = answer_is_correct(question, user_answer)
            if is_correct:
                correct_count += 1
            results[question.id] = QuestionResultInfo(
                question_id=question.id,
                correct=is_correct,
                user_answer=user_answer,
                correct_answer=question.correct if reveal_answers else [],
            )

        self.quiz_results = results
        self.quiz_submitted = True
        self.quiz_correct_count = correct_count
        self.quiz_total_count = len(lesson.questions)
        self.quiz_all_correct = correct_count == len(lesson.questions)
        if self.quiz_all_correct:
            self._mark_completed(
                f"{self.current_module_id}/{self.current_lesson_id}",
                {"answers": dict(self.quiz_responses)},
            )

    def reset_quiz(self) -> None:
        """Reset quiz state for retry."""
        self.quiz_responses = {}
        self.quiz_results = {}
        self.quiz_submitted = False
        self.quiz_all_correct = False
        self.quiz_correct_count = 0
        self.quiz_total_count = 0

    # ------------------------------------------------------------------
    # Running code

    @rx.event(background=True)
    async def run_scratch(self) -> None:
        """Run the student's code with their own input, without grading."""
        async with self:
            if self.is_running:
                return
            self.is_running = True
            self.run_status = ""
            module_id = self.current_module_id
            lesson_id = self.current_lesson_id
            code = self.current_code
            stdin = self.run_stdin
            self._write_draft(self.code_lesson_key, code)

        try:
            lesson = get_lesson_loader().get_lesson(module_id, lesson_id)
            result = await get_local_executor().execute(
                source_code=code,
                stdin=stdin,
                data_files=lesson.data_files if lesson else [],
                timeout=lesson.timeout if lesson else None,
            )
            async with self:
                self.run_stdout = result.stdout
                self.run_stderr = result.stderr
                if result.timed_out:
                    self.run_status, self.run_message = "timeout", result.error_message
                elif result.output_limit_exceeded:
                    self.run_status, self.run_message = "limit", result.error_message
                elif result.is_success:
                    self.run_status, self.run_message = "ok", ""
                else:
                    self.run_status = "error"
                    self.run_message = result.hint if result.stderr else result.error_message
                self.is_running = False
        except Exception as e:  # pragma: no cover - defensive
            async with self:
                self.run_status = "error"
                self.run_message = f"Could not run code: {e}"
                self.is_running = False

    @rx.event(background=True)
    async def run_code(self) -> None:
        """Grade the current code against the lesson's test cases."""
        async with self:
            if self.is_running:
                return
            self.is_running = True
            self.test_results = []
            self.error_message = ""
            module_id = self.current_module_id
            lesson_id = self.current_lesson_id
            code = self.current_code
            self._write_draft(self.code_lesson_key, code)

        try:
            # Test cases come from the server-side lesson, never from client
            # state, so hidden tests cannot be read or tampered with.
            lesson = get_lesson_loader().get_lesson(module_id, lesson_id)
            if lesson is None:
                raise LookupError(f"Lesson not found: {module_id}/{lesson_id}")
            results = await get_local_executor().run_tests(
                source_code=code,
                test_cases=[tc.to_dict() for tc in lesson.test_cases],
                data_files=lesson.data_files,
                timeout=lesson.timeout,
            )

            infos = []
            for tr in results.test_results:
                tc = lesson.test_cases[tr.test_index]
                hint = ""
                if (
                    not tr.passed
                    and not tr.hidden
                    and not tr.error_message
                    and tc.match == "exact"
                    and not tc.check
                ):
                    hint = explain_mismatch(tr.actual_output, tr.expected_output)
                infos.append(
                    TestResultInfo(
                        test_index=tr.test_index,
                        description=tr.description,
                        passed=tr.passed,
                        stdin="" if tr.hidden else tr.stdin,
                        expected_output="" if tr.hidden else tr.expected_output,
                        actual_output=tr.actual_output,
                        error_message=tr.error_message,
                        hint=hint,
                        hidden=tr.hidden,
                    )
                )

            async with self:
                self.test_results = infos
                self.tests_all_passed = results.all_passed
                self.tests_passed_count = results.passed_count
                self.tests_total_count = results.total_tests
                if results.all_passed and module_id and lesson_id:
                    self._mark_completed(f"{module_id}/{lesson_id}", {"code": code})
                else:
                    self.failed_attempts = self.failed_attempts + 1
                self.is_running = False

        except Exception as e:
            async with self:
                self.error_message = f"Error running code: {str(e)}"
                self.test_results = []
                self.tests_all_passed = False
                self.tests_passed_count = 0
                self.tests_total_count = 0
                self.is_running = False

    # ------------------------------------------------------------------
    # Navigation

    @rx.var
    def has_next_lesson(self) -> bool:
        """Check if there's a next lesson."""
        return self.current_lesson_index < self.current_lesson_total - 1

    @rx.var
    def has_previous_lesson(self) -> bool:
        """Check if there's a previous lesson."""
        return self.current_lesson_index > 0

    @rx.var
    def next_lesson_url(self) -> str:
        """Get the next lesson URL or empty string."""
        next_idx = self.current_lesson_index + 1
        if 0 <= next_idx < len(self.current_module_lessons):
            return f"/lesson/{self.current_module_id}/{self.current_module_lessons[next_idx].id}"
        return ""

    @rx.var
    def previous_lesson_url(self) -> str:
        """Get the previous lesson URL or empty string."""
        prev_idx = self.current_lesson_index - 1
        if 0 <= prev_idx < len(self.current_module_lessons):
            return f"/lesson/{self.current_module_id}/{self.current_module_lessons[prev_idx].id}"
        return ""

    @rx.var
    def lesson_number(self) -> int:
        """Get the current lesson number (1-indexed)."""
        return self.current_lesson_index + 1

    @rx.var
    def editor_key(self) -> str:
        """Unique key that re-mounts the editor on lesson change or reset."""
        return f"{self.current_module_id}-{self.current_lesson_id}-{self.editor_reset_count}"

    @rx.var
    def lesson_completed(self) -> bool:
        """The current lesson was completed now or earlier in this browser."""
        full_id = f"{self.current_module_id}/{self.current_lesson_id}"
        return self.tests_all_passed or self.quiz_all_correct or full_id in self.completed_lessons

    @rx.var
    def total_lessons(self) -> int:
        return sum(m.lesson_count for m in self.modules)

    @rx.var
    def total_completed(self) -> int:
        return sum(m.completed_count for m in self.modules)
