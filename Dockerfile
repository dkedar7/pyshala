# PyShala: one container, one port.
#
#   docker build -t pyshala .
#   docker run -p 8080:8080 -v "$PWD/my-course:/lessons:ro" pyshala
#
# Open http://localhost:8080. When students reach it at another address, set
# PUBLIC_URL to that address (e.g. -e PUBLIC_URL=https://python.example.edu).
# Without a mounted course, the bundled sample course is served.

FROM python:3.12-slim

ARG CADDY_VERSION=2.8.4
ARG NODE_MAJOR=22

RUN apt-get update \
    && apt-get install -y --no-install-recommends curl ca-certificates unzip \
    && curl -fsSL "https://deb.nodesource.com/setup_${NODE_MAJOR}.x" | bash - \
    && apt-get install -y --no-install-recommends nodejs \
    && arch="$(dpkg --print-architecture)" \
    && curl -fsSL "https://github.com/caddyserver/caddy/releases/download/v${CADDY_VERSION}/caddy_${CADDY_VERSION}_linux_${arch}.tar.gz" \
       | tar -xz -C /usr/local/bin caddy \
    && rm -rf /var/lib/apt/lists/*

COPY . /src
RUN pip install --no-cache-dir /src && rm -rf /src

# Student code runs as this unprivileged user, never as root.
RUN useradd --create-home --uid 1000 pyshala && mkdir -p /lessons && chown pyshala /lessons
USER pyshala
WORKDIR /home/pyshala
ENV PYTHONUNBUFFERED=1 \
    PYSHALA_HOME=/home/pyshala/.pyshala \
    REFLEX_TELEMETRY_ENABLED=false \
    PORT=8080

COPY --chown=pyshala docker/Caddyfile /home/pyshala/Caddyfile
COPY --chown=pyshala --chmod=755 docker/entrypoint.sh /home/pyshala/entrypoint.sh

# Install the web front end's packages now, so containers start in seconds.
RUN /home/pyshala/entrypoint.sh --warm-up

EXPOSE 8080
HEALTHCHECK --interval=30s --timeout=5s --start-period=120s --retries=3 \
    CMD curl -fs "http://localhost:${PORT}/ping" || exit 1

ENTRYPOINT ["/home/pyshala/entrypoint.sh"]
