#!/usr/bin/env bash
set -euo pipefail
branch=league-data
archive="${RUNNER_TEMP:?}/sand-munk-data"
case "${1:-}" in
  restore)
    # An unexpected network failure must not be treated as a missing branch.
    if git ls-remote --exit-code --heads origin "refs/heads/$branch" >/dev/null; then
      git fetch --no-tags origin "refs/heads/$branch"
      git worktree add --detach "$archive" FETCH_HEAD
      test -s "$archive/data.json"
      cp "$archive/data.json" site/data.json
      echo "Restored existing archive."
    else
      rc=$?
      if [[ "$rc" != 2 ]]; then exit "$rc"; fi
      # Bootstrap from the most recent main archive; never overwrite it.
      test -s site/data.json
      git worktree add --detach "$archive" HEAD
      git -C "$archive" switch --orphan "$branch"
      cp site/data.json "$archive/data.json"
      echo "First run: seeded league-data from main."
      # Only gate bypass is needed until branch is created.
      touch "${RUNNER_TEMP}/sand-munk-bootstrap"
    fi
    ;;
  persist)
    test -s site/data.json
    test -d "$archive"
    cp site/data.json "$archive/data.json"
    git -C "$archive" config user.name league-sync
    git -C "$archive" config user.email league-sync@users.noreply.github.com
    git -C "$archive" add data.json
    # Existing branch keeps its complete history. No force-pushing, ever.
    if ! git -C "$archive" diff --cached --quiet; then
      git -C "$archive" commit -m "Update league archive"
    fi
    git -C "$archive" push origin "HEAD:refs/heads/$branch"
    ;;
  *) echo "Usage: $0 restore|persist" >&2; exit 2;;
esac
