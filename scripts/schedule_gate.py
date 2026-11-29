"""Decide whether a trigger should run the watch, so it captures once per day from 4 AM Eastern.

GitHub evaluates `schedule` crons in UTC, ignores daylight saving time, and may deliver a trigger
hours late or drop it. The workflow therefore fires at both 08:00 and 09:00 UTC (4 AM in EDT and
EST) plus later catch-up triggers. Each trigger asks this gate whether today's capture is already
done, so exactly one run does the work and a late trigger still catches up the same day.
"""

import argparse
import json
import os
import sys
import urllib.error
import urllib.request
from datetime import datetime, time, timezone
from zoneinfo import ZoneInfo

EASTERN = ZoneInfo("America/New_York")
START_HOUR = 4
STATE_BRANCHES = ("watch-history", "watch-encrypted-history", "watch-public-starter")
MANUAL_EVENTS = {"workflow_dispatch"}
GATED_EVENTS = {"schedule", "repository_dispatch"}


def slot_start(now):
    """4:00 a.m. Eastern of the Eastern calendar day containing `now`."""
    local = now.astimezone(EASTERN)
    return datetime.combine(local.date(), time(START_HOUR), tzinfo=EASTERN)


def decide(event, now, last_capture=None, force=False):
    """Return (run, reason, due) for a trigger arriving at `now` (timezone-aware)."""
    due = slot_start(now)
    if event in MANUAL_EVENTS or force:
        return True, "manual run", due
    if event not in GATED_EVENTS:
        return True, f"{event or 'unknown'} event is not gated", due
    if now < due:
        return False, f"before {START_HOUR}:00 a.m. Eastern ({now.astimezone(EASTERN):%H:%M})", due
    if last_capture is not None and last_capture >= due:
        return False, f"today's capture already finished at {last_capture.astimezone(EASTERN):%H:%M} Eastern", due
    return True, "today's capture is due", due


def commit_time(repository, branch, token, opener=urllib.request.urlopen):
    """Time of the newest commit on a state branch, or None when the branch does not exist."""
    request = urllib.request.Request(
        f"https://api.github.com/repos/{repository}/commits?sha={branch}&per_page=1",
        headers={"Authorization": f"Bearer {token}", "Accept": "application/vnd.github+json",
                 "X-GitHub-Api-Version": "2022-11-28"},
    )
    try:
        with opener(request, timeout=30) as response:
            commits = json.load(response)
    except urllib.error.HTTPError as exc:
        if exc.code in {404, 409, 422}:
            return None
        raise
    if not commits:
        return None
    return datetime.fromisoformat(commits[0]["commit"]["committer"]["date"].replace("Z", "+00:00"))


def last_capture(repository, token, opener=urllib.request.urlopen):
    times = [commit_time(repository, branch, token, opener) for branch in STATE_BRANCHES]
    times = [value for value in times if value is not None]
    return max(times) if times else None


def main(argv=None, environ=os.environ, now=None, opener=urllib.request.urlopen):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--event", default=environ.get("GITHUB_EVENT_NAME", ""))
    parser.add_argument("--force", action="store_true")
    args = parser.parse_args(argv)
    now = now or datetime.now(timezone.utc)
    previous = None
    needs_state = args.event in GATED_EVENTS and not args.force
    if needs_state and environ.get("GITHUB_REPOSITORY") and environ.get("GITHUB_TOKEN"):
        try:
            previous = last_capture(environ["GITHUB_REPOSITORY"], environ["GITHUB_TOKEN"], opener)
        except (urllib.error.URLError, OSError, ValueError, KeyError) as exc:
            # A broken lookup must never silently skip the daily capture.
            print(f"::warning::Could not read the last capture time ({exc}); running.")
    run, reason, due = decide(args.event, now, previous, args.force)
    print(f"{'Running' if run else 'Skipping'}: {reason}.")
    if environ.get("GITHUB_OUTPUT"):
        with open(environ["GITHUB_OUTPUT"], "a", encoding="utf-8") as file:
            file.write(f"run={str(run).lower()}\n")
            file.write(f"scheduled_for={due.astimezone(timezone.utc).isoformat(timespec='seconds')}\n")
            file.write(f"reason={reason}\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
