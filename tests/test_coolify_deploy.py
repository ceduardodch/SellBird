"""Coolify deploy files: compose shape, proxy config, and the webhook POST.

The webhook script is bash. Windows skips that part; the file checks run
everywhere.
"""
from __future__ import annotations

import os
import shutil
import subprocess
import sys
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import pytest
import yaml

ROOT = Path(__file__).resolve().parents[1]
HAS_BASH = shutil.which("bash") is not None and shutil.which("curl") is not None
SKIP_WEBHOOK = sys.platform == "win32" or not HAS_BASH


def test_coolify_compose_keeps_state_on_volumes_and_keys_out_of_the_file():
    config = yaml.safe_load((ROOT / "docker-compose.coolify.yml").read_text())
    service = config["services"]["sellbird"]
    assert service["build"]["dockerfile"] == "Dockerfile.coolify"
    assert "network_mode" not in service
    assert "env_file" not in service
    assert "8080" in service["expose"]
    mounts = {item.split(":")[1] for item in service["volumes"]}
    assert mounts == {
        "/var/lib/sellbird",
        "/home/sellbird/.claude",
        "/home/sellbird/.codex",
    }
    env = service["environment"]
    assert env["SELLBIRD_HOME"] == "/var/lib/sellbird"
    assert env["CODEX_HOME"] == "/home/sellbird/.codex"
    assert env["APOLLO_API_KEY"] == "${APOLLO_API_KEY:-}"
    allowed = {"/var/lib/sellbird", "/home/sellbird/.codex"}
    for key, value in env.items():
        assert isinstance(value, str), key
        if value in allowed:
            continue
        assert value.startswith("${") and value.endswith("}"), key
        assert " " not in value and "\n" not in value
    raw = (ROOT / "docker-compose.coolify.yml").read_text()
    assert "AKIA" not in raw
    assert "sk-" not in raw


def test_coolify_image_publishes_the_proxy_and_pins_codex():
    docker = (ROOT / "Dockerfile.coolify").read_text()
    assert "HEALTHCHECK" in docker
    assert "http://127.0.0.1:8080/" in docker
    assert "0.159.3" in docker
    assert "https://claude.ai/install.sh" in docker
    assert "SELLBIRD_HOME=/var/lib/sellbird" in docker
    assert "/usr/bin/tini" in docker
    assert not any(
        line.strip().startswith("COPY") and "pyproject.toml" in line
        for line in docker.splitlines()
    )
    nginx = (ROOT / "deploy/coolify/nginx.conf").read_text()
    assert "listen 8080;" in nginx
    assert "proxy_set_header Host 127.0.0.1:5555;" in nginx
    assert "proxy_set_header Origin http://127.0.0.1:5555;" in nginx
    assert "location = /api/navigate/card" in nginx
    ignore = (ROOT / ".dockerignore").read_text()
    assert "!Dockerfile.coolify" in ignore
    assert "!.env.example" in ignore
    workflow = (ROOT / ".github/workflows/deploy-coolify.yml").read_text()
    assert "--post301" in (ROOT / "deploy/coolify/notify-webhook.sh").read_text()
    assert "COOLIFY_GITHUB_WEBHOOK_URL" in workflow
    assert "COOLIFY_TOKEN" in workflow
    assert 'workflows: ["tests"]' in workflow


@pytest.mark.skipif(SKIP_WEBHOOK, reason="webhook script needs bash and curl")
def test_shell_scripts_parse():
    for name in ("entrypoint.sh", "notify-webhook.sh", "smoke.sh"):
        path = ROOT / "deploy" / "coolify" / name
        subprocess.run(["bash", "-n", str(path)], check=True)


class _Server(ThreadingHTTPServer):
    daemon_threads = True


def _serve(handler) -> tuple[ThreadingHTTPServer, int]:
    httpd = _Server(("127.0.0.1", 0), handler)
    port = httpd.server_address[1]
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    return httpd, port


def _run_webhook(url: str, token: str | None = None) -> subprocess.CompletedProcess[str]:
    env = os.environ.copy()
    env["COOLIFY_GITHUB_WEBHOOK_URL"] = url
    if token is None:
        env.pop("COOLIFY_TOKEN", None)
    else:
        env["COOLIFY_TOKEN"] = token
    return subprocess.run(
        ["bash", str(ROOT / "deploy" / "coolify" / "notify-webhook.sh")],
        env=env, text=True, capture_output=True, timeout=20,
    )


@pytest.mark.skipif(SKIP_WEBHOOK, reason="webhook script needs bash and curl")
def test_webhook_follows_301_and_keeps_the_post():
    seen: list[tuple[str, str, str]] = []

    class Handler(BaseHTTPRequestHandler):
        def _read(self) -> None:
            length = int(self.headers.get("Content-Length") or 0)
            if length:
                self.rfile.read(length)

        def _note(self) -> None:
            self._read()
            seen.append((self.command, self.path.split("?", 1)[0],
                         self.headers.get("Authorization") or ""))

        def do_POST(self) -> None:
            path = self.path.split("?", 1)[0]
            if path == "/hook":
                self._note()
                body = b"<!doctype html><title>redirect</title>"
                self.send_response(301)
                self.send_header("Location", f"http://127.0.0.1:{Handler.redirect_port}/done")
                self.send_header("Content-Type", "text/html")
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)
                return
            if path == "/done":
                self._note()
                self.send_response(204)
                self.send_header("Content-Length", "0")
                self.end_headers()
                return
            self._note()
            self.send_response(500)
            self.end_headers()

        def do_GET(self) -> None:
            # A POST that curl rewrites into a GET must not look successful.
            self._note()
            body = b"GET"
            self.send_response(500)
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def log_message(self, fmt: str, *args) -> None:
            return

    Handler.redirect_port = 0
    httpd, port = _serve(Handler)
    Handler.redirect_port = port
    try:
        result = _run_webhook(f"http://127.0.0.1:{port}/hook?token=supersecret", token="fixture-token")
    finally:
        httpd.shutdown()
    assert result.returncode == 0, result.stderr
    assert result.stdout.strip() == "HTTP status: 204"
    assert "supersecret" not in result.stdout + result.stderr
    assert "fixture-token" not in result.stdout + result.stderr
    posts = [row for row in seen if row[0] == "POST"]
    assert ("POST", "/done", "Bearer fixture-token") in posts
    assert not any(row[0] == "GET" for row in seen)


@pytest.mark.skipif(SKIP_WEBHOOK, reason="webhook script needs bash and curl")
def test_webhook_fails_on_final_301_and_on_500():
    class Stuck(BaseHTTPRequestHandler):
        def do_POST(self) -> None:
            length = int(self.headers.get("Content-Length") or 0)
            if length:
                self.rfile.read(length)
            body = b"<html>still redirecting</html>"
            self.send_response(301)
            self.send_header("Content-Type", "text/html")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def do_GET(self) -> None:
            self.do_POST()

        def log_message(self, fmt: str, *args) -> None:
            return

    httpd, port = _serve(Stuck)
    try:
        stuck = _run_webhook(f"http://127.0.0.1:{port}/hook")
    finally:
        httpd.shutdown()
    assert stuck.returncode != 0
    assert "HTTP status:" in stuck.stdout
    assert "supersecret" not in stuck.stdout

    class Boom(BaseHTTPRequestHandler):
        def do_POST(self) -> None:
            length = int(self.headers.get("Content-Length") or 0)
            if length:
                self.rfile.read(length)
            body = b"no"
            self.send_response(500)
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def log_message(self, fmt: str, *args) -> None:
            return

    httpd, port = _serve(Boom)
    try:
        failed = _run_webhook(f"http://127.0.0.1:{port}/hook")
    finally:
        httpd.shutdown()
    assert failed.returncode != 0
    assert failed.stdout.strip() == "HTTP status: 500"
    assert "did not return 2xx" in failed.stderr


@pytest.mark.skipif(SKIP_WEBHOOK, reason="webhook script needs bash and curl")
def test_webhook_refuses_to_run_without_the_url():
    env = os.environ.copy()
    env.pop("COOLIFY_GITHUB_WEBHOOK_URL", None)
    env.pop("COOLIFY_TOKEN", None)
    result = subprocess.run(
        ["bash", str(ROOT / "deploy" / "coolify" / "notify-webhook.sh")],
        env=env, text=True, capture_output=True, timeout=20,
    )
    assert result.returncode != 0
    assert "COOLIFY_GITHUB_WEBHOOK_URL is not set" in result.stderr
    assert "HTTP status:" not in result.stdout
