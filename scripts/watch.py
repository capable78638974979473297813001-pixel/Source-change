"""Compare each source against its last successful capture and report every difference."""

import argparse
import asyncio
import difflib
import gzip
import json
import os
import re
import subprocess
import time
from collections import Counter, defaultdict
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urlsplit

from capture import Capture, Result, json_bytes, sha, short_error
from failures import KINDS
from throttle import HostThrottle

CHUNK = 150
RETRY_LATER = {"blocked", "timeout", "server_error", "connection", "rate_limited", "tls"}
RENDERED = {"dom", "styles", "screenshot", "assets"}
# No single source may hold the run: browser stalls and slow hosts are cut off here.
SOURCE_DEADLINE = 420
MAX_IN_FLIGHT = 120
EXT = {"dom": ".html", "styles": ".json", "screenshot": ".png", "assets": ".json", "wire": ".json"}
LABEL = {
    "body": "raw response", "dom": "rendered HTML", "styles": "computed styles and layout",
    "screenshot": "screenshot", "assets": "loaded resources", "wire": "HTTP headers and redirects",
    "download": "form download",
}


class State:
    def __init__(self, root, output):
        self.root = root
        self.output = output
        self.objects = root / "objects"
        self.objects.mkdir(parents=True, exist_ok=True)
        self.index = root / "index.json"
        self.previous = json.loads(self.index.read_text()) if self.index.exists() else {}
        self.current = {}

    def remember(self, content):
        digest = sha(content)
        path = self.objects / digest[:2] / (digest + ".gz")
        if not path.exists():
            path.parent.mkdir(exist_ok=True)
            path.write_bytes(gzip.compress(content, compresslevel=3, mtime=0))
        return digest

    def recall(self, digest):
        return gzip.decompress((self.objects / digest[:2] / (digest + ".gz")).read_bytes())

    def compare(self, source, result, now):
        url = source["url"]
        layers, wire, documents = result.layers, result.wire, result.documents
        error, warnings = result.error, list(result.warnings)
        notices = list(result.notices)
        previous = self.previous.get("sources", {}).get(url, {})
        before = previous.get("layers", {})
        if wire:
            layers["wire"] = json_bytes(wire)
        after = {part: self.remember(content) for part, content in layers.items()}
        changes = []
        for part, digest in after.items():
            if part in before and digest != before[part]:
                changes.append(self.evidence(url, part, before[part], digest))
        added_layers = sorted(set(after) - set(before))
        missing_layers = sorted(set(before) - set(after))
        if missing_layers and not error:
            lost = [part for part in missing_layers if not (result.rendered_unavailable and part in RENDERED)]
            if lost:
                warnings = [*warnings, "capture missing previous layers: " + ", ".join(lost)]
            else:
                notices.append("rendered layers not captured this time; the raw document was compared")
        gone = bool(error and result.failure == "not_found" and source.get("discover") is False and not before)
        if not error and not warnings:
            status = "changed" if changes else "baseline" if not before or added_layers else "unchanged"
        elif gone:
            # A page linked to a file that was never readable: the link is dead, nothing was lost.
            status = "gone"
        else:
            status = "failed" if error else "partial"
        if error or warnings:
            documents.update(previous.get("documents", []))
        self.current[url] = {
            "layers": {**before, **after}, "documents": sorted(documents), "checked_at": now,
            "status": status, "source": source,
        }
        return {
            **source, "status": status, "changes": changes, "error": error,
            "warnings": warnings, "captured": sorted(after), "added_layers": added_layers,
            "documents_added": sorted(documents - set(previous.get("documents", []))) if before else [],
            "documents_removed": sorted(set(previous.get("documents", [])) - documents) if before else [],
            "recovered": previous.get("status") in {"failed", "partial", "gone"} and status in {"baseline", "changed", "unchanged"},
            "failure": result.failure if error else None, "via": result.via, "attempts": result.attempts,
            "notices": notices[:20], "notice_count": len(notices),
            "raw_only": bool(result.rendered_unavailable and not error),
        }

    def evidence(self, url, part, old, new):
        original, changed = self.recall(old), self.recall(new)
        folder = self.output / "changes" / sha(url.encode())[:24]
        folder.mkdir(parents=True, exist_ok=True)
        extension = EXT.get(part, detect_extension(changed, url))
        old_path = folder / f"{part}.before{extension}"
        new_path = folder / f"{part}.after{extension}"
        old_path.write_bytes(original)
        new_path.write_bytes(changed)
        diff_path = folder / f"{part}.diff"
        diff = text_diff(original, changed)
        if diff:
            diff_path.write_text(diff, encoding="utf-8")
        return {
            "part": part, "before_sha256": old, "after_sha256": new,
            "before": str(old_path.relative_to(self.output)), "after": str(new_path.relative_to(self.output)),
            "diff": str(diff_path.relative_to(self.output)) if diff else None,
        }

    def persist(self, inventory):
        # Only the latest successful value of each capture layer is needed to continue comparisons.
        # The branch's Git history and daily artifacts hold prior evidence.
        used = {digest for item in self.current.values() for digest in item["layers"].values()}
        for path in self.objects.glob("*/*.gz"):
            if path.stem not in used:
                path.unlink()
        self.index.write_bytes(json_bytes({
            "sources": self.current, "engine_commit": inventory["engine_commit"],
            "engine_files": inventory["files"],
        }))


def detect_extension(content, url):
    if content.startswith(b"%PDF-"):
        return ".pdf"
    if content.startswith(b"PK\x03\x04"):
        suffix = Path(urlsplit(url).path).suffix.lower()
        return suffix if suffix in {".zip", ".xlsx", ".ods", ".docx"} else ".zip"
    suffix = Path(urlsplit(url).path).suffix.lower()
    if re.fullmatch(r"\.[a-z0-9]{1,5}", suffix):
        return suffix
    return ".bin"


def text_diff(before, after):
    if len(before) + len(after) > 4_000_000 or b"\0" in before or b"\0" in after:
        return ""
    try:
        a, b = before.decode("utf-8"), after.decode("utf-8")
    except UnicodeDecodeError:
        return ""
    # Splitting into bounded chunks makes minified HTML/CSS and a one-character
    # edit reviewable while keeping the raw evidence above intact.
    def lines(value):
        return [line[i:i + 240] for line in value.splitlines(keepends=True) for i in range(0, len(line), 240)]

    diff = list(difflib.unified_diff(lines(a), lines(b), "before", "after"))
    return "\n".join(line.rstrip("\r\n") for line in diff) + "\n" if diff else ""


def md(value):
    return re.sub(r"([\\`*_{}\[\]<>()#!|])", r"\\\1", str(value)).replace("\n", " ")


def scope_by_parent(urls, before, sources, limit):
    by_url = {source["url"]: source for source in sources}
    candidates = defaultdict(list)
    for parent, item in urls.items():
        for url in item["documents"]:
            if url not in by_url:
                candidates[url].append(parent)
    ordered = sorted(candidates, key=lambda url: (before.get(url, {}).get("checked_at", ""), url))
    to_check = []
    for url in ordered:
        parents = candidates[url]
        to_check.append({
            "url": url, "parents": sorted(parents), "discover": False,
            "files": sorted({path for parent in parents for path in by_url[parent]["files"]}),
            "categories": sorted({cat for parent in parents for cat in by_url[parent]["categories"]}),
            "alternates": [],
        })
    return to_check[:limit], to_check[limit:]


def engine_changes(state, inventory, engine, output, compare_enabled):
    previous = state.previous.get("engine_files", {})
    current = inventory["files"]
    touched = []
    for path in sorted(previous.keys() | current.keys()):
        if previous.get(path) != current.get(path):
            touched.append({
                "path": path, "before": previous.get(path), "after": current.get(path),
                "status": "modified" if path in previous and path in current else "added" if path in current else "removed",
            })
    baseline_sha = state.previous.get("engine_commit")
    live_sha = inventory["engine_commit"]
    diff = None
    diff_error = None
    if compare_enabled and touched and baseline_sha and engine and not inventory.get("public"):
        try:
            if not re.fullmatch(r"[0-9a-f]{40}", baseline_sha):
                raise ValueError("stored payroll commit is invalid")
            result = subprocess.run(
                ["git", "-C", str(engine), "diff", "--no-ext-diff", "--binary", baseline_sha, live_sha, "--",
                 *[item["path"] for item in touched]],
                check=True, capture_output=True,
            )
            diff = "payroll-engine.diff"
            (output / diff).write_bytes(result.stdout)
        except (subprocess.CalledProcessError, ValueError) as exc:
            diff_error = type(exc).__name__
    return {
        "commit": live_sha, "previous_commit": baseline_sha, "live": compare_enabled,
        "files": touched if previous and compare_enabled and not inventory.get("public") else [],
        "file_counts": dict(Counter(item["status"] for item in touched)) if previous and compare_enabled else {},
        "diff": diff, "diff_error": diff_error,
    }


PAYCHECK_AREAS = {
    "tax rates": {"federal taxes", "state taxes", "local taxes", "territory taxes", "pension withholding", "employer thresholds"},
    "minimum wage": {"minimum wage"},
    "garnishments": {"garnishments"},
}


def source_health(results):
    """Reachability of the sources behind tax rates, minimum wage and garnishments."""
    health = {}
    for area, categories in PAYCHECK_AREAS.items():
        rows = [row for row in results if categories.intersection(row.get("categories", [])) and row["status"] != "gone"]
        statuses = Counter(row["status"] for row in rows)
        health[area] = {
            "sources": len(rows),
            "readable": statuses["changed"] + statuses["unchanged"] + statuses["baseline"],
            "partial": statuses["partial"], "failed": statuses["failed"],
            "failures": dict(Counter(row["failure"] for row in rows if row["failure"])),
        }
    return health


def schedule_note(now, environ=os.environ):
    """When the run was due and how late it started (GitHub can queue scheduled runs for hours)."""
    due = environ.get("WATCH_SCHEDULED_FOR")
    if not due:
        return None
    started = datetime.fromisoformat(now)
    late = round((started - datetime.fromisoformat(due)).total_seconds() / 60)
    return {
        "event": environ.get("WATCH_EVENT", ""), "scheduled_for_utc": due,
        "started_utc": now, "minutes_late": late,
    }


def fallback_rows(results):
    """Watched sources that stand in for stale engine URLs, with every engine URL they replace."""
    return [
        {"url": row["url"], "status": row["status"], "supersedes": row["supersedes"],
         "files": row.get("files", []), "failure": row["failure"]}
        for row in results if row.get("supersedes")
    ]


def write_reports(output, results, deferred, removed, engine, now, repository, restricted,
                  coverage=None, schedule=None):
    statuses = Counter(row["status"] for row in results)
    changed = [row for row in results if row["changes"]]
    gone = [row for row in results if row["status"] == "gone"]
    issues = [row for row in results if (row["error"] or row["warnings"]) and row["status"] != "gone"]
    statuses_by_url = {entry["url"]: entry["status"] for entry in results}
    for row in issues:
        row["alternate_results"] = [
            {"url": url, "status": statuses_by_url.get(url, "not checked")}
            for url in row.get("alternates", [])
        ]
    fallbacks = fallback_rows(results)
    totals = {
        "attempted": len(results), "changed": len(changed), "failed": statuses["failed"],
        "partial": statuses["partial"], "unchanged": statuses["unchanged"],
        "baseline": statuses["baseline"], "deferred": len(deferred), "removed": len(removed),
        "engine_files_changed": sum(engine["file_counts"].values()), "engine_live": engine["live"],
        "failure_kinds": dict(Counter(row["failure"] for row in issues if row["failure"])),
        "dead_document_links": len(gone), "fallbacks": len(fallbacks), "raw_only": sum(1 for row in results if row.get("raw_only")),
    }
    health = source_health(results)
    report_checks = results
    if restricted:
        report_checks = [row for row in results if (
            row["changes"] or row["error"] or row["warnings"] or row["documents_added"]
            or row["documents_removed"] or row["recovered"]
        )]
    (output / "report.json").write_bytes(json_bytes({
        "time_utc": now, "totals": totals, "engine": engine, "health": health,
        "coverage": coverage or {}, "schedule": schedule, "fallbacks": fallbacks,
        "checks": report_checks, "deferred": [] if restricted else deferred, "removed": removed,
    }))
    lines = [
        "# Payroll source watch", "", f"Captured at {now}.", "",
        "| Attempted | Changed | Failed | Partial | Unchanged | Baseline | Deferred |",
        "| ---: | ---: | ---: | ---: | ---: | ---: | ---: |",
        f"| {len(results)} | {len(changed)} | {statuses['failed']} | {statuses['partial']} | "
        f"{statuses['unchanged']} | {statuses['baseline']} | {len(deferred)} |",
        "",
    ]
    if gone:
        lines.extend([f"{len(gone)} linked documents were dead links on the watched pages (HTTP 404/410, never readable). "
                      "They are listed under Inventory changes and not counted as failed.", ""])
    if totals["raw_only"]:
        lines.extend([f"{totals['raw_only']} sources were read as raw HTTP documents only: their rendered browser "
                      "view was blocked this run (not counted as partial; the document itself was compared).", ""])
    if schedule:
        lines.extend([
            "## Schedule", "",
            f"Due 4:00 a.m. Eastern ({schedule['scheduled_for_utc']}). Started {schedule['started_utc']}, "
            f"{schedule['minutes_late']} minutes after the due time. Trigger: {schedule['event'] or 'unknown'}.", "",
        ])
    lines.extend(["## Official source health", "", "| Area | Sources | Readable | Partial | Failed | Why sources failed |",
                  "| --- | ---: | ---: | ---: | ---: | --- |"])
    for area, row in health.items():
        reasons = ", ".join(f"{KINDS[kind].split(' (')[0].lower()} {count}" for kind, count in sorted(
            row["failures"].items(), key=lambda item: -item[1])) or "none"
        lines.append(f"| {area} | {row['sources']} | {row['readable']} | {row['partial']} | {row['failed']} | {reasons} |")
    if coverage and coverage.get("areas"):
        lines.extend(["", "## US source coverage", "",
                      f"{coverage['gaps']} engine data areas have no official source in the watch list.", "",
                      "| Area | Official sources | Jurisdictions or files lacking a source |", "| --- | ---: | --- |"])
        for name, area in coverage["areas"].items():
            gaps = list(area["missing"]) + (
                area["files_without_sources"] if isinstance(area["files_without_sources"], list)
                else [f"{area['files_without_sources']} files"] if area["files_without_sources"] else []
            )
            lines.append(f"| {name} | {area['sources']} | {', '.join(map(str, gaps)) or 'none'} |")
    if fallbacks:
        lines.extend(["", "## Official fallbacks for stale engine citations", "",
                      f"{len(fallbacks)} watched sources replace {sum(len(row['supersedes']) for row in fallbacks)} "
                      "engine URLs that block automated reads or no longer exist. The engine still cites the "
                      "old address until its data files are updated.", ""])
        for row in fallbacks:
            for old in row["supersedes"]:
                lines.append(f"- {md(old['kind'].replace('_', ' '))}: engine cites <{old['url']}> "
                             f"→ watching <{row['url']}> ({row['status']}; verified {old['verified']}). {md(old['reason'])}")
    lines.extend(["", "## Payroll tax engine", ""])
    if engine["commit"]:
        lines.append(f"Commit [{engine['commit']}](https://github.com/{repository}/commit/{engine['commit']}).")
    if not engine["live"]:
        lines.append("Live checkout unavailable. This run used standalone public agency sources.")
    if engine["file_counts"]:
        lines.append("Engine files: " + ", ".join(f"{count} {status}" for status, count in engine["file_counts"].items()) + ".")
    if engine["diff"]:
        lines.append(f"[Full payroll-engine diff]({engine['diff']}).")
    if engine["diff_error"]:
        lines.append(f"Could not generate the full payroll-engine diff ({engine['diff_error']}).")
    for item in engine["files"]:
        lines.append(f"- {item['status']} `{md(item['path'])}`")
    lines.extend(["", "## Changed sources", ""])
    for row in changed:
        lines.append(f"- {md(row.get('title', row['url']))} — <{row['url']}>")
        for change in row["changes"]:
            diff = f" · [diff]({change['diff']})" if change["diff"] else ""
            lines.append(f"  - {LABEL[change['part']]} · [before]({change['before']}) · [after]({change['after']}){diff}")
        if row["files"]:
            lines.append("  - Payroll files: " + ", ".join(f"`{md(path)}`" for path in row["files"]))
    if not changed:
        lines.append("No differences from previously successful captures.")
    lines.extend(["", "## Failed and incomplete checks", ""])
    groups = defaultdict(list)
    for row in issues:
        groups[row["failure"] or "partial"].append(row)
    for kind in sorted(groups, key=lambda key: (-len(groups[key]), key)):
        label = KINDS[kind].split(" (")[0] if kind in KINDS else "Captured with warnings"
        lines.extend([f"### {label} ({len(groups[kind])})", ""])
        for row in groups[kind]:
            lines.append(f"- <{row['url']}> — {row['status']}")
            for note in ([row["error"]] if row["error"] else []) + row["warnings"]:
                lines.append(f"  - {md(note)}")
            for alternate in row["alternate_results"]:
                lines.append(f"  - Alternate <{alternate['url']}> — {alternate['status']}")
        lines.append("")
    if not issues:
        lines.append("No failed or incomplete checks.")
    lines.extend(["", "## Inventory changes", ""])
    for row in gone:
        parents = ", ".join(f"<{parent}>" for parent in row.get("parents", [])[:3])
        lines.append(f"- Dead document link <{row['url']}> (linked from {parents or 'a watched page'})")
    for row in results:
        for url in row["documents_added"]:
            lines.append(f"- Document link added at <{row['url']}>: <{url}>")
        for url in row["documents_removed"]:
            lines.append(f"- Document link removed at <{row['url']}>: <{url}>")
    for url in removed:
        lines.append(f"- Removed from the watch inventory: <{url}>")
    if not restricted:
        for row in deferred:
            lines.append(f"- Deferred linked document: <{row['url']}>")
    lines.extend(["", "The JSON report lists " + (
        "changes and coverage gaps. Unchanged and first-capture totals are shown above."
        if restricted else "every attempted URL, including unchanged sources and first captures."
    ), ""])
    (output / "report.md").write_text("\n".join(lines), encoding="utf-8")
    summary = (
        f"### Payroll source watch\n\n{len(results)} attempted · **{len(changed)} changed** · "
        f"**{statuses['failed']} failed** · **{statuses['partial']} partial** · {len(gone)} dead document links · "
        f"{len(deferred)} deferred · {totals['engine_files_changed']} payroll files changed.\n\n"
        f"Payroll engine checkout: {'live' if engine['live'] else 'standalone public sources only'}. "
        "Download the report artifact for every change, the evidence, and every incomplete check.\n"
    )
    print(summary)
    if os.environ.get("GITHUB_STEP_SUMMARY"):
        with open(os.environ["GITHUB_STEP_SUMMARY"], "a", encoding="utf-8") as file:
            file.write(summary)
    if os.environ.get("GITHUB_OUTPUT"):
        with open(os.environ["GITHUB_OUTPUT"], "a", encoding="utf-8") as file:
            for key, value in totals.items():
                file.write(f"{key}={str(value).lower()}\n")


def awaiting(coroutine):
    """The chain of coroutines a task is suspended in, outermost first."""
    chain = []
    while coroutine is not None and len(chain) < 12:
        frame = getattr(coroutine, "cr_frame", None) or getattr(coroutine, "ag_frame", None)
        if frame is None:
            chain.append(type(coroutine).__name__)
            break
        chain.append(f"{frame.f_code.co_name}:{frame.f_lineno}")
        coroutine = getattr(coroutine, "cr_await", None) or getattr(coroutine, "ag_await", None)
    return " > ".join(chain)


def interleave(sources):
    """Order sources round-robin by host so slow, throttled hosts never fill the work queue."""
    queues = defaultdict(list)
    for source in sources:
        queues[urlsplit(source["url"]).hostname].append(source)
    ordered = []
    while queues:
        for host in list(queues):
            ordered.append(queues[host].pop(0))
            if not queues[host]:
                del queues[host]
    return ordered


async def watch_for_stalls(results, quiet=240):
    """Print where every pending task is waiting if the run stops making progress."""
    seen = len(results)
    while True:
        await asyncio.sleep(quiet)
        if len(results) == seen:
            tasks = [task for task in asyncio.all_tasks() if not task.done()]
            print(f"::warning::No source finished in {quiet} seconds; {len(tasks)} tasks pending", flush=True)
            for task in tasks[:12]:
                print(f"  pending {task.get_name()} {awaiting(task.get_coro())}", flush=True)
        seen = len(results)


async def run(args):
    inventory = json.loads(args.inventory.read_text())
    if not inventory["sources"]:
        raise ValueError("empty source inventory")
    output = args.output
    output.mkdir(parents=True, exist_ok=True)
    state = State(args.state, output)
    before = state.previous.get("sources", {})
    now = datetime.now(timezone.utc).isoformat(timespec="seconds")
    sources = inventory["sources"]
    results = []
    throttle = HostThrottle(min_delay=args.host_delay, concurrency=args.host_concurrency)
    started = time.monotonic()
    deadline = started + args.max_minutes * 60
    started_slots = asyncio.Semaphore(MAX_IN_FLIGHT)
    async with Capture(args.browser_workers, args.http_workers, throttle=throttle) as capture:
        async def attempt(source):
            async with started_slots:  # the deadline counts from when work starts, not from queueing
                try:
                    return await asyncio.wait_for(capture.fetch(source), timeout=SOURCE_DEADLINE)
                except TimeoutError:
                    return Result(error=f"no result after {SOURCE_DEADLINE} seconds", failure="timeout")
                except Exception as exc:  # one source must never abort the whole run
                    return Result(error=f"unexpected {type(exc).__name__}: {short_error(exc)}", failure="other")

        async def batch(batch_sources):
            retry = []

            async def first(source):
                result = await attempt(source)
                if result.failure in RETRY_LATER and not args.no_retry:
                    retry.append(source)
                    return None
                return state.compare(source, result, now)

            total = len(batch_sources)
            for done, task in enumerate(asyncio.as_completed([first(source) for source in interleave(batch_sources)]), 1):
                row = await task
                if row is not None:
                    results.append(row)
                if done % 100 == 0 or done == total:
                    outcome = Counter(row["status"] for row in results)
                    print(f"Progress {done}/{total} in {(time.monotonic() - started) / 60:.1f} min: "
                          + ", ".join(f"{count} {status}" for status, count in sorted(outcome.items())), flush=True)
            if retry:
                # Blocks and overload are often bursts: try those sources once more after a cool-down.
                print(f"Retrying {len(retry)} sources that were blocked, overloaded or unreachable, "
                      f"after {args.retry_pause:.0f} seconds", flush=True)
                await asyncio.sleep(args.retry_pause)
                throttle.cool_down()
                capture.cool_down()

                async def second(source):
                    return state.compare(source, await attempt(source), now)

                again = await asyncio.gather(*(second(source) for source in interleave(retry)))
                results.extend(again)
                recovered = sum(row["status"] != "failed" for row in again)
                print(f"{recovered} of {len(retry)} recovered on the second try", flush=True)

        monitor = asyncio.create_task(watch_for_stalls(results))
        await batch(sources)
        to_check, deferred = scope_by_parent(state.current, before, sources, args.document_limit)
        scheduled = to_check
        to_check = []
        for start in range(0, len(scheduled), CHUNK):
            if time.monotonic() > deadline:
                deferred = [*scheduled[start:], *deferred]
                break
            chunk = scheduled[start:start + CHUNK]
            to_check.extend(chunk)
            await batch(chunk)
        for source in deferred:
            if source["url"] in before:
                state.current[source["url"]] = before[source["url"]]

    monitor.cancel()
    removed = sorted(set(before) - set(state.current))
    result_engine = engine_changes(state, inventory, args.engine, output, bool(args.engine))
    results.sort(key=lambda row: row["url"])
    write_reports(output, results, deferred, removed, result_engine, now, args.repository,
                  restricted=bool(args.engine and inventory.get("public")),
                  coverage=inventory.get("coverage"), schedule=schedule_note(now))
    if not args.no_save:
        state.persist(inventory)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--inventory", type=Path, required=True)
    parser.add_argument("--state", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--engine", type=Path)
    parser.add_argument("--repository", required=True)
    parser.add_argument("--http-workers", type=int, default=30)
    parser.add_argument("--browser-workers", type=int, default=10)
    parser.add_argument("--document-limit", type=int, default=2000)
    parser.add_argument("--host-delay", type=float, default=1.0, help="minimum seconds between requests to one host")
    parser.add_argument("--host-concurrency", type=int, default=2, help="simultaneous requests per host")
    parser.add_argument("--max-minutes", type=float, default=200, help="stop reading linked documents after this long")
    parser.add_argument("--retry-pause", type=float, default=60, help="seconds to wait before retrying blocked sources")
    parser.add_argument("--no-retry", action="store_true", help="report first-try failures without a second pass")
    parser.add_argument("--no-save", action="store_true")
    args = parser.parse_args()
    asyncio.run(run(args))


if __name__ == "__main__":
    main()
