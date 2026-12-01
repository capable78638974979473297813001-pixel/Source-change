import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import support  # noqa: F401
import publish_issues


NOW = "2026-11-28T09:05:00+00:00"  # 4:05 a.m. EST
LATE_UTC = "2026-11-29T03:00:00+00:00"  # 10:00 p.m. EST on the 28th


def report(totals=None, time_utc=NOW, extra=None):
    data = {
        "time_utc": time_utc,
        "totals": {"attempted": 10, "changed": 1, "failed": 2, "partial": 0, **(totals or {})},
        "headline": "1 of 10 sources changed; 2 failed and 0 partial.",
        **(extra or {}),
    }
    return data


class FakeGitHub:
    """Records REST calls and stores issues so a second publish of the same run updates."""

    def __init__(self):
        self.calls = []
        self.issues = []
        self.comments = {}
        self.labels = set()
        self.next_number = 1
        self.next_comment_id = 1
        self.fail_after_comments = None

    def request(self, method, path, body=None):
        self.calls.append((method, path, body))
        if method == "POST" and path.endswith("/labels"):
            if body["name"] in self.labels:
                raise RuntimeError("GitHub POST /labels -> HTTP 422: already_exists")
            self.labels.add(body["name"])
            return {"name": body["name"]}
        if method == "GET" and "/issues?" in path:
            return list(self.issues)
        if method == "POST" and path.endswith("/issues"):
            issue = {
                "number": self.next_number,
                "html_url": f"https://github.com/o/r/issues/{self.next_number}",
                "title": body["title"],
                "body": body["body"],
                "labels": body.get("labels") or [],
                "state": "open",
            }
            self.next_number += 1
            self.issues.append(issue)
            return dict(issue)
        if method == "PATCH" and "/issues/comments/" in path:
            comment_id = int(path.rsplit("/", 1)[-1])
            for items in self.comments.values():
                for item in items:
                    if item["id"] == comment_id:
                        item["body"] = body["body"]
                        return dict(item)
            raise RuntimeError(f"GitHub PATCH {path} -> HTTP 404")
        if method == "PATCH" and "/issues/" in path:
            number = int(path.rsplit("/", 1)[-1])
            for issue in self.issues:
                if issue["number"] == number:
                    issue.update({k: v for k, v in body.items() if v is not None})
                    return dict(issue)
            raise RuntimeError(f"GitHub PATCH {path} -> HTTP 404")
        if method == "GET" and path.endswith("/comments?per_page=100"):
            number = int(path.split("/issues/")[1].split("/")[0])
            return list(self.comments.get(number, []))
        if method == "POST" and "/comments" in path:
            number = int(path.split("/issues/")[1].split("/")[0])
            already = len(self.comments.get(number, []))
            if self.fail_after_comments is not None and already >= self.fail_after_comments:
                raise RuntimeError("GitHub POST comments -> HTTP 502")
            item = {"id": self.next_comment_id, "body": body["body"]}
            self.next_comment_id += 1
            self.comments.setdefault(number, []).append(item)
            return item
        raise AssertionError(f"unexpected {method} {path}")


class PublishIssuesTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.output = Path(self.temp.name)

    def write(self, markdown, data=None, summary=None):
        (self.output / "run-report.md").write_text(markdown, encoding="utf-8")
        (self.output / "run-report.json").write_text(json.dumps(data or report()), encoding="utf-8")
        (self.output / "report.json").write_text(json.dumps(summary or report()), encoding="utf-8")

    def test_eastern_date_uses_america_new_york_not_utc(self):
        self.assertEqual(publish_issues.eastern_date(NOW), "2026-11-28")
        self.assertEqual(publish_issues.eastern_date(LATE_UTC), "2026-11-28")
        self.assertEqual(publish_issues.eastern_date("2026-07-01T08:00:00+00:00"), "2026-07-01")

    def test_title_and_labels_come_from_the_headline(self):
        title, labels, body, comments = publish_issues.issue_parts(
            "# Report\n\nall good\n", report(), report(), "99", "owner/source-change")
        self.assertEqual(title, "Source watch 2026-11-28: 1 of 10 sources changed; 2 failed and 0 partial.")
        self.assertEqual(labels, ["source-watch", "source-watch-changed", "source-watch-failed"])
        self.assertIn("<!-- source-watch-run:99 -->", body)
        self.assertIn("https://github.com/owner/source-change/actions/runs/99", body)
        self.assertEqual(comments, [])

    def test_clean_run_does_not_get_changed_or_failed_labels(self):
        data = report(totals={"changed": 0, "failed": 0, "partial": 0}, extra={"headline": "nothing moved"})
        _, labels, _, _ = publish_issues.issue_parts("# ok\n", data, data, "1", "o/r")
        self.assertEqual(labels, ["source-watch"])

    def test_partial_counts_as_failed_label(self):
        data = report(totals={"changed": 0, "failed": 0, "partial": 3})
        _, labels, _, _ = publish_issues.issue_parts("# ok\n", data, data, "1", "o/r")
        self.assertIn("source-watch-failed", labels)

    def test_long_report_continues_in_comments(self):
        original = publish_issues.BODY_LIMIT
        self.addCleanup(lambda: setattr(publish_issues, "BODY_LIMIT", original))
        publish_issues.BODY_LIMIT = 800
        markdown = "## One\n\n" + ("alpha " * 80) + "\n## Two\n\n" + ("beta " * 80) + "\n"
        _, _, body, comments = publish_issues.issue_parts(markdown, report(), report(), "7", "o/r")
        self.assertLessEqual(len(body), 800 + 80)  # cap plus a little slack for the last line
        self.assertTrue(comments)
        self.assertIn("Continued (2/", comments[0])
        self.assertIn("<!-- source-watch-run:7 -->", comments[0])

    def test_dry_run_does_not_call_github(self):
        self.write("# Watch\n\nhello\n")
        fake = FakeGitHub()
        result = publish_issues.publish(self.output, token="secret", repository="o/r", run_id="5",
                                        dry_run=True, github=publish_issues.GitHub("secret", "o/r", request=fake.request))
        self.assertFalse(result["posted"])
        self.assertEqual(fake.calls, [])
        self.assertIn("source-watch", result["labels"])

    def test_missing_token_prints_and_does_not_post(self):
        self.write("# Watch\n\nhello\n")
        result = publish_issues.publish(self.output, token="", repository="o/r", run_id="5")
        self.assertFalse(result["posted"])

    def test_creates_then_updates_the_same_run_id(self):
        self.write("# Watch\n\nhello\n")
        fake = FakeGitHub()
        client = publish_issues.GitHub("secret", "o/r", request=fake.request)
        first = publish_issues.publish(self.output, "secret", "o/r", "42", github=client)
        self.assertTrue(first["created"])
        self.assertEqual(first["number"], 1)
        (self.output / "run-report.md").write_text("# Watch\n\nupdated\n", encoding="utf-8")
        second = publish_issues.publish(self.output, "secret", "o/r", "42", github=client)
        self.assertFalse(second["created"])
        self.assertEqual(second["number"], 1)
        self.assertEqual(len(fake.issues), 1)
        self.assertIn("updated", fake.issues[0]["body"])
        self.assertEqual(sum(1 for method, path, _ in fake.calls if method == "POST" and path.endswith("/issues")), 1)

    def _long_report(self, sections=3):
        original = publish_issues.BODY_LIMIT
        self.addCleanup(lambda: setattr(publish_issues, "BODY_LIMIT", original))
        publish_issues.BODY_LIMIT = 800
        parts = [f"## {name}\n\n" + (word + " ") * 80 for name, word in
                 list(zip(["One", "Two", "Three", "Four"], ["alpha", "beta", "gamma", "delta"]))[:sections]]
        self.write("".join(parts))

    def test_retry_does_not_duplicate_continuation_comments(self):
        self._long_report(2)
        fake = FakeGitHub()
        client = publish_issues.GitHub("secret", "o/r", request=fake.request)
        publish_issues.publish(self.output, "secret", "o/r", "8", github=client)
        publish_issues.publish(self.output, "secret", "o/r", "8", github=client)
        self.assertEqual(len(fake.issues), 1)
        self.assertEqual(len(fake.comments.get(1, [])), 1)

    def test_retry_posts_each_missing_continuation_comment(self):
        self._long_report(3)
        fake = FakeGitHub()
        fake.fail_after_comments = 1
        client = publish_issues.GitHub("secret", "o/r", request=fake.request)
        with self.assertRaises(RuntimeError):
            publish_issues.publish(self.output, "secret", "o/r", "8", github=client)
        self.assertEqual(len(fake.comments.get(1, [])), 1)
        fake.fail_after_comments = None
        publish_issues.publish(self.output, "secret", "o/r", "8", github=client)
        bodies = [item["body"] for item in fake.comments[1]]
        self.assertGreaterEqual(len(bodies), 2)
        indexes = [publish_issues.continuation_index(body) for body in bodies]
        self.assertEqual(indexes, sorted(indexes))
        self.assertEqual(len(indexes), len(set(indexes)))

    def test_ensure_labels_ignores_already_exists(self):
        fake = FakeGitHub()
        client = publish_issues.GitHub("secret", "o/r", request=fake.request)
        client.ensure_labels()
        client.ensure_labels()
        self.assertEqual(fake.labels, set(publish_issues.LABELS))

    def test_falls_back_to_report_md_when_run_report_is_missing(self):
        (self.output / "report.md").write_text("# Short report\n", encoding="utf-8")
        (self.output / "report.json").write_text(json.dumps(report()), encoding="utf-8")
        result = publish_issues.publish(self.output, "", "o/r", "1")
        self.assertIn("# Short report", result["body"])

    def test_missing_markdown_exits(self):
        with self.assertRaises(SystemExit):
            publish_issues.publish(self.output, "", "o/r", "1")

    def test_main_dry_run_exits_zero(self):
        self.write("# Watch\n\nhello\n")
        code = publish_issues.main(["--output", str(self.output), "--dry-run", "--repository", "o/r", "--run-id", "3"])
        self.assertEqual(code, 0)

    def test_github_error_is_a_warning_not_a_failure(self):
        self.write("# Watch\n\nhello\n")
        def boom(*_args, **_kwargs):
            raise RuntimeError("GitHub POST /issues -> HTTP 403: resource not accessible")
        with patch.object(publish_issues, "GitHub") as github:
            github.return_value.ensure_labels.side_effect = boom
            code = publish_issues.main(["--output", str(self.output), "--repository", "o/r",
                                        "--run-id", "3", "--token", "secret"])
        self.assertEqual(code, 0)


if __name__ == "__main__":
    unittest.main()
