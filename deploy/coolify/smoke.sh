#!/bin/bash
# Prove the published proxy serves the shell and still requires the token,
# and that the dashboard itself still refuses a public Host.
set -euo pipefail

port="${1:-8080}"
container="${2:-}"

echo "Waiting for http://127.0.0.1:${port}/"
ready=0
for _ in $(seq 1 60); do
  if curl -fsS -o /dev/null "http://127.0.0.1:${port}/"; then
    ready=1
    break
  fi
  sleep 2
done
if [ "$ready" != 1 ]; then
  echo "dashboard did not become ready" >&2
  exit 1
fi

body="$(mktemp)"
trap 'rm -f "$body"' EXIT

code="$(curl -sS -o "$body" -w "%{http_code}" \
  -H "Host: sellbird.example" \
  -H "Origin: https://sellbird.example" \
  "http://127.0.0.1:${port}/api/stats")"
echo "proxied /api/stats: ${code}"
if [ "$code" != "401" ]; then
  echo "expected 401 from the proxy" >&2
  cat "$body" >&2 || true
  exit 1
fi
if grep -q bad_host "$body"; then
  echo "proxy left a public Host in place" >&2
  exit 1
fi

home_code="$(curl -sS -o /dev/null -w "%{http_code}" \
  -H "Host: sellbird.example" \
  -H "Origin: https://sellbird.example" \
  "http://127.0.0.1:${port}/")"
echo "proxied /: ${home_code}"
if [ "$home_code" != "200" ]; then
  echo "expected 200 from the shell" >&2
  exit 1
fi

if [ -n "$container" ]; then
  running="$(docker inspect -f '{{.State.Running}}' "$container")"
  if [ "$running" != "true" ]; then
    echo "container is not running" >&2
    exit 1
  fi
  direct="$(docker exec "$container" curl -sS -o /tmp/sellbird-direct-body -w "%{http_code}" \
    -H "Host: sellbird.example" \
    "http://127.0.0.1:5555/api/stats")"
  echo "direct /api/stats: ${direct}"
  if [ "$direct" != "400" ]; then
    echo "dashboard should still refuse a public Host on 5555" >&2
    docker exec "$container" cat /tmp/sellbird-direct-body >&2 || true
    exit 1
  fi
fi

echo "smoke ok"
