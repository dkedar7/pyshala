---
title: Install PyShala
description: Install PyShala with pip, uv or pipx, and what to expect the first time it starts.
---

# Installation

PyShala needs **Python 3.10 or newer**.

=== "pip"

    ```bash
    pip install pyshala
    ```

=== "uv"

    ```bash
    uv tool install pyshala      # as a command-line tool
    # or, inside a project:
    uv add pyshala
    ```

=== "pipx"

    ```bash
    pipx install pyshala
    ```

Check it worked:

```bash
pyshala --version
```

## The first start

PyShala's web interface is built with [Reflex](https://reflex.dev). The first
time you run `pyshala`, Reflex sets up its frontend toolchain and JavaScript
packages, which needs an internet connection and takes a minute or two.
Later starts reuse that setup (kept in `~/.pyshala/app`; set `PYSHALA_HOME`
to move it) and take a few seconds.

### Without the internet

After that first start, nothing needs the internet: not the server, and not
the students' browsers, which load everything, including the code editor,
from PyShala (the editor is new in 0.5.0; it used to come from a public CDN).
For a classroom without internet, start PyShala once at home or on another
network, then bring the computer in. Start it again after upgrading PyShala,
too. The [Docker image](../deployment/docker.md#without-the-internet) is ready
without that first start.

Images and links that your own lessons point to on other sites still need
the internet.

## Which Python runs student code?

By default, student code runs with the same Python interpreter as PyShala,
so it can import anything installed alongside PyShala. To give students
extra packages (say, `numpy`) without adding them to PyShala's environment,
point `--python-path` at another interpreter:

```bash
python -m venv course-env
course-env/bin/pip install numpy
pyshala my-course --python-path course-env/bin/python
```

## Install from source

```bash
git clone https://github.com/dkedar7/pyshala.git
cd pyshala
uv sync --extra dev
uv run pyshala            # serves ./lessons, the sample course
uv run pytest             # unit tests
```

## Next

[Quick start →](quickstart.md)
