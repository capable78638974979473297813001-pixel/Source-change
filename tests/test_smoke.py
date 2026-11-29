import unittest
from unittest import mock

import support
import smoke
from test_watch import FakeCapture


class SmokeTests(unittest.TestCase):
    def run_smoke(self, script, urls):
        FakeCapture.script, FakeCapture.calls, FakeCapture.cooled = script, [], []
        with mock.patch.object(smoke, "Capture", FakeCapture):
            return support.run(smoke.run(urls, 0, 4, 0, retry_pause=0))

    def test_blocked_sources_are_retried_once_and_the_outcome_records_the_second_try(self):
        urls = [{"url": "https://a.gov/1", "previous": "blocked"},
                {"url": "https://a.gov/2", "previous": "blocked", "original": "https://mirror.com/2"},
                {"url": "https://a.gov/3", "previous": "not_found"}]
        results = {row["url"]: row for row in self.run_smoke({
            "https://a.gov/1": ["blocked", "ok"], "https://a.gov/2": ["blocked"], "https://a.gov/3": ["not_found"],
        }, urls)}
        self.assertTrue(results["https://a.gov/1"]["ok"])
        self.assertTrue(results["https://a.gov/1"]["second_try"])
        self.assertFalse(results["https://a.gov/2"]["ok"])
        self.assertEqual(results["https://a.gov/2"]["original"], "https://mirror.com/2")
        self.assertEqual(FakeCapture.calls.count("https://a.gov/3"), 1)
        self.assertEqual(FakeCapture.calls.count("https://a.gov/2"), 2)

    def test_nothing_failing_means_no_second_pass(self):
        self.run_smoke({"https://a.gov/1": ["ok"]}, [{"url": "https://a.gov/1"}])
        self.assertEqual(FakeCapture.cooled, [])


if __name__ == "__main__":
    unittest.main()
