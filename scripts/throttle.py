"""Per-host politeness: spacing with jitter, bounded concurrency, adaptive slow-down, Retry-After."""

import asyncio
import random
import time
from collections import defaultdict
from contextlib import asynccontextmanager
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime

SLOW_HOSTS = {
    "justia.com": 4.0,
    "amlegal.com": 4.0,
    "municode.com": 4.0,
    "findlaw.com": 4.0,
    "legalconsumer.com": 4.0,
}
RETRY_AFTER_CAP = 120.0


def parse_retry_after(value, now=None):
    """Seconds to wait from a Retry-After header (delta-seconds or HTTP-date), or None."""
    if not value:
        return None
    value = value.strip()
    if value.isdigit():
        return min(float(value), RETRY_AFTER_CAP)
    try:
        when = parsedate_to_datetime(value)
    except (TypeError, ValueError):
        return None
    if when.tzinfo is None:
        when = when.replace(tzinfo=timezone.utc)
    now = now or datetime.now(timezone.utc)
    return max(0.0, min((when - now).total_seconds(), RETRY_AFTER_CAP))


def backoff_delay(attempt, retry_after=None, base=2.0, cap=60.0, rng=random.random):
    """Exponential backoff with jitter. A server's Retry-After is a floor, never ignored."""
    delay = min(cap, base * (2 ** attempt))
    delay = delay * (0.5 + rng() / 2)
    if retry_after is not None:
        delay = max(delay, retry_after)
    return delay


class HostThrottle:
    """Reserves request slots per host so bursts never hit one agency site.

    Each host gets at most `concurrency` requests in flight, and successive requests are
    spaced by the host's delay plus random jitter. A throttling or blocking response doubles
    that host's delay (up to `max_delay`) and honours Retry-After; successes ease it back.
    """

    def __init__(self, min_delay=1.0, jitter=0.6, concurrency=2, max_delay=30.0,
                 host_delays=None, clock=time.monotonic, sleep=asyncio.sleep, rng=random.random):
        self.min_delay = min_delay
        self.jitter = jitter
        self.concurrency = concurrency
        self.max_delay = max_delay
        self.host_delays = dict(SLOW_HOSTS if host_delays is None else host_delays)
        self.clock = clock
        self.sleep = sleep
        self.rng = rng
        self.slots = {}
        self.next_slot = defaultdict(float)
        self.delay = {}
        self.cooldown = defaultdict(float)

    def base_delay(self, host):
        for suffix, delay in self.host_delays.items():
            if host == suffix or host.endswith("." + suffix):
                return max(delay, self.min_delay)
        return self.min_delay

    def current_delay(self, host):
        return self.delay.get(host, self.base_delay(host))

    def reserve(self, host):
        """Return how long the caller must wait, and book the slot after it."""
        now = self.clock()
        slot = max(now, self.next_slot[host], self.cooldown[host])
        self.next_slot[host] = slot + self.current_delay(host) + self.jitter * self.rng()
        return slot - now

    @asynccontextmanager
    async def request(self, host):
        semaphore = self.slots.setdefault(host, asyncio.Semaphore(self.concurrency))
        async with semaphore:
            wait = self.reserve(host)
            if wait > 0:
                await self.sleep(wait)
            yield

    def penalize(self, host, retry_after=None):
        self.delay[host] = min(self.max_delay, self.current_delay(host) * 2)
        if retry_after:
            self.cooldown[host] = max(self.cooldown[host], self.clock() + retry_after)

    def reward(self, host):
        base = self.base_delay(host)
        if host in self.delay:
            self.delay[host] = max(base, self.delay[host] * 0.75)
            if self.delay[host] <= base:
                del self.delay[host]

    def cool_down(self):
        """Forget every slow-down and Retry-After pause, e.g. before a second try at failed hosts."""
        self.delay.clear()
        self.cooldown.clear()
        self.next_slot.clear()
