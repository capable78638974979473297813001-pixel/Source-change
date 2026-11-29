import json
import tempfile
import unittest
from datetime import date
from pathlib import Path
from types import SimpleNamespace

import support  # noqa: F401
from paycheck_impact import (
    BACKUP_WITHHOLDING, GARNISHMENT, MINIMUM_WAGE, PAYROLL_TAX_RATES, SOCIAL_SECURITY, classify, federal_comparisons,
    format_report, possible_changes, visible,
)


class PaycheckImpactTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.today = date(2026, 11, 27)

    def test_color_and_header_changes_stay_in_full_report(self):
        (self.root / "before.html").write_text(
            "<style>p{color:red}</style><h1>Old header</h1><p>Rate 3%.</p>"
        )
        (self.root / "after.html").write_text(
            "<style>p{color:green}</style><h1>New header</h1><p>Rate 3 %.</p>"
        )
        row = {"url": "https://agency.gov/tax", "categories": ["state taxes"],
               "changes": [{"part": "body", "before": "before.html", "after": "after.html"},
                           {"part": "screenshot", "before": "unused1", "after": "unused2"}]}
        report = {"checks": [row]}
        self.assertEqual(possible_changes(report, self.root), ([], []))
        self.assertEqual(len(report["checks"][0]["changes"]), 2)
        (self.root / "after.html").write_text("<h1>New header</h1><p>Rate 4%.</p>")
        possible, unreadable = possible_changes(report, self.root)
        self.assertFalse(unreadable)
        self.assertEqual(possible[0]["removed"], ["3%"])
        self.assertEqual(possible[0]["added"], ["4%"])

    def test_unreadable_changed_pdf_does_not_break_report(self):
        (self.root / "before.pdf").write_bytes(b"%PDF-\x00")
        (self.root / "after.pdf").write_bytes(b"%PDF-\x01")
        row = {"url": "https://agency.gov/rate.pdf", "categories": ["local taxes"],
               "changes": [{"part": "body", "before": "before.pdf", "after": "after.pdf"}]}
        self.assertEqual(possible_changes({"checks": [row]}, self.root), (
            [], [{"url": row["url"], "part": "body"}],
        ))

    def test_effective_dates_confirmations_and_public_fields(self):
        url = "https://agency.gov/rate"
        base = {"kind": "rate_differs", "source_id": "state", "jurisdiction": "ZZ", "severity": "action",
                "name": "Payroll withholding", "detail": "a private report detail"}
        change = {"file": "data/states/ZZ-2026.json", "new": 0.05, "old": 0.04, "source_url": url}
        today = self.today.isoformat()
        results = [
            {**base, "change": {**change, "effective_from": today}, "reads": [{}, {}]},
            {**base, "change": {**change, "effective_from": "2027-01-01"}, "reads": [{}, {}]},
            {**base, "change": {**change, "effective_from": today}, "reads": [{}]},
            {**base, "change": {**change, "effective_from": "invalid"}, "reads": [{}, {}]},
        ]
        report = classify(results, {}, self.today, public=True)
        self.assertEqual({key: len(rows) for key, rows in report.items()}, {"current": 1, "upcoming": 1, "review": 2})
        self.assertEqual(report["current"][0]["official_value"], 0.05)
        self.assertNotIn("engine_value", report["current"][0])
        self.assertNotIn("data/states", json.dumps(report))
        self.assertNotIn("private report", json.dumps(report))
        private = classify(results, {}, self.today, public=False)
        self.assertEqual(private["current"][0]["engine_value"], 0.04)

    def test_federal_rules_compare_dated_and_current_figures(self):
        statements = {
            SOCIAL_SECURITY: "<tr><td>2026</td><td>123,456</td></tr><tr><td>2027</td><td>234,567</td></tr>",
            MINIMUM_WAGE: "The federal minimum wage is $11.00 per hour effective February 1, 2026.",
            PAYROLL_TAX_RATES: "The current tax rate for Social Security is 6.2% for the employer and 6.2% for the "
                               "employee, or 12.4% total. The current rate for Medicare is 1.45% for the employer and "
                               "1.45% for the employee, or 2.9% total. Employers are responsible for withholding the "
                               "0.9% Additional Medicare tax on an individual's wages paid in excess of $250,000 in a "
                               "calendar year.",
            BACKUP_WITHHOLDING: "the payer is required to withhold at the current rate of 28 percent.",
            GARNISHMENT: "For ordinary garnishments, the weekly amount may not exceed the lesser of two figures: "
                         "23% of the employee’s disposable earnings, or the amount by which an employee’s "
                         "disposable earnings are greater than 29 times the federal minimum wage.",
        }
        files = {
            "data/federal/2026.json": {
                "socialSecurity": {"wageBase": 200000, "employerRate": 0.062, "employeeRate": 0.062},
                "medicare": {"employerRate": 0.0145, "employeeRate": 0.0145,
                             "additional": {"rate": 0.009, "threshold": 200000}},
                "incomeTax": {"backupWithholdingRate": 0.24},
            },
            "data/federal/2027.json": {"socialSecurity": {"wageBase": 234000}},
            "data/minimum-wage/federal-2026.json": {"standard": {"hourly": 10}},
            "data/garnishment/federal-2026.json": {
                "federalMinimumHourlyWage": 10,
                "ordinaryGarnishment": {"maxDisposableEarningsFraction": 0.25, "minimumWageWeeklyMultiplier": 29},
            },
        }
        for relative, data in files.items():
            path = self.root / relative
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(json.dumps(data))
        def fetch(url):
            return SimpleNamespace(ok=True, body=statements[url].encode())
        findings = federal_comparisons(fetch, self.today.isoformat(), self.root)
        for finding in findings:
            finding["reads"] = [{}, {}]
        report = classify(findings, {}, self.today, public=True)
        self.assertEqual(len(report["current"]), 6)
        official = {row["name"]: row["official_value"] for row in report["current"]}
        self.assertEqual(official["Backup withholding rate"], 0.28)
        self.assertEqual(official["Additional Medicare withholding threshold"], 250000)
        self.assertNotIn("Social Security employee rate", official)
        self.assertEqual(len(report["upcoming"]), 1)
        self.assertIn(0.23, {row["official_value"] for row in report["current"]})
        self.assertIn("2026-02-01", {row["effective_from"] for row in report["current"]})
        self.assertEqual(visible("<style>$100</style><p>$2</p>"), "$2")

    def test_no_engine_has_an_explicit_coverage_message(self):
        result = {"as_of": "2026-11-27", "engine_checked": False, "coverage": {},
                  "current": [], "upcoming": [], "review": [], "possible": [], "unreadable_changes": []}
        self.assertIn("could not read the payroll engine", format_report(result))


if __name__ == "__main__":
    unittest.main()
