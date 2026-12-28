#!/bin/sh
# Start Caddy on $PORT and PyShala behind it.
#   entrypoint.sh [pyshala options]   serve /lessons (or the sample course)
#   entrypoint.sh --warm-up           start once and stop (used at build time)
set -e

PORT="${PORT:-8080}"
PUBLIC_URL="${PUBLIC_URL:-http://localhost:${PORT}}"

if [ "$1" = "--warm-up" ]; then
    # A throwaway key, so no secret is written into the image: each container
    # creates its own in $PYSHALA_HOME on first start.
    REFLEX_SECRET_KEY="$(od -An -N32 -tx1 /dev/urandom | tr -d ' \n')" \
        pyshala --host 127.0.0.1 > /tmp/warm-up.log 2>&1 &
    pid=$!
    for _ in $(seq 1 180); do
        if curl -fs http://127.0.0.1:8000/ping > /dev/null && curl -fs http://127.0.0.1:3000 > /dev/null; then
            kill "$pid"; wait "$pid" 2>/dev/null || true
            pkill -f "reflex run" 2>/dev/null || true
            rm -f "${PYSHALA_HOME:-$HOME/.pyshala}/secret_key"
            echo "Warm-up done."; exit 0
        fi
        sleep 2
    done
    cat /tmp/warm-up.log; exit 1
fi

# Serve the mounted course if there is one, else the bundled sample.
if [ -n "$(ls -A /lessons 2>/dev/null)" ]; then
    set -- /lessons "$@"
fi

caddy start --config "$HOME/Caddyfile" --adapter caddyfile > /dev/null
echo "PyShala is starting at ${PUBLIC_URL}"
exec pyshala "$@" --host 127.0.0.1 --port 3000 --backend-port 8000 --api-url "$PUBLIC_URL"
