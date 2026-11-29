"""Push capture history to its branch in small, retried batches.

One large push of thousands of encrypted snapshot objects can be rejected by GitHub with an
HTTP 500 and lose the whole run's history. This splits the change into bounded commits, pushes
each with exponential backoff, and publishes the index last, so every intermediate state of the
branch is consistent: the index on the branch only ever refers to objects already pushed.
"""

import argparse
import subprocess
import sys
import time
from pathlib import Path

MAX_FILES = 300
MAX_BYTES = 24 * 1024 * 1024
RETRIES = 5
LAST_FILES = ("snapshots/index.json", "latest.json", "latest.md", "runs/INDEX.md")


def git(repo, *args, check=True, capture=True):
    return subprocess.run(
        ["git", "-C", str(repo), *args], check=check, capture_output=capture, text=True,
    )


def pending_changes(repo):
    """(path, deleted) for every change in the working tree, including untracked files."""
    output = subprocess.run(
        ["git", "-C", str(repo), "status", "--porcelain=v1", "-z", "--untracked-files=all"],
        check=True, capture_output=True,
    ).stdout.decode("utf-8", errors="surrogateescape")
    changes = []
    entries = output.split("\0")
    index = 0
    while index < len(entries):
        entry = entries[index]
        index += 1
        if len(entry) < 4:
            continue
        status, path = entry[:2], entry[3:]
        if status[0] in "RC":
            index += 1
        changes.append((path, "D" in status))
    return changes


def plan_batches(changes, sizes, last=LAST_FILES, max_files=MAX_FILES, max_bytes=MAX_BYTES):
    """Split changes into object batches, then one final batch holding the index and deletions."""
    last = set(last)
    batches = []
    current, weight = [], 0
    for path, deleted in changes:
        if deleted or path in last:
            continue
        size = sizes.get(path, 0)
        if current and (len(current) >= max_files or weight + size > max_bytes):
            batches.append(current)
            current, weight = [], 0
        current.append(path)
        weight += size
    if current:
        batches.append(current)
    final = [path for path, deleted in changes if deleted or path in last]
    if final:
        batches.append(final)
    return batches


def push(repo, branch, retries=RETRIES, sleep=time.sleep):
    delay = 5.0
    for attempt in range(1, retries + 1):
        result = git(repo, "push", "origin", f"HEAD:refs/heads/{branch}", check=False)
        if result.returncode == 0:
            return
        print(f"::warning::Push attempt {attempt}/{retries} failed: {(result.stderr or '').strip()[-300:]}")
        if attempt == retries:
            raise subprocess.CalledProcessError(result.returncode, result.args, result.stdout, result.stderr)
        sleep(delay)
        delay = min(delay * 3, 120)


def save(repo, branch, message, max_files=MAX_FILES, max_bytes=MAX_BYTES, retries=RETRIES, sleep=time.sleep):
    repo = Path(repo)
    changes = pending_changes(repo)
    if not changes:
        print("Capture history is unchanged.")
        return 0
    sizes = {path: (repo / path).stat().st_size for path, deleted in changes if not deleted and (repo / path).exists()}
    batches = plan_batches(changes, sizes, max_files=max_files, max_bytes=max_bytes)
    git(repo, "config", "http.postBuffer", "524288000")
    for number, paths in enumerate(batches, 1):
        git(repo, "add", "-A", "--", *paths)
        label = message if len(batches) == 1 else f"{message} ({number}/{len(batches)})"
        git(repo, "-c", "commit.gpgsign=false", "commit", "--quiet", "-m", label)
        push(repo, branch, retries=retries, sleep=sleep)
        print(f"Pushed batch {number}/{len(batches)} ({len(paths)} files).")
    return len(batches)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("repo", type=Path)
    parser.add_argument("branch")
    parser.add_argument("--message", required=True)
    parser.add_argument("--max-files", type=int, default=MAX_FILES)
    parser.add_argument("--max-bytes", type=int, default=MAX_BYTES)
    parser.add_argument("--retries", type=int, default=RETRIES)
    args = parser.parse_args(argv)
    save(args.repo, args.branch, args.message, args.max_files, args.max_bytes, args.retries)
    return 0


if __name__ == "__main__":
    sys.exit(main())
