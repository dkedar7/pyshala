# Changelog

All notable changes to this project will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.0.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

### Added
- **Completion records.** Students can download a file with the work that
  passed ("Download record" on the home page), and
  `pyshala results my-course records/` grades it again and lists who finished
  what, with `--csv` for a spreadsheet. No accounts or database: the work is
  checked, not the browser's list of completed lessons.
- `pyshala import lab.ipynb` makes a course from Jupyter notebooks. Each code
  cell followed by `assert` tests becomes a lesson, with the answer removed
  from the starter code and kept as the solution. nbgrader notebooks work as
  they are, including solution regions and hidden tests. The notebook's code
  is never run, and an existing course gets a new module.
- **The code editor works without the internet.** PyShala now serves the
  Monaco editor itself. It used to load from a public CDN, so students on a
  network that blocks it, or with no internet, had no editor. Only the
  computer that runs PyShala needs the internet, and only for the install
  and first start; the Docker image doesn't need it at all.
- `data_files` accepts plain file names: `data_files: [sales.csv]` is short
  for `name: sales.csv` and `path: sales.csv`.

### Fixed
- In the Docker image, the browser's request for a session cookie
  (`/_reflex/session`) went to the web front end and was refused with a 400.
  It now reaches the backend. Lessons worked before and still do.

## [0.4.3] - 2026-12-29

### Fixed
- Error messages showed the server's temporary path, e.g.
  `File "C:\Users\<server user>\AppData\Local\Temp\tmpab12\script.py"`,
  which told every student the server's user name and folders. Tracebacks
  now name the student's file `main.py`, and the run folder is hidden.
- An `EOFError` ("EOF when reading a line") now comes with a hint: input()
  was called with no input to read, or more times than the input has lines
  (with the count). Shown under Run and in test results.

## [0.4.2] - 2026-12-28

### Fixed
- Every start printed Reflex's "REFLEX_SECRET_KEY is not set" warning and
  made a new session key, so every open browser page lost its session when
  the server restarted. PyShala now creates a key once, keeps it in
  `PYSHALA_HOME/secret_key` (readable only by you), and passes it to Reflex.
  A `REFLEX_SECRET_KEY` you set yourself still wins. The Docker image's
  build-time warm-up uses a throwaway key, so no key ships in the image;
  each container creates its own on first start.
- From a source checkout (`pip install -e .`), `pyshala` with no path
  outside a course folder failed with "Lessons path does not exist" instead
  of serving the sample course as the help text promises.

## [0.4.1] - 2026-12-27

### Fixed
- A quoted true/false was read backwards: `hidden: "false"` hid the test,
  because any non-empty text counts as true. `hidden`, `ignore_case`,
  `ignore_whitespace` and `multi_select` now read `"false"`, `"no"`, `"off"`
  and `"0"` as false, and `pyshala validate` warns about the quotes. Other
  words (`hidden: sometimes`) are an error.
- A single test written without its leading `- ` (`test_cases:` followed by
  `expected_output: ...`) was dropped, leaving the lesson with no tests, so
  any submission completed it. It is now read as one test, and `validate`
  warns. The same goes for one data file, one quiz question, and a single
  lesson name in `module.yaml`'s `lessons`.
- A failed bare `assert` in a check said only "Check failed." It now names
  the failing line, e.g. "Check failed: assert f(1) == 2", in the app and in
  `pyshala validate --check-solutions`. Hidden tests still don't reveal it.

## [0.4.0] - 2026-12-26

### Added
- A shorter way to write quizzes. Question `id`s default to `q1`, `q2`... by
  position; options may be plain text (`options: ["5", "23"]`, ids `a`, `b`,
  ...); `correct` may give an option's exact text instead of its id; a
  question without `type` is `mcq` when it has options and `text` otherwise,
  and `multiple_choice`, `choice` and `short_answer` are accepted as types;
  `multi_select` turns on by itself when several options are correct.
  Quizzes written in the full form are unchanged.

### Fixed
- Two quiz questions without ids both got the id `""`, so an answer to one
  overwrote the other and the quiz was graded wrong. Each question now gets
  its own id.

## [0.3.5] - 2026-12-25

### Security
- A fork bomb in student code used to run until the time limit, and could
  exhaust the host first. On Windows, a submission may now start at most 64
  extra processes (`MAX_PROCESSES`, `0` disables), enforced by its Job Object.
  On Linux, the Docker docs and `docker-compose.yml` now set
  `--pids-limit 512` / `pids_limit`, which caps the container. `RLIMIT_NPROC`
  isn't used because it counts the user's processes machine-wide, including
  ones PyShala can't see, so it would break thread-using lessons on busy hosts.
- Numeric libraries (OpenBLAS, MKL, OpenMP, numexpr) in student code default to
  one thread, so `import numpy` doesn't start a thread per CPU on a shared
  server.

## [0.3.4] - 2026-12-24

### Added
- Python 3.14 and 3.15 are tested in CI and listed as supported. The locked
  dependencies were updated so every native package has wheels for 3.15
  (watchfiles, pydantic-core, markupsafe, pyyaml).

## [0.3.3] - 2026-12-23

### Fixed
- A busy port no longer fails deep inside Reflex's startup log. If the default
  port (3000 or 8000) is taken, PyShala uses the next free one and prints it.
  If you chose the port with `--port`/`--backend-port` (or the backend port is
  part of `--api-url`), PyShala stops at once with a clear message and a free
  port to try. Using the same port for both is refused.

## [0.3.2] - 2026-12-22

### Fixed
- Pointing `pyshala` at a lesson file, `config.yaml` or a module folder now
  says which course folder to pass instead, rather than "not a directory" or a
  stack of "not shown" warnings. `pyshala validate` gives the same hint.
- A mistyped command (`pyshala nwe`, `pyshala serve`, `pyshala init`) now
  suggests the right one instead of printing the usage text or a missing path.
- The code-lesson example in `llms.txt` (the reference for AI assistants that
  write lessons) had a solution that failed its own stdin test. It now shows a
  `check` + `expected_output` test that passes.

### Added
- Every lesson YAML example in the README, LESSONS.md and the docs is now
  tested: it must validate without errors, and its solution must pass its tests.

## [0.3.1] - 2026-12-20

### Fixed
- `pyshala validate` no longer adds a misleading "No lessons found" error when
  lesson files exist but contain invalid YAML; it reports the YAML error alone.
- Unknown lesson fields now suggest the real name for common synonyms, such as
  `question` → `text`, `answer` → `correct`, `choices` → `options`,
  `input` → `stdin` and `output` → `expected_output`.

## [0.3.0] - 2026-12-19

### Added
- **Documentation site** rewritten, with an **example gallery**: five complete
  courses (functions and testing, working with data, text processing,
  algorithms, quizzes) whose screenshots come from the running app on every
  docs build. New pages: YAML reference, hints and solutions, validating a
  course, what students see.
- `pyshala new PATH --example NAME` copies one of the gallery courses.
- `pyshala --api-url URL` lets students on other machines use the course
  (before, the page only worked on the machine running PyShala).
- Docker image rebuilt: one port behind a small proxy (ready for HTTPS and
  cloud hosts), `PUBLIC_URL` for the address students open, runs as a
  non-root user, starts in seconds. CI runs the browser tests against it.
  Release tags publish it to `ghcr.io`.
- **Run** button: run code with your own input (an optional input box for
  `input()` calls) and see the output, without grading. **Submit** grades.
  Shortcuts: Ctrl/Cmd+Enter submits, Ctrl/Cmd+Shift+Enter runs.
- Progress, code and the dark-mode choice are saved in the browser
  (`localStorage`). They survive refreshes and restarts, with no accounts.
  Before, a refresh lost everything.
- The home page shows each module's progress with a Start/Continue/Review
  link to the first unfinished lesson, the overall progress, and a "Reset
  progress" button.
- Hints are revealed one at a time. Solutions can be revealed after a failed
  submission (`show_solutions: after_attempt | always | never` in
  config.yaml).
- Failed tests say where the output differs, e.g. "Line 2 differs: expected
  '3.0', got '3'", or "differs only in upper/lower case".
- Responsive layout: lessons stack vertically on phones and narrow windows.
- In dev mode, the home page lists problems in your lesson files.
- Quiz questions and options render Markdown (inline code, bold, links).
- After the last lesson of a module, a button leads back to all modules.
- Browser tests (Playwright) in CI cover the full student flow.
- `pyshala validate PATH`: checks a course and reports each problem with its
  file, field (or line number for YAML syntax errors) and a fix: typos in
  field names ("did you mean 'title'?"), missing data files, invalid regexes,
  quiz answers that point at missing options, and more. Exits non-zero on
  errors; `--strict` also fails on warnings.
- `pyshala validate --check-solutions` runs each lesson's `solution:` against
  its tests, so you know every lesson is solvable.
- `pyshala new PATH` creates a working starter course.
- `pyshala` prints lesson problems at startup instead of silently dropping
  broken lessons.
- Lessons and `config.yaml` reload when you edit them: refresh the browser,
  no restart needed.
- New lesson fields (all optional, existing lessons are unchanged):
  - `check:` on a test case: Python code that runs after the student's code,
    e.g. `assert add(2, 3) == 5`, so lessons can test functions, not just
    printed output. A failing assert's message is shown to the student.
  - `match: exact | contains | regex`, `ignore_case:` and
    `ignore_whitespace:` on a test case.
  - `solution:` (never sent to the browser), `hints:`, and a per-lesson
    `timeout:`.

### Changed
- `--app-name` and `--app-description` now override `title` and
  `description` in config.yaml (and set the browser tab title). Before,
  `--app-name` only changed the tab title, and the navbar always showed
  config.yaml's title or "PyShala".
- Requires Reflex 0.9 or newer.

### Fixed
- In multi-select quiz questions, clicking an option's text did nothing;
  the whole row is now clickable.
- Lesson files are read as UTF-8 on every platform. On Windows, lessons with
  curly quotes, accents or non-Latin text crashed or showed garbled text.
- `expected_output: 42` (a number in YAML) no longer crashes grading.
- `correct: Paris` (a single text answer without a list) was treated as the
  list of letters `P, a, r, i, s`.
- The bundled sample course's data lesson required pandas, which isn't
  installed with PyShala; it now uses the built-in `csv` module. Every
  sample lesson has a solution and hints, and passes
  `pyshala validate --check-solutions`.

### Security
- Hidden test cases no longer reach the browser. Test inputs and expected
  outputs used to be part of the client-synced app state; grading now reads
  them from the lesson files on the server.
- Student code runs with a scrubbed environment: no server environment
  variables or secrets. `HOME` and temp dirs point to the throwaway
  working directory.
- Memory limit for student code (`MAX_MEMORY_MB`, default 1024; enforced with
  `RLIMIT_AS` on Linux/macOS and the Job Object on Windows), plus a 64 MB
  file-size cap on Linux/macOS.
- At most `MAX_CONCURRENT_RUNS` submissions (default: CPU count) run at once;
  the rest wait instead of overloading the server.
- Lesson data files can no longer be written outside the working directory.

### Documentation
- New "Security and isolation" page: what PyShala enforces, what a subprocess
  can't protect against, and how to deploy for untrusted users.

## [0.2.0] - 2026-12-19

### Fixed
- `pip install pyshala && pyshala` now starts the app. The wheel did not ship
  `rxconfig.py`, so Reflex had no config to run from; PyShala now runs Reflex
  from a workspace in `~/.pyshala/app` (override with `PYSHALA_HOME`) built
  from files shipped inside the package. The stray top-level `assets/`
  package is gone from site-packages.
- Grading on Windows: multi-line output (`\r\n`) no longer fails tests that
  expect `\n`.
- The execution time limit now kills the whole process tree, including
  subprocesses started by student code (process group on Linux/macOS, Job
  Object on Windows, where a venv `python.exe` launcher previously kept the
  real interpreter running).
- A background process left behind by student code no longer stalls grading.
- Fresh installs crashed with `ModuleNotFoundError: pydantic`: PyShala imports
  pydantic but did not declare it, and current Reflex no longer pulls it in.
  It is now a declared dependency.
- `pyshala` now exits non-zero when the Reflex server fails.
- `pyshala --version` reported 0.1.0; the version now comes from package metadata.

### Added
- Zero-config start: with no lessons path and no `./lessons` folder, `pyshala`
  serves the bundled sample course.
- Output limit: student code that prints more than 1 MB per stream (configurable
  with `MAX_OUTPUT_BYTES`) is stopped with a clear "Output limit exceeded"
  message instead of filling server memory.
- Clearer errors for a missing or non-directory lessons path.
- Test workflow: pytest on Python 3.10–3.13 (plus Windows), and a clean-venv
  wheel install that boots the app and checks both servers respond.

## [0.1.1] - 2026-01-18

### Added
- **Quiz Lessons**: New lesson type supporting multiple choice questions (MCQ) and text-based questions
  - Single-select MCQ with radio buttons
  - Multi-select MCQ with checkboxes
  - Text input questions with case-insensitive matching
  - Automatic grading with instant feedback
- **App Configuration**: New `config.yaml` file for customizing:
  - App title and subtitle
  - Home page description
  - About link URL and text
  - Navbar icon (Lucide icons)
- **Enhanced Documentation**: Comprehensive guide for building effective modules, quiz best practices, and LLM prompt templates

### Changed
- Simplified navigation by removing intermediate module page - users now go directly from home to lessons
- Renamed "Run Code" button to "Submit" for consistency across code and quiz lessons

### Fixed
- Fixed rxconfig.py location for proper package structure
- Added .gitignore to exclude build artifacts

## [0.1.0] - 2025-01-18

### Added
- Initial public release
- Interactive Python lessons with live code execution
- Monaco code editor integration
- Automated test case validation with instant feedback
- YAML-based lesson configuration
- Module and lesson organization system
- Data file support for lessons (CSV, JSON, etc.)
- Local Python code execution (no Docker required)
- CLI tool (`pyshala`) with configurable options
- Python API for programmatic usage
- Dark mode theme toggle
- Collapsible sidebar navigation
- Session-based progress tracking
- Customizable app name and description
- Docker deployment support

### Features
- **Lesson System**: Create custom lessons using simple YAML files
- **Code Execution**: Secure local Python subprocess execution with timeout
- **Test Cases**: Define test cases with expected outputs, hidden tests support
- **UI/UX**: Responsive design with light/dark themes, compact layout
- **CLI**: Full-featured command line interface with all configuration options
- **API**: Python API for embedding in custom applications

### Documentation
- README with quick start guide
- LESSONS.md guide for content creators
- Docker deployment instructions
- Environment variable configuration
