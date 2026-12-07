#!/usr/bin/env bash
# Recreate/repair the project venv if it is missing or incomplete. Idempotent, fast when healthy.
set -euo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
VENV="$ROOT/.venv"
PKGS=(yt-dlp cloudscraper requests beautifulsoup4 pandas)
if [ ! -x "$VENV/bin/python" ]; then
  echo "[ensure_env] creating venv at $VENV"
  python3 -m venv "$VENV"
fi
if ! "$VENV/bin/python" -c "import yt_dlp, cloudscraper, requests, bs4, pandas" 2>/dev/null \
   || [ ! -x "$VENV/bin/yt-dlp" ]; then
  echo "[ensure_env] installing ${PKGS[*]}"
  "$VENV/bin/pip" install -q --upgrade pip
  "$VENV/bin/pip" install -q "${PKGS[@]}"
fi
"$VENV/bin/python" -c "import yt_dlp, cloudscraper, requests, bs4, pandas" && [ -x "$VENV/bin/yt-dlp" ]
echo "[ensure_env] ok"
