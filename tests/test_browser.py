"""Browser fallback tests against a local server. Skipped when Chromium is not installed."""

import os
import threading
import unittest
from collections import Counter
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from unittest import mock

import support
import capture
from capture import Capture
from test_capture import OpenResolver, fast_throttle

PDF = b"%PDF-1.4\n1 0 obj\n<< /Type /Catalog >>\nendobj\ntrailer\n<< /Root 1 0 R >>\n%%EOF\n"
CHALLENGE = b"<html><head><title>Just a moment...</title></head><body>Checking your browser</body></html>"
PAGE = b"""<html><head><title>Withholding rates</title><style>p{color:red}</style></head>
<body><p>Rate 4.25%</p><img src="/missing.png"><a href="/rates.pdf">Rates</a>
<script>document.body.setAttribute('data-webdriver', String(navigator.webdriver));
document.body.setAttribute('data-agent', navigator.userAgent);</script></body></html>"""


class Handler(BaseHTTPRequestHandler):
    hits = Counter()

    def log_message(self, *args):
        pass

    def respond(self, status, body, content_type="text/html", extra=None):
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        for name, value in (extra or {}).items():
            self.send_header(name, value)
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        path = self.path
        Handler.hits[path] += 1
        first = Handler.hits[path] <= 2  # the plain request and its warmed-up retry
        if path.startswith("/blocked-then-open"):
            if first:
                return self.respond(403, b"<html><title>Forbidden</title></html>")
            return self.respond(200, PAGE)
        if path.startswith("/doc.pdf"):
            if first:
                return self.respond(403, b"nope")
            return self.respond(200, PDF, "application/pdf", {"Content-Disposition": "attachment; filename=doc.pdf"})
        if path.startswith("/challenge"):
            return self.respond(403, CHALLENGE)
        if path == "/dead":
            return self.respond(404, b"<html><title>Not Found</title></html>")
        if path == "/missing.png":
            return self.respond(404, b"missing", "text/plain")
        return self.respond(200, PAGE)


class BrowserTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        try:
            async def probe():
                async with Capture(1, 1, throttle=fast_throttle(), resolver=OpenResolver(), proxy=""):
                    pass

            support.run(probe())
        except Exception as exc:  # noqa: BLE001
            if os.environ.get("REQUIRE_BROWSER_TESTS"):
                raise
            raise unittest.SkipTest(f"Chromium is unavailable: {exc}")
        cls.server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        cls.base = f"http://127.0.0.1:{cls.server.server_port}"
        threading.Thread(target=cls.server.serve_forever, daemon=True).start()
        cls.addClassCleanup(cls.server.shutdown)
        patcher = mock.patch.object(capture, "clean_url", lambda value: value)
        patcher.start()
        cls.addClassCleanup(patcher.stop)

    def setUp(self):
        Handler.hits.clear()

    def fetch(self, *paths, workers=1):
        async def scenario():
            async with Capture(workers, 4, throttle=fast_throttle(), resolver=OpenResolver(), proxy="",
                               impersonate=False) as client:
                return [await client.fetch({"url": self.base + path}) for path in paths]

        return support.run(scenario())

    def test_a_page_that_blocks_plain_http_is_recovered_in_the_browser(self):
        (result,) = self.fetch("/blocked-then-open")
        self.assertIsNone(result.error)
        self.assertEqual(result.via, "browser")
        self.assertEqual(result.wire["status"], 200)
        self.assertLessEqual({"body", "dom", "styles", "screenshot", "assets"}, set(result.layers))
        self.assertEqual(Handler.hits["/blocked-then-open"], 3)

    def test_a_blocked_pdf_is_read_as_a_browser_download(self):
        (result,) = self.fetch("/doc.pdf")
        self.assertIsNone(result.error, result.error)
        self.assertEqual(result.via, "browser")
        self.assertTrue(result.layers["body"].startswith(b"%PDF-"))
        self.assertTrue(result.wire["browser_download"])

    def test_a_successful_page_has_every_layer_and_resource_noise_does_not_make_it_partial(self):
        (result,) = self.fetch("/page")
        self.assertIsNone(result.error)
        self.assertEqual(result.warnings, [])
        self.assertTrue(any("/missing.png" in notice for notice in result.notices))
        self.assertLessEqual({"body", "dom", "styles", "screenshot", "assets", }, set(result.layers))
        self.assertEqual(result.documents, {self.base + "/rates.pdf"})

    def test_the_browser_does_not_announce_automation(self):
        (result,) = self.fetch("/page")
        dom = result.layers["dom"].decode()
        self.assertIn('data-webdriver="undefined"', dom)
        self.assertNotIn("HeadlessChrome", dom)
        self.assertIn("Chrome/", dom)

    def test_a_challenge_that_never_clears_is_blocked_and_the_host_is_not_hammered(self):
        with mock.patch.object(capture, "CHALLENGE_WAIT_SECONDS", 1):
            results = self.fetch(*[f"/challenge/{number}" for number in range(5)])
        self.assertEqual({result.failure for result in results}, {"blocked"})
        browser_visits = sum(Handler.hits[f"/challenge/{number}"] == 3 for number in range(5))
        self.assertEqual(browser_visits, capture.HOST_BLOCK_LIMIT)
        self.assertTrue(any("browser skipped" in notice for notice in results[-1].notices))

    def test_dead_links_are_not_retried_in_the_browser(self):
        (result,) = self.fetch("/dead")
        self.assertEqual(result.failure, "not_found")
        self.assertEqual(Handler.hits["/dead"], 1)


if __name__ == "__main__":
    unittest.main()
