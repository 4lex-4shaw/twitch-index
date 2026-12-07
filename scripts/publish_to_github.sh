#!/usr/bin/env bash
# Commit and push a successful Twitch Index build to GitHub.
#
# - git add -A && commit "Daily update YYYY-MM-DD" (America/New_York date) && push
# - Skips cleanly when there is nothing new to commit or push
# - Never force-pushes
# - Non-fatal for the scrape: prints a clear PUSH FAILED line and exits 1 on
#   failure; the caller must not treat that as the scrape's exit code
# - On success, prints the commit URL
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT"

log() { echo "[publish_to_github] $*"; }
fail() { echo "[publish_to_github] PUSH FAILED: $*" >&2; exit 1; }

commit_url() {
  local sha remote
  sha="$(git rev-parse HEAD)"
  remote="$(git remote get-url origin 2>/dev/null || true)"
  remote="${remote%.git}"
  remote="${remote%/}"
  if [[ "$remote" =~ ^git@github\.com:(.+)$ ]]; then
    echo "https://github.com/${BASH_REMATCH[1]}/commit/${sha}"
  elif [[ "$remote" =~ ^https://github\.com/(.+)$ ]]; then
    echo "https://github.com/${BASH_REMATCH[1]}/commit/${sha}"
  elif [[ "$remote" =~ ^ssh://git@github\.com/(.+)$ ]]; then
    echo "https://github.com/${BASH_REMATCH[1]}/commit/${sha}"
  else
    echo "https://github.com/4lex-4shaw/twitch-index/commit/${sha}"
  fi
}

if [[ ! -d .git ]]; then
  fail "not a git repository ($ROOT)"
fi

if ! git remote get-url origin >/dev/null 2>&1; then
  fail "no git remote named origin"
fi

# Refuse any force-push flags if this script is ever wrapped with extra args.
for arg in "$@"; do
  case "$arg" in
    --force|-f|--force-with-lease|--force-if-includes)
      fail "refusing force-push flag: $arg"
      ;;
  esac
done

date_et="$(TZ=America/New_York date +%F)"
msg="Daily update ${date_et}"

git add -A

if git diff --cached --quiet; then
  log "no new changes to commit"
else
  git commit -m "$msg" || fail "git commit failed"
  log "committed: $msg"
fi

ahead=0
if git rev-parse --abbrev-ref --symbolic-full-name '@{u}' >/dev/null 2>&1; then
  ahead="$(git rev-list --count '@{u}..HEAD')"
else
  # No upstream yet — push if we have at least one local commit.
  if git rev-parse --verify HEAD >/dev/null 2>&1; then
    ahead=1
  fi
fi

if [[ "$ahead" -eq 0 ]]; then
  log "already in sync with upstream; nothing to push"
  exit 0
fi

# Regular push only. No --force, no +refspec.
if ! git push origin HEAD; then
  fail "git push failed (no force-push was attempted)"
fi

url="$(commit_url)"
log "pushed $(git rev-parse --short HEAD)"
echo "[publish_to_github] commit URL: ${url}"
