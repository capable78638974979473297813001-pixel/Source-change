#!/usr/bin/env bash
set -euo pipefail

state=.watch-state
history=.watch-history-repo
branch=${WATCH_STATE_BRANCH:?}
case "$branch" in
  watch-encrypted-history|watch-public-starter) ;;
  watch-history)
    if [[ "${WATCH_PRIVATE:-false}" != true ]]; then
      echo "::error::Plaintext engine capture history requires a private watcher repository."
      exit 2
    fi
    ;;
  *)
    echo "::error::Refusing to write or restore a branch outside the capture history."
    exit 2
    ;;
esac
remote="${GITHUB_SERVER_URL}/${GITHUB_REPOSITORY}.git"
authorization=$(printf 'x-access-token:%s' "$GITHUB_TOKEN" | base64 -w 0)
echo "::add-mask::$authorization"
export GIT_CONFIG_COUNT=1
export GIT_CONFIG_KEY_0="http.${GITHUB_SERVER_URL}/.extraheader"
export GIT_CONFIG_VALUE_0="Authorization: basic ${authorization}"
export GIT_TERMINAL_PROMPT=0

case "$1" in
  restore)
    if git ls-remote --exit-code --heads "$remote" "refs/heads/$branch" >/dev/null; then
      git clone --quiet --single-branch --depth 1 --branch "$branch" "$remote" "$history"
    else
      status=$?
      if [[ "$status" -ne 2 ]]; then
        exit "$status"
      fi
      git init --quiet --initial-branch="$branch" "$history"
      git -C "$history" remote add origin "$remote"
    fi
    if [[ "$branch" == watch-encrypted-history ]]; then
      python scripts/seal_state.py open "$state" "$history/snapshots"
    elif [[ -d "$history/snapshots" ]]; then
      cp -a "$history/snapshots" "$state"
    fi
    ;;
  save)
    if [[ "$branch" == watch-encrypted-history ]]; then
      python scripts/seal_state.py seal "$state" "$history/snapshots"
    else
      rm -rf "$history/snapshots"
      cp -a "$state" "$history/snapshots"
    fi
    cp watch-output/report.md "$history/latest.md"
    cp watch-output/report.json "$history/latest.json"
    git -C "$history" config user.name 'github-actions[bot]'
    git -C "$history" config user.email '41898282+github-actions[bot]@users.noreply.github.com'
    git -C "$history" add -A
    if ! git -C "$history" diff --cached --quiet; then
      git -C "$history" commit --quiet -m "Source captures for run $GITHUB_RUN_ID"
      git -C "$history" push origin "HEAD:refs/heads/$branch"
    fi
    ;;
  *) exit 2 ;;
esac
