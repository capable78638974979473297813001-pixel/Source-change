"""Diagnose why a URL cannot be read from this machine, one browser fingerprint at a time.

    python scripts/probe.py https://pl.mn.gov/resources/calculators/premium-rate-and-contributions
    python scripts/probe.py --from-smoke smoke.json      # every URL a smoke run could not read

For each URL it prints, per Chrome/Edge/Firefox/Safari profile and for plain httpx, the status, the
`server` header, the response size and the page title, plus DNS answers. It is the quickest way to tell
a WAF fingerprint block (some profiles pass) from an IP block (none pass), a dead link (404 for all) and
a host that does not answer from a hosted runner.
"""

import argparse
import asyncio
import json
import re
import socket
import sys
from pathlib import Path
from urllib.parse import urlsplit

import httpx

from capture import BROWSER_HEADERS, CURL_PROFILES, curl_requests

TITLE = re.compile(rb"<title[^>]*>\s*(.*?)\s*</title>", re.I | re.S)


def describe(status, headers, body):
    title = TITLE.search(body[:60000])
    return {
        "status": status, "server": headers.get("server", ""), "bytes": len(body),
        "title": (title.group(1)[:60].decode("utf-8", "replace") if title else ""),
        "mitigated": headers.get("cf-mitigated", ""), "allow": headers.get("allow", ""),
        "location": headers.get("location", "")[:80],
    }


async def probe_curl(url, profile):
    try:
        async with curl_requests.AsyncSession(impersonate=profile, timeout=25) as session:
            response = await session.get(url, allow_redirects=False)
            return describe(response.status_code, response.headers, response.content)
    except Exception as exc:  # noqa: BLE001 - a diagnostic reports every failure mode
        return {"error": str(exc).splitlines()[0][:110]}


async def probe_httpx(url):
    try:
        async with httpx.AsyncClient(headers=BROWSER_HEADERS, http2=True, timeout=25, follow_redirects=False) as client:
            response = await client.get(url)
            return describe(response.status_code, response.headers, response.content)
    except Exception as exc:  # noqa: BLE001
        return {"error": f"{type(exc).__name__}: {str(exc)[:90]}"}


async def probe(url):
    host = urlsplit(url).hostname
    try:
        addresses = sorted({item[4][0] for item in socket.getaddrinfo(host, None, type=socket.SOCK_STREAM)})[:3]
    except OSError as exc:
        addresses = [f"DNS error: {exc}"]
    lines = [f"{url[:140]}", f"  dns: {addresses}"]
    profiles = list(CURL_PROFILES) if curl_requests else []
    results = await asyncio.gather(*(probe_curl(url, profile) for profile in profiles), probe_httpx(url))
    for name, result in zip([*profiles, "httpx"], results):
        lines.append(f"  {name:<10} {json.dumps(result, ensure_ascii=False)}")
    return "\n".join(lines)


async def main_async(urls, parallel):
    gate = asyncio.Semaphore(parallel)

    async def one(url):
        async with gate:
            return await probe(url)

    for text in await asyncio.gather(*(one(url) for url in urls)):
        print(text, flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("urls", nargs="*")
    parser.add_argument("--from-smoke", type=Path, help="smoke.json: probe the URLs that failed")
    parser.add_argument("--limit", type=int, default=80)
    parser.add_argument("--parallel", type=int, default=6)
    args = parser.parse_args()
    urls = list(args.urls)
    if args.from_smoke:
        rows = json.loads(args.from_smoke.read_text())
        urls += [row["url"] for row in rows if not row["ok"] and row["failure"] != "not_found"][: args.limit]
    if not urls:
        parser.error("give URLs or --from-smoke")
    asyncio.run(main_async(urls, args.parallel))
    return 0


if __name__ == "__main__":
    sys.exit(main())
