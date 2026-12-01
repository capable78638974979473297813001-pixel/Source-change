"""Post one watch run's results as a GitHub issue so they show up in the Issues tab.

    python scripts/publish_issues.py --output watch-output
    python scripts/publish_issues.py --output watch-output --dry-run

Each run becomes one issue, labelled `source-watch`, titled with the Eastern date and the headline
(changed / failed / partial). The body is the detailed run report (`run-report.md`, falling back to
`report.md`) plus a link to the Actions run. GitHub caps an issue body at 65,536 characters, so a
long report continues in comments. A retried workflow job with the same run id updates the existing
issue instead of opening a second one.

Needs `issues: write` (the workflow grants it) and `GITHUB_TOKEN`. Without a token the command
prints what it would post and exits 0, so a local run never fails for missing GitHub access.
"""

import argparse
import json
import os
import re
import sys
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

BODY_LIMIT = 60_000          # GitHub's cap is 65,536; leave room for the marker and footer
TITLE_LIMIT = 240
EASTERN = ZoneInfo("America/New_York")
LABEL = "source-watch"
LABELS = {
    LABEL: ("0E8A16", "Daily payroll source watch results"),
    "source-watch-changed": ("1D76DB", "At least one official source changed this run"),
    "source-watch-failed": ("D73A4A", "At least one official source could not be read"),
}
MARKER = "<!-- source-watch-run:{run_id} -->"
CONTINUED = re.compile(r"Continued \((\d+)/(\d+)\):")


def eastern_date(time_utc):
    when = datetime.fromisoformat(time_utc)
    if when.tzinfo is None:
        when = when.replace(tzinfo=timezone.utc)
    return when.astimezone(EASTERN).strftime("%Y-%m-%d")


def marker(run_id):
    return MARKER.format(run_id=re.sub(r"[^A-Za-z0-9_.-]", "", str(run_id)) or "local")


def continuation_index(text):
    match = CONTINUED.search(text or "")
    return int(match.group(1)) if match else None


def title_for(data, report):
    totals = (data or report).get("totals") or {}
    captured = (data or report).get("time_utc") or datetime.now(timezone.utc).isoformat(timespec="seconds")
    day = eastern_date(captured)
    changed, failed, partial = totals.get("changed", 0), totals.get("failed", 0), totals.get("partial", 0)
    headline = (data or {}).get("headline") or (
        f"{changed} of {totals.get('attempted', 0)} sources changed; {failed} failed and {partial} partial."
    )
    title = f"Source watch {day}: {headline}".replace("\n", " ")
    return title[: TITLE_LIMIT - 1] + "…" if len(title) > TITLE_LIMIT else title


def labels_for(totals):
    names = [LABEL]
    if totals.get("changed"):
        names.append("source-watch-changed")
    if totals.get("failed") or totals.get("partial"):
        names.append("source-watch-failed")
    return names


def chunks(markdown, limit=BODY_LIMIT):
    """Split markdown into pieces that each fit under `limit`, preferring `##` headings."""
    markdown = markdown.strip("\n") + "\n"
    if len(markdown) <= limit:
        return [markdown]
    pieces, current = [], ""
    for block in re.split(r"(?=\n## )", markdown):
        if current and len(current) + len(block) > limit:
            pieces.append(current)
            current = ""
        if len(block) <= limit:
            current += block
            continue
        for line in block.splitlines(keepends=True):
            if current and len(current) + len(line) > limit:
                pieces.append(current)
                current = ""
            if len(line) > limit:
                for start in range(0, len(line), limit):
                    if current:
                        pieces.append(current)
                        current = ""
                    pieces.append(line[start:start + limit])
            else:
                current += line
    if current:
        pieces.append(current)
    return pieces or [markdown[:limit]]


def issue_parts(markdown, data, report, run_id, repository):
    """(title, labels, body, extra comment bodies) ready to send to GitHub."""
    totals = (data or report).get("totals") or {}
    captured = (data or report).get("time_utc") or ""
    run_url = f"https://github.com/{repository}/actions/runs/{run_id}" if repository and run_id not in {"", "local"} else ""
    header = [
        marker(run_id), "",
        f"Captured {captured} (America/New_York date {eastern_date(captured) if captured else 'unknown'}).",
    ]
    if run_url:
        header.append(f"[GitHub Actions run {run_id}]({run_url}) (artifact: `payroll-source-watch-{run_id}-*`).")
    header += ["", "This issue is the daily source-watch result. Evidence files live in the run artifact.", ""]
    preface = "\n".join(header) + "\n"
    rest = chunks(markdown, max(200, BODY_LIMIT - len(preface)))
    body = preface + rest[0]
    extras = []
    for index, part in enumerate(rest[1:], start=2):
        extras.append(f"{marker(run_id)}\n\nContinued ({index}/{len(rest)}):\n\n{part}")
    return title_for(data, report), labels_for(totals), body, extras


class GitHub:
    """Tiny REST client. `request(method, path, body)` is injected in tests."""

    def __init__(self, token, repository, api="https://api.github.com", request=None):
        self.token = token
        self.repository = repository
        self.api = api.rstrip("/")
        self.request = request or self.send

    def send(self, method, path, body=None):
        payload = None if body is None else json.dumps(body).encode()
        request = urllib.request.Request(
            self.api + path, data=payload, method=method,
            headers={
                "Accept": "application/vnd.github+json",
                "Authorization": f"Bearer {self.token}",
                "X-GitHub-Api-Version": "2022-11-28",
                "User-Agent": "payroll-source-watch",
                **({"Content-Type": "application/json"} if payload else {}),
            },
        )
        try:
            with urllib.request.urlopen(request, timeout=30) as response:
                raw = response.read()
                return json.loads(raw) if raw else {}
        except urllib.error.HTTPError as exc:
            detail = exc.read().decode("utf-8", "replace")[:400]
            raise RuntimeError(f"GitHub {method} {path} -> HTTP {exc.code}: {detail}") from exc

    def ensure_labels(self):
        for name, (color, description) in LABELS.items():
            try:
                self.request("POST", f"/repos/{self.repository}/labels",
                             {"name": name, "color": color, "description": description})
            except RuntimeError as exc:
                if "HTTP 422" not in str(exc):
                    raise

    def find(self, run_id):
        needle = marker(run_id)
        query = urllib.parse.urlencode({"labels": LABEL, "state": "all", "per_page": 30,
                                        "sort": "created", "direction": "desc"})
        for issue in self.request("GET", f"/repos/{self.repository}/issues?{query}") or []:
            if "pull_request" in issue:
                continue
            if needle in (issue.get("body") or ""):
                return issue
        return None

    def publish(self, title, labels, body, comments):
        needle = marker(_run_id_from_marker(body))
        found = self.find(_run_id_from_marker(body))
        if found:
            issue = self.request("PATCH", f"/repos/{self.repository}/issues/{found['number']}",
                                 {"title": title, "body": body, "labels": labels, "state": "open"})
            created = False
        else:
            issue = self.request("POST", f"/repos/{self.repository}/issues",
                                 {"title": title, "body": body, "labels": labels})
            created = True
        posted = []
        number = issue["number"]
        existing = []
        if comments and not created:
            existing = self.request("GET", f"/repos/{self.repository}/issues/{number}/comments?per_page=100") or []
        have = {}
        for item in existing:
            text = item.get("body") or ""
            idx = continuation_index(text)
            if idx is not None and needle in text:
                have[idx] = item
        for comment in comments:
            idx = continuation_index(comment)
            current = have.get(idx)
            if current is None:
                posted.append(self.request("POST", f"/repos/{self.repository}/issues/{number}/comments",
                                           {"body": comment}))
            elif current.get("body") != comment:
                posted.append(self.request("PATCH", f"/repos/{self.repository}/issues/comments/{current['id']}",
                                           {"body": comment}))
        return issue, created, posted


def _run_id_from_marker(body):
    match = re.search(r"<!-- source-watch-run:([A-Za-z0-9_.-]+) -->", body)
    return match.group(1) if match else "local"


def load(path):
    try:
        return json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None


def read_markdown(output):
    for name in ("run-report.md", "report.md"):
        path = output / name
        if path.is_file():
            return path.read_text(encoding="utf-8")
    return None


def publish(output, token, repository, run_id, dry_run=False, github=None):
    report = load(output / "report.json") or {}
    data = load(output / "run-report.json")
    markdown = read_markdown(output)
    if markdown is None:
        raise SystemExit("run-report.md or report.md is missing: run watch.py first")
    title, labels, body, comments = issue_parts(markdown, data, report, run_id, repository)
    if dry_run or not token:
        print(f"{'Would post' if dry_run or not token else 'Posting'} issue {title!r} ({len(body)} chars, "
              f"{len(comments)} comments, labels {labels})")
        if not token and not dry_run:
            print("GITHUB_TOKEN is not set; nothing was posted.")
        return {"title": title, "labels": labels, "body": body, "comments": comments, "posted": False}
    client = github or GitHub(token, repository)
    client.ensure_labels()
    issue, created, extra = client.publish(title, labels, body, comments)
    action = "Opened" if created else "Updated"
    print(f"{action} issue #{issue['number']}: {issue.get('html_url') or title}")
    if extra:
        print(f"Posted {len(extra)} continuation comments")
    return {"title": title, "labels": labels, "body": body, "comments": comments, "posted": True,
            "number": issue["number"], "url": issue.get("html_url"), "created": created}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--repository", default=os.environ.get("GITHUB_REPOSITORY", ""))
    parser.add_argument("--run-id", default=os.environ.get("GITHUB_RUN_ID", "local"))
    parser.add_argument("--token", default=os.environ.get("GITHUB_TOKEN", ""))
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args(argv)
    if not args.repository and (args.token and not args.dry_run):
        parser.error("set --repository or GITHUB_REPOSITORY")
    try:
        publish(args.output, args.token, args.repository, args.run_id, dry_run=args.dry_run)
    except RuntimeError as exc:
        print(f"::warning::{exc}")
        return 0
    return 0


if __name__ == "__main__":
    sys.exit(main())
