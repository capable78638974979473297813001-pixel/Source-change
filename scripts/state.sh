#!/usr/bin/env bash
set -euo pipefail

state=.watch-state
history=.watch-history-repo
branch=${WATCH_STATE_BRANCH:?}
script_dir=$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)
python_bin=${PYTHON:-$(command -v python || command -v python3)}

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

remote="${GITHUB_SERVER_URL:-https://github.com}/${GITHUB_REPOSITORY}.git"
authorization=$(printf 'x-access-token:%s' "$GITHUB_TOKEN" | base64 -w 0)
echo "::add-mask::$authorization"
export GIT_CONFIG_COUNT=1
export GIT_CONFIG_KEY_0="http.${GITHUB_SERVER_URL:-https://github.com}/.extraheader"
export GIT_CONFIG_VALUE_0="Authorization: basic ${authorization}"
export GIT_TERMINAL_PROMPT=0

retry() {
  local attempt=1 delay=5
  until "$@"; do
    if (( attempt >= 5 )); then
      return 1
    fi
    echo "::warning::'$1 $2' failed (attempt $attempt of 5); retrying in ${delay}s."
    sleep "$delay"
    attempt=$((attempt + 1))
    delay=$((delay * 3))
  done
}

remote_has_branch() {
  local status=0
  git ls-remote --exit-code --heads "$remote" "refs/heads/$branch" >/dev/null || status=$?
  if [[ "$status" -eq 0 ]]; then
    return 0
  elif [[ "$status" -eq 2 ]]; then
    return 1
  fi
  return "$status"
}

case "$1" in
  restore)
    rm -rf "$history" "$state"
    exists=0
    probe=0
    for attempt in 1 2 3 4 5; do
      probe=0
      remote_has_branch && exists=1 || probe=$?
      if [[ "$probe" -le 1 ]]; then
        break
      fi
      echo "::warning::Could not list $branch (attempt $attempt of 5)."
      sleep $((attempt * 5))
    done
    if [[ "$probe" -gt 1 ]]; then
      echo "::error::Could not reach the capture history on GitHub."
      exit 1
    fi
    if [[ "$exists" -eq 1 ]]; then
      retry git clone --quiet --single-branch --depth 1 --branch "$branch" "$remote" "$history"
    else
      git init --quiet --initial-branch="$branch" "$history"
      git -C "$history" remote add origin "$remote"
    fi
    if [[ "$branch" == watch-encrypted-history ]]; then
      "$python_bin" "$script_dir/seal_state.py" open "$state" "$history/snapshots"
    elif [[ -d "$history/snapshots" ]]; then
      cp -a "$history/snapshots" "$state"
    fi
    ;;
  save)
    if [[ "$branch" == watch-encrypted-history ]]; then
      "$python_bin" "$script_dir/seal_state.py" seal "$state" "$history/snapshots"
    else
      rm -rf "$history/snapshots"
      cp -a "$state" "$history/snapshots"
    fi
    cp watch-output/report.md "$history/latest.md"
    cp watch-output/report.json "$history/latest.json"
    # Keep every run's detailed report (runs/<year>/<date>-run<id>.md) and the runs/INDEX.md table.
    if [[ -f watch-output/run-report.json ]]; then
      "$python_bin" "$script_dir/run_report.py" archive --output watch-output --history "$history" ||
        echo "::warning::Could not archive this run's detailed report."
    fi
    git -C "$history" config user.name 'github-actions[bot]'
    git -C "$history" config user.email '41898282+github-actions[bot]@users.noreply.github.com'
    "$python_bin" "$script_dir/state_push.py" "$history" "$branch" --message "Source captures for run ${GITHUB_RUN_ID:-local}"
    ;;
  *) exit 2 ;;
esac
