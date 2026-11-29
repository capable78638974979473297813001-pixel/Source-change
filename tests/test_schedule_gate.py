import io
import json
import re
import tempfile
import unittest
import urllib.error
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

import support
from schedule_gate import EASTERN, commit_time, decide, last_capture, main, slot_start

UTC = timezone.utc
WORKFLOW = (support.ROOT / ".github" / "workflows" / "source-watch.yml").read_text()


def eastern(*parts):
    return datetime(*parts, tzinfo=ZoneInfo("America/New_York"))


class DecideTests(unittest.TestCase):
    def test_summer_primary_trigger_runs_at_four_am_edt(self):
        now = datetime(2026, 7, 15, 8, 0, tzinfo=UTC)
        run, _, due = decide("schedule", now)
        self.assertTrue(run)
        self.assertEqual(due.astimezone(UTC), now)

    def test_winter_trigger_at_08_utc_is_three_am_est_and_skips_then_09_utc_runs(self):
        self.assertFalse(decide("schedule", datetime(2026, 1, 15, 8, 0, tzinfo=UTC))[0])
        run, _, due = decide("schedule", datetime(2026, 1, 15, 9, 0, tzinfo=UTC))
        self.assertTrue(run)
        self.assertEqual(due.astimezone(UTC), datetime(2026, 1, 15, 9, 0, tzinfo=UTC))

    def test_second_primary_trigger_skips_after_the_first_captured(self):
        done = datetime(2026, 7, 15, 8, 25, tzinfo=UTC)
        run, reason, _ = decide("schedule", datetime(2026, 7, 15, 9, 0, tzinfo=UTC), done)
        self.assertFalse(run)
        self.assertIn("already finished", reason)

    def test_late_trigger_still_catches_up_when_nothing_ran_today(self):
        now = datetime(2026, 11, 28, 17, 21, tzinfo=UTC)
        run, _, due = decide("schedule", now, last_capture=datetime(2026, 11, 27, 9, 30, tzinfo=UTC))
        self.assertTrue(run)
        self.assertEqual(due.astimezone(EASTERN), eastern(2026, 11, 28, 4))

    def test_manual_run_before_four_does_not_count_as_todays_capture(self):
        early_manual = eastern(2026, 11, 28, 1, 0)
        run, _, _ = decide("schedule", eastern(2026, 11, 28, 4, 5), early_manual)
        self.assertTrue(run)

    def test_manual_and_forced_runs_always_run(self):
        now = eastern(2026, 11, 28, 2, 0)
        self.assertTrue(decide("workflow_dispatch", now, now)[0])
        self.assertTrue(decide("repository_dispatch", now, now, force=True)[0])
        self.assertTrue(decide("push", now, now)[0])

    def test_external_dispatch_is_gated_like_a_schedule(self):
        done = eastern(2026, 11, 28, 4, 30)
        self.assertFalse(decide("repository_dispatch", eastern(2026, 11, 28, 6, 0), done)[0])
        self.assertTrue(decide("repository_dispatch", eastern(2026, 11, 28, 6, 0), None)[0])

    def test_spring_forward_and_fall_back_days(self):
        spring = date(2026, 3, 8)
        fall = date(2026, 11, 1)
        for day in (spring, fall):
            due = slot_start(datetime(day.year, day.month, day.day, 15, tzinfo=UTC))
            self.assertEqual((due.hour, due.minute), (4, 0))
        self.assertEqual(slot_start(datetime(2026, 3, 8, 12, tzinfo=UTC)).astimezone(UTC).hour, 8)
        self.assertEqual(slot_start(datetime(2026, 11, 1, 12, tzinfo=UTC)).astimezone(UTC).hour, 9)

    def test_every_day_of_the_year_exactly_one_primary_cron_is_the_four_am_slot(self):
        primary = {(int(m[2]), int(m[1])) for m in re.finditer(r"- cron: '(\d+) (\d+) \* \* \*'", WORKFLOW)
                   if m[1] == "0" and int(m[2]) in (8, 9)}
        self.assertEqual(primary, {(8, 0), (9, 0)})
        day = date(2026, 1, 1)
        while day.year == 2026:
            at_four = 0
            for hour, minute in primary:
                trigger = datetime(day.year, day.month, day.day, hour, minute, tzinfo=UTC)
                local = trigger.astimezone(EASTERN)
                if local.hour == 4 and local.minute == 0:
                    at_four += 1
                    self.assertTrue(decide("schedule", trigger)[0], day)
            self.assertEqual(at_four, 1, day)
            day += timedelta(days=1)


class WorkflowTests(unittest.TestCase):
    def test_schedule_is_utc_only_and_gated(self):
        self.assertNotIn("timezone:", WORKFLOW)
        self.assertIn("repository_dispatch", WORKFLOW)
        self.assertIn("workflow_dispatch", WORKFLOW)
        self.assertIn("needs.gate.outputs.run == 'true'", WORKFLOW)
        self.assertIn("scripts/schedule_gate.py", WORKFLOW)
        self.assertRegex(WORKFLOW, r"cancel-in-progress: false")
        catch_up = re.findall(r"- cron: '30 (\d+) \* \* \*'", WORKFLOW)
        self.assertGreaterEqual(len(catch_up), 4)
        self.assertTrue(all(10 <= int(hour) <= 23 for hour in catch_up))

    def test_capture_history_is_saved_with_the_retrying_batcher(self):
        self.assertIn("bash scripts/state.sh save", WORKFLOW)
        state = (support.ROOT / "scripts" / "state.sh").read_text()
        self.assertIn("state_push.py", state)

    def test_test_workflow_exists_and_runs_discovery(self):
        tests = (support.ROOT / ".github" / "workflows" / "tests.yml").read_text()
        self.assertIn("unittest discover", tests)
        self.assertIn("pull_request", tests)


class FakeResponse(io.BytesIO):
    def __enter__(self):
        return self

    def __exit__(self, *_):
        return False


def commits(date_text):
    return FakeResponse(json.dumps([{"commit": {"committer": {"date": date_text}}}]).encode())


class LookupTests(unittest.TestCase):
    def test_commit_time_parses_and_handles_missing_branch(self):
        when = commit_time("o/r", "watch-history", "t", lambda request, timeout: commits("2026-11-28T13:05:00Z"))
        self.assertEqual(when, datetime(2026, 11, 28, 13, 5, tzinfo=UTC))

        def missing(request, timeout):
            raise urllib.error.HTTPError(request.full_url, 404, "nf", {}, None)

        self.assertIsNone(commit_time("o/r", "watch-history", "t", missing))
        self.assertIsNone(commit_time("o/r", "b", "t", lambda request, timeout: FakeResponse(b"[]")))

    def test_last_capture_is_the_newest_across_state_branches(self):
        answers = {"watch-history": "2026-11-27T10:00:00Z", "watch-encrypted-history": "2026-11-28T13:05:00Z"}

        def opener(request, timeout):
            for branch, value in answers.items():
                if f"sha={branch}&" in request.full_url:
                    return commits(value)
            raise urllib.error.HTTPError(request.full_url, 404, "nf", {}, None)

        self.assertEqual(last_capture("o/r", "t", opener), datetime(2026, 11, 28, 13, 5, tzinfo=UTC))

    def run_main(self, event, now, opener, extra=None):
        with tempfile.TemporaryDirectory() as folder:
            output = Path(folder) / "out"
            environ = {"GITHUB_OUTPUT": str(output), "GITHUB_REPOSITORY": "o/r", "GITHUB_TOKEN": "t", **(extra or {})}
            main(["--event", event], environ=environ, now=now, opener=opener)
            return dict(line.split("=", 1) for line in output.read_text().splitlines())

    def test_main_writes_outputs_and_skips_when_done(self):
        now = datetime(2026, 11, 28, 9, 30, tzinfo=UTC)
        outputs = self.run_main("schedule", now, lambda request, timeout: commits("2026-11-28T09:10:00Z"))
        self.assertEqual(outputs["run"], "false")
        self.assertEqual(outputs["scheduled_for"], "2026-11-28T09:00:00+00:00")

    def test_main_runs_when_the_state_lookup_fails(self):
        def broken(request, timeout):
            raise urllib.error.URLError("network down")

        outputs = self.run_main("schedule", datetime(2026, 11, 28, 9, 30, tzinfo=UTC), broken)
        self.assertEqual(outputs["run"], "true")

    def test_main_manual_run_does_not_consult_github(self):
        def forbidden(request, timeout):
            raise AssertionError("manual runs must not call the API")

        outputs = self.run_main("workflow_dispatch", datetime(2026, 11, 28, 2, 0, tzinfo=UTC), forbidden)
        self.assertEqual(outputs["run"], "true")


if __name__ == "__main__":
    unittest.main()
