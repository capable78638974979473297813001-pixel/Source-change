import socket
import ssl
import unittest

import httpx

import support  # noqa: F401
from failures import KINDS, FetchError, classify_exception, http_error, kind_for_status


class FailureTests(unittest.TestCase):
    def test_statuses_map_to_categories(self):
        expected = {401: "blocked", 403: "blocked", 404: "not_found", 410: "not_found", 429: "rate_limited",
                    408: "timeout", 500: "server_error", 503: "server_error", 418: "client_error"}
        for status, kind in expected.items():
            self.assertEqual(kind_for_status(status), kind, status)
        error = http_error(429, retry_after=12)
        self.assertEqual((error.kind, str(error), error.retry_after, error.retryable), ("rate_limited", "HTTP 429", 12, True))
        self.assertFalse(http_error(403).retryable)
        self.assertFalse(http_error(404).retryable)
        self.assertTrue(http_error(503).retryable)

    def test_exceptions_map_to_categories(self):
        self.assertEqual(classify_exception(httpx.ConnectTimeout("x")), "timeout")
        self.assertEqual(classify_exception(TimeoutError()), "timeout")
        self.assertEqual(classify_exception(ssl.SSLCertVerificationError("certificate verify failed")), "tls")
        self.assertEqual(classify_exception(httpx.ConnectError("[SSL: CERTIFICATE_VERIFY_FAILED]")), "tls")
        self.assertEqual(classify_exception(httpx.RemoteProtocolError("Server disconnected without sending a response.")), "connection")
        self.assertEqual(classify_exception(Exception("net::ERR_NAME_NOT_RESOLVED at https://a.gov")), "dns")
        self.assertEqual(classify_exception(Exception("Page.goto: net::ERR_ABORTED")), "connection")
        self.assertEqual(classify_exception(httpx.ConnectError("[Errno -3] Temporary failure in name resolution")), "connection")
        self.assertEqual(classify_exception(httpx.ConnectError("[Errno -2] Name or service not known")), "dns")
        self.assertEqual(classify_exception(FetchError("blocked", "x")), "blocked")
        self.assertEqual(classify_exception(ValueError("odd")), "other")
        self.assertEqual(classify_exception(socket.gaierror("x")), "connection")

    def test_every_category_has_a_description(self):
        for kind in ("blocked", "rate_limited", "not_found", "server_error", "timeout", "dns", "non_public", "tls",
                     "connection", "too_large", "empty", "credentials", "redirect", "client_error", "browser", "other"):
            self.assertIn(kind, KINDS)


if __name__ == "__main__":
    unittest.main()
