import json
import tempfile
import unittest
from pathlib import Path

import support  # noqa: F401
import run_report
from capture import Result
from watch import State, write_reports

NOW = "2026-11-28T09:05:00+00:00"
LATER = "2026-11-29T09:07:00+00:00"
ENGINE = {"commit": "a" * 40, "previous_commit": "b" * 40, "live": True, "files": [], "file_counts": {}, "diff": None,
          "diff_error": None}


def source(url, categories=("garnishments",)):
    return {"url": url, "title": url, "files": [], "categories": list(categories), "alternates": []}


def page(body, **extra):
    return Result(layers={"body": body, "dom": body}, wire={"status": 200, "headers": {}}, via="http", **extra)


class RunReportTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)

    def capture(self, results, name, now):
        """Run one watch pass over {url: Result} with persistent state; returns the output folder."""
        output = self.root / name
        output.mkdir()
        state = State(self.root / "state", output)
        rows = [state.compare(source(url), result, now) for url, result in sorted(results.items())]
        write_reports(output, rows, [], [], ENGINE, now, "owner/engine", restricted=False)
        state.persist({"engine_commit": None, "files": {}})
        return output

    def first_two_runs(self):
        first = self.capture({
            "https://a.gov/wage": page(b"<p>The base is $168,600 at 6.2%</p>"),
            "https://a.gov/skin": page(b"<div class='a'>Same words</div>"),
            "https://a.gov/gone": page(b"<p>ok</p>"),
            "https://a.gov/stable": page(b"<p>nothing</p>"),
        }, "one", NOW)
        second = self.capture({
            "https://a.gov/wage": page(b"<p>The base is $176,100 at 6.2%</p>"),
            "https://a.gov/skin": page(b"<div class='b'>Same words</div>"),
            "https://a.gov/gone": Result(error="HTTP 403", failure="blocked"),
            "https://a.gov/stable": page(b"<p>nothing</p>"),
        }, "two", LATER)
        return first, second

    def test_a_changed_figure_is_reported_with_its_old_and_new_value(self):
        first, second = self.first_two_runs()
        report = json.loads((second / "report.json").read_text())
        previous = json.loads((first / "report.json").read_text())
        markdown, data = run_report.build_report(report, previous, second, run_id="42")
        self.assertIn("### Content changed (1)", markdown)
        self.assertIn("removed `$168,600`", markdown)
        self.assertIn("added `$176,100`", markdown)
        self.assertIn("    - The base is $168,600 at 6.2%\n    + The base is $176,100 at 6.2%\n", markdown)
        kinds = {source["url"]: source["kind"] for source in data["sources"]}
        self.assertEqual(kinds, {"https://a.gov/wage": "content", "https://a.gov/skin": "markup"})
        self.assertIn("1 content, 1 markup only", data["headline"])

    def test_markup_only_changes_are_separated_from_content_changes(self):
        first, second = self.first_two_runs()
        markdown, _ = run_report.build_report(json.loads((second / "report.json").read_text()),
                                              json.loads((first / "report.json").read_text()), second)
        self.assertIn("### Markup only (1)", markdown)
        self.assertIn("visible text identical", markdown)

    def test_compares_totals_and_flags_new_failures(self):
        first, second = self.first_two_runs()
        report = json.loads((second / "report.json").read_text())
        previous = json.loads((first / "report.json").read_text())
        markdown, data = run_report.build_report(report, previous, second)
        self.assertEqual(data["failures"]["new"], ["https://a.gov/gone"])
        self.assertIn("| Failed | 1 | 0 | +1 |", markdown)
        self.assertIn("| Changed | 2 | 0 | +2 |", markdown)
        self.assertIn("**new**", markdown)
        self.assertIn("1 new, 0 still failing", data["headline"])

    def test_recovery_and_ongoing_failures_are_told_apart(self):
        first = self.capture({"https://a.gov/x": Result(error="HTTP 403", failure="blocked"),
                              "https://a.gov/y": Result(error="HTTP 403", failure="blocked")}, "one", NOW)
        second = self.capture({"https://a.gov/x": page(b"ok"),
                               "https://a.gov/y": Result(error="HTTP 403", failure="blocked")}, "two", LATER)
        _, data = run_report.build_report(json.loads((second / "report.json").read_text()),
                                          json.loads((first / "report.json").read_text()), second)
        self.assertEqual(data["failures"]["still"], ["https://a.gov/y"])
        self.assertEqual(data["failures"]["new"], [])

    def test_the_first_run_has_no_comparison_and_says_so(self):
        output = self.capture({"https://a.gov/x": page(b"<p>1%</p>")}, "one", NOW)
        markdown, data = run_report.build_report(json.loads((output / "report.json").read_text()), None, output)
        self.assertIn("nothing to compare this run with", markdown)
        self.assertIsNone(data["previous_totals"])
        self.assertIn("No differences from previously successful captures.", markdown)

    def test_binary_changes_report_sizes_when_there_is_no_text_diff(self):
        output = self.capture({"https://a.gov/f.pdf": Result(layers={"body": b"%PDF-1.4\0abc"}, via="http")}, "one", NOW)
        changed = self.capture({"https://a.gov/f.pdf": Result(layers={"body": b"%PDF-1.4\0abcdef"}, via="http")}, "two", LATER)
        markdown, _ = run_report.build_report(json.loads((changed / "report.json").read_text()),
                                              json.loads((output / "report.json").read_text()), changed)
        self.assertIn("12 → 15 bytes", markdown)

    def test_page_text_cannot_inject_markdown_or_break_the_fences(self):
        first = self.capture({"https://a.gov/x": page(b"<p>old</p>")}, "one", NOW)
        second = self.capture({"https://a.gov/x": page(b"<p>```\n[click](http://evil) now</p>")}, "two", LATER)
        markdown, _ = run_report.build_report(json.loads((second / "report.json").read_text()),
                                              json.loads((first / "report.json").read_text()), second)
        fences = [line.strip() for line in markdown.splitlines() if line.strip().startswith("```")]
        self.assertTrue(fences)
        self.assertEqual(fences, ["```diff", "```"] * (len(fences) // 2))  # every block opens once and closes once
        self.assertIn("'''", markdown)  # the page's own backticks were neutralised

    def test_a_large_run_is_bounded(self):
        urls = {f"https://a.gov/{n:03d}": page(f"<p>{n}%</p>".encode()) for n in range(140)}
        first = self.capture(urls, "one", NOW)
        second = self.capture({url: page(b"<p>changed</p>") for url in urls}, "two", LATER)
        markdown, data = run_report.build_report(json.loads((second / "report.json").read_text()),
                                                 json.loads((first / "report.json").read_text()), second)
        self.assertEqual(len(data["sources"]), 140)
        self.assertEqual(markdown.count("- [https://a.gov/"), run_report.MAX_DETAILED + run_report.MAX_LISTED)
        self.assertIn("more appear only in report.md", markdown)

    def test_restricted_public_reports_keep_working_without_unchanged_rows(self):
        output = self.root / "public"
        output.mkdir()
        rows = [{"url": "https://a.gov/x", "status": "unchanged", "changes": [], "error": None, "warnings": [],
                 "documents_added": [], "documents_removed": [], "recovered": False, "failure": None,
                 "categories": [], "files": [], "raw_only": False}]
        write_reports(output, rows, [], [], {**ENGINE, "live": True}, NOW, "o/e", restricted=True)
        report = json.loads((output / "report.json").read_text())
        markdown, data = run_report.build_report(report, None, output)
        self.assertEqual(data["totals"]["unchanged"], 1)
        self.assertIn("0 of 1 sources changed", markdown)


class ArchiveTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.output, self.history = self.root / "out", self.root / "history"
        self.output.mkdir()
        self.history.mkdir()

    def build(self, now, run_id, state_name):
        results = {"https://a.gov/x": page(b"<p>1%</p>" if run_id == "1" else b"<p>2%</p>")}
        state = State(self.root / "state", self.output)
        rows = [state.compare(source(url), result, now) for url, result in results.items()]
        write_reports(self.output, rows, [], [], ENGINE, now, "o/e", restricted=False)
        state.persist({"engine_commit": None, "files": {}})
        run_report.main(["build", "--output", str(self.output), "--run-id", run_id])

    def test_every_run_is_kept_and_indexed_newest_first(self):
        self.build(NOW, "1", "s")
        run_report.main(["archive", "--output", str(self.output), "--history", str(self.history)])
        self.build(LATER, "2", "s")
        run_report.main(["archive", "--output", str(self.output), "--history", str(self.history)])
        run_report.main(["archive", "--output", str(self.output), "--history", str(self.history)])  # rerun: no duplicate
        files = sorted(path.name for path in (self.history / "runs" / "2026").iterdir())
        self.assertEqual(files, ["2026-11-28-run1.md", "2026-11-29-run2.md"])
        rows = [line for line in (self.history / "runs" / "INDEX.md").read_text().splitlines() if line.startswith("| [")]
        self.assertEqual(len(rows), 2)
        self.assertIn("2026-11-29-run2.md", rows[0])
        self.assertIn("1 of 1 sources changed", rows[0])

    def test_archiving_without_a_built_report_fails_clearly(self):
        with self.assertRaises(SystemExit):
            run_report.main(["archive", "--output", str(self.output), "--history", str(self.history)])


if __name__ == "__main__":
    unittest.main()
