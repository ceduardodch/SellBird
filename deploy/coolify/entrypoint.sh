#!/bin/bash
# Coolify starts this as root so volume mounts can be handed to sellbird.
# nginx listens on 0.0.0.0:8080. The dashboard stays on 127.0.0.1:5555.
set -euo pipefail

home="${SELLBIRD_HOME:-/var/lib/sellbird}"
export SELLBIRD_HOME="$home"
export PYTHONPATH="${PYTHONPATH:-/app}"
export CODEX_HOME="${CODEX_HOME:-/home/sellbird/.codex}"
export PATH="/home/sellbird/.local/bin:/usr/local/bin:${PATH}"

seed="/opt/sellbird/seed"
mkdir -p "$home/data" "$CODEX_HOME" /home/sellbird/.claude \
  /tmp/nginx-body /tmp/nginx-proxy

copy_missing() {
  local rel="$1"
  if [ ! -e "$home/$rel" ]; then
    cp -a "$seed/$rel" "$home/$rel"
  fi
}

copy_missing sellbird.yaml
copy_missing .env.example
copy_missing prompts
copy_missing skills

# An empty file is enough for the heartbeat to look past "no .env".
# Provider keys still come from the container environment.
if [ ! -e "$home/.env" ]; then
  printf '%s\n' "# Keys may live in the container environment. This file exists so Sellbird can start." \
    > "$home/.env"
fi
chmod 600 "$home/.env" || true

# Claude Code also writes ~/.claude.json. Keep that file on the Claude volume.
if [ ! -e /home/sellbird/.claude.json ] && [ ! -L /home/sellbird/.claude.json ]; then
  ln -s .claude/claude.json /home/sellbird/.claude.json
fi

if [ ! -f "$CODEX_HOME/config.toml" ]; then
  printf '%s\n' 'cli_auth_credentials_store = "file"' > "$CODEX_HOME/config.toml"
fi

chown -R sellbird:sellbird "$home" /home/sellbird/.claude /home/sellbird/.codex
chown -h sellbird:sellbird /home/sellbird/.claude.json || true
touch "$home/data/sellbird.log"
chown sellbird:sellbird "$home/data/sellbird.log"
chmod 640 "$home/data/sellbird.log"
chmod 700 /home/sellbird/.claude "$CODEX_HOME" || true
chmod 600 "$CODEX_HOME/config.toml" || true
if [ -f "$CODEX_HOME/auth.json" ]; then
  chmod 600 "$CODEX_HOME/auth.json" || true
fi
if [ -f /home/sellbird/.claude/.credentials.json ]; then
  chmod 600 /home/sellbird/.claude/.credentials.json || true
fi

nginx -c /opt/sellbird/nginx.conf &
nginx_pid=$!
sleep 0.2
if ! kill -0 "$nginx_pid" 2>/dev/null; then
  echo "nginx exited during start" >&2
  cat /tmp/nginx-error.log >&2 || true
  exit 1
fi

dash_pid=""
hb_pid=""

cleanup() {
  trap - TERM INT
  if [ -n "${dash_pid}" ]; then
    kill -TERM "$dash_pid" 2>/dev/null || true
  fi
  if [ -n "${hb_pid}" ]; then
    kill -TERM "$hb_pid" 2>/dev/null || true
  fi
  if [ -n "${nginx_pid}" ]; then
    kill -TERM "$nginx_pid" 2>/dev/null || true
  fi
  wait || true
}

trap 'cleanup; exit 0' TERM INT

cd "$home"

# One attempt. If setup is still the template, this process exits and the
# dashboard stays up. A later Start from the dashboard is not restarted here,
# so Stop keeps working until the container itself restarts.
if [ "${SELLBIRD_AUTOSTART:-1}" != "0" ]; then
  /usr/sbin/gosu sellbird python -m sellbird run >> "$home/data/sellbird.log" 2>&1 &
  hb_pid=$!
fi

/usr/sbin/gosu sellbird python -m sellbird dashboard --host 127.0.0.1 --port 5555 &
dash_pid=$!

set +e
wait "$dash_pid"
status=$?
set -e
cleanup
exit "$status"
