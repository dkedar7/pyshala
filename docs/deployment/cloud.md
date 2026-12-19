# Cloud hosting

Any host that runs a container and supports WebSockets works. Use the
[Docker image](docker.md), then tell it two things:

1. **The port.** The image listens on `$PORT` (default `8080`). Most hosts
   set `PORT` for you or let you choose the internal port.
2. **The public address.** Set `PUBLIC_URL` to the URL students open, such as
   `https://my-course.fly.dev`.

Put your course in the image so it ships with each deploy:

```dockerfile title="Dockerfile (in your course repository)"
FROM ghcr.io/dkedar7/pyshala:latest
COPY --chown=pyshala lessons/ /lessons/
```

!!! note "Until the image is published"
    Build the base image yourself: `docker build -t pyshala
    https://github.com/dkedar7/pyshala.git`, then use `FROM pyshala`.

Then, whatever the host:

- **Memory:** at least 2 GB.
- **Instances:** exactly one (sessions are kept in memory).
- **Health check:** `/ping`.
- **Sleep on idle:** fine, but the first visitor waits for a cold start.

## Fly.io

```toml title="fly.toml"
app = "my-course"

[build]
  dockerfile = "Dockerfile"

[env]
  PUBLIC_URL = "https://my-course.fly.dev"

[http_service]
  internal_port = 8080
  force_https = true
  min_machines_running = 1

[[vm]]
  memory = "2gb"
```

`fly launch --no-deploy`, adjust the file, then `fly deploy`.

## Render

Create a **Web Service** from your course repository with the Docker
runtime. Set `PUBLIC_URL` to the service's `onrender.com` URL and the health
check path to `/ping`. Render sets `PORT`, which the image uses.

## Google Cloud Run

```bash
gcloud run deploy my-course --source . --port 8080 \
  --memory 2Gi --min-instances 1 --max-instances 1 \
  --session-affinity --timeout 3600 \
  --set-env-vars PUBLIC_URL=https://my-course-xxxxx.run.app
```

Deploy once to learn the URL, then set `PUBLIC_URL` and deploy again.
`--timeout 3600` keeps students' WebSocket connections open for up to an hour.

## Your own server

Run the container on port 8080 behind a reverse proxy that handles HTTPS and
WebSockets, e.g. Caddy:

```caddyfile
python.example.edu {
    reverse_proxy localhost:8080
}
```

with `PUBLIC_URL=https://python.example.edu`.
