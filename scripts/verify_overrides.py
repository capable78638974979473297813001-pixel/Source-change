"""Read every official fallback live and confirm it is the document the engine cites.

    python scripts/verify_overrides.py --output overrides-check.json
    python scripts/verify_overrides.py --file candidates.json --only https://law.justia.com/codes/texas

A fallback passes only when the official page is readable with the production capture stack and
its text contains every `expect` phrase of the rule (a statute number, a form name, a heading),
so a redirect to a generic home page or an unrelated document cannot pass.
"""

import argparse
import asyncio
import json
import re
import sys
from pathlib import Path
from urllib.parse import urlsplit

import documents
from capture import Capture
from documents import read_document
from inventory import load_overrides
from throttle import HostThrottle


# Official statutes are often one very long PDF; reading them whole is fine for a one-off check.
documents.MAX_EVIDENCE_PAGES = 3000


def normalise(text):
    return re.sub(r"[\W_]+", " ", text.lower()).strip()


def page_text(layers, url):
    parts = []
    for name in ("body", "dom", "download"):
        if name in layers:
            document = read_document(layers[name], urlsplit(url).path)
            if document:
                parts.append(document.text)
    return " ".join(parts)


def missing_phrases(text, phrases):
    haystack = normalise(text)
    return [phrase for phrase in phrases if normalise(phrase) not in haystack]


async def verify(overrides, browser_workers, http_workers, host_delay):
    results = []
    throttle = HostThrottle(min_delay=host_delay)
    async with Capture(browser_workers, http_workers, throttle=throttle) as capture:
        async def one(original, rule):
            result = await capture.fetch({"url": rule["use"]})
            text = page_text(result.layers, rule["use"]) if not result.error else ""
            missing = missing_phrases(text, rule["expect"]) if not result.error else rule["expect"]
            results.append({
                "original": original, "use": rule["use"], "kind": rule["kind"], "readable": result.error is None,
                "via": result.via, "failure": result.failure, "error": result.error,
                "warnings": result.warnings, "missing_phrases": missing,
                "final_url": (result.wire.get("browser") or result.wire).get("url"),
                "ok": result.error is None and not missing,
            })

        await asyncio.gather(*(one(original, rule) for original, rule in overrides.items()))
    return sorted(results, key=lambda row: row["original"])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--file", type=Path, default=Path(__file__).with_name("source-overrides.json"))
    parser.add_argument("--only", help="check only rules whose original URL starts with this")
    parser.add_argument("--output", type=Path)
    parser.add_argument("--browser-workers", type=int, default=4)
    parser.add_argument("--http-workers", type=int, default=16)
    parser.add_argument("--host-delay", type=float, default=1.0)
    args = parser.parse_args()
    overrides = load_overrides(args.file)
    if args.only:
        overrides = {key: rule for key, rule in overrides.items() if key.startswith(args.only)}
    results = asyncio.run(verify(overrides, args.browser_workers, args.http_workers, args.host_delay))
    good = sum(row["ok"] for row in results)
    print(f"{good}/{len(results)} official fallbacks readable and matching their expected text")
    for row in results:
        if not row["ok"]:
            detail = row["error"] or f"page lacks: {row['missing_phrases']}"
            print(f"  FAIL {row['use'][:110]} | {str(detail)[:100]}")
    if args.output:
        args.output.write_text(json.dumps(results, indent=2) + "\n")
    return 0 if good == len(results) else 1


if __name__ == "__main__":
    sys.exit(main())
