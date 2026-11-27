"""Fetch public sources and capture browser-rendered HTML, pixels and assets."""

import asyncio
import hashlib
import ipaddress
import json
import os
import re
import socket
from collections import defaultdict
from html.parser import HTMLParser
from urllib.parse import quote, unquote, urljoin, urlsplit

import httpx
from playwright.async_api import Error as BrowserError
from playwright.async_api import async_playwright

from inventory import clean_url

MAX_BYTES = 50 * 1024 * 1024
DOCUMENT = re.compile(r"\.(pdf|csv|tsv|xls[xmb]?|ods|doc[xm]?|txt|rtf|json|xml|zip)$", re.I)
DENIED_TITLE = re.compile(
    rb"<title[^>]*>\s*(?:access denied|request rejected|just a moment|attention required|"
    rb"verify (?:you are|that you're) human|captcha|forbidden|request blocked)\b", re.I
)
USER_AGENT = "Payroll source monitor (daily public-source change detection)"
RETRY_STATUS = {408, 425, 429, 500, 502, 503, 504}


def sha(content):
    return hashlib.sha256(content).hexdigest()


def looks_html(content, content_type):
    return "html" in content_type.lower() or content.lstrip()[:50].lower().startswith(
        (b"<!doctype html", b"<html")
    )


def check_response(status, headers, body):
    if not 200 <= status < 300:
        raise ValueError(f"HTTP {status}")
    if headers.get("cf-mitigated") == "challenge" or DENIED_TITLE.search(body[:40000]):
        raise ValueError("access denied or human verification page")
    if not body:
        raise ValueError("empty response body")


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


class Capture:
    def __init__(self, browser_workers, http_workers):
        self.http_slots = asyncio.Semaphore(http_workers)
        self.browser_slots = asyncio.Semaphore(browser_workers or 1)
        self.host_slots = defaultdict(lambda: asyncio.Semaphore(3))
        self.addresses = {}
        self.browser_workers = browser_workers
        self.browser = None

    async def __aenter__(self):
        self.client = httpx.AsyncClient(
            follow_redirects=False, timeout=15, headers={"User-Agent": USER_AGENT},
            limits=httpx.Limits(max_connections=48),
        )
        if self.browser_workers:
            self.playwright = await async_playwright().start()
            try:
                self.browser = await self.playwright.chromium.launch()
            except BaseException:
                await self.playwright.stop()
                await self.client.aclose()
                raise
        return self

    async def __aexit__(self, *_):
        if self.browser is not None:
            await self.browser.close()
            await self.playwright.stop()
        await self.client.aclose()

    async def public_url(self, url):
        if not clean_url(url):
            return False
        host = urlsplit(url).hostname
        if host not in self.addresses:
            self.addresses[host] = asyncio.create_task(self.public_host(host))
        return await asyncio.shield(self.addresses[host])

    @staticmethod
    async def public_host(host):
        try:
            records = await asyncio.wait_for(
                asyncio.get_running_loop().getaddrinfo(host, None, type=socket.SOCK_STREAM),
                timeout=6,
            )
            return bool(records) and all(ipaddress.ip_address(r[4][0]).is_global for r in records)
        except (OSError, ValueError, TimeoutError):
            return False

    async def direct(self, url, api_key=None):
        history = []
        for _ in range(9):
            if not await self.public_url(url):
                raise ValueError(f"DNS failed or destination is outside public HTTP(S): {url}")
            host = urlsplit(url).hostname
            if api_key and (host != "legislation.nysenate.gov" or urlsplit(url).scheme != "https"):
                raise ValueError("credentialed API redirected away from its official HTTPS host")
            async with self.host_slots[host], self.http_slots, asyncio.timeout(35):
                async with self.client.stream("GET", url) as response:
                    status = response.status_code
                    hop = {"url": str(response.url), "status": status, "headers": headers_map(response.headers.multi_items())}
                    if response.next_request:
                        history.append(hop)
                        url = str(response.next_request.url)
                        continue
                    check_response(status, response.headers, b"response pending")
                    body = bytearray()
                    async for chunk in response.aiter_bytes():
                        body.extend(chunk)
                        if len(body) > MAX_BYTES:
                            raise ValueError(f"response exceeds {MAX_BYTES} bytes")
                    check_response(status, response.headers, body)
                    return bytes(body), {**hop, "redirects": history}
        raise ValueError("too many redirects")

    async def render(self, url, source):
        async with self.browser_slots:
            return await asyncio.wait_for(self.browser_capture(url, source), timeout=55)

    async def browser_capture(self, url, source):
        context = await self.browser.new_context(
            viewport={"width": 1440, "height": 1000},
            locale="en-US", timezone_id="America/New_York", accept_downloads=True,
            service_workers="block",
        )
        try:
            return await self.read_page(context, url, source)
        finally:
            await context.close()

    async def read_page(self, context, url, source):
        resources = {}
        tasks = set()
        pending = {}
        warnings = set()
        page = await context.new_page()

        async def route_request(route):
            url = route.request.url
            if await self.public_url(url):
                await route.continue_()
            else:
                warnings.add(f"resource unavailable: {url}")
                await route.abort()

        async def resource(response):
            url = response.url
            resource_type = response.request.resource_type
            try:
                headers = await response.all_headers()
                size = headers.get("content-length", "")
                if response.status in range(300, 400) or response.status >= 400:
                    resources.setdefault(url, []).append([resource_type, response.status, None])
                    if response.status >= 400 and resource_type in {"stylesheet", "script", "image", "font", "xhr", "fetch"}:
                        warnings.add(f"resource HTTP {response.status}: {url}")
                    return
                if size.isdigit() and int(size) > MAX_BYTES:
                    raise ValueError(f"resource exceeds {MAX_BYTES} bytes")
                body = await asyncio.wait_for(response.body(), timeout=10)
                if len(body) > MAX_BYTES:
                    raise ValueError(f"resource exceeds {MAX_BYTES} bytes")
                resources.setdefault(url, []).append([resource_type, response.status, sha(body)])
            except (BrowserError, TimeoutError, ValueError) as exc:
                warnings.add(f"resource could not be captured: {url} ({short_error(exc)})")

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
            if request.resource_type in {"stylesheet", "script", "image", "font", "xhr", "fetch"}:
                warnings.add(f"resource request failed: {request.url} ({request.failure})")

        await context.route("**/*", route_request)
        page.on("response", on_response)
        page.on("requestfailed", request_failed)
        response = await page.goto(url, wait_until="domcontentloaded", timeout=21000)
        if response is None:
            raise ValueError("browser returned no main document response")
        headers = await response.all_headers()
        body = await response.body()
        check_response(response.status, headers, body)
        if len(body) > MAX_BYTES:
            raise ValueError(f"browser document exceeds {MAX_BYTES} bytes")
        redirects = []
        request = response.request.redirected_from
        while request:
            hop = await request.response()
            if hop:
                redirects.insert(0, {"url": hop.url, "status": hop.status,
                                     "headers": headers_map((h["name"], h["value"]) for h in await hop.headers_array())})
            request = request.redirected_from
        wire = {"url": response.url, "status": response.status,
                "headers": headers_map((h["name"], h["value"]) for h in await response.headers_array()),
                "redirects": redirects}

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
                warnings.add("full page exceeds screenshot budget; screenshot covers viewport, DOM/styles cover the document")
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
                warnings.add(f"resource capture timed out: {pending[task]}")
                task.cancel()
            if waiting:
                await asyncio.gather(*waiting, return_exceptions=True)
        layers["assets"] = json_bytes({
            key: sorted(values, key=str) for key, values in sorted(resources.items())
        })
        return layers, wire, sorted(warnings)

    async def fetch(self, source):
        url = source["url"]
        capture = {}
        warnings = []
        wire = None
        documents = set()
        api_key = None
        placeholder = "{env:NYSENATE_API_KEY}"
        if url.startswith("https://legislation.nysenate.gov/") and placeholder in url:
            api_key = os.environ.get("NYSENATE_API_KEY")
            if not api_key:
                return capture, {}, documents, "official API requires NYSENATE_API_KEY", warnings
            url = url.replace(placeholder, quote(api_key, safe=""))
        elif re.search(r"\$?\{[\w.:-]+\}", url):
            return capture, {}, documents, "URL requires credentials or parameters", warnings
        if not await self.public_url(url):
            return capture, {}, documents, "DNS failed or destination is outside public HTTP(S)", warnings
        for attempt in range(2):
            try:
                body, wire = await self.direct(url, api_key)
                capture["body"] = body
                error = None
                break
            except (httpx.HTTPError, TimeoutError, ValueError) as exc:
                error = short_error(exc)
                if error.startswith("HTTP ") and not any(error == f"HTTP {code}" for code in RETRY_STATUS):
                    break
                if attempt == 0:
                    await asyncio.sleep(2)
        content_type = (wire or {}).get("headers", {}).get("content-type", [""])[0]
        html_page = "body" in capture and looks_html(capture["body"], content_type)
        if self.browser is not None and not api_key and (html_page or source.get("button") or error):
            try:
                rendered, browser_wire, warnings = await self.render(url, source)
                if wire is None:
                    wire = {**browser_wire}
                    capture.update(rendered)
                    error = None
                    html_page = looks_html(capture["body"], browser_wire["headers"].get("content-type", [""])[0])
                else:
                    capture.update({key: value for key, value in rendered.items() if key != "body"})
                wire["browser"] = browser_wire
            except (BrowserError, TimeoutError, ValueError) as exc:
                warnings.append(f"browser: {short_error(exc)}")
        if html_page and source.get("discover", True):
            for content in (capture["body"], capture.get("dom", b"")):
                parser = Links(wire.get("browser", wire)["url"])
                parser.feed(content.decode("utf-8", errors="replace"))
                documents.update(parser.documents())
        if api_key:
            for secret in {api_key, quote(api_key, safe="")}:
                if wire:
                    wire = json.loads(json.dumps(wire).replace(secret, "{{redacted}}"))
                if error:
                    error = error.replace(secret, "{{redacted}}")
                for name, value in capture.items():
                    capture[name] = value.replace(secret.encode(), b"{{redacted}}")
        return capture, wire or {}, documents, error, warnings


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
