"""Fetch public sources politely and capture browser-rendered HTML, pixels and assets."""

import asyncio
import hashlib
import ipaddress
import json
import os
import re
import socket
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from contextlib import AsyncExitStack, asynccontextmanager
from dataclasses import dataclass, field
from html.parser import HTMLParser
from urllib.parse import quote, unquote, urljoin, urlsplit

import httpx
from playwright.async_api import Error as BrowserError
from playwright.async_api import async_playwright

from failures import FetchError, classify_exception, http_error
from inventory import clean_url
from throttle import HostThrottle, backoff_delay, parse_retry_after
from tlschain import ChainRepair, is_chain_error

try:  # Chrome TLS and HTTP/2 impersonation; the capture degrades to httpx without it
    from curl_cffi import requests as curl_requests
except ImportError:  # pragma: no cover - exercised only where the wheel is unavailable
    curl_requests = None

MAX_BYTES = 50 * 1024 * 1024
HASH_ONLY_LIMIT = 400 * 1024 * 1024
DOCUMENT = re.compile(r"\.(pdf|csv|tsv|xls[xmb]?|ods|doc[xm]?|txt|rtf|json|xml|zip)$", re.I)
DENIED_TITLE = re.compile(
    rb"<title[^>]*>\s*(?:access denied|request rejected|just a moment|attention required|"
    rb"verify (?:you are|that you're) human|captcha|forbidden|request blocked)\b", re.I
)
CHALLENGE_TITLE = re.compile(rb"<title[^>]*>\s*just a moment", re.I)
BROWSER_VERSION = "141"
USER_AGENT = (
    f"Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) "
    f"Chrome/{BROWSER_VERSION}.0.0.0 Safari/537.36"
)
BROWSER_HEADERS = {
    "User-Agent": USER_AGENT,
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,image/avif,image/webp,image/apng,*/*;q=0.8",
    "Accept-Language": "en-US,en;q=0.9",
    "Upgrade-Insecure-Requests": "1",
    "Sec-Fetch-Dest": "document",
    "Sec-Fetch-Mode": "navigate",
    "Sec-Fetch-Site": "none",
    "Sec-Fetch-User": "?1",
    "sec-ch-ua": f'"Chromium";v="{BROWSER_VERSION}", "Not?A_Brand";v="8"',
    "sec-ch-ua-mobile": "?0",
    "sec-ch-ua-platform": '"Linux"',
}
STEALTH_SCRIPT = """
Object.defineProperty(navigator, 'webdriver', {get: () => undefined});
Object.defineProperty(navigator, 'languages', {get: () => ['en-US', 'en']});
if (!window.chrome) { window.chrome = {runtime: {}}; }
"""
BROWSER_ARGS = ["--disable-blink-features=AutomationControlled", "--disable-dev-shm-usage"]
# A page that cannot be fixed by retrying in a browser.
NO_BROWSER_RETRY = {"not_found", "dns", "non_public", "too_large", "credentials"}
RESOURCE_TYPES = {"stylesheet", "script", "image", "font", "xhr", "fetch"}
CHALLENGE_WAIT_SECONDS = 8
HOST_BLOCK_LIMIT = 3
NYSENATE_API = re.compile(r"^https://legislation\.nysenate\.gov/api/3/laws/([A-Z]+)/([\w.-]+)\?key=\{env:NYSENATE_API_KEY\}$")
HEAD_TIMEOUT = 30
RENDER_DEADLINE = 75
BROWSER_RESTART_AFTER = 3
UNREACHABLE_AFTER = 3
HTTP_BUDGET = 150
FAVOURITE_COOLDOWN = 15
IDLE_TIMEOUT = 30
BODY_DEADLINE = 300
CURL_TIMEOUT = 300
# Failures another HTTP client might not share (fingerprint blocks, handshake quirks).
ENGINE_RETRY = {"blocked", "client_error", "connection", "tls", "other", "server_error"}
# WAFs allow-list TLS fingerprints by browser build, and the newest one is often not listed yet.
CURL_PROFILES = ("chrome", "edge", "chrome131", "firefox", "safari")


def ignore_closed_browser_errors(loop, context):
    """A page closed mid-capture leaves playwright futures nobody awaits; that is expected."""
    error = context.get("exception")
    if error is not None and type(error).__name__ == "TargetClosedError":
        return
    loop.default_exception_handler(context)


@dataclass
class Result:
    """What one source fetch produced. `warnings` degrade a check to partial; `notices` do not."""

    layers: dict = field(default_factory=dict)
    wire: dict = field(default_factory=dict)
    documents: set = field(default_factory=set)
    error: str = None
    failure: str = None
    warnings: list = field(default_factory=list)
    notices: list = field(default_factory=list)
    via: str = None
    attempts: int = 0
    rendered_unavailable: bool = False


def sha(content):
    return hashlib.sha256(content).hexdigest()


def looks_html(content, content_type):
    return "html" in content_type.lower() or content.lstrip()[:50].lower().startswith(
        (b"<!doctype html", b"<html")
    )


def check_response(status, headers, body):
    if not 200 <= status < 300:
        error = http_error(status, parse_retry_after(headers.get("retry-after")))
        error.challenge = headers.get("cf-mitigated") == "challenge" or bool(CHALLENGE_TITLE.search(body[:40000]))
        raise error
    if headers.get("cf-mitigated") == "challenge" or CHALLENGE_TITLE.search(body[:40000]):
        # An interactive challenge is not a fingerprint problem: no other client profile passes it.
        raise FetchError("blocked", "human verification challenge page", status=status, challenge=True)
    if DENIED_TITLE.search(body[:40000]):
        raise FetchError("blocked", "access denied page", status=status)
    if not body:
        raise FetchError("empty", "empty response body", status=status)


class Links(HTMLParser):
    def __init__(self, base):
        super().__init__(convert_charrefs=True)
        self.base = base
        self.links = []

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if tag == "base" and attrs.get("href"):
            self.base = urljoin(self.base, attrs["href"])
        if tag == "a" and attrs.get("href"):
            self.links.append((attrs["href"], "download" in attrs))
        if tag in {"iframe", "embed", "object"}:
            src = attrs.get("src") or attrs.get("data")
            if src:
                self.links.append((src, False))

    def documents(self):
        urls = set()
        for target, download in self.links:
            url = clean_url(urljoin(self.base, target))
            if url and (download or DOCUMENT.search(unquote(urlsplit(url).path))):
                urls.add(url.split("#", 1)[0])
        return urls


class PublicResolver:
    """Resolves hosts on a dedicated thread pool so a burst of lookups cannot starve itself.

    Only definite answers are remembered: a resolved public host, a private destination, or an
    authoritative "no such host". A timeout or temporary failure is retried and never cached,
    so one slow lookup can no longer mark a healthy site unreachable for the whole run.
    """

    def __init__(self, lookup=None, timeout=12, attempts=3, workers=32, pause=0.4):
        self.lookup = lookup or (lambda host: socket.getaddrinfo(host, None, type=socket.SOCK_STREAM))
        self.timeout = timeout
        self.attempts = attempts
        self.pause = pause
        self.executor = ThreadPoolExecutor(max_workers=workers, thread_name_prefix="resolve")
        self.final = {}
        self.pending = {}

    async def check(self, host):
        """Return None for a public host, otherwise "dns" or "non_public"."""
        if host in self.final:
            return self.final[host]
        task = self.pending.get(host)
        if task is None:
            task = self.pending[host] = asyncio.create_task(self.resolve(host))
        try:
            return await asyncio.shield(task)
        finally:
            if task.done():
                self.pending.pop(host, None)

    @staticmethod
    def classify(addresses):
        if not addresses:
            return "dns"
        return None if all(ipaddress.ip_address(item[4][0]).is_global for item in addresses) else "non_public"

    async def resolve(self, host):
        try:
            literal = ipaddress.ip_address(host.strip("[]"))
        except ValueError:
            literal = None
        if literal is not None:
            self.final[host] = None if literal.is_global else "non_public"
            return self.final[host]
        loop = asyncio.get_running_loop()
        for attempt in range(self.attempts):
            try:
                records = await asyncio.wait_for(
                    loop.run_in_executor(self.executor, self.lookup, host), timeout=self.timeout
                )
            except socket.gaierror as exc:
                if exc.errno == socket.EAI_NONAME and attempt:
                    self.final[host] = "dns"
                    return "dns"
            except (OSError, ValueError, TimeoutError, asyncio.TimeoutError):
                pass
            else:
                self.final[host] = self.classify(records)
                return self.final[host]
            await asyncio.sleep(self.pause * (attempt + 1))
        return "dns"

    def close(self):
        self.executor.shutdown(wait=False, cancel_futures=True)


@dataclass
class Hop:
    """One HTTP response head plus its body stream, whichever client produced it."""

    status: int
    headers: list
    chunks: object

    @property
    def lowered(self):
        return {key.lower(): value for key, value in reversed(self.headers)}


class Capture:
    """Reads sources over HTTP and, when a page needs it, a real browser.

    HTTP goes through Chrome-impersonating curl (browser-grade TLS and HTTP/2 fingerprints) with
    plain httpx as the second engine. A server that sends an incomplete certificate chain is
    completed through its AIA links with verification left on. Pages that still refuse automated
    reads are retried with a warmed-up cookie and Referer, then loaded in Chromium.
    """

    def __init__(self, browser_workers, http_workers, throttle=None, transport=None, resolver=None,
                 proxy=None, http_attempts=4, sleep=asyncio.sleep, curl_session=None, chain=None, impersonate=True):
        self.http_slots = asyncio.Semaphore(http_workers)
        self.browser_slots = asyncio.Semaphore(browser_workers or 1)
        self.throttle = throttle or HostThrottle()
        self.resolver = resolver or PublicResolver()
        self.transport = transport
        self.proxy = proxy if proxy is not None else (os.environ.get("WATCH_PROXY_URL") or None)
        self.http_attempts = http_attempts
        self.sleep = sleep
        self.browser_workers = browser_workers
        self.browser = None
        self.host_blocks = Counter()
        self.host_successes = Counter()
        self.curl = curl_session
        self.use_curl = impersonate and (curl_session is not None or (transport is None and curl_requests is not None))
        self.chain = chain or ChainRepair(self.download_certificate)
        self.chain_bundles = {}
        self.chain_clients = {}
        self.warmed = set()
        self.host_profiles = {}
        self.host_unreachable = Counter()
        self.browser_hangs = 0
        self.restarting = False

    async def __aenter__(self):
        asyncio.get_running_loop().set_exception_handler(ignore_closed_browser_errors)
        options = {
            "follow_redirects": False, "timeout": 15, "headers": BROWSER_HEADERS,
            "limits": httpx.Limits(max_connections=48), "http2": self.transport is None,
        }
        if self.transport is not None:
            options["transport"] = self.transport
        elif self.proxy:
            options["proxy"] = self.proxy
        self.client = httpx.AsyncClient(**options)
        self.owns_curl = False
        if self.use_curl and self.curl is None:
            self.curl = curl_requests.AsyncSession(
                impersonate="chrome", timeout=CURL_TIMEOUT, max_clients=48, proxy=self.proxy,
            )
            self.owns_curl = True
        if self.browser_workers:
            self.playwright = await async_playwright().start()
            try:
                self.browser = await self.launch_browser()
            except BaseException:
                await self.playwright.stop()
                await self.close_clients()
                raise
        return self

    async def close_clients(self):
        await self.client.aclose()
        for client in self.chain_clients.values():
            await client.aclose()
        if self.owns_curl:
            await self.curl.close()

    async def launch_browser(self):
        options = {"args": BROWSER_ARGS, "ignore_default_args": ["--enable-automation"]}
        if self.proxy:
            options["proxy"] = {"server": self.proxy}
        try:
            # The "chromium" channel is the full browser in new headless mode, which
            # looks like an ordinary desktop Chrome rather than the stripped-down shell.
            return await self.playwright.chromium.launch(channel="chromium", **options)
        except BrowserError:
            return await self.playwright.chromium.launch(**options)

    async def __aexit__(self, *_):
        if self.browser is not None:
            await self.browser.close()
            await self.playwright.stop()
        await self.close_clients()
        self.resolver.close()

    async def url_problem(self, url):
        """None when the URL is a public HTTP(S) destination, else the failure category."""
        if not clean_url(url):
            return "non_public"
        return await self.resolver.check(urlsplit(url).hostname)

    async def public_url(self, url):
        return await self.url_problem(url) is None

    async def require_public(self, url):
        problem = await self.url_problem(url)
        if problem == "dns":
            raise FetchError("dns", f"DNS lookup failed: {urlsplit(url).hostname}")
        if problem:
            raise FetchError("non_public", f"destination is outside public HTTP(S): {url}")

    @asynccontextmanager
    async def open_hop(self, engine, url, headers=None, bundle=None):
        """Send one GET without following redirects and expose the response head and body stream."""
        if engine.startswith("curl"):
            options = {"allow_redirects": False, "headers": headers or {},
                       "impersonate": engine.partition(":")[2] or "chrome"}
            if bundle:
                options["verify"] = bundle
            async with self.curl.stream("GET", url, **options) as response:
                yield Hop(response.status_code, list(response.headers.multi_items()), response.aiter_content())
        else:
            client = self.client_for(bundle)
            async with client.stream("GET", url, headers=headers) as response:
                yield Hop(response.status_code, list(response.headers.multi_items()), response.aiter_bytes())

    def client_for(self, bundle):
        if not bundle:
            return self.client
        if bundle not in self.chain_clients:
            options = {
                "follow_redirects": False, "timeout": 15, "headers": BROWSER_HEADERS, "http2": True,
                "verify": self.chain.context(bundle), "limits": httpx.Limits(max_connections=8),
            }
            if self.proxy:
                options["proxy"] = self.proxy
            self.chain_clients[bundle] = httpx.AsyncClient(**options)
        return self.chain_clients[bundle]

    async def connect(self, stack, engine, url, headers, host):
        """Open a response, completing the server's certificate chain once if it is incomplete."""
        bundle = self.chain_bundles.get(host)
        for repaired in (False, True):
            try:
                return await stack.enter_async_context(self.open_hop(engine, url, headers, bundle))
            except Exception as exc:
                if repaired or bundle or self.proxy or not is_chain_error(exc) or urlsplit(url).scheme != "https":
                    raise
                bundle = await self.chain.bundle(host)
                if not bundle:
                    raise
                self.chain_bundles[host] = bundle

    async def download_certificate(self, url):
        """Fetch a certificate named by a CA Issuers link, under the same public-host guard."""
        for _ in range(3):
            await self.require_public(url)
            async with self.client.stream("GET", url, headers={"Accept": "*/*"}) as response:
                location = response.headers.get("location")
                if response.status_code in (301, 302, 303, 307, 308) and location:
                    url = urljoin(url, location)
                    continue
                if response.status_code != 200:
                    raise FetchError("client_error", f"HTTP {response.status_code}")
                data = bytearray()
                async for chunk in response.aiter_bytes():
                    data.extend(chunk)
                    if len(data) > 256 * 1024:
                        raise FetchError("too_large", "certificate download too large")
                return bytes(data)
        raise FetchError("redirect", "too many redirects")

    async def direct(self, url, api_key=None, engine="httpx", referer=None):
        history = []
        for _ in range(9):
            await self.require_public(url)
            host = urlsplit(url).hostname
            if api_key and (host != "legislation.nysenate.gov" or urlsplit(url).scheme != "https"):
                raise FetchError("credentials", "credentialed API redirected away from its official HTTPS host")
            headers = {}
            if referer:
                same = urlsplit(referer).hostname == host
                headers = {"Referer": referer, "Sec-Fetch-Site": "same-origin" if same else "cross-site"}
            async with self.throttle.request(host), self.http_slots, AsyncExitStack() as stack:
                scope = await stack.enter_async_context(asyncio.timeout(HEAD_TIMEOUT))
                hop = await self.connect(stack, engine, url, headers, host)
                status, header_map = hop.status, hop.lowered
                entry = {"url": url, "status": status, "headers": headers_map(hop.headers)}
                location = header_map.get("location")
                if status in (301, 302, 303, 307, 308) and location:
                    history.append(entry)
                    url = urljoin(url, location).split("#", 1)[0]
                    continue
                try:
                    check_response(status, header_map, b"response pending")
                    body, total = await self.read_body(hop.chunks, scope)
                    check_response(status, header_map, body)
                except FetchError as exc:
                    self.note_response(host, exc)
                    raise
                self.throttle.reward(host)
                if total > MAX_BYTES:
                    entry["oversized_bytes"] = total
                if host in self.chain_bundles:
                    entry["chain_completed"] = True
                return body, {**entry, "redirects": history}
        raise FetchError("redirect", "too many redirects")

    @staticmethod
    async def read_body(chunks, scope=None):
        body = bytearray()
        digest = hashlib.sha256()
        total = 0
        hard = asyncio.get_running_loop().time() + BODY_DEADLINE
        async for chunk in chunks:
            total += len(chunk)
            if total > HASH_ONLY_LIMIT:
                raise FetchError("too_large", f"response exceeds {HASH_ONLY_LIMIT} bytes")
            digest.update(chunk)
            if total <= MAX_BYTES:
                body.extend(chunk)
            if scope is not None:
                # A large file may keep downloading as long as bytes keep arriving.
                now = asyncio.get_running_loop().time()
                scope.reschedule(min(now + IDLE_TIMEOUT, hard))
        if total > MAX_BYTES:
            # Too big to store, but its fingerprint still reveals a replaced document.
            return f"OVERSIZED DOCUMENT\nbytes={total}\nsha256={digest.hexdigest()}\n".encode(), total
        return bytes(body), total

    def note_response(self, host, error):
        if error.kind in {"rate_limited", "server_error", "blocked"}:
            self.throttle.penalize(host, error.retry_after)

    def cool_down(self):
        """Start a second try at failed hosts with a clean slate of per-host verdicts."""
        self.host_blocks.clear()
        self.host_unreachable.clear()
        self.warmed.clear()

    def unreachable(self, host):
        """A host that never answered several times this run is not worth more waiting."""
        return self.host_unreachable[host] >= UNREACHABLE_AFTER and not self.host_successes[host]

    def engines(self, host=None):
        """HTTP clients to try in order: browser-fingerprint profiles (the one that last worked for
        this host first), then plain httpx."""
        if not self.use_curl:
            return ["httpx"]
        if self.unreachable(host):
            return ["curl:chrome"]
        profiles = list(CURL_PROFILES)
        favourite = self.host_profiles.get(host)
        if favourite in profiles:
            profiles.remove(favourite)
            profiles.insert(0, favourite)
        return [f"curl:{profile}" for profile in profiles] + ["httpx"]

    async def warm_up(self, url, engine):
        """Visit the site's front page once so the next request carries its cookies and a Referer."""
        parts = urlsplit(url)
        root = f"{parts.scheme}://{parts.netloc}/"
        if root in self.warmed or root == url:
            return root
        self.warmed.add(root)
        try:
            await self.direct(root, engine=engine)
        except (httpx.HTTPError, TimeoutError, ValueError, OSError):
            pass  # warming is best effort; the retry below reports the real outcome
        return root

    async def http_fetch(self, url, api_key, referer=None):
        """Direct HTTP: curl with Chrome's fingerprint first, httpx as a second opinion.

        Transient errors back off exponentially (honouring Retry-After). A refusal is retried
        once with a warmed-up cookie and Referer before another engine or the browser is tried.
        """
        attempts = 0
        error = refusal = None
        host = urlsplit(url).hostname
        engines = self.engines(host)
        deadline = asyncio.get_running_loop().time() + HTTP_BUDGET
        for position, engine in enumerate(engines):
            if position and asyncio.get_running_loop().time() > deadline:
                break  # a stubborn host must not use up the source's whole time allowance
            # The first client retries transient errors; alternatives get a single try.
            warmed = position > 0 and not api_key
            limit = 1 if self.unreachable(host) else self.http_attempts if position == 0 else 1
            engine_attempts = 0
            cooldowns = 0
            while True:
                attempts += 1
                engine_attempts += 1
                try:
                    root = await self.warm_up(url, engine) if warmed else None
                    body, wire = await self.direct(url, api_key, engine, referer or root)
                    if engine.startswith("curl"):
                        self.host_profiles[host] = engine.partition(":")[2]
                    return body, wire, attempts
                except (httpx.HTTPError, TimeoutError, ValueError, OSError) as exc:
                    error = exc if isinstance(exc, FetchError) else FetchError(classify_exception(exc), short_error(exc))
                    refusal = refusal or (error if error.kind == "blocked" else None)
                    if error.challenge:
                        raise self.give_up(error, attempts)
                    favourite = engine.startswith("curl") and self.host_profiles.get(host) == engine.partition(":")[2]
                    if error.kind == "blocked" and favourite and cooldowns < 2:
                        # This profile worked for the host earlier, so the block is rate-based: wait it out
                        # rather than spraying other fingerprints at a WAF that is already suspicious.
                        cooldowns += 1
                        self.throttle.penalize(host, FAVOURITE_COOLDOWN * cooldowns)
                        await self.sleep(FAVOURITE_COOLDOWN * cooldowns)
                        continue
                    if error.kind == "blocked" and not warmed and not api_key and urlsplit(url).path not in {"", "/"}:
                        warmed = True
                        continue
                    if error.retryable and engine_attempts < limit:
                        await self.sleep(backoff_delay(engine_attempts - 1, error.retry_after))
                        continue
                    break
            if position + 1 >= len(engines) or error.kind not in ENGINE_RETRY:
                break
        raise self.give_up(refusal or error, attempts)

    @staticmethod
    def give_up(error, attempts):
        error.attempts = attempts
        return error

    async def render(self, url, source):
        host = urlsplit(url).hostname
        async with self.browser_slots, self.throttle.request(host):
            # The deadline must not depend on the browser cooperating: a wedged page is abandoned
            # (its cleanup keeps running in the background) so it can never hold a slot forever.
            task = asyncio.ensure_future(self.browser_capture(url, source))
            done, _ = await asyncio.wait({task}, timeout=RENDER_DEADLINE)
            if not done:
                task.cancel()
                task.add_done_callback(lambda finished: finished.cancelled() or finished.exception())
                await self.note_browser_hang()
                raise FetchError("timeout", f"browser did not finish within {RENDER_DEADLINE} seconds")
            return task.result()

    async def note_browser_hang(self):
        """After repeated hangs, start a fresh browser; the old one is closed in the background."""
        self.browser_hangs += 1
        if self.browser_hangs < BROWSER_RESTART_AFTER or self.restarting:
            return
        self.restarting = True
        try:
            old, self.browser = self.browser, await self.launch_browser()
            self.browser_hangs = 0
            closing = asyncio.ensure_future(asyncio.wait_for(old.close(), 15))
            closing.add_done_callback(lambda finished: finished.cancelled() or finished.exception())
        except BrowserError:
            pass  # keep using the existing browser
        finally:
            self.restarting = False

    async def browser_capture(self, url, source):
        context = await self.browser.new_context(
            user_agent=USER_AGENT, viewport={"width": 1440, "height": 1000},
            locale="en-US", timezone_id="America/New_York", accept_downloads=True,
            service_workers="block", extra_http_headers={"Accept-Language": "en-US,en;q=0.9"},
        )
        await context.add_init_script(STEALTH_SCRIPT)
        try:
            return await self.read_page(context, url, source)
        finally:
            await context.close()

    async def clear_challenge(self, page):
        """Give a JavaScript browser check a few seconds to finish. None if it never does."""
        for _ in range(CHALLENGE_WAIT_SECONDS):
            await asyncio.sleep(1)
            try:
                content = (await page.content()).encode()
            except BrowserError:
                return None
            if not DENIED_TITLE.search(content[:40000]):
                return content
        return None

    async def read_page(self, context, url, source):
        resources = {}
        tasks = set()
        pending = {}
        warnings = set()
        notices = set()
        downloads = []
        page = await context.new_page()
        page.on("download", lambda download: downloads.append(download))

        async def route_request(route):
            target = route.request.url
            try:
                if await self.public_url(target):
                    await route.continue_()
                else:
                    notices.add(f"resource unavailable: {target}")
                    await route.abort()
            except BrowserError:
                pass

        async def resource(response):
            target = response.url
            resource_type = response.request.resource_type
            try:
                headers = await response.all_headers()
                size = headers.get("content-length", "")
                if response.status in range(300, 400) or response.status >= 400:
                    resources.setdefault(target, []).append([resource_type, response.status, None])
                    if response.status >= 400 and resource_type in RESOURCE_TYPES:
                        notices.add(f"resource HTTP {response.status}: {target}")
                    return
                if size.isdigit() and int(size) > MAX_BYTES:
                    raise ValueError(f"resource exceeds {MAX_BYTES} bytes")
                body = await asyncio.wait_for(response.body(), timeout=10)
                if len(body) > MAX_BYTES:
                    raise ValueError(f"resource exceeds {MAX_BYTES} bytes")
                resources.setdefault(target, []).append([resource_type, response.status, sha(body)])
            except (BrowserError, TimeoutError, ValueError) as exc:
                notices.add(f"resource could not be captured: {target} ({short_error(exc)})")

        def on_response(response):
            # The navigation body is captured once in its own snapshot.
            if response.request.resource_type == "document":
                try:
                    if response.request.frame == page.main_frame:
                        return
                except BrowserError:
                    return
            task = asyncio.create_task(resource(response))
            tasks.add(task)
            pending[task] = response.url
            task.add_done_callback(tasks.discard)
            task.add_done_callback(pending.pop)

        def request_failed(request):
            if request.resource_type in RESOURCE_TYPES:
                notices.add(f"resource request failed: {request.url} ({request.failure})")

        await context.route("**/*", route_request)
        page.on("response", on_response)
        page.on("requestfailed", request_failed)
        try:
            response = await page.goto(url, wait_until="domcontentloaded", timeout=25000)
        except BrowserError as exc:
            if "Download is starting" not in str(exc):
                raise
            return await self.read_download(page, downloads, url)
        if response is None:
            raise FetchError("browser", "browser returned no main document response")
        headers = await response.all_headers()
        try:
            body = await response.body()
        except BrowserError:
            # The browser already discarded the response (a script navigated on); the settled DOM is the page.
            body = (await page.content()).encode()
        status = response.status
        challenged = headers.get("cf-mitigated") == "challenge" or CHALLENGE_TITLE.search(body[:40000])
        cleared = False
        if challenged:
            content = await self.clear_challenge(page)
            if content is None:
                raise FetchError("blocked", "bot challenge was not cleared", status=status)
            body, status, cleared = content, 200, True
        else:
            check_response(status, headers, body)
        if len(body) > MAX_BYTES:
            raise FetchError("too_large", f"browser document exceeds {MAX_BYTES} bytes")
        redirects = []
        request = response.request.redirected_from
        while request:
            hop = await request.response()
            if hop:
                redirects.insert(0, {"url": hop.url, "status": hop.status,
                                     "headers": headers_map((h["name"], h["value"]) for h in await hop.headers_array())})
            request = request.redirected_from
        wire = {"url": response.url, "status": status,
                "headers": headers_map((h["name"], h["value"]) for h in await response.headers_array()),
                "redirects": redirects}
        if cleared:
            wire["challenge_cleared"] = True

        # Wait briefly for late assets without treating polling as a page block.
        try:
            await page.wait_for_load_state("networkidle", timeout=3000)
        except BrowserError:
            pass
        layers = {"body": body}
        try:
            layers["dom"] = (await page.content()).encode()
            session = await context.new_cdp_session(page)
            styles = await session.send("DOMSnapshot.captureSnapshot", {
                "computedStyles": [
                    "color", "background-color", "background-image", "border-top-color",
                    "border-right-color", "border-bottom-color", "border-left-color",
                    "outline-color", "text-decoration-color", "fill", "stroke", "opacity",
                    "font-family", "font-size", "font-weight", "display", "visibility",
                ],
                "includeDOMRects": True,
                "includePaintOrder": True,
            })
            layers["styles"] = json_bytes(styles)
            dimensions = await page.locator("html").evaluate(
                "(el) => [Math.max(el.scrollWidth, innerWidth), Math.max(el.scrollHeight, innerHeight)]"
            )
            full_page = dimensions[0] * dimensions[1] <= 24_000_000
            if not full_page:
                notices.add("full page exceeds screenshot budget; screenshot covers viewport, DOM/styles cover the document")
            layers["screenshot"] = await page.screenshot(full_page=full_page, timeout=8000)
        except (BrowserError, TimeoutError) as exc:
            warnings.add(f"rendered capture incomplete: {short_error(exc)}")

        if source.get("button"):
            try:
                name = json.dumps(source["button"])
                button = page.locator(f"input[name={name}], button[name={name}]")
                if source.get("button_value"):
                    button = button.or_(page.get_by_role("button", name=source["button_value"], exact=True))
                async with page.expect_download(timeout=8000) as event:
                    await button.first.click(timeout=5000)
                download = await event.value
                path = await download.path()
                if path.stat().st_size > MAX_BYTES:
                    raise ValueError(f"form download exceeds {MAX_BYTES} bytes")
                layers["download"] = path.read_bytes()
            except (BrowserError, ValueError, OSError) as exc:
                warnings.add(f"form download unavailable: {short_error(exc)}")

        page.remove_listener("response", on_response)
        if tasks:
            _, waiting = await asyncio.wait(list(tasks), timeout=8)
            for task in waiting:
                notices.add(f"resource capture timed out: {pending[task]}")
                task.cancel()
            if waiting:
                await asyncio.gather(*waiting, return_exceptions=True)
        layers["assets"] = json_bytes({
            key: sorted(values, key=str) for key, values in sorted(resources.items())
        })
        return layers, wire, sorted(warnings), sorted(notices)

    async def read_download(self, page, downloads, url):
        """A URL that serves a file is a download to the browser, not a page."""
        for _ in range(20):
            if downloads:
                break
            await asyncio.sleep(0.25)
        if not downloads:
            raise FetchError("browser", "download did not start")
        path = await downloads[0].path()
        if path.stat().st_size > MAX_BYTES:
            raise FetchError("too_large", f"download exceeds {MAX_BYTES} bytes")
        body = path.read_bytes()
        if not body:
            raise FetchError("empty", "empty response body")
        wire = {"url": url, "status": 200, "headers": {}, "redirects": [], "browser_download": True}
        return {"body": body}, wire, [], []

    async def fetch(self, source):
        url = source["url"]
        result = Result()
        api_key = None
        placeholder = "{env:NYSENATE_API_KEY}"
        if url.startswith("https://legislation.nysenate.gov/") and placeholder in url:
            api_key = os.environ.get("NYSENATE_API_KEY")
            public = NYSENATE_API.match(source["url"])
            if not api_key and public:
                # Without the optional key, read the same section on the Senate's public website.
                url = f"https://www.nysenate.gov/legislation/laws/{public[1]}/{public[2]}"
                result.notices.append("NYSENATE_API_KEY is not set; read the public nysenate.gov law page instead")
            elif not api_key:
                return fail(result, FetchError("credentials", "official API requires NYSENATE_API_KEY"))
            else:
                url = url.replace(placeholder, quote(api_key, safe=""))
        elif re.search(r"\$?\{[\w.:-]+\}", url):
            return fail(result, FetchError("credentials", "URL requires credentials or parameters"))
        problem = await self.url_problem(url)
        if problem:
            return fail(result, FetchError(
                problem, "DNS lookup failed" if problem == "dns" else "destination is outside public HTTP(S)"))

        host = urlsplit(url).hostname
        error = None
        wire = None
        parents = source.get("parents") or []
        referer = parents[0] if parents and clean_url(parents[0]) else None
        try:
            body, wire, result.attempts = await self.http_fetch(url, api_key, referer)
            result.layers["body"] = body
            result.via = "http"
            self.host_successes[host] += 1
        except FetchError as exc:
            error = exc
            result.attempts = getattr(exc, "attempts", result.attempts)
            if exc.kind in {"timeout", "connection"}:
                self.host_unreachable[host] += 1
        content_type = (wire or {}).get("headers", {}).get("content-type", [""])[0]
        html_page = "body" in result.layers and looks_html(result.layers["body"], content_type)
        wants_browser = html_page or source.get("button") or (error and error.kind not in NO_BROWSER_RETRY)
        if self.browser is not None and not api_key and wants_browser:
            if error and self.host_blocks[host] >= HOST_BLOCK_LIMIT and not self.host_successes[host]:
                result.notices.append(f"browser skipped: {host} blocked {self.host_blocks[host]} earlier browser visits this run")
            elif error and error.kind in {"timeout", "connection"} and self.unreachable(host):
                result.notices.append(f"browser skipped: {host} did not answer {self.host_unreachable[host]} requests this run")
            else:
                try:
                    rendered, browser_wire, warnings, notices = await self.render(url, source)
                    for warning in warnings:
                        if warning.startswith("rendered capture incomplete") and not source.get("button"):
                            # Part of the optional rendered view failed; the raw document is intact.
                            result.rendered_unavailable = True
                            result.notices.append(warning)
                        else:
                            result.warnings.append(warning)
                    result.notices.extend(notices)
                    self.host_successes[host] += 1
                    if wire is None:
                        wire = {**browser_wire}
                        result.layers.update(rendered)
                        error = None
                        result.via = "browser"
                        html_page = looks_html(result.layers["body"], browser_wire["headers"].get("content-type", [""])[0])
                    else:
                        result.layers.update({key: value for key, value in rendered.items() if key != "body"})
                    wire["browser"] = browser_wire
                except Exception as exc:  # the browser is a best-effort second opinion
                    browser_error = exc if isinstance(exc, FetchError) else FetchError(classify_exception(exc), short_error(exc))
                    if browser_error.kind == "blocked":
                        self.host_blocks[host] += 1
                    if error is None and source.get("button"):
                        result.warnings.append(f"browser: {browser_error}")
                    elif error is None:
                        # The raw document was read over HTTP; only the optional rendered view is missing.
                        result.rendered_unavailable = True
                        result.notices.append(f"rendered view unavailable: {browser_error}")
                    elif error.kind in {"blocked", "rate_limited", "timeout", "server_error", "connection"} or browser_error.kind == "blocked":
                        error = FetchError(
                            browser_error.kind if browser_error.kind == "blocked" else error.kind,
                            f"{error} (browser: {browser_error})", status=error.status,
                        )
                    else:
                        error = FetchError(browser_error.kind, f"browser: {browser_error}", status=browser_error.status)
        if error is not None:
            result.wire = wire or {}
            result.error, result.failure = str(error), error.kind
            return self.redact(result, api_key)
        if wire.get("oversized_bytes"):
            result.notices.append(f"document is {wire['oversized_bytes']} bytes; only its fingerprint is stored")
        if html_page and source.get("discover", True):
            for content in (result.layers["body"], result.layers.get("dom", b"")):
                parser = Links(wire.get("browser", wire)["url"])
                parser.feed(content.decode("utf-8", errors="replace"))
                result.documents.update(parser.documents())
        result.wire = wire
        return self.redact(result, api_key)

    @staticmethod
    def redact(result, api_key):
        if not api_key:
            return result
        for secret in {api_key, quote(api_key, safe="")}:
            if result.wire:
                result.wire = json.loads(json.dumps(result.wire).replace(secret, "{{redacted}}"))
            if result.error:
                result.error = result.error.replace(secret, "{{redacted}}")
            for name, value in result.layers.items():
                result.layers[name] = value.replace(secret.encode(), b"{{redacted}}")
        return result


def fail(result, error):
    result.error, result.failure = str(error), error.kind
    return result


def json_bytes(value):
    return (json.dumps(value, ensure_ascii=False, indent=2, sort_keys=True) + "\n").encode()


def headers_map(pairs):
    headers = {}
    for key, value in pairs:
        key = key.lower()
        if key in {"set-cookie", "authorization", "proxy-authorization"}:
            value = f"sha256:{sha(value.encode())}"
        headers.setdefault(key, []).append(value)
    return headers


def short_error(error):
    return (str(error).strip().splitlines() or [type(error).__name__])[0][:400]
