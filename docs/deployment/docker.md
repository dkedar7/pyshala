---
title: Host a Python course with Docker
description: Run PyShala in Docker on one port, let other machines in, and choose how much memory a class needs.
---

# Docker

The image runs PyShala behind a small proxy, so the whole app is on **one
port**. That makes it easy to put behind HTTPS or a cloud load balancer.

## Run it

```bash
docker run -p 8080:8080 --pids-limit 512 -v "$PWD/my-course:/lessons:ro" ghcr.io/dkedar7/pyshala
```

`--pids-limit` caps the processes in the container, so a fork bomb in student
code can't take down the host. Keep it on any server students use;
`docker-compose.yml` sets it too.

(Or build it yourself: `docker build -t pyshala https://github.com/dkedar7/pyshala.git`.)

Open <http://localhost:8080>. Without a mounted course, the sample course is
served.

## Let other machines in

Browsers need to know the address they reach the app at. Set `PUBLIC_URL` to
it:

```bash
docker run -p 8080:8080 --pids-limit 512 -v "$PWD/my-course:/lessons:ro" \
  -e PUBLIC_URL=http://192.168.1.20:8080 ghcr.io/dkedar7/pyshala
```

Behind HTTPS, use the public URL, e.g. `-e PUBLIC_URL=https://python.example.edu`.

## Without the internet

The image holds everything it needs, so it runs on a network with no internet
access (new in 0.5.0; before that, browsers fetched the code editor from a
public CDN). To move it to a computer that can't download it:

```bash
docker save ghcr.io/dkedar7/pyshala -o pyshala.tar   # with internet
docker load -i pyshala.tar                           # in the classroom
```

## Options

Anything after the image name is passed to `pyshala`:

```bash
docker run -p 8080:8080 -v "$PWD/my-course:/lessons:ro" ghcr.io/dkedar7/pyshala --max-execution-time 5
```

| Environment variable | Default | Meaning |
|---|---|---|
| `PUBLIC_URL` | `http://localhost:$PORT` | Address students open |
| `PORT` | `8080` | Port inside the container (some hosts set this for you) |
| `APP_NAME`, `APP_DESCRIPTION` | from `config.yaml` | Override the course title and description |

## Docker Compose

```yaml title="docker-compose.yml"
services:
  pyshala:
    image: ghcr.io/dkedar7/pyshala
    ports:
      - "8080:8080"
    volumes:
      - ./lessons:/lessons:ro
    environment:
      PUBLIC_URL: http://localhost:8080
    restart: unless-stopped
```

## What the image does for you

- Student code runs as an unprivileged user, never root.
- The web front end's packages are installed at build time, so a container
  starts in seconds rather than minutes.
- `/ping` is the health check.
- CI builds the image and runs the full browser test suite against it.

## Sizing

Give it **2 GB of memory** for a class. Each run of student code may use up
to 1 GB (`MAX_MEMORY_MB`); lower that for big classes on small machines. Run
**one instance**: student sessions live in memory, so a second replica
behind a load balancer would lose them. Scale up, not out.

For isolation from other systems, see [Security](security.md).
