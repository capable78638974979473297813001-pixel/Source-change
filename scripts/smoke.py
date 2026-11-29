"""Live smoke test: fetch real official sources with the production capture stack and summarise.

    python scripts/smoke.py --sample sample.json --output smoke.json
    python scripts/smoke.py --url https://www.ssa.gov/oact/cola/cbb.html
"""

import argparse
import asyncio
import json
import sys
import time
from collections import Counter
from pathlib import Path

from capture import Capture
from throttle import HostThrottle

CRITICAL = [
    "https://www.ssa.gov/oact/cola/cbb.html",
    "https://www.irs.gov/taxtopics/tc751",
    "https://www.irs.gov/pub/irs-pdf/p15t.pdf",
    "https://www.dol.gov/agencies/whd/minimum-wage",
    "https://www.dol.gov/agencies/whd/minimum-wage/state",
    "https://www.dol.gov/agencies/whd/fact-sheets/30-cppa",
    "https://www.irs.gov/pub/irs-pdf/p1494.pdf",
    "https://oui.doleta.gov/unemploy/statelaws.asp",
]


async def run(urls, browser_workers, http_workers, host_delay):
    results = []
    throttle = HostThrottle(min_delay=host_delay)
    async with Capture(browser_workers, http_workers, throttle=throttle) as capture:
        async def one(entry):
            started = time.monotonic()
            result = await capture.fetch({"url": entry["url"]})
            results.append({
                "url": entry["url"], "previous": entry.get("previous"), "ok": result.error is None,
                "error": result.error, "failure": result.failure, "via": result.via,
                "attempts": result.attempts, "layers": sorted(result.layers),
                "warnings": len(result.warnings), "notices": len(result.notices),
                "seconds": round(time.monotonic() - started, 1),
            })

        await asyncio.gather(*(one(entry) for entry in urls))
    return sorted(results, key=lambda row: row["url"])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--sample", type=Path, help="JSON list of {url, previous}")
    parser.add_argument("--url", action="append", default=[])
    parser.add_argument("--output", type=Path)
    parser.add_argument("--browser-workers", type=int, default=4)
    parser.add_argument("--http-workers", type=int, default=16)
    parser.add_argument("--host-delay", type=float, default=1.0)
    args = parser.parse_args()
    urls = [{"url": url} for url in args.url]
    if args.sample:
        urls += [{"url": item["url"], "previous": item.get("k") or item.get("previous")} for item in json.loads(args.sample.read_text())]
    if not urls:
        urls = [{"url": url, "previous": "critical"} for url in CRITICAL]
    results = asyncio.run(run(urls, args.browser_workers, args.http_workers, args.host_delay))
    ok = sum(row["ok"] for row in results)
    print(f"{ok}/{len(results)} readable")
    print("failures:", dict(Counter(row["failure"] for row in results if row["failure"])))
    print("via:", dict(Counter(row["via"] for row in results if row["ok"])))
    for row in results:
        if not row["ok"]:
            print(f"  FAIL {row['failure']:<12} {row['url'][:100]} | {(row['error'] or '')[:80]}")
    if args.output:
        args.output.write_text(json.dumps(results, indent=2) + "\n")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
