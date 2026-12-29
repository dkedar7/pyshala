---
title: Running student code safely
description: What PyShala limits when it runs student code, what it doesn't protect against, and what to add before you open a course to the public.
---

# Security and isolation

PyShala runs student code on your server. Before you open it to the internet,
here is exactly what it does and doesn't protect against.

## What PyShala enforces

Every submission runs in a fresh Python subprocess with:

| Protection | Default | Setting |
|---|---|---|
| Time limit for the whole process tree (child processes included) | 10 s | `--max-execution-time` / `MAX_EXECUTION_TIME` |
| Memory limit | 1024 MB | `MAX_MEMORY_MB` (`0` disables) |
| Output cap per stream | 1 MB | `MAX_OUTPUT_BYTES` |
| Concurrent submissions (the rest queue) | CPU count | `MAX_CONCURRENT_RUNS` |
| Processes student code can start (stops fork bombs) | 64 on Windows; on Linux use `docker run --pids-limit 512` (set in `docker-compose.yml`) | `MAX_PROCESSES` (`0` disables) |
| Largest file it can write (Linux/macOS) | 64 MB | — |
| Environment | Scrubbed: no server variables or secrets, `HOME`/`TMP` point to a throwaway directory | — |
| Browser session signing key | Created on first start in `PYSHALA_HOME/secret_key` (owner-only), never baked into the Docker image | `REFLEX_SECRET_KEY` |

Hidden test cases never leave the server. The browser only receives a test's
description and, after grading, the result. Grading always uses the lesson
files on disk, never data sent by the browser.

## What it does not do

A subprocess is **not a security sandbox**. Student code runs as the same OS user
as PyShala, so it can:

- read any file that user can read (including your lessons, which contain the
  expected outputs of hidden tests),
- open network connections,
- see other processes.

That's fine for a classroom of people you trust, a workshop, or a course
you run on your own machine. It isn't fine for anonymous users on the public
internet.

## Running for untrusted users

Put an OS-level boundary around PyShala and keep it away from anything
valuable:

- **Run it in a container or a dedicated VM**, not on a machine with other
  services or credentials. See the [Docker guide](docker.md).
- **Run it as an unprivileged user** that owns nothing but PyShala's own files.
- **Mount lessons read-only**, so student code can't change them.
- **Limit resources at the container level** as well (for example
  `--memory 2g --pids-limit 256`), as a backstop for PyShala's own limits.
- **Put it behind authentication** (an identity-aware proxy, Cloudflare
  Access, or basic auth in your reverse proxy) if it shouldn't be public.
- **Restrict outbound network access** with firewall rules or a network
  policy if lessons don't need the internet.
