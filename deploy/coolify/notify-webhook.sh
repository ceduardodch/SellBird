#!/bin/bash
# POST Coolify's deploy webhook. Exit non-zero unless the final status is 2xx.
# Follow redirects and resend the POST: curl otherwise turns a 301 into a GET
# and still exits 0, so a Cloudflare HTML page used to look like a deploy.
set -euo pipefail

url="${COOLIFY_GITHUB_WEBHOOK_URL:-}"
if [ -z "$url" ]; then
  echo "COOLIFY_GITHUB_WEBHOOK_URL is not set" >&2
  exit 1
fi

body="$(mktemp)"
trap 'rm -f "$body"' EXIT

args=(
  --silent
  --show-error
  --location
  --location-trusted
  --post301
  --post302
  --post303
  --max-redirs 5
  --max-time 60
  --output "$body"
  --write-out "%{http_code}"
  --request POST
  --data ""
)
token="${COOLIFY_TOKEN:-}"
if [ -n "$token" ]; then
  args+=(--header "Authorization: Bearer ${token}")
fi

set +e
code="$(curl "${args[@]}" -- "$url")"
curl_exit=$?
set -e

printf 'HTTP status: %s\n' "${code:-000}"

if [ "$curl_exit" -ne 0 ] && [ -z "${code:-}" ]; then
  echo "curl failed before a response (exit ${curl_exit})" >&2
  exit 1
fi

case "${code:-000}" in
  2[0-9][0-9]) exit 0 ;;
  *)
    echo "Coolify webhook did not return 2xx" >&2
    exit 1
    ;;
esac
