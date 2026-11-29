import argparse
import asyncio
import json
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import support  # noqa: F401
import watch
from capture import Result
from watch import (
    State, detect_extension, engine_changes, interleave, schedule_note, scope_by_parent, source_health, text_diff,
    write_reports,
)

NOW = "2026-11-28T09:05:00+00:00"
SOURCE = {"url": "https://agency.gov/rates", "files": ["data/states/AL-2026.json"],
          "categories": ["state taxes"], "alternates": ["https://agency.gov/alt"]}


def page(body, **extra):
    return Result(layers={"body": body, "dom": body}, wire={"status": 200, "headers": {}}, via="http", **extra)


class StateTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)

    def state(self):
        return State(self.root / "state", self.root / "out")

    def run_once(self, result, source=SOURCE):
        state = self.state()
        row = state.compare(source, result, NOW)
        state.persist({"engine_commit": None, "files": {}})
        return row

    def test_baseline_unchanged_changed_lifecycle_with_evidence(self):
        self.assertEqual(self.run_once(page(b"<p>3%</p>"))["status"], "baseline")
        self.assertEqual(self.run_once(page(b"<p>3%</p>"))["status"], "unchanged")
        row = self.run_once(page(b"<p>4%</p>"))
        self.assertEqual(row["status"], "changed")
        self.assertEqual({change["part"] for change in row["changes"]}, {"body", "dom"})
        diff = (self.root / "out" / next(c["diff"] for c in row["changes"] if c["part"] == "body")).read_text()
        self.assertIn("-<p>3%</p>", diff)
        self.assertIn("+<p>4%</p>", diff)

    def test_failures_keep_the_last_good_baseline_and_recover(self):
        self.run_once(page(b"<p>3%</p>"))
        failed = self.run_once(Result(error="HTTP 403", failure="blocked"))
        self.assertEqual((failed["status"], failed["failure"]), ("failed", "blocked"))
        recovered = self.run_once(page(b"<p>3%</p>"))
        self.assertEqual(recovered["status"], "unchanged")
        self.assertTrue(recovered["recovered"])

    def test_a_linked_file_that_was_never_readable_is_a_dead_link_not_a_failure(self):
        document = {"url": "https://agency.gov/old.pdf", "discover": False, "parents": ["https://agency.gov/rates"],
                    "files": [], "categories": ["state taxes"], "alternates": []}
        dead = self.run_once(Result(error="HTTP 404", failure="not_found"), source=document)
        self.assertEqual((dead["status"], dead["failure"]), ("gone", "not_found"))
        self.run_once(page(b"<p>pdf</p>"), source=document)
        removed = self.run_once(Result(error="HTTP 404", failure="not_found"), source=document)
        self.assertEqual(removed["status"], "failed")  # a document that existed and vanished is a real change
        engine_source = self.run_once(Result(error="HTTP 404", failure="not_found"), source={**SOURCE, "url": "https://agency.gov/x"})
        self.assertEqual(engine_source["status"], "failed")  # an engine citation that 404s is still a failure

    def test_warnings_make_a_check_partial_but_notices_do_not(self):
        self.run_once(page(b"<p>3%</p>"))
        noisy = self.run_once(page(b"<p>3%</p>", notices=["resource HTTP 404: https://cdn/x.png"]))
        self.assertEqual(noisy["status"], "unchanged")
        self.assertEqual(noisy["notice_count"], 1)
        partial = self.run_once(page(b"<p>3%</p>", warnings=["rendered capture incomplete: boom"]))
        self.assertEqual(partial["status"], "partial")

    def test_removed_layers_are_reported_as_warnings(self):
        self.run_once(page(b"<p>3%</p>"))
        row = self.run_once(Result(layers={"body": b"<p>3%</p>"}, wire={"status": 200}, via="http"))
        self.assertEqual(row["status"], "partial")
        self.assertTrue(any("missing previous layers" in warning for warning in row["warnings"]))

    def test_persist_drops_snapshots_nothing_refers_to(self):
        state = self.state()
        state.compare(SOURCE, page(b"<p>old</p>"), NOW)
        state.persist({"engine_commit": None, "files": {}})
        state = self.state()
        state.compare(SOURCE, page(b"<p>new</p>"), NOW)
        state.persist({"engine_commit": None, "files": {}})
        stored = {path.stem for path in (self.root / "state" / "objects").glob("*/*.gz")}
        contents = {state.recall(digest) for digest in stored}
        self.assertIn(b"<p>new</p>", contents)
        self.assertNotIn(b"<p>old</p>", contents)

    def test_new_and_removed_document_links_are_tracked(self):
        self.run_once(page(b"x", documents={"https://agency.gov/a.pdf"}))
        row = self.run_once(page(b"x", documents={"https://agency.gov/b.pdf"}))
        self.assertEqual(row["documents_added"], ["https://agency.gov/b.pdf"])
        self.assertEqual(row["documents_removed"], ["https://agency.gov/a.pdf"])


class HelperTests(unittest.TestCase):
    def test_text_diff_splits_long_lines_and_skips_binary(self):
        before, after = ("x" * 1000 + "A").encode(), ("x" * 1000 + "B").encode()
        diff = text_diff(before, after)
        self.assertIn("-A", diff.replace("x", ""))
        self.assertEqual(text_diff(b"\0abc", b"\0abd"), "")
        self.assertEqual(text_diff(b"same", b"same"), "")

    def test_extensions_follow_the_content(self):
        self.assertEqual(detect_extension(b"%PDF-1.7", "https://a.gov/x"), ".pdf")
        self.assertEqual(detect_extension(b"PK\x03\x04", "https://a.gov/x.xlsx"), ".xlsx")
        self.assertEqual(detect_extension(b"PK\x03\x04", "https://a.gov/x"), ".zip")
        self.assertEqual(detect_extension(b"a,b", "https://a.gov/x.csv"), ".csv")
        self.assertEqual(detect_extension(b"?", "https://a.gov/download"), ".bin")

    def test_linked_documents_are_checked_least_recently_first_with_a_limit(self):
        urls = {"https://a.gov/p": {"documents": ["https://a.gov/1.pdf", "https://a.gov/2.pdf", "https://a.gov/3.pdf"]}}
        before = {"https://a.gov/1.pdf": {"checked_at": "2026-11-27"}, "https://a.gov/2.pdf": {"checked_at": "2026-11-01"}}
        sources = [{"url": "https://a.gov/p", "files": ["f"], "categories": ["minimum wage"]}]
        checked, deferred = scope_by_parent(urls, before, sources, 2)
        self.assertEqual([item["url"] for item in checked], ["https://a.gov/3.pdf", "https://a.gov/2.pdf"])
        self.assertEqual([item["url"] for item in deferred], ["https://a.gov/1.pdf"])
        self.assertEqual(checked[0]["categories"], ["minimum wage"])

    def test_schedule_note_reports_how_late_the_run_started(self):
        note = schedule_note(NOW, {"WATCH_SCHEDULED_FOR": "2026-11-28T09:00:00+00:00", "WATCH_EVENT": "schedule"})
        self.assertEqual(note["minutes_late"], 5)
        self.assertIsNone(schedule_note(NOW, {}))

    def test_engine_changes_hide_files_for_public_inventory(self):
        with tempfile.TemporaryDirectory() as temp:
            state = State(Path(temp) / "s", Path(temp) / "o")
            state.previous = {"engine_files": {"a": "1", "b": "1"}, "engine_commit": "0" * 40}
            inventory = {"files": {"a": "2", "c": "1"}, "engine_commit": "1" * 40, "public": True}
            result = engine_changes(state, inventory, None, Path(temp), True)
            self.assertEqual(result["files"], [])
            self.assertEqual(result["file_counts"], {"modified": 1, "added": 1, "removed": 1})


def row(url, status, failure=None, categories=("state taxes",), **extra):
    base = {"url": url, "status": status, "failure": failure, "categories": list(categories), "files": [],
            "changes": [], "error": f"HTTP {failure}" if failure else None, "warnings": [], "alternates": [],
            "documents_added": [], "documents_removed": [], "recovered": False}
    base.update(extra)
    return base


class FakeCapture:
    """Stands in for the capture stack: scripted outcomes per URL, in order."""

    script = {}
    calls = []
    cooled = []

    def __init__(self, *args, **kwargs):
        pass

    async def __aenter__(self):
        return self

    async def __aexit__(self, *_):
        return None

    def cool_down(self):
        FakeCapture.cooled.append(True)

    async def fetch(self, source):
        FakeCapture.calls.append(source["url"])
        outcomes = FakeCapture.script[source["url"]]
        outcome = outcomes.pop(0) if len(outcomes) > 1 else outcomes[0]
        if outcome == "ok":
            return page(b"<p>ok</p>")
        if outcome == "hang":
            await asyncio.sleep(60)
        return Result(error=f"HTTP {outcome}", failure=outcome)


class RunTests(unittest.TestCase):
    def run_watch(self, script, **options):
        FakeCapture.script, FakeCapture.calls, FakeCapture.cooled = script, [], []
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            inventory = root / "inventory.json"
            inventory.write_text(json.dumps({
                "engine_commit": None, "files": {}, "coverage": {"areas": {}, "gaps": 0},
                "sources": [{"url": url, "files": [], "categories": ["state taxes"], "alternates": []} for url in script],
            }))
            args = argparse.Namespace(
                inventory=inventory, state=root / "state", output=root / "out", engine=None, repository="o/r",
                http_workers=4, browser_workers=0, document_limit=0, host_delay=0, host_concurrency=2,
                max_minutes=5, retry_pause=0, no_retry=options.get("no_retry", False), no_save=True,
            )
            with mock.patch.object(watch, "Capture", FakeCapture):
                support.run(watch.run(args))
            return json.loads((root / "out" / "report.json").read_text())

    def test_blocked_sources_get_a_second_try_after_a_cool_down(self):
        report = self.run_watch({
            "https://a.gov/blocked-once": ["blocked", "ok"], "https://a.gov/dead": ["not_found"],
            "https://a.gov/always-blocked": ["blocked"], "https://a.gov/fine": ["ok"],
        })
        status = {row["url"]: row["status"] for row in report["checks"]}
        self.assertEqual(status["https://a.gov/blocked-once"], "baseline")
        self.assertEqual(status["https://a.gov/always-blocked"], "failed")
        self.assertEqual(status["https://a.gov/dead"], "failed")
        self.assertEqual(report["totals"]["attempted"], 4)
        self.assertEqual(FakeCapture.calls.count("https://a.gov/dead"), 1)
        self.assertEqual(FakeCapture.calls.count("https://a.gov/always-blocked"), 2)
        self.assertEqual(FakeCapture.cooled, [True])

    def test_retry_can_be_disabled(self):
        self.run_watch({"https://a.gov/b": ["blocked", "ok"]}, no_retry=True)
        self.assertEqual(FakeCapture.calls, ["https://a.gov/b"])

    def test_a_source_that_never_returns_is_cut_off_without_stalling_the_run(self):
        with mock.patch.object(watch, "SOURCE_DEADLINE", 0.05):
            report = self.run_watch({"https://a.gov/hang": ["hang"], "https://a.gov/ok": ["ok"]})
        status = {row["url"]: (row["status"], row["failure"]) for row in report["checks"]}
        self.assertEqual(status["https://a.gov/hang"], ("failed", "timeout"))
        self.assertEqual(status["https://a.gov/ok"][0], "baseline")


class SchedulingTests(unittest.TestCase):
    def test_sources_are_interleaved_by_host_so_one_host_cannot_fill_the_queue(self):
        urls = [f"https://a.gov/{n}" for n in range(3)] + ["https://b.gov/1", "https://c.gov/1", "https://b.gov/2"]
        ordered = [source["url"] for source in interleave([{"url": url} for url in urls])]
        self.assertEqual(ordered, ["https://a.gov/0", "https://b.gov/1", "https://c.gov/1",
                                   "https://a.gov/1", "https://b.gov/2", "https://a.gov/2"])
        self.assertEqual(sorted(ordered), sorted(urls))


class ReportTests(unittest.TestCase):
    def test_health_groups_sources_by_what_they_feed_and_why_they_failed(self):
        results = [
            row("https://a.gov/1", "unchanged"),
            row("https://a.gov/2", "failed", "blocked"),
            row("https://a.gov/3", "failed", "not_found", ("minimum wage",)),
            row("https://a.gov/4", "partial", None, ("garnishments", "federal taxes")),
            row("https://a.gov/5", "baseline", None, ("payroll filing",)),
        ]
        health = source_health(results)
        self.assertEqual(health["tax rates"], {"sources": 3, "readable": 1, "partial": 1, "failed": 1, "failures": {"blocked": 1}})
        self.assertEqual(health["minimum wage"]["failures"], {"not_found": 1})
        self.assertEqual(health["garnishments"]["partial"], 1)

    def test_reports_group_failures_and_show_health_coverage_and_schedule(self):
        results = [
            row("https://a.gov/1", "failed", "blocked"),
            row("https://a.gov/2", "failed", "not_found", ("minimum wage",)),
            row("https://a.gov/3", "changed", None, ("garnishments",), changes=[
                {"part": "body", "before": "x.before", "after": "x.after", "diff": None}], title="CCPA limits"),
            row("https://a.gov/4", "unchanged"),
        ]
        engine = {"commit": "a" * 40, "previous_commit": None, "live": True, "files": [], "file_counts": {}, "diff": None, "diff_error": None}
        coverage = {"gaps": 1, "areas": {"state pension withholding": {"sources": 40, "missing": ["DE"], "files_without_sources": []}}}
        schedule = {"event": "schedule", "scheduled_for_utc": "2026-11-28T09:00:00+00:00", "started_utc": NOW, "minutes_late": 5}
        with tempfile.TemporaryDirectory() as temp:
            output = Path(temp)
            write_reports(output, results, [], [], engine, NOW, "owner/engine", restricted=False,
                          coverage=coverage, schedule=schedule)
            markdown = (output / "report.md").read_text()
            report = json.loads((output / "report.json").read_text())
        self.assertIn("## Official source health", markdown)
        self.assertIn("| minimum wage | 1 | 0 | 0 | 1 | dead or moved link 1 |", markdown)
        self.assertIn("### Blocked by bot protection or access rules (1)", markdown)
        self.assertIn("### Dead or moved link (1)", markdown)
        self.assertIn("| state pension withholding | 40 | DE |", markdown)
        self.assertIn("5 minutes after the due time", markdown)
        self.assertIn("CCPA limits", markdown)
        self.assertEqual(report["totals"]["failure_kinds"], {"blocked": 1, "not_found": 1})
        self.assertEqual(report["health"]["garnishments"]["readable"], 1)
        self.assertEqual(report["schedule"]["minutes_late"], 5)

    def test_stale_engine_urls_stay_visible_next_to_the_official_page_that_replaces_them(self):
        old = {"url": "https://law.justia.com/codes/texas/x/", "kind": "official_mirror",
               "reason": "Cloudflare challenge", "verified": "2026-11-29"}
        results = [row("https://statutes.capitol.texas.gov/x", "baseline", None, ("garnishments",), supersedes=[old]),
                   row("https://a.gov/1", "unchanged")]
        engine = {"commit": None, "previous_commit": None, "live": True, "files": [], "file_counts": {}, "diff": None, "diff_error": None}
        with tempfile.TemporaryDirectory() as temp:
            write_reports(Path(temp), results, [], [], engine, NOW, "o/r", restricted=False)
            markdown = (Path(temp) / "report.md").read_text()
            report = json.loads((Path(temp) / "report.json").read_text())
        self.assertIn("## Official fallbacks for stale engine citations", markdown)
        self.assertIn("engine cites <https://law.justia.com/codes/texas/x/> → watching "
                      "<https://statutes.capitol.texas.gov/x> (baseline; verified 2026-11-29)", markdown)
        self.assertEqual(report["totals"]["fallbacks"], 1)
        self.assertEqual(report["fallbacks"][0]["supersedes"][0]["url"], old["url"])

    def test_dead_document_links_are_reported_but_not_counted_as_failed(self):
        results = [row("https://a.gov/doc.pdf", "gone", "not_found", parents=["https://a.gov/page"]),
                   row("https://a.gov/1", "failed", "blocked")]
        engine = {"commit": None, "previous_commit": None, "live": True, "files": [], "file_counts": {}, "diff": None, "diff_error": None}
        with tempfile.TemporaryDirectory() as temp:
            write_reports(Path(temp), results, [], [], engine, NOW, "o/r", restricted=False)
            markdown = (Path(temp) / "report.md").read_text()
            report = json.loads((Path(temp) / "report.json").read_text())
        self.assertEqual(report["totals"]["failed"], 1)
        self.assertEqual(report["totals"]["dead_document_links"], 1)
        self.assertIn("Dead document link <https://a.gov/doc.pdf> (linked from <https://a.gov/page>)", markdown)
        self.assertNotIn("### Dead or moved link", markdown)

    def test_reports_without_fallbacks_have_no_fallback_section(self):
        engine = {"commit": None, "previous_commit": None, "live": True, "files": [], "file_counts": {}, "diff": None, "diff_error": None}
        with tempfile.TemporaryDirectory() as temp:
            write_reports(Path(temp), [row("https://a.gov/1", "unchanged")], [], [], engine, NOW, "o/r", restricted=False)
            self.assertNotIn("Official fallbacks", (Path(temp) / "report.md").read_text())

    def test_restricted_reports_omit_unchanged_checks(self):
        results = [row("https://a.gov/1", "unchanged"), row("https://a.gov/2", "failed", "timeout")]
        engine = {"commit": None, "previous_commit": None, "live": True, "files": [], "file_counts": {}, "diff": None, "diff_error": None}
        with tempfile.TemporaryDirectory() as temp:
            write_reports(Path(temp), results, [], [], engine, NOW, "o/r", restricted=True)
            report = json.loads((Path(temp) / "report.json").read_text())
        self.assertEqual([check["url"] for check in report["checks"]], ["https://a.gov/2"])
        self.assertEqual(report["totals"]["unchanged"], 1)


if __name__ == "__main__":
    unittest.main()
