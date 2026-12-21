#!/bin/bash
# prepush_guard (bark-gate). Installed as .git/hooks/pre-push; git runs it before
# every `git push` and a non-zero exit aborts the push. CI runs it with --all.
#   1. repo-root check  - refuse if this isn't the bark-gate project folder
#                         (never the home directory or an ancestor of it)
#   2. banned paths     - refuse junk/secret files (.env, .venv, .idea ...) and
#                         real recordings (.mov, .mp4, .wav ... outside samples/)
#   3. content scan     - secret patterns + private banned terms
# Checks 2 and 3 cover the tracked tree AND every commit being published, so a
# key that was committed and then deleted before the push is still caught.
#
# Usage:
#   (as a hook)                     scans the commits git says it is about to push
#   scripts/prepush_guard.sh        scans commits not yet on any remote
#   scripts/prepush_guard.sh --all  scans the full history of HEAD (needs a full clone)
set -euo pipefail
export LC_ALL=C  # byte-wise matching: odd encodings can't hide a match

# --- 1. repo-root check -------------------------------------------------------
root="$(git rev-parse --show-toplevel)"
if [ "$root" = "$HOME" ] || [ "$(basename "$root")" != "bark-gate" ]; then
  echo "BLOCKED: repo root is '$root', expected the bark-gate project folder." >&2
  exit 1
fi
cd "$root"

fail=0
tmp="$(mktemp -d)"
trap 'rm -rf "$tmp"' EXIT

# --- which commits are being published? ----------------------------------------
: > "$tmp/commits"
if [ "${1:-}" = "--all" ]; then
  if [ "$(git rev-parse --is-shallow-repository)" = "true" ]; then
    echo "BLOCKED: --all needs the full history, but this is a shallow clone." >&2
    exit 1
  fi
  git rev-list HEAD > "$tmp/commits"
elif [ "$#" -ge 2 ]; then
  # Hook mode: git passes <remote> <url>, plus one line per ref on stdin.
  # A deleted ref has an all-zero local sha and publishes nothing.
  while read -r _ local_sha _ remote_sha; do
    case "$local_sha" in *[!0]*) ;; *) continue ;; esac
    known=""
    case "$remote_sha" in
      *[!0]*) if git cat-file -e "$remote_sha^{commit}" 2>/dev/null; then known="$remote_sha"; fi ;;
    esac
    git rev-list "$local_sha" --not ${known:+"$known"} --remotes="$1" >> "$tmp/commits"
  done
else
  git rev-list HEAD --not --remotes > "$tmp/commits"
fi
sort -u -o "$tmp/commits" "$tmp/commits"

# --- 2. banned paths ------------------------------------------------------------
git ls-files > "$tmp/paths"
if [ -s "$tmp/commits" ]; then
  # -m also covers files added while resolving a merge.
  git log --no-walk --stdin -m --name-only --diff-filter=ACMRT --format= < "$tmp/commits" >> "$tmp/paths"
fi
sort -u -o "$tmp/paths" "$tmp/paths"
# (.env.example is the one allowed .env file; samples/ is the one place .gitignore
# lets a deliberate clip in.)
bad_paths="$( { grep -iE '(^|/)(\.env(\..*)?$|\.venv/|venv/|\.idea/|\.guard/|.*\.pem$|.*\.key$|credentials\.json$)' "$tmp/paths" \
                | grep -vx '\.env\.example';
                grep -iE '\.(mp4|mov|m4v|webm|mkv|avi|ogv|wav|m4a|mp3|heic)$' "$tmp/paths" | grep -v '^samples/'; } || true)"
if [ -n "$bad_paths" ]; then
  echo "$bad_paths" >&2
  echo "BLOCKED: local-only files, secrets or recordings are tracked or in the commits being published (above)." >&2
  fail=1
fi

# --- 3. content scan --------------------------------------------------------------
# Two parallel files: line N of "body" is a line of text, line N of "where" says
# where it came from. Patterns anchored with ^ therefore still work.
#   - every line of every tracked text file
#   - every added line, and every message line, of every commit being published
git grep -nI --cached -e '' -- . > "$tmp/tree" || true
sed -E 's/^([^:]*:[0-9]+):.*$/\1/' "$tmp/tree" > "$tmp/where"
sed -E 's/^[^:]*:[0-9]+://' "$tmp/tree" > "$tmp/body"
if [ -s "$tmp/commits" ]; then
  git log --no-walk --stdin -p -m --no-color --no-ext-diff --no-textconv --unified=0 \
      --src-prefix=a/ --dst-prefix=b/ --format='commit %h%n%w(0,1,1)%B' < "$tmp/commits" |
    awk -v where="$tmp/where" -v body="$tmp/body" '
      /^commit [0-9a-f]+$/ { c = $2; f = "(message)"; hunk = 0; next }
      /^diff --git /       { f = "(diff)"; hunk = 0; next }
      /^@@ /               { hunk = 1; next }
      !hunk && /^\+\+\+ /  { f = substr($0, 7); next }
      f == "(message)" || (hunk && /^\+/) { print c ":" f >> where; print substr($0, 2) >> body }
    '
fi
if [ "$(wc -l < "$tmp/where")" -ne "$(wc -l < "$tmp/body")" ]; then
  echo "BLOCKED: internal error, scan index is out of step." >&2
  exit 1
fi

# scan <label> <grep-args...>
# -o prints only the matched text. Matches containing FAKE are allowed: bark-gate
# deliberately ships fake keys like sk-ant-api03-TESTFAKELEAKEDKEY... so the B7
# rule has something to catch. Only the first 4 characters are ever printed:
# this output lands in public CI logs.
scan() {
  local label="$1"; shift
  grep -a -no "$@" "$tmp/body" | grep -a -v 'FAKE' > "$tmp/hits" || true
  if [ -s "$tmp/hits" ]; then
    awk 'NR == FNR { i = index($0, ":"); m[substr($0, 1, i - 1)] = substr($0, i + 1, 4); next }
         FNR in m  { print $0 ": " m[FNR] "..." }' "$tmp/hits" "$tmp/where" | sort -u >&2
    echo "BLOCKED: $label found (above)." >&2
    fail=1
  fi
}

# Secret patterns. Some literals are split with '' so this script can never
# match itself. Keep in step with SECRET_PATTERNS in src/barkgate/config.py.
scan "GitHub token"        -E 'gh[oprsu]_[A-Za-z0-9]{20,}|github_''pat_[A-Za-z0-9_]{20,}'
scan "API key (sk-)"       -E 'sk-(ant-)?[A-Za-z0-9_-]{20,}'
scan "AWS key"             -E '(AKIA|ASIA)[A-Z0-9]{16}'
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
  while IFS= read -r pat || [ -n "$pat" ]; do
    [ -z "$pat" ] && continue
    scan "banned term '$pat'" -i -F -e "$pat"
  done < .guard/banned_patterns.txt
else
  echo "WARNING: .guard/banned_patterns.txt missing - banned-term scan skipped." >&2
fi

if [ "$fail" -ne 0 ]; then
  echo "Push blocked by prepush_guard. Remove the flagged content from the commits themselves" >&2
  echo "(amend or rebase; deleting it in a later commit still publishes it). Revoke any real key." >&2
  exit 1
fi
echo "prepush_guard: clean ($(wc -l < "$tmp/commits" | tr -d ' ') commits scanned)."
