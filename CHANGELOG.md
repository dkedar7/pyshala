# Changelog

All notable changes to this project will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.0.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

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
