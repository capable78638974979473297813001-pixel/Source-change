"""Write a detailed, readable account of what changed in one watch run, and keep one per run.

`build` reads the run's own output (report.json and the evidence under changes/) and, when given the
previous run's report, says how this run differs from it: what changed on each source (with line
counts, the changed text and the dollar amounts and percentages that moved), which sources started
failing or recovered, how the totals moved, and what changed in the payroll engine. It writes
run-report.md and run-report.json next to the other outputs and a short block for the job summary.

`archive` copies that report into the capture history branch as runs/YYYY/<date>-run<id>.md and
keeps runs/INDEX.md, a one-line-per-run table, so every run leaves a permanent record instead of
only the latest report. It reads nothing but the report files, so the public watcher publishes no
more than report.md already does (changed sources, failures and totals; engine file names stay
hidden because report.json never holds them in a public watcher).
"""

import argparse
import html
import json
import os
import re
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path

CONTENT_LAYERS = ("body", "dom", "download")
LAYER_ORDER = ("body", "download", "dom", "wire", "styles", "assets", "screenshot")
LAYER_LABEL = {
    "body": "raw response", "dom": "rendered HTML", "styles": "computed styles and layout",
    "screenshot": "screenshot", "assets": "loaded resources", "wire": "HTTP headers and redirects",
    "download": "form download",
}
TOTAL_ROWS = (
    ("attempted", "Sources attempted"), ("changed", "Changed"), ("failed", "Failed"), ("partial", "Partial"),
    ("unchanged", "Unchanged"), ("baseline", "First captures"), ("deferred", "Deferred documents"),
    ("removed", "Removed from the watch list"), ("engine_files_changed", "Payroll engine files changed"),
)
FIGURE = re.compile(r"\$\s?\d[\d,]*(?:\.\d+)?|\d+(?:\.\d+)?\s?%")
TAG = re.compile(r"<[^>]+>")
MAX_DETAILED = 60          # changed sources written out in full
MAX_LISTED = 40            # further changed sources listed in one line each
MAX_LINES = 6              # removed and added lines quoted per layer
MAX_FIGURES = 12
MAX_FAILURES_PER_KIND = 25
LINE_WIDTH = 200


def esc(value):
    return re.sub(r"([\\`*_{}\[\]<>()#!|])", r"\\\1", str(value)).replace("\n", " ")


def plain(line):
    """A diff line reduced to its visible text, so markup churn does not look like a change."""
    return " ".join(html.unescape(TAG.sub(" ", line)).split())


def read_diff(output, path):
    """(removed, added) text lines from a unified diff, or None when there is no readable diff."""
    if not path:
        return None
    file = output / path
    if not file.is_file():
        return None
    removed, added = [], []
    for line in file.read_text(encoding="utf-8", errors="replace").splitlines():
        if line.startswith(("---", "+++", "@@")):
            continue
        if line.startswith("-"):
            removed.append(line[1:])
        elif line.startswith("+"):
            added.append(line[1:])
    return removed, added


def figures(lines):
    return Counter(re.sub(r"\s+", "", match) for line in lines for match in FIGURE.findall(plain(line)))


def size_of(output, path):
    file = output / path if path else None
    return file.stat().st_size if file and file.is_file() else None


def describe_layer(output, change):
    """What changed in one capture layer of one source."""
    part = change["part"]
    entry = {
        "part": part, "label": LAYER_LABEL.get(part, part), "before": change["before"], "after": change["after"],
        "diff": change.get("diff"), "before_bytes": size_of(output, change["before"]),
        "after_bytes": size_of(output, change["after"]),
        "lines_removed": None, "lines_added": None, "removed": [], "added": [],
        "figures_removed": [], "figures_added": [], "text_changed": None,
    }
    lines = read_diff(output, change.get("diff"))
    if lines is None:
        return entry
    removed, added = lines
    entry["lines_removed"], entry["lines_added"] = len(removed), len(added)
    shown_removed, shown_added = Counter(map(plain, removed)), Counter(map(plain, added))
    shown_removed.pop("", None)
    shown_added.pop("", None)
    real_removed, real_added = shown_removed - shown_added, shown_added - shown_removed
    entry["text_changed"] = bool(real_removed or real_added)
    if part in CONTENT_LAYERS or part == "wire":
        entry["removed"] = [text[:LINE_WIDTH] for text in list(real_removed.elements())[:MAX_LINES]]
        entry["added"] = [text[:LINE_WIDTH] for text in list(real_added.elements())[:MAX_LINES]]
    if part in CONTENT_LAYERS:
        gone, new = figures(removed) - figures(added), figures(added) - figures(removed)
        entry["figures_removed"] = sorted(gone.elements())[:MAX_FIGURES]
        entry["figures_added"] = sorted(new.elements())[:MAX_FIGURES]
    return entry


def classify(layers):
    """content (the document's text or file changed), markup (only tags changed) or presentation."""
    content = [layer for layer in layers if layer["part"] in CONTENT_LAYERS]
    if not content:
        return "presentation"
    if all(layer["text_changed"] is False for layer in content):
        return "markup"
    return "content"


def describe_source(output, row):
    layers = sorted((describe_layer(output, change) for change in row["changes"]),
                    key=lambda layer: LAYER_ORDER.index(layer["part"]) if layer["part"] in LAYER_ORDER else 99)
    return {
        "url": row["url"], "title": row.get("title") or row["url"], "categories": row.get("categories", []),
        "files": row.get("files", []), "kind": classify(layers), "layers": layers,
        "documents_added": row.get("documents_added", []), "documents_removed": row.get("documents_removed", []),
    }


def compare_failures(current, previous):
    """Which sources started failing, recovered or stayed broken since the previous run."""
    now = {row["url"]: row for row in current["checks"]}
    before = {row["url"]: row for row in (previous or {}).get("checks", [])
              if row["status"] in {"failed", "partial"}}
    broken = {url: row for url, row in now.items() if row["status"] in {"failed", "partial"}}
    return {
        "new": sorted(url for url in broken if previous is not None and url not in before),
        "still": sorted(url for url in broken if url in before),
        "recovered": sorted(url for url, row in now.items() if row.get("recovered")),
        "dropped": sorted(url for url in before if url not in now),
    }


def delta(now, before):
    if before is None:
        return ""
    difference = now - before
    return f"{difference:+d}" if difference else "0"


def headline(report, sources, failures, previous):
    totals = report["totals"]
    kinds = Counter(source["kind"] for source in sources)
    parts = [f"{totals['changed']} of {totals['attempted']} sources changed"]
    if sources:
        parts[0] += (f" ({kinds['content']} content, {kinds['markup']} markup only, "
                     f"{kinds['presentation']} presentation or headers only)")
    broken = totals["failed"] + totals["partial"]
    failing = f"{totals['failed']} failed and {totals['partial']} partial" if broken else "no failed or partial checks"
    if previous is not None and broken:
        failing += f" ({len(failures['new'])} new, {len(failures['still'])} still failing)"
    parts.append(failing)
    if failures["recovered"]:
        parts.append(f"{len(failures['recovered'])} recovered")
    if totals.get("engine_files_changed"):
        parts.append(f"{totals['engine_files_changed']} payroll engine files changed")
    impact = report.get("paycheck_impact") or {}
    if impact.get("current"):
        parts.append(f"{len(impact['current'])} verified discrepancies affecting paychecks today")
    return "; ".join(parts) + "."


def totals_table(report, previous):
    lines = ["| | This run | Previous run | Change |", "| --- | ---: | ---: | ---: |"]
    for key, label in TOTAL_ROWS:
        now = report["totals"].get(key, 0)
        before = previous["totals"].get(key) if previous else None
        lines.append(f"| {label} | {now} | {'' if before is None else before} | {delta(now, before)} |")
    return lines


def health_table(report, previous):
    lines = ["| Area | Sources | Readable | Partial | Failed | Readable change |", "| --- | ---: | ---: | ---: | ---: | ---: |"]
    for area, row in report.get("health", {}).items():
        before = ((previous or {}).get("health") or {}).get(area)
        lines.append(f"| {area} | {row['sources']} | {row['readable']} | {row['partial']} | {row['failed']} | "
                     f"{delta(row['readable'], before['readable']) if before else ''} |")
    return lines


def fence(removed, added):
    """One diff block with the quoted lines; page text can never close it early."""
    body = [f"{marker} {line.replace('```', chr(39) * 3)}" for marker, lines in (("-", removed), ("+", added)) for line in lines]
    return ["  ```diff", *[f"  {line}" for line in body], "  ```"] if body else []


def layer_lines(layer):
    stats = []
    if layer["lines_removed"] is not None:
        stats.append(f"{layer['lines_removed']} lines removed, {layer['lines_added']} added")
    elif layer["before_bytes"] is not None:
        stats.append(f"{layer['before_bytes']:,} → {layer['after_bytes']:,} bytes (compare the files)")
    if layer["text_changed"] is False:
        stats.append("visible text identical, markup or whitespace only")
    links = f"[before]({layer['before']}) · [after]({layer['after']})"
    if layer["diff"]:
        links += f" · [diff]({layer['diff']})"
    lines = [f"  - **{layer['label']}**: {'; '.join(stats) or 'changed'} · {links}"]
    if layer["figures_removed"] or layer["figures_added"]:
        lines.append("    - Figures: removed " + (", ".join(f"`{figure}`" for figure in layer["figures_removed"]) or "none")
                     + " · added " + (", ".join(f"`{figure}`" for figure in layer["figures_added"]) or "none"))
    lines.extend(f"  {line}" for line in fence(layer["removed"], layer["added"]))
    return lines


def source_lines(source):
    lines = [f"- [{esc(source['title'])}]({source['url']})"]
    if source["categories"]:
        lines[0] += f" — {esc(', '.join(source['categories']))}"
    for layer in source["layers"]:
        lines.extend(layer_lines(layer))
    if source["files"]:
        lines.append("  - Payroll files: " + ", ".join(f"`{esc(path)}`" for path in source["files"]))
    for url in source["documents_added"]:
        lines.append(f"  - Linked document added: <{url}>")
    for url in source["documents_removed"]:
        lines.append(f"  - Linked document removed: <{url}>")
    return lines


def impact_lines(impact):
    if not impact:
        return []
    lines = ["## Paycheck impact", ""]
    for key, label in (("current", "Verified discrepancies affecting paychecks today"),
                       ("upcoming", "Verified future changes"),
                       ("review", "Official comparisons that need review")):
        rows = impact.get(key, [])
        lines.append(f"- **{label}:** {len(rows)}")
        for row in rows[:MAX_LISTED]:
            when = f", effective {row['effective_from']}" if row.get("effective_from") else ""
            value = f", official value {row['official_value']:g}" if row.get("official_value") is not None else ""
            lines.append(f"  - {esc(row['name'])} ({esc(row['category'])}{when}{value}) <{row['url']}>")
    possible = impact.get("possible", [])
    lines.append(f"- **Possible changes in published figures:** {len(possible)}")
    for row in possible[:MAX_LISTED]:
        lines.append(f"  - removed {esc(', '.join(row['removed']) or 'none')} · added "
                     f"{esc(', '.join(row['added']) or 'none')} · <{row['url']}>")
    if impact.get("unreadable_changes"):
        lines.append(f"- **Changed documents whose figures could not be read:** {len(impact['unreadable_changes'])}")
    return [*lines, ""]


def engine_lines(report, previous):
    engine = report.get("engine") or {}
    lines = ["## Payroll tax engine", ""]
    if not engine.get("live"):
        return [*lines, "Live checkout unavailable. This run used standalone public agency sources.", ""]
    commit, earlier = engine.get("commit"), engine.get("previous_commit")
    if commit and earlier and commit != earlier:
        lines.append(f"Commit moved `{earlier[:10]}` → `{commit[:10]}`.")
    elif commit:
        lines.append(f"Commit `{commit[:10]}` (unchanged since the last capture)." if commit == earlier else f"Commit `{commit[:10]}`.")
    counts = engine.get("file_counts") or {}
    lines.append("Files: " + (", ".join(f"{count} {status}" for status, count in counts.items()) or "no changes") + ".")
    for item in engine.get("files", [])[:MAX_LISTED * 5]:
        lines.append(f"- {item['status']} `{esc(item['path'])}`")
    if engine.get("diff"):
        lines.append(f"[Full payroll-engine diff]({engine['diff']})")
    return [*lines, ""]


def failure_lines(report, failures, previous):
    broken = [row for row in report["checks"] if row["status"] in {"failed", "partial"}]
    lines = ["## Failed and incomplete checks", ""]
    if previous is None:
        lines.extend(["No earlier report was available, so these are not marked new or recurring.", ""])
    kinds = Counter(row.get("failure") or "partial" for row in broken)
    if not broken:
        return [*lines, "No failed or incomplete checks.", ""]
    lines.append("By cause: " + ", ".join(f"{kind.replace('_', ' ')} {count}" for kind, count in kinds.most_common()) + ".")
    lines.append("")
    new = set(failures["new"])
    for kind, count in kinds.most_common():
        rows = [row for row in broken if (row.get("failure") or "partial") == kind]
        lines.append(f"### {kind.replace('_', ' ').capitalize()} ({count})")
        lines.append("")
        for row in rows[:MAX_FAILURES_PER_KIND]:
            tag = " **new**" if row["url"] in new else ""
            note = row.get("error") or "; ".join(row.get("warnings", []))
            lines.append(f"- <{row['url']}> — {row['status']}{tag}" + (f": {esc(note)[:240]}" if note else ""))
        if count > MAX_FAILURES_PER_KIND:
            lines.append(f"- … and {count - MAX_FAILURES_PER_KIND} more in report.md")
        lines.append("")
    return lines


def recovery_lines(failures):
    lines = []
    if failures["recovered"]:
        lines.extend([f"### Recovered since the previous run ({len(failures['recovered'])})", ""])
        lines.extend(f"- <{url}>" for url in failures["recovered"][:MAX_LISTED])
        lines.append("")
    if failures["dropped"]:
        lines.extend([f"### Failing last run, no longer in the report ({len(failures['dropped'])})", "",
                      "Removed from the watch list, or recovered with nothing else to report.", ""])
        lines.extend(f"- <{url}>" for url in failures["dropped"][:MAX_LISTED])
        lines.append("")
    return lines


def inventory_lines(report):
    lines = ["## Watch list changes", ""]
    added = [(row["url"], url) for row in report["checks"] for url in row.get("documents_added", [])]
    gone = [(row["url"], url) for row in report["checks"] for url in row.get("documents_removed", [])]
    lines.append(f"- Linked documents added: {len(added)}, removed: {len(gone)}, "
                 f"sources removed from the watch list: {len(report.get('removed', []))}, "
                 f"documents deferred: {len(report.get('deferred', [])) or report['totals'].get('deferred', 0)}.")
    for parent, url in added[:MAX_LISTED]:
        lines.append(f"  - added <{url}> (linked from <{parent}>)")
    for parent, url in gone[:MAX_LISTED]:
        lines.append(f"  - removed <{url}> (was linked from <{parent}>)")
    lines.extend(f"  - removed from watch list: <{url}>" for url in report.get("removed", [])[:MAX_LISTED])
    return [*lines, ""]


def coverage_lines(report, previous):
    areas = (report.get("coverage") or {}).get("areas")
    if not areas:
        return []
    gaps = report["coverage"].get("gaps", 0)
    before = ((previous or {}).get("coverage") or {}).get("gaps")
    lines = ["## US source coverage", "",
             f"{gaps} engine data areas have no official source in the watch list"
             + (f" ({delta(gaps, before)} since the previous run)." if before is not None else "."), ""]
    for name, area in areas.items():
        missing = list(area.get("missing", []))
        if missing:
            lines.append(f"- {esc(name)}: no source for {esc(', '.join(map(str, missing)))}")
    return [*lines, ""]


def build_report(report, previous, output, run_id="local", repository=""):
    sources = [describe_source(output, row) for row in report["checks"] if row.get("changes")]
    order = {"content": 0, "markup": 1, "presentation": 2}
    sources.sort(key=lambda source: (order[source["kind"]], source["url"]))
    failures = compare_failures(report, previous)
    summary = headline(report, sources, failures, previous)
    schedule = report.get("schedule")
    lines = ["# Payroll source watch: what changed this run", "",
             f"**{summary}**", "",
             f"Captured {report['time_utc']}"
             + (f" · run {run_id}" if run_id != "local" else "")
             + (f" · {schedule['minutes_late']} minutes after the 4:00 a.m. Eastern due time ({schedule['event'] or 'unknown'} trigger)"
                if schedule else "") + ".", ""]
    if previous is None:
        lines.extend(["No earlier report was available, so there is nothing to compare this run with. "
                      "Source changes below are still measured against each source's last successful capture.", ""])
    else:
        lines.extend([f"Compared with the previous run, captured {previous['time_utc']}.", ""])
    lines.extend(["## Totals", "", *totals_table(report, previous), "", "## Official source health", "",
                  *health_table(report, previous), ""])
    lines.extend(impact_lines(report.get("paycheck_impact")))
    lines.extend(["## Changed sources", ""])
    if not sources:
        lines.extend(["No differences from previously successful captures.", ""])
    names = {"content": ("Content changed", "The text of the page or the file itself is different."),
             "markup": ("Markup only", "Tags or whitespace changed; the visible text is identical."),
             "presentation": ("Presentation, headers and resources only",
                              "Styles, layout, screenshots, loaded resources or HTTP headers changed; the document did not.")}
    shown = 0
    for kind, (title, explanation) in names.items():
        group = [source for source in sources if source["kind"] == kind]
        if not group:
            continue
        lines.extend([f"### {title} ({len(group)})", "", explanation, ""])
        for source in group:
            if shown < MAX_DETAILED:
                lines.extend(source_lines(source))
            elif shown < MAX_DETAILED + MAX_LISTED:
                lines.append(f"- [{esc(source['title'])}]({source['url']}) — "
                             + ", ".join(layer["label"] for layer in source["layers"]))
            shown += 1
        lines.append("")
    if shown > MAX_DETAILED:
        lines.append(f"{min(shown - MAX_DETAILED, MAX_LISTED)} further sources are listed without detail"
                     + (f" and {shown - MAX_DETAILED - MAX_LISTED} more appear only in report.md." if shown > MAX_DETAILED + MAX_LISTED else "."))
        lines.append("")
    lines.extend(engine_lines(report, previous))
    lines.extend(failure_lines(report, failures, previous))
    lines.extend(recovery_lines(failures))
    lines.extend(coverage_lines(report, previous))
    lines.extend(inventory_lines(report))
    lines.extend(["Before and after files, diffs and screenshots are in the `changes/` folder of this run's "
                  "workflow artifact; links above are relative to it. `report.json` lists every attempted URL.", ""])
    data = {
        "time_utc": report["time_utc"], "previous_time_utc": previous["time_utc"] if previous else None,
        "run_id": run_id, "repository": repository, "headline": summary, "totals": report["totals"],
        "previous_totals": previous["totals"] if previous else None,
        "failures": failures, "sources": sources,
    }
    return "\n".join(lines), data


def job_summary(data):
    kinds = Counter(source["kind"] for source in data["sources"])
    lines = ["### What changed this run", "", data["headline"], ""]
    for source in [s for s in data["sources"] if s["kind"] == "content"][:10]:
        figs = [figure for layer in source["layers"] for figure in layer["figures_added"]][:4]
        lines.append(f"- [{esc(source['title'])}]({source['url']})" + (f" — figures now {', '.join(figs)}" if figs else ""))
    if kinds["content"] > 10:
        lines.append(f"- … and {kinds['content'] - 10} more content changes in the run report")
    if data["failures"]["new"]:
        lines.extend(["", f"{len(data['failures']['new'])} sources started failing; see the run report."])
    return "\n".join(lines) + "\n"


def load(path):
    try:
        return json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None


def build(args):
    report = load(args.output / "report.json")
    if report is None:
        raise SystemExit("report.json is missing: run watch.py first")
    previous = load(args.previous) if args.previous else None
    markdown, data = build_report(report, previous, args.output, args.run_id, args.repository)
    (args.output / "run-report.md").write_text(markdown, encoding="utf-8")
    (args.output / "run-report.json").write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(data["headline"])
    if os.environ.get("GITHUB_STEP_SUMMARY"):
        with open(os.environ["GITHUB_STEP_SUMMARY"], "a", encoding="utf-8") as file:
            file.write("\n" + job_summary(data))


INDEX_HEADER = ["# Payroll source watch: run history", "",
                "One row per run, newest first. Each report is in `runs/<year>/`.", "",
                "| Captured (UTC) | Run | Changed | Failed | Partial | Summary |", "| --- | --- | ---: | ---: | ---: | --- |"]


def archive_name(data):
    stamp = datetime.fromisoformat(data["time_utc"]).astimezone(timezone.utc)
    run = re.sub(r"[^A-Za-z0-9_-]", "", str(data.get("run_id") or "local")) or "local"
    return f"{stamp:%Y}", f"{stamp:%Y-%m-%d}-run{run}.md"


def archive(args):
    data = load(args.output / "run-report.json")
    if data is None or not (args.output / "run-report.md").is_file():
        raise SystemExit("run-report is missing: run `run_report.py build` first")
    year, name = archive_name(data)
    folder = args.history / "runs" / year
    folder.mkdir(parents=True, exist_ok=True)
    (folder / name).write_text((args.output / "run-report.md").read_text(encoding="utf-8"), encoding="utf-8")
    index = args.history / "runs" / "INDEX.md"
    link = f"[{data['time_utc']}]({year}/{name})"
    rows = []
    if index.is_file():
        rows = [line for line in index.read_text(encoding="utf-8").splitlines()
                if line.startswith("| [") and f"({year}/{name})" not in line]
    totals = data["totals"]
    rows.append(f"| {link} | {data['run_id']} | {totals['changed']} | {totals['failed']} | {totals['partial']} | "
                f"{data['headline'].replace('|', '/')} |")
    rows.sort(reverse=True)
    index.write_text("\n".join([*INDEX_HEADER, *rows]) + "\n", encoding="utf-8")
    print(f"Archived runs/{year}/{name}")


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    make = commands.add_parser("build", help="write run-report.md and run-report.json")
    make.add_argument("--output", type=Path, required=True)
    make.add_argument("--previous", type=Path, help="the previous run's report.json (latest.json in the history)")
    make.add_argument("--run-id", default=os.environ.get("GITHUB_RUN_ID", "local"))
    make.add_argument("--repository", default=os.environ.get("GITHUB_REPOSITORY", ""))
    make.set_defaults(func=build)
    keep = commands.add_parser("archive", help="copy the run report into the history branch checkout")
    keep.add_argument("--output", type=Path, required=True)
    keep.add_argument("--history", type=Path, required=True)
    keep.set_defaults(func=archive)
    args = parser.parse_args(argv)
    args.func(args)


if __name__ == "__main__":
    main()
