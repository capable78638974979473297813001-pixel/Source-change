"""Failure categories shown in reports so every unreachable source has an obvious reason."""

import ssl

import httpx

KINDS = {
    "blocked": "Blocked by bot protection or access rules (HTTP 401/403, WAF or challenge page)",
    "rate_limited": "Rate limited (HTTP 429)",
    "not_found": "Dead or moved link (HTTP 404/410)",
    "server_error": "Server error or unavailable (HTTP 5xx)",
    "timeout": "Timed out",
    "dns": "DNS lookup failed",
    "non_public": "Destination is not a public HTTP(S) host",
    "tls": "TLS or certificate error",
    "connection": "Connection dropped or refused",
    "too_large": "Response too large to store",
    "empty": "Empty response",
    "credentials": "Needs credentials or parameters",
    "redirect": "Too many redirects or redirected away from HTTPS",
    "client_error": "Other HTTP client error",
    "browser": "Browser could not load the page",
    "other": "Other error",
}


class FetchError(ValueError):
    """A fetch failure with a stable category, optional HTTP status and Retry-After."""

    def __init__(self, kind, message, status=None, retry_after=None, challenge=False):
        super().__init__(message)
        self.kind = kind
        self.status = status
        self.retry_after = retry_after
        self.challenge = challenge

    @property
    def retryable(self):
        return self.kind in {"rate_limited", "server_error", "timeout", "connection"}


def kind_for_status(status):
    if status in (401, 403):
        return "blocked"
    if status in (404, 410):
        return "not_found"
    if status == 429:
        return "rate_limited"
    if status == 408:
        return "timeout"
    if status >= 500:
        return "server_error"
    return "client_error"


def http_error(status, retry_after=None):
    return FetchError(kind_for_status(status), f"HTTP {status}", status=status, retry_after=retry_after)


def classify_exception(exc):
    """Map any exception raised while fetching to a category."""
    if isinstance(exc, FetchError):
        return exc.kind
    if isinstance(exc, (httpx.TimeoutException, TimeoutError)):
        return "timeout"
    text = str(exc).lower()
    if isinstance(exc, ssl.SSLError) or "certificate" in text or "ssl" in text or "err_cert" in text:
        return "tls"
    if "timeout" in text or "timed out" in text:
        return "timeout"
    if "temporary failure in name resolution" in text:
        return "connection"
    if "name_not_resolved" in text or "name or service not known" in text or "nodename nor servname" in text:
        return "dns"
    if isinstance(exc, (httpx.TransportError, ConnectionError, OSError)) or any(
        marker in text for marker in ("disconnected", "connection", "err_aborted", "err_failed", "socket", "protocol_error")
    ):
        return "connection"
    if "download is starting" in text:
        return "browser"
    return "other"
