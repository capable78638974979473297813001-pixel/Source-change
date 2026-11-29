import json
import subprocess
import tempfile
import unittest
from pathlib import Path

import support
from coverage import ALL_JURISDICTIONS, STATES, TERRITORIES
from inventory import (
    BARE_URL, CATEGORIES, OVERRIDE_KINDS, apply_overrides, build, category_for, clean_url, find_urls,
    load_overrides, merge_host_variants, public_inventory, read_checkout, tracked_file, vendor_url,
)

SUPPLEMENTAL = json.loads((support.ROOT / "scripts" / "supplemental.json").read_text())


def git(root, *args):
    subprocess.run(["git", "-C", str(root), "-c", "commit.gpgsign=false", *args], check=True, capture_output=True)


def write(root, relative, value):
    path = root / relative
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(value if isinstance(value, str) else json.dumps(value))


def make_engine(root, states=STATES, territories=TERRITORIES):
    git(root, "init", "-q", "-b", "main")
    git(root, "config", "user.email", "t@example.com")
    git(root, "config", "user.name", "t")
    write(root, "watcher/curated.json", {"sources": [
        {"url": "https://tax.example-state.gov/withholding", "title": "State withholding", "kind": "index",
         "used_by": ["data/states/AL-2026.json"], "replaces": ["https://old.state.gov/rates"]},
    ]})
    for code in states:
        write(root, f"data/states/{code}-2026.json", {"source": {"url": f"https://tax.{code.lower()}.gov/rates"}})
        write(root, f"data/minimum-wage/states/{code}-2026.json", {"url": f"https://labor.{code.lower()}.gov/wage"})
    for code in territories:
        write(root, f"data/territories/{code}-2026.json", {"url": f"https://hacienda.{code.lower()}.gov/tax"})
        write(root, f"data/minimum-wage/territories/{code}-2026.json", {"url": f"https://dol.{code.lower()}.gov/wage"})
    write(root, "data/federal/2026.json", {"cite": "https://www.irs.gov/pub/irs-pdf/p15t.pdf"})
    write(root, "data/minimum-wage/federal-2026.json", {"cite": "https://www.dol.gov/agencies/whd/minimum-wage"})
    write(root, "data/garnishment/federal-2026.json", {"cite": "https://www.dol.gov/agencies/whd/fact-sheets/30-cppa"})
    write(root, "data/garnishment/irs-levy-2026.json", {"cite": "https://www.irs.gov/pub/irs-pdf/p1494.pdf"})
    write(root, "data/garnishment/state-overrides-2026.json", {"states": {
        "TX": {"law": "https://statutes.capitol.texas.gov/Docs/CP/htm/CP.63.htm"},
        "PA": {"law": "see statute"},
    }})
    write(root, "data/local/OH-municipalities-2026.json", {"note": "Rates: tax.ohio.gov/static/rates.pdf (see page 2)."})
    write(root, "data/employer-thresholds/NY-2026.json", {"cite": "https://www.tax.ny.gov/bus/mctmt/emp.htm"})
    write(root, "data/minimum-wage/local/CA-local-2026.json", {"cite": "https://www.sfgov.org/minimum-wage"})
    write(root, "payroll/backupWithholding.ts", "// https://www.irs.gov/businesses/small-businesses-self-employed/backup-withholding\n"
                                               "const stripe = 'https://api.stripe.com/v1';")
    write(root, "payroll/njFli.test.ts", "https://www.irs.gov/should-not-be-read")
    write(root, "tests/payroll.test.ts", "https://www.irs.gov/also-not-read")
    write(root, "data/symmetry/county-fips.json", {"url": "https://census.gov/ignored"})
    git(root, "add", "-A")
    git(root, "commit", "-q", "-m", "fixture")


class UrlTests(unittest.TestCase):
    def test_clean_url_normalises_and_rejects(self):
        self.assertEqual(clean_url("HTTPS://Tax.Ohio.GOV"), "https://tax.ohio.gov/")
        self.assertEqual(clean_url("https://a.gov/x)."), "https://a.gov/x")
        self.assertEqual(clean_url("https://a.gov/f(1)"), "https://a.gov/f(1)")
        for bad in ("ftp://a.gov/x", "https://user:pw@a.gov/", "https://a.gov:8443/", "https://localhost/", "mailto:a@b.gov"):
            self.assertIsNone(clean_url(bad), bad)

    def test_scheme_less_official_citations_are_found(self):
        text = "NY Tax Dept., Employers: MCTMT (tax.ny.gov/bus/mctmt/emp.htm). See also https://www.irs.gov/p15 and a@b.gov/x"
        urls = find_urls(text)
        self.assertIn("https://tax.ny.gov/bus/mctmt/emp.htm", urls)
        self.assertIn("https://www.irs.gov/p15", urls)
        self.assertFalse(any("b.gov" in url for url in urls))
        self.assertIsNone(BARE_URL.search("example.com/path"))

    def test_vendor_hosts_are_not_sources(self):
        self.assertTrue(vendor_url("https://api.stripe.com/v1"))
        self.assertTrue(vendor_url("https://fonts.googleapis.com/css"))
        self.assertFalse(vendor_url("https://www.irs.gov/"))

    def test_www_and_http_variants_merge_with_an_alternate(self):
        sources = {
            "https://irs.gov/p15": {"url": "https://irs.gov/p15", "files": {"a"}, "categories": {"federal taxes"}, "alternates": set()},
            "https://www.irs.gov/p15": {"url": "https://www.irs.gov/p15", "files": {"b"}, "categories": set(), "alternates": set(), "title": "P15"},
            "http://other.gov/x": {"url": "http://other.gov/x", "files": set(), "categories": set(), "alternates": set()},
        }
        merge_host_variants(sources)
        self.assertEqual(sorted(sources), ["http://other.gov/x", "https://www.irs.gov/p15"])
        kept = sources["https://www.irs.gov/p15"]
        self.assertEqual(kept["files"], {"a", "b"})
        self.assertEqual(kept["categories"], {"federal taxes"})
        self.assertEqual(kept["alternates"], {"https://irs.gov/p15"})

    def test_supplemental_sources_are_valid_and_cover_the_federal_basics(self):
        urls = [item["url"] for item in SUPPLEMENTAL]
        self.assertEqual(len(urls), len(set(urls)))
        for item in SUPPLEMENTAL:
            self.assertEqual(clean_url(item["url"]), item["url"].split("#")[0] if clean_url(item["url"]) == item["url"] else clean_url(item["url"]))
            self.assertIn(item["category"], set(CATEGORIES.values()))
        needed = {
            "https://www.ssa.gov/oact/cola/cbb.html", "https://www.irs.gov/taxtopics/tc751",
            "https://www.dol.gov/agencies/whd/minimum-wage/state", "https://www.dol.gov/agencies/whd/fact-sheets/30-cppa",
            "https://www.irs.gov/pub/irs-pdf/p1494.pdf", "https://www.irs.gov/pub/irs-pdf/p15t.pdf",
        }
        self.assertLessEqual(needed, {clean_url(url) for url in urls})
        categories = {item["category"] for item in SUPPLEMENTAL}
        self.assertLessEqual({"federal taxes", "state taxes", "local taxes", "minimum wage", "garnishments"}, categories)


class CheckoutTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(cls.temp.cleanup)
        cls.root = Path(cls.temp.name)
        make_engine(cls.root)
        cls.sha, cls.rows = read_checkout(cls.root)
        cls.inventory = build(cls.sha, cls.rows, SUPPLEMENTAL)
        cls.urls = {source["url"] for source in cls.inventory["sources"]}

    def test_every_us_jurisdiction_is_discovered_for_rates_and_minimum_wage(self):
        for code in ALL_JURISDICTIONS:
            lower = code.lower()
            if code in STATES:
                self.assertIn(f"https://tax.{lower}.gov/rates", self.urls)
                self.assertIn(f"https://labor.{lower}.gov/wage", self.urls)
            else:
                self.assertIn(f"https://hacienda.{lower}.gov/tax", self.urls)
                self.assertIn(f"https://dol.{lower}.gov/wage", self.urls)

    def test_federal_minimum_wage_and_garnishment_sources_are_categorised(self):
        by_url = {source["url"]: source for source in self.inventory["sources"]}
        self.assertIn("minimum wage", by_url["https://www.dol.gov/agencies/whd/minimum-wage"]["categories"])
        self.assertIn("garnishments", by_url["https://www.dol.gov/agencies/whd/fact-sheets/30-cppa"]["categories"])
        self.assertIn("garnishments", by_url["https://www.irs.gov/pub/irs-pdf/p1494.pdf"]["categories"])
        self.assertIn("federal taxes", by_url["https://www.irs.gov/pub/irs-pdf/p15t.pdf"]["categories"])
        self.assertIn("state taxes", by_url["https://tax.ca.gov/rates"]["categories"])
        self.assertIn("territory taxes", by_url["https://hacienda.pr.gov/tax"]["categories"])

    def test_bare_citations_code_and_registries_are_included_and_vendors_tests_excluded(self):
        self.assertIn("https://tax.ohio.gov/static/rates.pdf", self.urls)
        self.assertIn("https://www.irs.gov/businesses/small-businesses-self-employed/backup-withholding", self.urls)
        self.assertIn("https://tax.example-state.gov/withholding", self.urls)
        self.assertNotIn("https://api.stripe.com/v1", self.urls)
        self.assertFalse(any("should-not-be-read" in url or "also-not-read" in url or "census.gov" in url for url in self.urls))
        by_url = {source["url"]: source for source in self.inventory["sources"]}
        self.assertIn("payroll compliance",
                      by_url["https://www.irs.gov/businesses/small-businesses-self-employed/backup-withholding"]["categories"])
        self.assertEqual(by_url["https://old.state.gov/rates"]["alternates"], ["https://tax.example-state.gov/withholding"])

    def test_coverage_is_complete_for_the_fixture_and_flags_gaps(self):
        areas = self.inventory["coverage"]["areas"]
        self.assertEqual(areas["state tax rates"]["missing"], [])
        self.assertEqual(areas["state minimum wage"]["covered"], sorted(STATES))
        self.assertEqual(areas["territory minimum wage"]["missing"], [])
        for name in ("federal tax rates", "federal minimum wage", "federal garnishment limits", "IRS levy exempt amounts", "local tax rates"):
            self.assertEqual(areas[name]["missing"] + areas[name]["files_without_sources"], [], name)
        self.assertEqual(areas["state garnishment overrides"]["missing"], ["PA"])
        self.assertEqual(self.inventory["coverage"]["gaps"], 1)

    def test_coverage_reports_missing_jurisdictions_and_uncited_files(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            make_engine(root, states=[code for code in STATES if code != "WY"], territories=["PR"])
            write(root, "data/states/WY-2026.json", {"note": "no citation"})
            write(root, "data/local/OH-jedd-2026.json", {"note": "no citation either"})
            git(root, "add", "-A")
            git(root, "commit", "-q", "-m", "gaps")
            sha, rows = read_checkout(root)
            coverage = build(sha, rows, SUPPLEMENTAL)["coverage"]["areas"]
        self.assertEqual(coverage["state tax rates"]["missing"], ["WY"])
        self.assertEqual(coverage["state tax rates"]["files_without_sources"], ["data/states/WY-2026.json"])
        self.assertEqual(coverage["state minimum wage"]["missing"], ["WY"])
        self.assertEqual(coverage["territory tax rates"]["missing"], ["AS", "GU", "MP", "VI"])
        self.assertEqual(coverage["local tax rates"]["files_without_sources"], ["data/local/OH-jedd-2026.json"])

    def test_public_inventory_hides_engine_paths_but_keeps_categories(self):
        public = public_inventory(self.inventory)
        text = json.dumps(public)
        self.assertNotIn("data/states", text)
        self.assertNotIn("WY-2026", text)
        self.assertTrue(all(source["files"] == [] for source in public["sources"]))
        self.assertTrue(any(source["categories"] for source in public["sources"]))
        self.assertIsInstance(public["coverage"]["areas"]["state garnishment overrides"]["files_without_sources"], int)

    def test_category_and_file_selection(self):
        self.assertEqual(category_for("data/minimum-wage/states/CA-2026.json"), "minimum wage")
        self.assertEqual(category_for("data/garnishment/federal-2026.json"), "garnishments")
        self.assertEqual(category_for("harvester/baseline.json"), "local taxes")
        self.assertEqual(category_for("payroll/nyPfl.ts"), "payroll compliance")
        self.assertIsNone(category_for("watcher/curated.json"))
        self.assertTrue(tracked_file("src/garnishment.ts"))
        self.assertFalse(tracked_file("src/garnishment.test.ts"))
        self.assertFalse(tracked_file("payroll/tests/x.ts"))
        self.assertFalse(tracked_file("data/symmetry/county-fips.json"))
        self.assertFalse(tracked_file("data/address-points/x.json"))
        self.assertTrue(tracked_file("watcher/scope.json"))

    def test_missing_registry_is_an_error(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            git(root, "init", "-q", "-b", "main")
            git(root, "config", "user.email", "t@example.com")
            git(root, "config", "user.name", "t")
            write(root, "data/states/AL-2026.json", {"url": "https://a.gov/x"})
            git(root, "add", "-A")
            git(root, "commit", "-q", "-m", "x")
            with self.assertRaises(ValueError):
                read_checkout(root)


class EntityTests(unittest.TestCase):
    def test_query_parameters_that_look_like_html_entities_are_not_decoded(self):
        for url in (
            "https://apps.dced.pa.gov/munstats-public/ReportToPdf.aspx?report=Eit&paramList=O;2025",
            "https://leginfo.legislature.ca.gov/faces/codes_displaySection.xhtml?lawCode=CCP&sectionNum=706.050",
            "https://mgaleg.maryland.gov/mgawebsite/laws/StatuteText?article=gtg&section=10-822",
            "https://example.gov/a?x=1&copy=2&reg=3&para=4",
        ):
            self.assertEqual(clean_url(url), url)

    def test_real_entities_are_still_decoded(self):
        self.assertEqual(clean_url("https://a.gov/p?x=1&amp;y=2"), "https://a.gov/p?x=1&y=2")
        self.assertEqual(clean_url("https://a.gov/p?x=1&#38;y=2"), "https://a.gov/p?x=1&y=2")
        self.assertEqual(clean_url("https://a.gov/p?x=1&sect;y=2"), "https://a.gov/p?x=1§y=2")


class OverrideTests(unittest.TestCase):
    RULE = {"original": "https://law.justia.com/codes/texas/x/", "use": "https://statutes.capitol.texas.gov/x",
            "kind": "official_mirror", "reason": "Cloudflare challenge", "verified": "2026-11-29",
            "expect": ["Texas Civil Practice"]}

    def write(self, overrides):
        directory = tempfile.mkdtemp()
        path = Path(directory) / "overrides.json"
        path.write_text(json.dumps({"overrides": overrides}))
        return load_overrides(path)

    def test_a_stale_url_is_replaced_and_the_engine_citation_stays_on_record(self):
        overrides = self.write([self.RULE])
        sources = {
            "https://law.justia.com/codes/texas/x/": {
                "url": "https://law.justia.com/codes/texas/x/", "files": {"data/garnishment/state-overrides-2026.json"},
                "categories": {"garnishments"}, "alternates": set(), "title": "Texas",
            },
            "https://other.gov/": {"url": "https://other.gov/", "files": set(), "categories": set(), "alternates": set()},
        }
        self.assertEqual(apply_overrides(sources, overrides), [])
        self.assertNotIn("https://law.justia.com/codes/texas/x/", sources)
        entry = sources["https://statutes.capitol.texas.gov/x"]
        self.assertEqual(entry["files"], {"data/garnishment/state-overrides-2026.json"})
        self.assertEqual(entry["categories"], {"garnishments"})
        self.assertEqual(entry["title"], "Texas")
        self.assertEqual(entry["supersedes"][0]["url"], "https://law.justia.com/codes/texas/x/")
        self.assertEqual(entry["supersedes"][0]["kind"], "official_mirror")

    def test_two_engine_urls_can_share_one_official_page_and_both_are_recorded(self):
        overrides = self.write([self.RULE, {**self.RULE, "original": "https://law.justia.com/codes/texas/y/"}])
        sources = {url: {"url": url, "files": {url[-3:]}, "categories": set(), "alternates": set()}
                   for url in overrides}
        apply_overrides(sources, overrides)
        (entry,) = sources.values()
        self.assertEqual({item["url"] for item in entry["supersedes"]}, set(overrides))
        self.assertEqual(len(entry["files"]), 2)

    def test_overrides_the_engine_no_longer_needs_are_reported(self):
        overrides = self.write([self.RULE])
        self.assertEqual(apply_overrides({}, overrides), ["https://law.justia.com/codes/texas/x/"])

    def test_invalid_rules_are_rejected(self):
        for bad in (
            {**self.RULE, "use": "http://statutes.capitol.texas.gov/x"},
            {**self.RULE, "use": self.RULE["original"]},
            {**self.RULE, "kind": "whim"},
            {**self.RULE, "use": "not a url"},
            {**self.RULE, "expect": []},
            {key: value for key, value in self.RULE.items() if key != "expect"},
        ):
            with self.assertRaises(ValueError):
                self.write([bad])
        with self.assertRaises(ValueError):
            self.write([self.RULE, self.RULE])

    def test_build_applies_overrides_to_coverage_keys_and_reports_counts(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            make_engine(root)
            write(root, "data/garnishment/state-overrides-2026.json", {"states": {
                "TX": {"law": "https://law.justia.com/codes/texas/x/"}}})
            git(root, "add", "-A")
            git(root, "commit", "-q", "-m", "justia")
            sha, rows = read_checkout(root)
        overrides = self.write([self.RULE, {**self.RULE, "original": "https://gone.example.gov/page"}])
        inventory = build(sha, rows, SUPPLEMENTAL, overrides)
        urls = {source["url"] for source in inventory["sources"]}
        self.assertNotIn("https://law.justia.com/codes/texas/x/", urls)
        self.assertIn("https://statutes.capitol.texas.gov/x", urls)
        self.assertEqual(inventory["overrides"], {"applied": 1, "unused": ["https://gone.example.gov/page"]})
        garnishment = inventory["coverage"]["areas"]["state garnishment overrides"]
        self.assertNotIn("TX", garnishment["missing"])

    def test_the_shipped_overrides_are_valid_https_official_pages(self):
        overrides = load_overrides(support.ROOT / "scripts" / "source-overrides.json")
        for original, rule in overrides.items():
            self.assertTrue(clean_url(original))
            self.assertIn(rule["kind"], OVERRIDE_KINDS)
            host = rule["use"].split("/")[2]
            self.assertFalse(any(mirror in host for mirror in (
                "justia.com", "amlegal.com", "municode.com", "findlaw.com", "legalconsumer.com")), rule["use"])


class SupplementalCoverageTests(unittest.TestCase):
    def test_supplemental_official_sources_fill_states_the_engine_lists_without_a_citation(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            make_engine(root)
            write(root, "data/pension/state-withholding-2026.json", {"states": {
                "DE": {"note": "no citation"}, "NY": {"url": "https://www.tax.ny.gov/pdf/pension.pdf"}}})
            git(root, "add", "-A")
            git(root, "commit", "-q", "-m", "pension")
            sha, rows = read_checkout(root)
        shipped = [item for item in SUPPLEMENTAL if "coverage" not in item]
        supplemental = [*shipped, {
            "url": "https://revenue.delaware.gov/pension-withholding/", "title": "Delaware pension withholding",
            "category": "pension withholding",
            "coverage": {"area": "state pension withholding", "state": "DE"},
        }]
        without = build(sha, rows, shipped)["coverage"]["areas"]["state pension withholding"]
        self.assertEqual(without["missing"], ["DE"])
        covered = build(sha, rows, supplemental)["coverage"]["areas"]["state pension withholding"]
        self.assertEqual(covered["missing"], [])

    def test_the_shipped_supplemental_sources_cover_the_four_states_the_engine_leaves_out(self):
        covered = {item["coverage"]["state"] for item in SUPPLEMENTAL if item.get("coverage")}
        self.assertEqual(covered, {"DE", "KS", "OR", "PA"})
        self.assertTrue(all(item["category"] == "pension withholding" for item in SUPPLEMENTAL if item.get("coverage")))

    def test_every_shipped_supplemental_source_is_https_and_categorised(self):
        for item in SUPPLEMENTAL:
            self.assertTrue(item["url"].startswith("https://"), item)
            self.assertTrue(item["title"] and item["category"], item)


class LiveEngineTests(unittest.TestCase):
    """Runs only when ENGINE_PATH points at a payroll-tax-engine checkout."""

    def test_the_real_engine_has_complete_us_coverage(self):
        import os
        path = os.environ.get("ENGINE_PATH")
        if not path:
            self.skipTest("ENGINE_PATH is not set")
        sha, rows = read_checkout(Path(path))
        areas = build(sha, rows, SUPPLEMENTAL)["coverage"]["areas"]
        for name in ("state tax rates", "territory tax rates", "state minimum wage", "territory minimum wage"):
            self.assertEqual(areas[name]["missing"], [], name)
            self.assertEqual(areas[name]["files_without_sources"], [], name)


if __name__ == "__main__":
    unittest.main()
