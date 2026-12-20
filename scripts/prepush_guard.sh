#!/bin/bash
# prepush_guard (bark-gate). Installed as .git/hooks/pre-push; git runs it before
# every `git push` and a non-zero exit aborts the push. Same scans as the other
# -gate repos, plus a repo-root check, a banned-tracked-path check, and an
# allowance for bark-gate's deliberate FAKE test keys:
#   1. repo-root check  - refuse if this isn't the bark-gate project folder
#                         (never the home directory or an ancestor of it)
#   2. banned paths     - refuse if junk/secret files are tracked (.env, .venv, .idea ...)
#   3. content scan     - secret patterns + private banned terms in tracked files
# Scans the TRACKED TREE AT HEAD (what a push actually publishes), not the
# working directory.
set -euo pipefail

# --- 1. repo-root check -------------------------------------------------------
root="$(git rev-parse --show-toplevel)"
if [ "$root" = "$HOME" ] || [ "$(basename "$root")" != "bark-gate" ]; then
  echo "BLOCKED: repo root is '$root', expected the bark-gate project folder." >&2
  exit 1
fi
cd "$root"

fail=0

# --- 2. banned tracked paths --------------------------------------------------
# git ls-files lists every tracked file; grep -E picks any that look like
# local-only/secret material. (.env.example is the one allowed .env file.)
bad_paths="$(git ls-files | grep -E '(^|/)(\.env(\..*)?|\.venv/|venv/|\.idea/|\.guard/|.*\.pem|.*\.key|credentials\.json)' \
             | grep -vx '\.env\.example' || true)"
if [ -n "$bad_paths" ]; then
  echo "$bad_paths" >&2
  echo "BLOCKED: local-only or secret files are tracked (above). git rm --cached them." >&2
  fail=1
fi

# --- 3. content scan ----------------------------------------------------------
# scan <label> <grep-args...>
# git grep --cached searches tracked blobs; -o prints only the matched text.
# Matches containing FAKE are allowed: bark-gate deliberately ships fake keys
# like sk-ant-api03-TESTFAKELEAKEDKEY... so the B7 rule has something to catch.
scan() {
  local label="$1"; shift
  local hits
  hits="$(git grep -nIo --cached "$@" -- . 2>/dev/null | grep -v 'FAKE' || true)"
  if [ -n "$hits" ]; then
    echo "$hits" >&2
    echo "BLOCKED: $label found in tracked content (above)." >&2
    fail=1
  fi
}

# Secret patterns (see ~/.claude/CLAUDE.md checklist). Some literals are split
# with '' so this script can never match itself if it's ever copied into a repo.
scan "GitHub token"        -E 'gh[ops]_[A-Za-z0-9]{20,}|github_''pat_[A-Za-z0-9_]{20,}'
scan "API key (sk-)"       -E 'sk-(ant-)?[A-Za-z0-9_-]{20,}'
scan "AWS key"             -E 'AKIA[A-Z0-9]{16}|ASIA[A-Z0-9]{16}'
scan "Slack token"         -E 'xox[baprs]-[A-Za-z0-9-]{10,}'
scan "Google key"          -E 'AIza[A-Za-z0-9_-]{30,}'
scan "Private key block"   -F -e "-----""BEGIN"
scan "JWT"                 -E 'eyJ[A-Za-z0-9_-]{10,}\.eyJ'
# Filled-in .env-style assignment of a known key variable (empty values are fine).
scan ".env key assignment" -E '^[A-Z_]*(API_KEY|_TOKEN|_SECRET)=[^[:space:]#]{8,}'

# Banned terms (your username, emails, hostnames, etc.) live in
# .guard/banned_patterns.txt - one per line, gitignored ON PURPOSE so the list
# itself never ships.
if [ -f .guard/banned_patterns.txt ]; then
  while IFS= read -r pat; do
    [ -z "$pat" ] && continue
    scan "banned term '$pat'" -i -F -e "$pat"
  done < .guard/banned_patterns.txt
else
  echo "WARNING: .guard/banned_patterns.txt missing - banned-term scan skipped." >&2
fi

if [ "$fail" -ne 0 ]; then
  echo "Push blocked by prepush_guard. Remove the flagged content and re-commit." >&2
  exit 1
fi
echo "prepush_guard: clean."
