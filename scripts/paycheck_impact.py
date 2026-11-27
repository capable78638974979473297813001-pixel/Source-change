"""Report paycheck discrepancies using the checked-out engine's read-only verifiers."""

import argparse
import asyncio
import importlib
import io
import json
import logging
import os
import re
import sys
from collections import Counter
from datetime import date, datetime
from decimal import Decimal
from html.parser import HTMLParser
from pathlib import Path
from zoneinfo import ZoneInfo

from pypdf import PdfReader
from pypdf.errors import PyPdfError

from capture import Capture
from inventory import CATEGORIES, clean_url

EASTERN = ZoneInfo("America/New_York")
PAYCHECK = set(CATEGORIES) - {"filing", "sources"}
PAYCHECK_CATEGORIES = {CATEGORIES[key] for key in PAYCHECK}
VALUE_KINDS = {"rate_differs", "scheduled_change_missing", "stated_value_differs"}
COVERAGE_KINDS = {
    "unreadable", "no_engine_file", "reconcile_error", "unknown_reconciler",
    "verification_incomplete",
}
CHANGED_VALUES = re.compile(
    r"\$\s*([\d,]+(?:\.\d+)?)|(?<![\w.])([\d,]+(?:\.\d+)?)\s*%"
    r"|(?<![\w.])(\d+(?:\.\d+)?)\s+(?:times|[×x])\s+(?:the\s+)?(?:federal\s+)?minimum wage",
    re.IGNORECASE,
)
SOCIAL_SECURITY = "https://www.ssa.gov/oact/cola/cbb.html"
MINIMUM_WAGE = "https://www.dol.gov/agencies/whd/minimum-wage"
GARNISHMENT = "https://www.dol.gov/agencies/whd/fact-sheets/30-cppa"
FEDERAL_SOURCES = {SOCIAL_SECURITY, MINIMUM_WAGE, GARNISHMENT}
WAGE_BASE_ROW = re.compile(
    r"<tr\b[^>]*>\s*<td\b[^>]*>\s*(20\d{2})\s*</td>\s*"
    r"<td\b[^>]*>\s*\$?([\d,]+)\s*</td>", re.IGNORECASE,
)
MINIMUM_WAGE_STATEMENT = re.compile(
    r"the federal minimum wage(?: for covered nonexempt employees)?\s+is\s*"
    r"\$\s*([\d,]+(?:\.\d+)?)\s+(?:per|an)\s+hour"
    r"(?:\s+effective\s+([A-Za-z]+\s+\d{1,2},\s+20\d{2}))?", re.IGNORECASE,
)
GARNISHMENT_STATEMENT = re.compile(
    r"for ordinary garnishments.{0,260}?weekly amount.{0,100}?lesser of two figures:"
    r"\s*(\d+(?:\.\d+)?)\s*%\s+of the employee.s disposable earnings,"
    r".{0,180}?greater than\s+(\d+(?:\.\d+)?)\s+times the federal minimum wage",
    re.IGNORECASE,
)
MARKUP = re.compile(r"<(?:!doctype|html|head|body|main|p\b|div\b|table\b|span\b|h[1-6]\b)", re.I)
MAX_EVIDENCE_BYTES = 8 * 1024 * 1024
MAX_EVIDENCE_PAGES = 150


class VisibleText(HTMLParser):
    HIDDEN = {"script", "style", "template", "svg", "head"}
    BLOCK = {"br", "p", "div", "section", "li", "tr", "td", "th", "hr", "h1", "h2", "h3", "h4", "h5", "h6"}

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.hidden = []
        self.parts = []

    def handle_starttag(self, tag, attrs):
        if tag in self.HIDDEN:
            self.hidden.append(tag)
        elif not self.hidden and tag in self.BLOCK:
            self.parts.append(" ")

    def handle_endtag(self, tag):
        if self.hidden and tag == self.hidden[-1]:
            self.hidden.pop()
        elif not self.hidden and tag in self.BLOCK:
            self.parts.append(" ")

    def handle_data(self, data):
        if not self.hidden:
            self.parts.append(data)


def visible(text):
    if MARKUP.search(text[:12000]):
        parser = VisibleText()
        parser.feed(text)
        text = "".join(parser.parts)
    return " ".join(text.split())


def text_of(path):
    try:
        if path.stat().st_size > MAX_EVIDENCE_BYTES:
            return None
        body = path.read_bytes()
        if body.startswith(b"%PDF-"):
            reader = PdfReader(io.BytesIO(body))
            if len(reader.pages) > MAX_EVIDENCE_PAGES:
                return None
            text = " ".join(page.extract_text() or "" for page in reader.pages)
            return visible(text) if text.strip() else None
        if b"\0" in body:
            return None
        return visible(body.decode("utf-8"))
    except (OSError, ValueError, KeyError, RuntimeError, PyPdfError):
        return None


def figures(text):
    values = set()
    for match in CHANGED_VALUES.finditer(text):
        value = Decimal(match[match.lastindex].replace(",", ""))
        rendered = format(value.normalize(), "f")
        values.add({1: "$" + rendered, 2: rendered + "%", 3: rendered + " × minimum wage"}[match.lastindex])
    return values


def possible_changes(report, output):
    possible = []
    unreadable = []
    for row in report["checks"]:
        if not PAYCHECK_CATEGORIES.intersection(row.get("categories", [])):
            continue
        differences = {c["part"]: c for c in row.get("changes", [])}
        layers = [differences["dom"]] if "dom" in differences else [differences["body"]] if "body" in differences else []
        if "download" in differences:
            layers.append(differences["download"])
        for layer in layers:
            before = text_of(output / layer["before"])
            after = text_of(output / layer["after"])
            if before is None or after is None:
                unreadable.append({"url": row["url"], "part": layer["part"]})
                continue
            former, current = figures(before), figures(after)
            if former != current:
                possible.append({
                    "url": row["url"], "part": layer["part"],
                    "removed": sorted(former - current), "added": sorted(current - former),
                })
    return possible, unreadable


def unique_matches(pattern, text):
    matches = set(pattern.findall(text))
    return next(iter(matches)) if len(matches) == 1 else None


def federal_comparisons(fetch, today, engine):
    checks = []
    year = int(today[:4])

    def text(url):
        result = fetch(url)
        return result.body.decode("utf-8", errors="replace") if result.ok else ""

    def compare(url, name, field, official, effective, current=False, year_of_rule=year, multiplier=1):
        group, *keys = field
        category = CATEGORIES[group]
        path = f"data/{group}/{'federal-' if group != 'federal' else ''}{year_of_rule}.json"
        base = {"source_id": url, "jurisdiction": "US", "name": name, "public_label": name,
                "severity": "action", "code": ".".join(keys)}
        if official is None:
            checks.append({**base, "kind": "verification_incomplete"})
            return
        try:
            stored = json.loads((engine / path).read_text(encoding="utf-8"))
            for key in keys:
                stored = stored[key]
            old = Decimal(str(stored))
        except (OSError, KeyError, ValueError, ArithmeticError, TypeError):
            checks.append({**base, "kind": "no_engine_file"})
            return
        new = Decimal(official.replace(",", "")) / multiplier
        if old != new:
            checks.append({
                **base, "kind": "stated_value_differs", "category": category,
                "change": {"file": path, "source_url": url, "old": float(old), "new": float(new),
                           "key": ".".join(keys), "effective_from": effective, "explicitly_current": current},
            })

    base_rows = WAGE_BASE_ROW.findall(text(SOCIAL_SECURITY))
    for year_of_rule in (year, year + 1):
        amounts = {amount for year_text, amount in base_rows if int(year_text) == year_of_rule}
        if amounts or year_of_rule == year:
            compare(
                SOCIAL_SECURITY, "Social Security taxable wage base", ("federal", "socialSecurity", "wageBase"),
                next(iter(amounts)) if len(amounts) == 1 else None, f"{year_of_rule}-01-01", year_of_rule=year_of_rule,
            )
    minimum, date_text = unique_matches(MINIMUM_WAGE_STATEMENT, visible(text(MINIMUM_WAGE))) or (None, "")
    effective = None
    if date_text:
        try:
            effective = datetime.strptime(date_text, "%B %d, %Y").date().isoformat()
        except ValueError:
            minimum = None
    wage_year = max(year, int(effective[:4])) if effective else year
    compare(MINIMUM_WAGE, "Federal minimum hourly wage", ("minimum-wage", "standard", "hourly"),
            minimum, effective, current=True, year_of_rule=wage_year)
    cap = unique_matches(GARNISHMENT_STATEMENT, visible(text(GARNISHMENT)))
    compare(
        GARNISHMENT, "Ordinary garnishment share of disposable earnings",
        ("garnishment", "ordinaryGarnishment", "maxDisposableEarningsFraction"),
        cap[0] if cap else None, None, current=True, multiplier=100,
    )
    compare(
        GARNISHMENT, "Ordinary garnishment minimum-wage multiplier",
        ("garnishment", "ordinaryGarnishment", "minimumWageWeeklyMultiplier"),
        cap[1] if cap else None, None, current=True,
    )
    if minimum is not None:
        compare(
            MINIMUM_WAGE, "Federal hourly minimum used in garnishment calculations",
            ("garnishment", "federalMinimumHourlyWage"), minimum, effective, current=True, year_of_rule=wage_year,
        )
    return checks


async def read_official(urls, fetched_type):
    async with Capture(browser_workers=0, http_workers=16) as capture:
        async def read(url):
            if not url.startswith("https://") or not clean_url(url):
                return url, fetched_type(ok=False, error="official HTTPS source required")
            layers, wire, _, error, _ = await capture.fetch({"url": url, "discover": False})
            if error or not wire.get("url", "").startswith("https://"):
                return url, fetched_type(ok=False, error=error or "source redirected away from HTTPS")
            return url, fetched_type(
                ok=True, body=layers["body"], status=wire["status"], final_url=wire["url"],
                content_type=wire["headers"].get("content-type", [""])[0],
            )

        return dict(await asyncio.gather(*(read(url) for url in sorted(urls))))


def verify_engine(engine, today):
    # Run the engine's checked-out comparison functions. The CLI entry points
    # for its watcher and updater would create files in the engine checkout.
    sys.path.insert(0, str(engine / "watcher"))
    watch = importlib.import_module("watch")
    auto = importlib.import_module("autoupdate")
    extractors = importlib.import_module("extractors")
    registry = extractors.load(engine / "watcher" / "extractors.json")
    sources = json.loads((engine / "watcher" / "sources.json").read_text())["sources"]
    by_id = {source["id"]: source for source in sources}
    targets = {rule["source_id"] for rule in registry}
    targets.update(other["source_id"] for rule in registry for other in rule.get("also", []))
    relevant = [s for s in sources if s.get("reconcile") or s["id"] in targets]
    urls = {entry["url"] for entry in relevant} | FEDERAL_SOURCES
    urls.update(entry["directory"] for entry in relevant if entry.get("directory"))
    coverage = Counter()
    raw_findings = []

    def read_pass(sources, _fetcher, today, repo):
        responses = asyncio.run(read_official(urls, watch.Fetched))
        coverage["attempted_reads"] += len(responses)
        coverage["failed_reads"] += sum(not value.ok for value in responses.values())

        def fetch(url):
            return responses.get(url) or watch.Fetched(ok=False, error="source absent from verification inventory")

        texts = {}

        def text_of(source, result):
            extracted = watch.extract(source, result).text
            texts[source["id"]] = extracted
            return extracted

        findings = auto.run_all(sources, fetch, today, repo, text_of)
        for rule in registry:
            patterns = [rule, *rule.get("also", [])]
            values = [
                extractors.stated_value(
                    texts.get(pattern["source_id"], ""), pattern["pattern"], int(today[:4]), pattern.get("transform", "")
                )
                for pattern in patterns
            ]
            amounts = [value[0] for value in values if value is not None]
            if len(amounts) != len(values) or max(amounts) - min(amounts) > 5e-7:
                findings.append({
                    "source_id": rule["source_id"], "kind": "verification_incomplete", "severity": "action",
                    "code": rule["id"], "detail": "could not confirm this year's statement",
                })
        findings.extend(federal_comparisons(fetch, today, repo))
        raw_findings.append(findings)
        return findings

    config = auto.load_config(engine / "watcher" / "autoupdate.json")
    confirmed_without_values = []
    confirmed, _ = auto.gather(
        relevant, None, today, engine, max(2, config["min_confirm_gap_seconds"] + 2),
        run=read_pass, others=confirmed_without_values,
    )
    # Coverage is independent of whether a failed read repeats.
    gap_sources = {
        (f.get("source_id"), f["kind"], f.get("code"))
        for findings in raw_findings for f in findings if f["kind"] in COVERAGE_KINDS
    }
    coverage["comparison_gaps"] = len(gap_sources) + len(targets - set(by_id))
    coverage["unconfirmed_value_findings"] = len({
        json.dumps(f, sort_keys=True) for findings in raw_findings for f in findings
        if f.get("change") and f["severity"] == "action"
    } - {json.dumps({k: v for k, v in f.items() if k != "reads"}, sort_keys=True) for f in confirmed})
    return confirmed + confirmed_without_values, by_id, dict(coverage)


def classify(findings, sources, today, public):
    report = {"current": [], "upcoming": [], "review": []}
    for finding in findings:
        if finding["severity"] != "action" or finding["kind"] in COVERAGE_KINDS:
            continue
        datum = finding.get("change", {})
        source = sources.get(finding.get("source_id"), {})
        url = clean_url(datum.get("source_url") or source.get("url", "") or finding.get("source_id", ""))
        if not url or not url.startswith("https://") or "{" in url:
            continue
        parts = Path(datum.get("file", "")).parts
        if datum and (len(parts) < 3 or parts[0] != "data" or parts[1] not in PAYCHECK):
            continue
        category = CATEGORIES[parts[1]] if datum else "payroll"
        effective = None
        try:
            effective = date.fromisoformat(datum["effective_from"])
        except (KeyError, ValueError, TypeError):
            pass
        observed_current = datum.get("explicitly_current", False)
        verified = (
            finding["kind"] in VALUE_KINDS and len(finding.get("reads", [])) >= 2
            and (effective is not None or observed_current)
        )
        section = "review"
        if verified:
            section = "upcoming" if effective and effective > today else "current"
        label = finding.get("public_label") or source.get("jurisdiction") or finding.get("jurisdiction") or category
        # A reconciler's jurisdiction names are public record labels from the
        # official tables. Suppress the engine paths, keys and internal details.
        if public and source.get("reconcile") and finding.get("name"):
            label = finding["name"]
        item = {
            "url": url, "category": category, "jurisdiction": finding.get("jurisdiction", ""),
            "effective_from": effective.isoformat() if effective else None,
            "official_value": datum.get("new"),
            "name": label if public else finding.get("name", ""),
        }
        if not public:
            item.update({"engine_file": datum.get("file"), "engine_value": datum.get("old"), "detail": finding.get("detail")})
        report[section].append(item)
    return {key: sorted(items, key=lambda x: (x["url"], x["effective_from"] or "", x["name"])) for key, items in report.items()}


def format_report(result):
    lines = ["## Paycheck impact", "", f"Check date {result['as_of']} Eastern.", ""]
    if result["engine_checked"]:
        counts = result["coverage"]
        lines.append(
            f"Official verification made {counts.get('attempted_reads', 0)} reads. "
            f"{counts.get('failed_reads', 0)} reads failed, "
            f"{counts.get('comparison_gaps', 0)} comparisons could not be completed, and "
            f"{counts.get('unconfirmed_value_findings', 0)} numeric findings could not be confirmed twice."
        )
    else:
        lines.append("Official comparisons are unavailable because the workflow could not read the payroll engine.")
    lines.append("")
    for key, label in (
        ("current", "Verified discrepancies affecting paychecks today"),
        ("upcoming", "Verified future changes"),
        ("review", "Official comparisons that need review"),
    ):
        lines.extend([f"### {label} ({len(result[key])})", ""])
        for row in result[key]:
            date_text = f" · effective {row['effective_from']}" if row["effective_from"] else ""
            value = f" · official value {row['official_value']:g}" if row["official_value"] is not None else ""
            field = f" · engine value {row['engine_value']:g}" if row.get("engine_value") is not None else ""
            lines.append(f"- {row['name']} ({row['category']}){date_text}{value}{field} · <{row['url']}>")
        lines.append("")
    lines.extend([f"### Possible changes in published figures ({len(result['possible'])})", ""])
    for row in result["possible"]:
        removed = ", ".join(row["removed"]) or "none"
        added = ", ".join(row["added"]) or "none"
        lines.append(f"- Removed {removed} · added {added} · <{row['url']}>")
    if result["unreadable_changes"]:
        lines.extend(["", "### Changed documents whose figures could not be read", ""])
        for row in result["unreadable_changes"]:
            lines.append(f"- <{row['url']}>")
    lines.extend(["", "All source changes, including page design, appear in the full report below. This check produces reports only.", ""])
    return "\n".join(lines)


def main():
    logging.getLogger("pypdf").setLevel(logging.ERROR)
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--engine", type=Path)
    parser.add_argument("--public", action="store_true")
    args = parser.parse_args()
    report_path = args.output / "report.json"
    report = json.loads(report_path.read_text())
    today = datetime.fromisoformat(report["time_utc"]).astimezone(EASTERN).date()
    possible, unreadable = possible_changes(report, args.output)
    findings, sources, coverage = verify_engine(args.engine.resolve(), today.isoformat()) if args.engine else ([], {}, {})
    result = {
        "as_of": today.isoformat(), "engine_checked": bool(args.engine), "coverage": coverage,
        **classify(findings, sources, today, args.public), "possible": possible, "unreadable_changes": unreadable,
    }
    report["paycheck_impact"] = result
    report_path.write_text(json.dumps(report, indent=2, ensure_ascii=False, sort_keys=True) + "\n", encoding="utf-8")
    markdown_path = args.output / "report.md"
    original = markdown_path.read_text(encoding="utf-8")
    section = format_report(result)
    heading = "\n## Changed sources\n"
    markdown_path.write_text(original.replace(heading, "\n" + section + "\n" + heading, 1), encoding="utf-8")
    summary = (
        f"{len(result['current'])} verified current · {len(result['upcoming'])} verified upcoming · "
        f"{len(result['review'])} need review · {len(possible)} possible figure changes"
    )
    print(f"Paycheck impact: {summary}.")
    if os.environ.get("GITHUB_STEP_SUMMARY"):
        with open(os.environ["GITHUB_STEP_SUMMARY"], "a", encoding="utf-8") as file:
            file.write(f"\n### Paycheck impact\n\n{summary}.\n")
            if not args.engine:
                file.write("\nLive payroll checkout unavailable. Only changed-source figures could be reviewed.\n")


if __name__ == "__main__":
    main()
