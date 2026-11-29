import asyncio
import json
import socket
import unittest
from unittest import mock

import httpx

import support
import capture
from capture import BROWSER_HEADERS, USER_AGENT, Capture, PublicResolver, check_response, headers_map
from failures import FetchError
from throttle import HostThrottle

PUBLIC = [(socket.AF_INET, socket.SOCK_STREAM, 6, "", ("93.184.216.34", 0))]
PRIVATE = [(socket.AF_INET, socket.SOCK_STREAM, 6, "", ("10.0.0.5", 0))]


class OpenResolver:
    """Treats every host as public; tests exercise fetching, not DNS."""

    def __init__(self, blocked=None):
        self.blocked = blocked or {}

    async def check(self, host):
        return self.blocked.get(host)

    def close(self):
        pass


def fast_throttle():
    async def no_sleep(_):
        return None

    return HostThrottle(min_delay=0, jitter=0, host_delays={}, sleep=no_sleep)


def make_capture(handler, resolver=None, attempts=3, sleeps=None):
    async def sleep(seconds):
        if sleeps is not None:
            sleeps.append(seconds)

    return Capture(
        0, 4, throttle=fast_throttle(), transport=httpx.MockTransport(handler),
        resolver=resolver or OpenResolver(), proxy="", http_attempts=attempts, sleep=sleep,
    )


async def fetch(handler, url="https://agency.gov/page", **options):
    source = options.pop("source", {"url": url})
    async with make_capture(handler, **options) as client:
        return await client.fetch(source)


HTML = b"<html><head><title>Rates</title></head><body><a href='/rates.pdf'>Rates</a><a href='/about'>About</a></body></html>"


class ResolverTests(unittest.TestCase):
    def test_public_private_and_literal_addresses(self):
        async def scenario():
            lookups = {"ok.gov": PUBLIC, "internal.gov": PRIVATE}
            resolver = PublicResolver(lookup=lambda host: lookups[host], pause=0)
            self.assertIsNone(await resolver.check("ok.gov"))
            self.assertEqual(await resolver.check("internal.gov"), "non_public")
            self.assertEqual(await resolver.check("127.0.0.1"), "non_public")
            self.assertIsNone(await resolver.check("93.184.216.34"))
            resolver.close()

        support.run(scenario())

    def test_a_slow_or_failing_lookup_is_retried_and_not_remembered(self):
        calls = []

        def lookup(host):
            calls.append(host)
            if len(calls) < 3:
                raise socket.gaierror(socket.EAI_AGAIN, "temporary failure")
            return PUBLIC

        async def scenario():
            resolver = PublicResolver(lookup=lookup, pause=0)
            self.assertIsNone(await resolver.check("www.irs.gov"))
            self.assertEqual(len(calls), 3)
            self.assertIsNone(await resolver.check("www.irs.gov"))
            self.assertEqual(len(calls), 3)
            resolver.close()

        support.run(scenario())

    def test_exhausted_temporary_failures_are_not_cached_so_a_later_check_can_succeed(self):
        state = {"fail": True}

        def lookup(host):
            if state["fail"]:
                raise socket.gaierror(socket.EAI_AGAIN, "temporary failure")
            return PUBLIC

        async def scenario():
            resolver = PublicResolver(lookup=lookup, attempts=2, pause=0)
            self.assertEqual(await resolver.check("www.dol.gov"), "dns")
            state["fail"] = False
            self.assertIsNone(await resolver.check("www.dol.gov"))
            resolver.close()

        support.run(scenario())

    def test_nonexistent_hosts_are_final(self):
        calls = []

        def lookup(host):
            calls.append(host)
            raise socket.gaierror(socket.EAI_NONAME, "unknown")

        async def scenario():
            resolver = PublicResolver(lookup=lookup, attempts=3, pause=0)
            self.assertEqual(await resolver.check("gone.gov"), "dns")
            count = len(calls)
            self.assertEqual(await resolver.check("gone.gov"), "dns")
            self.assertEqual(len(calls), count)
            resolver.close()

        support.run(scenario())

    def test_a_burst_of_lookups_does_not_time_out_each_other(self):
        import time

        def lookup(host):
            time.sleep(0.05)
            return PUBLIC

        async def scenario():
            resolver = PublicResolver(lookup=lookup, timeout=2, workers=32, pause=0)
            results = await asyncio.gather(*(resolver.check(f"host{n}.gov") for n in range(200)))
            resolver.close()
            return results

        self.assertEqual(set(support.run(scenario())), {None})


class HeaderTests(unittest.TestCase):
    def test_requests_look_like_a_desktop_browser_not_a_monitor(self):
        seen = {}

        def handler(request):
            seen.update(request.headers)
            return httpx.Response(200, content=HTML, headers={"content-type": "text/html"})

        result = support.run(fetch(handler))
        self.assertIsNone(result.error)
        self.assertEqual(seen["user-agent"], USER_AGENT)
        self.assertNotIn("monitor", seen["user-agent"].lower())
        self.assertIn("Chrome/", seen["user-agent"])
        for name in ("accept", "accept-language", "sec-fetch-mode", "upgrade-insecure-requests", "sec-ch-ua"):
            self.assertIn(name, seen)
        self.assertEqual(BROWSER_HEADERS["Sec-Fetch-Dest"], "document")

    def test_documents_are_discovered_from_html(self):
        def handler(request):
            return httpx.Response(200, content=HTML, headers={"content-type": "text/html"})

        result = support.run(fetch(handler))
        self.assertEqual(result.documents, {"https://agency.gov/rates.pdf"})
        self.assertEqual(result.via, "http")
        self.assertEqual(result.layers["body"], HTML)

    def test_secret_headers_are_stored_as_hashes(self):
        stored = headers_map([("Set-Cookie", "session=abc"), ("Content-Type", "text/html")])
        self.assertTrue(stored["set-cookie"][0].startswith("sha256:"))
        self.assertNotIn("abc", json.dumps(stored))


class RetryTests(unittest.TestCase):
    def test_429_honours_retry_after_then_succeeds(self):
        calls = []
        sleeps = []

        def handler(request):
            calls.append(1)
            if len(calls) == 1:
                return httpx.Response(429, headers={"retry-after": "37"})
            return httpx.Response(200, content=HTML, headers={"content-type": "text/html"})

        result = support.run(fetch(handler, sleeps=sleeps))
        self.assertIsNone(result.error)
        self.assertEqual(result.attempts, 2)
        self.assertEqual(len(sleeps), 1)
        self.assertGreaterEqual(sleeps[0], 37)

    def test_5xx_is_retried_with_growing_backoff_then_reported(self):
        sleeps = []
        calls = []

        def handler(request):
            calls.append(1)
            return httpx.Response(503)

        result = support.run(fetch(handler, sleeps=sleeps, attempts=3))
        self.assertEqual(len(calls), 3)
        self.assertEqual((result.error, result.failure), ("HTTP 503", "server_error"))
        self.assertEqual(len(sleeps), 2)
        self.assertGreater(sleeps[1], sleeps[0] * 0.9)

    def test_connection_drops_are_retried(self):
        calls = []

        def handler(request):
            calls.append(1)
            if len(calls) < 2:
                raise httpx.RemoteProtocolError("Server disconnected without sending a response.")
            return httpx.Response(200, content=HTML, headers={"content-type": "text/html"})

        result = support.run(fetch(handler))
        self.assertIsNone(result.error)
        self.assertEqual(len(calls), 2)

    def test_403_and_404_are_not_retried_and_are_categorised(self):
        for status, kind in ((403, "blocked"), (404, "not_found"), (410, "not_found"), (401, "blocked")):
            calls = []

            def handler(request):
                calls.append(1)
                return httpx.Response(status)

            result = support.run(fetch(handler))
            # A refusal is retried once after visiting the site front page; a dead link is not.
            self.assertEqual(len(calls), 3 if kind == "blocked" else 1, status)
            self.assertEqual((result.failure, result.error), (kind, f"HTTP {status}"))

    def test_rate_limiting_slows_the_host_down(self):
        async def no_sleep(_):
            return None

        throttle = HostThrottle(min_delay=1.0, jitter=0, host_delays={}, sleep=no_sleep)

        def handler(request):
            return httpx.Response(429, headers={"retry-after": "5"})

        async def scenario():
            client = Capture(0, 2, throttle=throttle, transport=httpx.MockTransport(handler), resolver=OpenResolver(),
                             proxy="", http_attempts=1)
            async with client:
                await client.fetch({"url": "https://agency.gov/a"})

        support.run(scenario())
        self.assertEqual(throttle.current_delay("agency.gov"), 2.0)
        self.assertGreater(throttle.cooldown["agency.gov"], 0)


class ResponseTests(unittest.TestCase):
    def test_bot_challenge_pages_and_empty_bodies_are_failures(self):
        def challenge(request):
            return httpx.Response(200, content=b"<html><title>Just a moment...</title></html>", headers={"content-type": "text/html"})

        result = support.run(fetch(challenge))
        self.assertEqual(result.failure, "blocked")
        result = support.run(fetch(lambda request: httpx.Response(200, content=b"")))
        self.assertEqual(result.failure, "empty")
        with self.assertRaises(FetchError):
            check_response(200, {"cf-mitigated": "challenge"}, b"<html>x</html>")

    def test_redirects_are_followed_and_recorded(self):
        def handler(request):
            if request.url.path == "/old":
                return httpx.Response(301, headers={"location": "https://agency.gov/new"})
            return httpx.Response(200, content=HTML, headers={"content-type": "text/html"})

        result = support.run(fetch(handler, url="https://agency.gov/old"))
        self.assertIsNone(result.error)
        self.assertEqual(result.wire["url"], "https://agency.gov/new")
        self.assertEqual(result.wire["redirects"][0]["status"], 301)

    def test_redirect_to_a_private_host_is_refused(self):
        def handler(request):
            return httpx.Response(302, headers={"location": "https://intranet.agency.gov/secret"})

        result = support.run(fetch(handler, resolver=OpenResolver({"intranet.agency.gov": "non_public"})))
        self.assertEqual(result.failure, "non_public")

    def test_redirect_loops_are_reported(self):
        def handler(request):
            return httpx.Response(302, headers={"location": "https://agency.gov/loop"})

        result = support.run(fetch(handler))
        self.assertEqual(result.failure, "redirect")

    def test_dns_and_non_public_failures_are_distinct(self):
        result = support.run(fetch(lambda r: httpx.Response(200, content=b"x"), resolver=OpenResolver({"agency.gov": "dns"})))
        self.assertEqual(result.failure, "dns")
        result = support.run(fetch(lambda r: httpx.Response(200, content=b"x"), resolver=OpenResolver({"agency.gov": "non_public"})))
        self.assertEqual(result.failure, "non_public")
        result = support.run(fetch(lambda r: httpx.Response(200, content=b"x"), url="https://localhost:8080/x"))
        self.assertEqual(result.failure, "non_public")

    def test_oversized_documents_keep_a_fingerprint_instead_of_failing(self):
        data = b"A" * 5000

        def handler(request):
            return httpx.Response(200, content=data, headers={"content-type": "application/pdf"})

        with mock.patch.object(capture, "MAX_BYTES", 1000):
            first = support.run(fetch(handler))
            changed = support.run(fetch(lambda r: httpx.Response(200, content=b"B" * 5000, headers={"content-type": "application/pdf"})))
        self.assertIsNone(first.error)
        self.assertTrue(first.layers["body"].startswith(b"OVERSIZED DOCUMENT"))
        self.assertNotEqual(first.layers["body"], changed.layers["body"])
        self.assertTrue(any("fingerprint" in notice for notice in first.notices))

    def test_unbounded_documents_fail_as_too_large(self):
        with mock.patch.object(capture, "MAX_BYTES", 10), mock.patch.object(capture, "HASH_ONLY_LIMIT", 100):
            result = support.run(fetch(lambda r: httpx.Response(200, content=b"A" * 500)))
        self.assertEqual(result.failure, "too_large")

    def test_placeholders_need_credentials(self):
        result = support.run(fetch(lambda r: httpx.Response(200, content=b"x"), url="https://agency.gov/api?key={KEY}"))
        self.assertEqual(result.failure, "credentials")
        with mock.patch.dict("os.environ", {}, clear=False):
            import os
            os.environ.pop("NYSENATE_API_KEY", None)
            result = support.run(fetch(lambda r: httpx.Response(200, content=b"x"),
                                       url="https://legislation.nysenate.gov/api/3/laws/ELN?key={env:NYSENATE_API_KEY}"))
        self.assertEqual((result.failure, result.error), ("credentials", "official API requires NYSENATE_API_KEY"))

    def test_api_key_is_redacted_from_results(self):
        def handler(request):
            return httpx.Response(200, content=b'{"echo": "s3cret/key"}', headers={"content-type": "application/json"})

        with mock.patch.dict("os.environ", {"NYSENATE_API_KEY": "s3cret/key"}):
            result = support.run(fetch(
                handler, url="https://legislation.nysenate.gov/api/3/laws/ELN?key={env:NYSENATE_API_KEY}"))
        self.assertIsNone(result.error)
        self.assertNotIn(b"s3cret", result.layers["body"])
        self.assertNotIn("s3cret", json.dumps(result.wire))

    def test_credentialed_requests_never_follow_redirects_off_host(self):
        def handler(request):
            return httpx.Response(302, headers={"location": "https://evil.example.com/steal"})

        with mock.patch.dict("os.environ", {"NYSENATE_API_KEY": "k"}):
            result = support.run(fetch(
                handler, url="https://legislation.nysenate.gov/api/3/laws/ELN?key={env:NYSENATE_API_KEY}"))
        self.assertEqual(result.failure, "credentials")


class ConcurrencyTests(unittest.TestCase):
    def test_per_host_spacing_applies_to_real_fetches(self):
        stamps = []
        clock = {"now": 0.0}

        async def sleep(seconds):
            clock["now"] += seconds

        throttle = HostThrottle(min_delay=2.0, jitter=0, concurrency=1, host_delays={},
                                clock=lambda: clock["now"], sleep=sleep, rng=lambda: 0)

        def handler(request):
            stamps.append(clock["now"])
            return httpx.Response(200, content=HTML, headers={"content-type": "text/html"})

        async def scenario():
            client = Capture(0, 4, throttle=throttle, transport=httpx.MockTransport(handler), resolver=OpenResolver(), proxy="")
            async with client:
                await asyncio.gather(*(client.fetch({"url": f"https://agency.gov/{n}"}) for n in range(4)))
                await client.fetch({"url": "https://other.gov/x"})

        support.run(scenario())
        self.assertEqual(stamps[:4], [0.0, 2.0, 4.0, 6.0])
        self.assertEqual(stamps[4], 6.0)


if __name__ == "__main__":
    unittest.main()
