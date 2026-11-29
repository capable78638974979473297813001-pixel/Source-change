"""Chrome-impersonating HTTP, httpx fallback, warm-up retry and certificate chain completion."""

import asyncio
import unittest
from contextlib import asynccontextmanager
from unittest import mock

import httpx

import support
import capture
from capture import Capture
from test_capture import HTML, OpenResolver, fast_throttle

PAGE_HEADERS = {"content-type": "text/html"}


class FakeHeaders:
    def __init__(self, headers):
        self.headers = headers

    def multi_items(self):
        return list(self.headers.items())


class FakeResponse:
    def __init__(self, status, headers, body):
        self.status_code = status
        self.headers = FakeHeaders(headers)
        self.body = body

    async def aiter_content(self):
        for start in range(0, len(self.body), 4096):
            yield self.body[start:start + 4096]


class FakeCurl:
    """Stands in for curl_cffi's AsyncSession; `handler(url, options)` returns (status, headers, body)."""

    def __init__(self, handler):
        self.handler = handler
        self.calls = []

    @asynccontextmanager
    async def stream(self, method, url, **options):
        self.calls.append((url, options))
        status, headers, body = self.handler(url, options)
        yield FakeResponse(status, headers, body)

    async def close(self):
        pass


def make(curl, handler=None, sleeps=None, **options):
    transport = httpx.MockTransport(handler) if handler else None

    async def sleep(seconds):
        if sleeps is not None:
            sleeps.append(seconds)

    return Capture(
        0, 4, throttle=fast_throttle(), resolver=OpenResolver(), proxy="", sleep=sleep, curl_session=curl,
        transport=transport, **options,
    )


async def fetch(client, url="https://agency.gov/rates/page", source=None):
    async with client:
        return await client.fetch(source or {"url": url})


class EngineOrderTests(unittest.TestCase):
    def test_curl_is_the_first_engine_and_httpx_is_not_asked_when_it_succeeds(self):
        curl = FakeCurl(lambda url, options: (200, PAGE_HEADERS, HTML))
        asked = []
        result = support.run(fetch(make(curl, lambda request: asked.append(request) or httpx.Response(500))))
        self.assertIsNone(result.error)
        self.assertEqual(result.layers["body"], HTML)
        self.assertEqual(len(curl.calls), 1)
        self.assertEqual(asked, [])
        self.assertIs(curl.calls[0][1]["allow_redirects"], False)

    def test_a_blocked_fingerprint_rotates_to_the_next_browser_profile_and_the_winner_is_remembered(self):
        def handler(url, options):
            profile = options["impersonate"]
            return (200, PAGE_HEADERS, HTML) if profile == "chrome131" else (403, {}, b"Access denied")

        curl = FakeCurl(handler)
        client = make(curl)
        async def scenario():
            async with client:
                first = await client.fetch({"url": "https://agency.gov/a"})
                before = len(curl.calls)
                second = await client.fetch({"url": "https://agency.gov/b"})
                return first, second, before
        first, second, before = support.run(scenario())
        self.assertIsNone(first.error)
        profiles = [options["impersonate"] for url, options in curl.calls if url == "https://agency.gov/a"]
        self.assertEqual(profiles[:2], ["chrome", "chrome"])  # first profile gets the warm-up retry
        self.assertIn("chrome131", profiles)
        self.assertLess(profiles.index("edge"), profiles.index("chrome131"))
        self.assertIsNone(second.error)
        later = [options["impersonate"] for url, options in curl.calls[before:] if url == "https://agency.gov/b"]
        self.assertEqual(later, ["chrome131"])

    def test_blocked_is_reported_when_every_profile_and_httpx_are_refused(self):
        curl = FakeCurl(lambda url, options: (403, {}, b"Access denied"))
        result = support.run(fetch(make(curl, lambda request: httpx.Response(403))))
        self.assertEqual(result.failure, "blocked")
        used = {options["impersonate"] for _, options in curl.calls}
        self.assertEqual(used, set(capture.CURL_PROFILES))

    def test_transient_errors_are_not_retried_on_every_profile(self):
        curl = FakeCurl(lambda url, options: (503, {}, b""))
        result = support.run(fetch(make(curl, lambda request: httpx.Response(503), http_attempts=3)))
        self.assertEqual(result.failure, "server_error")
        by_profile = {}
        for url, options in curl.calls:
            if url.endswith("/rates/page"):
                by_profile[options["impersonate"]] = by_profile.get(options["impersonate"], 0) + 1
        self.assertEqual(by_profile["chrome"], 3)
        self.assertEqual({count for profile, count in by_profile.items() if profile != "chrome"}, {1})

    def test_without_the_curl_wheel_or_with_an_injected_transport_only_httpx_is_used(self):
        client = Capture(0, 1, resolver=OpenResolver(), transport=httpx.MockTransport(lambda r: httpx.Response(200)))
        self.assertEqual(client.engines(), ["httpx"])
        with mock.patch.object(capture, "curl_requests", None):
            self.assertEqual(Capture(0, 1, resolver=OpenResolver()).engines(), ["httpx"])
        self.assertEqual(Capture(0, 1, resolver=OpenResolver(), impersonate=False).engines(), ["httpx"])

    def test_a_connection_level_failure_in_curl_falls_back_to_httpx(self):
        def broken(url, options):
            raise OSError("curl: (92) HTTP/2 stream 1 was not closed cleanly")

        curl = FakeCurl(broken)
        client = Capture(0, 4, throttle=fast_throttle(), resolver=OpenResolver(), proxy="", curl_session=curl,
                         transport=None, sleep=lambda _: asyncio.sleep(0), http_attempts=1)
        client.client_for = lambda bundle: httpx.AsyncClient(transport=httpx.MockTransport(
            lambda request: httpx.Response(200, content=HTML, headers=PAGE_HEADERS)))
        result = support.run(fetch(client))
        self.assertIsNone(result.error)
        self.assertEqual(result.via, "http")

    def test_a_405_that_only_this_client_gets_is_retried_with_the_other_engine(self):
        curl = FakeCurl(lambda url, options: (405, {}, b""))
        client = Capture(0, 4, throttle=fast_throttle(), resolver=OpenResolver(), proxy="", curl_session=curl,
                         sleep=lambda _: asyncio.sleep(0), http_attempts=1)
        client.client_for = lambda bundle: httpx.AsyncClient(transport=httpx.MockTransport(
            lambda request: httpx.Response(200, content=HTML, headers=PAGE_HEADERS)))
        result = support.run(fetch(client))
        self.assertIsNone(result.error, result.error)
        self.assertEqual(result.layers["body"], HTML)


class RateBlockTests(unittest.TestCase):
    def test_a_profile_that_worked_earlier_waits_out_a_block_instead_of_rotating(self):
        state = {"blocked": 0}

        def handler(url, options):
            if url.endswith("/second"):
                state["blocked"] += 1
                if state["blocked"] <= 2:
                    return 403, {}, b"Access denied"
            return 200, PAGE_HEADERS, HTML

        sleeps, curl = [], FakeCurl(handler)
        client = make(curl, sleeps=sleeps)

        async def scenario():
            async with client:
                await client.fetch({"url": "https://agency.gov/first"})
                return await client.fetch({"url": "https://agency.gov/second"})

        result = support.run(scenario())
        self.assertIsNone(result.error)
        profiles = [options["impersonate"] for url, options in curl.calls if url.endswith("/second")]
        self.assertEqual(profiles, ["chrome", "chrome", "chrome"])
        self.assertEqual(sleeps[:2], [capture.FAVOURITE_COOLDOWN, capture.FAVOURITE_COOLDOWN * 2])

    def test_a_stubborn_host_stops_rotating_when_the_http_budget_is_spent(self):
        curl = FakeCurl(lambda url, options: (403, {}, b"Access denied"))
        client = make(curl)
        with mock.patch.object(capture, "HTTP_BUDGET", -1):
            result = support.run(fetch(client))
        self.assertEqual(result.failure, "blocked")
        self.assertEqual({options["impersonate"] for _, options in curl.calls}, {"chrome"})


class ChallengeTests(unittest.TestCase):
    def test_an_interactive_challenge_is_not_retried_with_other_profiles(self):
        curl = FakeCurl(lambda url, options: (403, {"cf-mitigated": "challenge"}, b"<title>Just a moment...</title>"))
        result = support.run(fetch(make(curl, lambda request: httpx.Response(403))))
        self.assertEqual(result.failure, "blocked")
        self.assertEqual(len(curl.calls), 1)


class UnreachableHostTests(unittest.TestCase):
    def test_a_host_that_keeps_timing_out_stops_costing_retries(self):
        def handler(url, options):
            raise TimeoutError("curl: (28) Connection timed out after 30001 milliseconds")

        curl = FakeCurl(handler)
        client = make(curl, http_attempts=4)

        async def scenario():
            async with client:
                for number in range(5):
                    await client.fetch({"url": f"https://slow.gov/{number}"})

        support.run(scenario())
        per_source = [sum(url.endswith(f"/{number}") for url, _ in curl.calls) for number in range(5)]
        self.assertEqual(per_source[:3], [4, 4, 4])
        self.assertEqual(per_source[3:], [1, 1])


class RenderedViewTests(unittest.TestCase):
    def fetch_with_browser(self, render, source=None):
        curl = FakeCurl(lambda url, options: (200, PAGE_HEADERS, HTML))
        client = make(curl)

        async def scenario():
            async with client:
                client.browser = object()
                try:
                    with mock.patch.object(Capture, "render", render):
                        return await client.fetch(source or {"url": "https://agency.gov/rates"})
                finally:
                    client.browser = None

        return support.run(scenario())

    def test_a_blocked_browser_does_not_make_a_readable_document_partial(self):
        async def render(self, url, source):
            from failures import FetchError
            raise FetchError("blocked", "bot challenge was not cleared")

        result = self.fetch_with_browser(render)
        self.assertIsNone(result.error)
        self.assertEqual(result.warnings, [])
        self.assertTrue(result.rendered_unavailable)
        self.assertTrue(any("rendered view unavailable" in notice for notice in result.notices))

    def test_an_incomplete_screenshot_is_a_notice_for_a_readable_document(self):
        async def render(self, url, source):
            return {"dom": b"<html></html>"}, {"headers": {}, "url": url}, ["rendered capture incomplete: screenshot timed out"], []

        result = self.fetch_with_browser(render)
        self.assertEqual(result.warnings, [])
        self.assertTrue(result.rendered_unavailable)
        self.assertIn("dom", result.layers)

    def test_a_form_download_the_browser_could_not_produce_is_still_partial(self):
        async def render(self, url, source):
            from failures import FetchError
            raise FetchError("blocked", "bot challenge was not cleared")

        result = self.fetch_with_browser(render, {"url": "https://agency.gov/form", "button": "download"})
        self.assertTrue(any(warning.startswith("browser:") for warning in result.warnings))


class WarmUpTests(unittest.TestCase):
    def test_a_refusal_is_retried_once_with_the_front_page_cookie_and_a_referer(self):
        def handler(url, options):
            referer = options["headers"].get("Referer")
            if url == "https://agency.gov/":
                return 200, PAGE_HEADERS, HTML
            return (200, PAGE_HEADERS, HTML) if referer == "https://agency.gov/" else (403, {}, b"denied")

        curl = FakeCurl(handler)
        result = support.run(fetch(make(curl)))
        self.assertIsNone(result.error)
        urls = [url for url, _ in curl.calls]
        self.assertEqual(urls, ["https://agency.gov/rates/page", "https://agency.gov/", "https://agency.gov/rates/page"])
        self.assertEqual(curl.calls[2][1]["headers"]["Sec-Fetch-Site"], "same-origin")

    def test_linked_documents_present_their_parent_page_as_the_referer(self):
        seen = []

        def handler(url, options):
            seen.append(options["headers"].get("Referer"))
            return 200, {"content-type": "application/pdf"}, b"%PDF-1.4 rates"

        source = {"url": "https://agency.gov/files/rates.pdf", "parents": ["https://agency.gov/rates"], "discover": False}
        result = support.run(fetch(make(FakeCurl(handler)), source=source))
        self.assertIsNone(result.error)
        self.assertEqual(seen, ["https://agency.gov/rates"])

    def test_the_front_page_is_visited_once_per_site_and_dead_links_are_not_warmed(self):
        curl = FakeCurl(lambda url, options: (404, {}, b"missing"))
        result = support.run(fetch(make(curl)))
        self.assertEqual(result.failure, "not_found")
        self.assertEqual(len(curl.calls), 1)  # no warm-up, and httpx is not asked about a dead link

    def test_credentialed_requests_are_never_warmed_up_or_given_a_referer(self):
        curl = FakeCurl(lambda url, options: (403, {}, b""))
        with mock.patch.dict("os.environ", {"NYSENATE_API_KEY": "k"}):
            result = support.run(fetch(
                make(curl), url="https://legislation.nysenate.gov/api/3/laws/ELN?key={env:NYSENATE_API_KEY}"))
        self.assertEqual(result.failure, "blocked")
        self.assertTrue(all("Referer" not in options["headers"] for _, options in curl.calls))


class PublicFallbackTests(unittest.TestCase):
    def test_new_york_senate_api_sources_fall_back_to_the_public_law_page_without_a_key(self):
        seen = []

        def handler(url, options):
            seen.append(url)
            return 200, PAGE_HEADERS, HTML

        api = "https://legislation.nysenate.gov/api/3/laws/LAB/651?key={env:NYSENATE_API_KEY}"
        with mock.patch.dict("os.environ", {}, clear=False) as env:
            env.pop("NYSENATE_API_KEY", None)
            result = support.run(fetch(make(FakeCurl(handler)), url=api))
        self.assertIsNone(result.error)
        self.assertEqual(seen[0], "https://www.nysenate.gov/legislation/laws/LAB/651")
        self.assertTrue(any("NYSENATE_API_KEY is not set" in notice for notice in result.notices))

    def test_with_a_key_the_api_is_used(self):
        seen = []

        def handler(url, options):
            seen.append(url)
            return 200, {"content-type": "application/json"}, b'{"ok": true}'

        api = "https://legislation.nysenate.gov/api/3/laws/LAB/651?key={env:NYSENATE_API_KEY}"
        with mock.patch.dict("os.environ", {"NYSENATE_API_KEY": "abc"}):
            result = support.run(fetch(make(FakeCurl(handler)), url=api))
        self.assertIsNone(result.error)
        self.assertEqual(seen, ["https://legislation.nysenate.gov/api/3/laws/LAB/651?key=abc"])


class CertificateChainTests(unittest.TestCase):
    def test_an_incomplete_chain_is_completed_once_and_verification_stays_on(self):
        class Chain:
            requests = []

            async def bundle(self, host, port=443):
                self.requests.append(host)
                return "/tmp/completed-chain.pem"

            def context(self, path):
                raise AssertionError("curl uses the bundle path directly")

            async def leaf(self, *_):
                raise AssertionError

        verify_options = []

        def handler(url, options):
            verify_options.append(options.get("verify"))
            if "verify" not in options:
                raise OSError("Failed to perform, curl: (60) SSL certificate OpenSSL verify result: "
                              "unable to get local issuer certificate (20)")
            return 200, PAGE_HEADERS, HTML

        chain = Chain()
        client = make(FakeCurl(handler), chain=chain)
        result = support.run(fetch(client, url="https://www.ilga.gov/"))
        self.assertIsNone(result.error, result.error)
        self.assertEqual(verify_options, [None, "/tmp/completed-chain.pem"])
        self.assertTrue(result.wire["chain_completed"])
        support.run(fetch(make(FakeCurl(handler), chain=chain), url="https://www.ilga.gov/other"))
        self.assertNotIn(False, [option is not False for option in verify_options])

    def test_a_chain_that_cannot_be_completed_is_reported_as_a_tls_failure(self):
        class Chain:
            async def bundle(self, host, port=443):
                return None

        def handler(url, options):
            raise OSError("curl: (60) SSL certificate OpenSSL verify result: unable to get local issuer certificate (20)")

        client = make(FakeCurl(handler), chain=Chain(), http_attempts=1)
        def refuse(request):
            raise httpx.ConnectError("[SSL: CERTIFICATE_VERIFY_FAILED] unable to get local issuer certificate")

        client.client_for = lambda bundle: httpx.AsyncClient(transport=httpx.MockTransport(refuse))
        result = support.run(fetch(client, url="https://www.ilga.gov/"))
        self.assertEqual(result.failure, "tls")

    def test_certificate_downloads_obey_the_public_host_guard(self):
        requested = []

        def handler(request):
            requested.append(str(request.url))
            return httpx.Response(200, content=b"cert")

        client = make(None, handler)
        client.resolver = OpenResolver({"internal.gov": "non_public"})

        async def scenario():
            async with client:
                self.assertEqual(await client.download_certificate("http://ca.example.gov/i.crt"), b"cert")
                with self.assertRaises(Exception):
                    await client.download_certificate("http://internal.gov/i.crt")

        support.run(scenario())
        self.assertEqual(requested, ["http://ca.example.gov/i.crt"])


class TimeoutTests(unittest.TestCase):
    def test_a_large_download_that_keeps_flowing_is_not_cut_off_by_the_header_timeout(self):
        body = b"x" * 40_000

        class Slow(FakeResponse):
            async def aiter_content(self):
                for start in range(0, len(self.body), 10_000):
                    await asyncio.sleep(0.05)
                    yield self.body[start:start + 10_000]

        class SlowCurl(FakeCurl):
            @asynccontextmanager
            async def stream(self, method, url, **options):
                yield Slow(200, {"content-type": "application/pdf"}, body)

        with mock.patch.object(capture, "HEAD_TIMEOUT", 0.12), mock.patch.object(capture, "IDLE_TIMEOUT", 0.12):
            result = support.run(fetch(make(SlowCurl(None)), url="https://agency.gov/big.pdf"))
        self.assertIsNone(result.error, result.error)
        self.assertEqual(len(result.layers["body"]), 40_000)

    def test_a_stalled_download_times_out_and_is_retried(self):
        calls = []

        class Stalled(FakeResponse):
            async def aiter_content(self):
                await asyncio.sleep(5)
                yield b"never"

        class StalledCurl(FakeCurl):
            @asynccontextmanager
            async def stream(self, method, url, **options):
                calls.append(url)
                yield Stalled(200, {"content-type": "application/pdf"}, b"")

        with mock.patch.object(capture, "HEAD_TIMEOUT", 0.05):
            result = support.run(fetch(make(StalledCurl(None), http_attempts=2), url="https://agency.gov/big.pdf"))
        self.assertEqual(result.failure, "timeout")
        self.assertGreaterEqual(len(calls), 2)


if __name__ == "__main__":
    unittest.main()
