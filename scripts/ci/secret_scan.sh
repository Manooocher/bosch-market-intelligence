#!/usr/bin/env bash
# Secret scan of the committed files and, with a range such as origin/main..HEAD, of the added commits.
# Older history is not scanned: it is known to hold published values (docs/cto/DECISIONS.md, D-034).
set -euo pipefail
# Hooks and `git rebase --exec` export GIT_DIR: every git command below would use the caller's repository.
unset $(git rev-parse --local-env-vars)

case "${1-}" in  # git reads an empty side as HEAD: `..<sha>` could count 0 commits and pass
    ..* | *..) echo "FAIL: the range '$1' has an empty side; expected <base>..<head>" >&2; exit 2 ;;
esac

GITLEAKS=zricethezav/gitleaks:v8.30.1@sha256:c00b6bd0aeb3071cbcb79009cb16a60dd9e0a7c60e2be9ab65d25e6bc8abbb7f
WORK="$(realpath "$(mktemp -d)")"
trap 'rm -rf "$WORK"' EXIT
cd "$(dirname "${BASH_SOURCE[0]}")/../.."

scan() {  # scan <dir|git> <path> [options]; fails on a finding, on a gitleaks error and when nothing was read
    local log status=0
    log="$(mktemp -p "$WORK")"
    docker run --rm --network none --user "$(id -u):$(id -g)" -v "$(realpath "$2"):/scan:ro" \
        -v "$PWD/.gitleaks.toml:/config.toml:ro" "$GITLEAKS" "$1" /scan -c /config.toml --redact --no-banner \
        --no-color "${@:3}" 2> "$log" || status=$?
    cat "$log" >&2
    # gitleaks ends with 0 and "no leaks found" also when it could not read the files or the history.
    if grep -qE ' (ERR|FTL) ' "$log" || ! grep -qE 'scanned ~[1-9]' "$log"; then
        echo "FAIL: gitleaks reported an error or read nothing" >&2
        return 2
    fi
    return "$status"
}

scan_commits() {  # scan_commits <repository> <range> [options]
    local copy
    copy="$(mktemp -d -p "$WORK")"  # a complete copy: the folder of a git worktree does not hold the history
    git clone -q --bare "$1" "$copy" &&
        scan git "$copy" --log-opts="$(git -C "$1" rev-parse --revs-only "$2" | xargs)" "${@:3}"
}

echo "== Self-test: every planted value is found, no placeholder is"
mkdir "$WORK/self-test" "$WORK/tree"
plant() { printf "$1\n" "$2" "$3" >> "$WORK/self-test/planted.txt"; }  # values never stand in this file
fake="invented$RANDOM"
plant '%s=%s' TOROB_PROXY_PASS "$fake"
plant '%s=%s' DB_PASSWORD "$fake"
plant '# %s: %s' DB_PASSWORD "$fake"
plant '  %s: %s' POSTGRES_PASSWORD "$fake"
plant '  %s: ${X:-%s}' POSTGRES_PASSWORD "$fake"
plant 'os.getenv("%s", "%s")' DB_PASSWORD "$fake"
plant 'postgresql://%s:%s@db.example/market' someone "$fake"
for symbol in '<' '>' '(' ')' '[' ']' '%'; do plant '%s=%s' DB_PASSWORD "x$symbol$fake"; done
planted="$(wc -l < "$WORK/self-test/planted.txt")"
for value in your_db_password change_me_password dummy_value '<password>' '${X}' '${X:?must be set}'; do
    plant '%s=%s' DB_PASSWORD "$value"
done
report="$(scan dir "$WORK/self-test" --report-format json --report-path - 2>/dev/null || true)"
found="$(grep -o '"StartLine": [0-9]*' <<< "$report" | sort -u | grep -o '[0-9]*' | sort -n | xargs)"
[ "$found" = "$(seq -s ' ' "$planted")" ] || { echo "FAIL: lines found: $found; expected 1 to $planted"; exit 1; }
[[ "$report" != *"$fake"* ]] || { echo "FAIL: the report is not redacted"; exit 1; }
echo "ok: $planted of $planted found, output redacted"

echo "== Self-test: a value that one commit adds and the next one removes is found, also from a git worktree"
own="$WORK/repo/.git"
git --git-dir="$own" init -q "$WORK/repo"
commit() {  # only into the repository made above, never into the one that calls this script
    [ "$(git -C "$WORK/repo" rev-parse --path-format=absolute --git-dir --git-common-dir)" = "$own"$'\n'"$own" ] ||
        { echo "FAIL: the self-test would commit outside its own folder" >&2; exit 1; }
    git -C "$WORK/repo" -c user.name=test -c user.email=test@example.invalid commit -q --no-verify --no-gpg-sign "$@"
}
commit --allow-empty -m start
cp "$WORK/self-test/planted.txt" "$WORK/repo" && git -C "$WORK/repo" add . && commit -m add
added="$(git -C "$WORK/repo" rev-parse HEAD)"
git -C "$WORK/repo" rm -q planted.txt && commit -m remove
git -C "$WORK/repo" worktree add -q --detach "$WORK/worktree"
report="$(scan_commits "$WORK/worktree" HEAD~2..HEAD --report-format json --report-path - 2>/dev/null || true)"
[[ "$report" == *"\"Commit\": \"$added\""* ]] || { echo "FAIL: the commit scan missed it"; exit 1; }
# The folder alone: gitleaks finds no history there, and that must not count as a clean scan.
! scan git "$WORK/worktree" &>/dev/null || { echo "FAIL: a scan without history is reported as clean"; exit 1; }
echo "ok: found, and a scan that cannot read the history fails"

echo "== Committed files"
git archive HEAD | tar -x -C "$WORK/tree"
scan dir "$WORK/tree"

if [ $# -gt 0 ]; then
    count="$(git rev-list --count "$1")"  # stops here if the range is not valid: gitleaks would report no leaks
    echo "== $count commits in $1"
    changes="$(git log --format= --numstat "$1")"
    # Merges, empty commits and deletions add nothing that gitleaks could read.
    [[ $'\n'"$changes" == *$'\n'[1-9]* ]] || { echo "ok: these commits add no text"; exit 0; }
    scan_commits . "$1"
fi
