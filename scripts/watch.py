"""Compare each source against its last successful capture and report every difference."""

import argparse
import asyncio
import difflib
import gzip
import json
import os
import re
import subprocess
from collections import Counter, defaultdict
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urlsplit

from capture import Capture, json_bytes, sha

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
        layers, wire, documents, error, warnings = result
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
            warnings = [*warnings, "capture missing previous layers: " + ", ".join(missing_layers)]
        if not error and not warnings:
            status = "changed" if changes else "baseline" if not before or added_layers else "unchanged"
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
            "recovered": previous.get("status") in {"failed", "partial"} and status in {"baseline", "changed", "unchanged"},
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


def write_reports(output, results, deferred, removed, engine, now, repository, restricted):
    statuses = Counter(row["status"] for row in results)
    changed = [row for row in results if row["changes"]]
    issues = [row for row in results if row["error"] or row["warnings"]]
    statuses_by_url = {entry["url"]: entry["status"] for entry in results}
    for row in issues:
        row["alternate_results"] = [
            {"url": url, "status": statuses_by_url.get(url, "not checked")}
            for url in row.get("alternates", [])
        ]
    totals = {
        "attempted": len(results), "changed": len(changed), "failed": statuses["failed"],
        "partial": statuses["partial"], "unchanged": statuses["unchanged"],
        "baseline": statuses["baseline"], "deferred": len(deferred), "removed": len(removed),
        "engine_files_changed": sum(engine["file_counts"].values()), "engine_live": engine["live"],
    }
    report_checks = results
    if restricted:
        report_checks = [row for row in results if (
            row["changes"] or row["error"] or row["warnings"] or row["documents_added"]
            or row["documents_removed"] or row["recovered"]
        )]
    (output / "report.json").write_bytes(json_bytes({
        "time_utc": now, "totals": totals, "engine": engine,
        "checks": report_checks, "deferred": [] if restricted else deferred, "removed": removed,
    }))
    lines = [
        "# Payroll source watch", "", f"Captured at {now}.", "",
        "| Attempted | Changed | Failed | Partial | Unchanged | Baseline | Deferred |",
        "| ---: | ---: | ---: | ---: | ---: | ---: | ---: |",
        f"| {len(results)} | {len(changed)} | {statuses['failed']} | {statuses['partial']} | "
        f"{statuses['unchanged']} | {statuses['baseline']} | {len(deferred)} |",
        "", "## Payroll tax engine", "",
    ]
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
    for row in issues:
        lines.append(f"- <{row['url']}> — {row['status']}")
        for note in ([row["error"]] if row["error"] else []) + row["warnings"]:
            lines.append(f"  - {md(note)}")
        for alternate in row["alternate_results"]:
            lines.append(f"  - Alternate <{alternate['url']}> — {alternate['status']}")
    if not issues:
        lines.append("No failed or incomplete checks.")
    lines.extend(["", "## Inventory changes", ""])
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
        f"**{statuses['failed']} failed** · **{statuses['partial']} partial** · "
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
    async with Capture(args.browser_workers, args.http_workers) as capture:
        async def batch(batch_sources):
            async def one(source):
                result = await capture.fetch(source)
                return state.compare(source, result, now)

            for task in asyncio.as_completed([one(source) for source in batch_sources]):
                results.append(await task)

        await batch(sources)
        to_check, deferred = scope_by_parent(state.current, before, sources, args.document_limit)
        for source in deferred:
            if source["url"] in before:
                state.current[source["url"]] = before[source["url"]]
        await batch(to_check)

    removed = sorted(set(before) - set(state.current))
    result_engine = engine_changes(state, inventory, args.engine, output, bool(args.engine))
    results.sort(key=lambda row: row["url"])
    write_reports(output, results, deferred, removed, result_engine, now, args.repository,
                  restricted=bool(args.engine and inventory.get("public")))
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
    parser.add_argument("--browser-workers", type=int, default=8)
    parser.add_argument("--document-limit", type=int, default=2000)
    parser.add_argument("--no-save", action="store_true")
    args = parser.parse_args()
    asyncio.run(run(args))


if __name__ == "__main__":
    main()
