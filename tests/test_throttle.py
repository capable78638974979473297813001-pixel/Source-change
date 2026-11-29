import asyncio
import unittest
from datetime import datetime, timedelta, timezone

import support
from throttle import HostThrottle, backoff_delay, parse_retry_after


class FakeClock:
    def __init__(self):
        self.now = 1000.0
        self.sleeps = []

    def __call__(self):
        return self.now

    async def sleep(self, seconds):
        self.sleeps.append(seconds)
        self.now += seconds


class RetryAfterTests(unittest.TestCase):
    def test_seconds_and_dates_and_garbage(self):
        self.assertEqual(parse_retry_after("7"), 7.0)
        self.assertEqual(parse_retry_after(" 30 "), 30.0)
        self.assertEqual(parse_retry_after("100000"), 120.0)
        self.assertIsNone(parse_retry_after(None))
        self.assertIsNone(parse_retry_after("soon"))
        now = datetime(2026, 11, 28, 9, 0, tzinfo=timezone.utc)
        later = (now + timedelta(seconds=45)).strftime("%a, %d %b %Y %H:%M:%S GMT")
        self.assertAlmostEqual(parse_retry_after(later, now=now), 45.0, delta=1)
        past = (now - timedelta(minutes=5)).strftime("%a, %d %b %Y %H:%M:%S GMT")
        self.assertEqual(parse_retry_after(past, now=now), 0.0)

    def test_backoff_grows_has_jitter_and_respects_retry_after(self):
        first = backoff_delay(0, rng=lambda: 1.0)
        third = backoff_delay(2, rng=lambda: 1.0)
        self.assertEqual(first, 2.0)
        self.assertEqual(third, 8.0)
        self.assertEqual(backoff_delay(0, rng=lambda: 0.0), 1.0)
        self.assertEqual(backoff_delay(20, rng=lambda: 1.0), 60.0)
        self.assertEqual(backoff_delay(0, retry_after=45, rng=lambda: 1.0), 45)


class HostThrottleTests(unittest.TestCase):
    def make(self, **options):
        clock = FakeClock()
        options.setdefault("jitter", 0)
        return clock, HostThrottle(clock=clock, sleep=clock.sleep, rng=lambda: 0.0, **options)

    def test_requests_to_one_host_are_spaced_and_other_hosts_are_not_delayed(self):
        clock, throttle = self.make(min_delay=2.0, concurrency=1, host_delays={})

        async def scenario():
            for _ in range(3):
                async with throttle.request("agency.gov"):
                    pass
            async with throttle.request("other.gov"):
                pass

        support.run(scenario())
        self.assertEqual(clock.sleeps, [2.0, 2.0])

    def test_jitter_is_added_to_the_spacing(self):
        clock = FakeClock()
        throttle = HostThrottle(min_delay=1.0, jitter=1.0, concurrency=1, host_delays={},
                                clock=clock, sleep=clock.sleep, rng=lambda: 0.5)

        async def scenario():
            for _ in range(2):
                async with throttle.request("a.gov"):
                    pass

        support.run(scenario())
        self.assertEqual(clock.sleeps, [1.5])

    def test_concurrency_per_host_is_bounded(self):
        clock, throttle = self.make(min_delay=0.0, concurrency=2, host_delays={})
        running, peak = 0, 0

        async def work():
            nonlocal running, peak
            async with throttle.request("a.gov"):
                running += 1
                peak = max(peak, running)
                await asyncio.sleep(0.01)
                running -= 1

        async def scenario():
            await asyncio.gather(*(work() for _ in range(8)))

        support.run(scenario())
        self.assertEqual(peak, 2)

    def test_slow_hosts_get_longer_spacing_by_suffix(self):
        _, throttle = self.make(min_delay=1.0)
        self.assertEqual(throttle.base_delay("law.justia.com"), 4.0)
        self.assertEqual(throttle.base_delay("justia.com"), 4.0)
        self.assertEqual(throttle.base_delay("notjustia.com"), 1.0)
        self.assertEqual(throttle.base_delay("www.irs.gov"), 1.0)

    def test_penalty_doubles_delay_caps_it_and_reward_eases_it(self):
        _, throttle = self.make(min_delay=1.0, max_delay=5.0, host_delays={})
        throttle.penalize("a.gov")
        self.assertEqual(throttle.current_delay("a.gov"), 2.0)
        throttle.penalize("a.gov")
        throttle.penalize("a.gov")
        self.assertEqual(throttle.current_delay("a.gov"), 5.0)
        for _ in range(20):
            throttle.reward("a.gov")
        self.assertEqual(throttle.current_delay("a.gov"), 1.0)

    def test_retry_after_pauses_the_whole_host(self):
        clock, throttle = self.make(min_delay=0.5, host_delays={})
        throttle.penalize("a.gov", retry_after=30)

        async def scenario():
            async with throttle.request("a.gov"):
                pass

        support.run(scenario())
        self.assertGreaterEqual(clock.sleeps[0], 30)


class CoolDownTests(unittest.TestCase):
    def test_cool_down_forgets_slow_downs_and_retry_after_pauses(self):
        throttle = HostThrottle(min_delay=1.0, jitter=0, host_delays={})
        throttle.penalize("agency.gov", retry_after=90)
        self.assertEqual(throttle.current_delay("agency.gov"), 2.0)
        throttle.cool_down()
        self.assertEqual(throttle.current_delay("agency.gov"), 1.0)
        self.assertEqual(throttle.cooldown["agency.gov"], 0)


if __name__ == "__main__":
    unittest.main()
