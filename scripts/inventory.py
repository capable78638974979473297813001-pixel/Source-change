"""Build the watch list from payroll-engine citations and watch registries."""

import argparse
import hashlib
import html
import json
import re
import subprocess
from collections import defaultdict
from pathlib import Path
from urllib.parse import urlsplit, urlunsplit

import coverage as us_coverage

DATA = {
    "employer-thresholds", "federal", "filing", "garnishment", "local",
    "minimum-wage", "pension", "sources", "states", "territories",
}
REGISTRIES = {
    "watcher/curated.json", "watcher/sources.json",
    "watcher/extractors.json", "watcher/autoupdate.json",
    "watcher/scope.json", "watcher/autoupdate-coverage.json",
    "harvester/baseline.json",
}
# Engine code and baselines that cite official sources outside data/ (backup withholding,
# state paid-leave programs, retirement and wage thresholds, the local-tax evidence baseline).
CODE_TREES = {"payroll", "src"}
CODE_SUFFIXES = {".ts", ".json", ".md"}
SKIPPED_PARTS = {"tests", "test", "fixtures", "__tests__", "node_modules", "snapshots", "state", "reports"}
VENDOR_HOSTS = (
    "stripe.com", "googleapis.com", "gstatic.com", "w3.org", "omniatax.io", "resend.com",
    "render.com", "example.com", "example.org", "example.net", "example.gov", "example.test",
    "paycheckcity.com", "openaddresses.io", "github.com", "githubusercontent.com", "localhost",
    "schema.org", "npmjs.com", "nodejs.org", "supabase.co", "supabase.com",
)
CURATED = {"watcher/curated.json", "watcher/sources.json"}
URL = re.compile(r"""https?://[^\s<>"'`\\|]+""", re.I)
# Citations written as prose often drop the scheme: "tax.ny.gov/bus/mctmt/emp.htm".
BARE_URL = re.compile(
    r"""(?<![\w@/.:-])((?:[a-z0-9][a-z0-9-]*\.)+(?:gov|us|mil)/[^\s<>"'`\\|)\]]+)""", re.I
)
CATEGORIES = {
    "federal": "federal taxes", "states": "state taxes", "local": "local taxes",
    "minimum-wage": "minimum wage", "garnishment": "garnishments",
    "filing": "payroll filing", "pension": "pension withholding",
    "employer-thresholds": "employer thresholds", "territories": "territory taxes",
    "sources": "tax registry",
}
COMPLIANCE = "payroll compliance"


def category_for(path):
    """The report category of an engine file, or None when it is not categorised."""
    parts = path.split("/")
    if parts[0] == "data" and len(parts) > 2:
        return CATEGORIES.get(parts[1])
    if parts[0] == "harvester":
        return CATEGORIES["local"]
    if parts[0] in CODE_TREES:
        return COMPLIANCE
    return None


def vendor_url(url):
    host = urlsplit(url).hostname or ""
    return any(host == suffix or host.endswith("." + suffix) for suffix in VENDOR_HOSTS)


def find_urls(text):
    """Every http(s) URL in a string, plus scheme-less official (.gov/.us/.mil) citations."""
    found = {match.group() for match in URL.finditer(text)}
    for match in BARE_URL.finditer(URL.sub(" ", text)):
        found.add("https://" + match.group(1))
    return found


ENTITY = re.compile(r"&(?:#\d+|#x[0-9a-f]+|[a-z][a-z0-9]+);", re.I)


def unescape(value):
    """Decode HTML entities written with their `;` (`&amp;`). A bare `&sect` or `&para` in a query
    string (`?a=1&sectionNum=2`, `&paramList=`) is a parameter, not a section or paragraph sign."""
    return ENTITY.sub(lambda match: html.unescape(match.group()), value)


def clean_url(value):
    value = unescape(value).rstrip(".,;:")
    for left, right in (("(", ")"), ("[", "]"), ("{", "}")):
        while value.endswith(right) and value.count(right) > value.count(left):
            value = value[:-1]
    try:
        parsed = urlsplit(value)
        if (
            parsed.scheme not in {"http", "https"} or not parsed.hostname
            or "." not in parsed.hostname or parsed.username or parsed.password
            or parsed.port not in {None, 80, 443}
        ):
            return None
    except ValueError:
        return None
    return urlunsplit(parsed._replace(netloc=parsed.netloc.lower(), path=parsed.path or "/"))


def strings(node):
    if isinstance(node, str):
        yield node
    elif isinstance(node, (list, dict)):
        for value in node:
            if isinstance(node, dict):
                yield value
                yield from strings(node[value])
            else:
                yield from strings(value)


def find_urls_in(node):
    return {url for text in strings(node) for url in find_urls(text)}


def tracked_file(path):
    """Whether an engine file is read for citations, and whether it is code rather than data."""
    parts = Path(path).parts
    suffix = Path(path).suffix
    if path in REGISTRIES:
        return True
    if parts[0] == "data":
        return len(parts) > 2 and parts[1] in DATA and suffix in {".json", ".md"}
    if parts[0] in CODE_TREES:
        name = Path(path).name
        return (
            suffix in CODE_SUFFIXES and not SKIPPED_PARTS.intersection(parts[:-1])
            and not name.startswith("test") and ".test." not in name and ".spec." not in name
        )
    return False


def read_checkout(root):
    def git(*args):
        return subprocess.check_output(["git", "-C", str(root), *args]).decode()

    rows = []
    for row in git("ls-tree", "-rz", "HEAD", "data", "watcher", "harvester", *sorted(CODE_TREES)).split("\0"):
        if not row:
            continue
        meta, path = row.split("\t", 1)
        mode, kind, sha = meta.split()
        if kind != "blob" or mode == "120000" or not tracked_file(path):
            continue
        raw = (root / path).read_text(encoding="utf-8-sig")
        parsed = json.loads(raw) if path.endswith(".json") else raw
        if path in CURATED:
            rows.append({"path": path, "sha": sha, "items": parsed["sources"]})
        else:
            urls = {match for value in strings(parsed) for match in find_urls(value)}
            if path.split("/")[0] in CODE_TREES:
                urls = {url for url in urls if clean_url(url) and not vendor_url(clean_url(url))}
            row = {"path": path, "sha": sha, "urls": sorted(urls)}
            if any(pattern.match(path) for pattern in us_coverage.KEYED.values()):
                row["by_state"] = {
                    code: sorted(find_urls_in(value)) for code, value in (parsed.get("states") or {}).items()
                }
            rows.append(row)
    if not rows or not any(row["path"] == "watcher/curated.json" for row in rows):
        raise ValueError("Payroll checkout is missing the source registry")
    return git("rev-parse", "HEAD").strip(), rows


def merge_host_variants(sources):
    """Fold `irs.gov/x` and `www.irs.gov/x` (or http/https) into one source with the other as alternate."""
    groups = {}
    for url in sources:
        parts = urlsplit(url)
        key = ((parts.hostname or "").removeprefix("www."), parts.path, parts.query)
        groups.setdefault(key, []).append(url)
    for urls in groups.values():
        if len(urls) < 2:
            continue
        keep = max(urls, key=lambda url: (
            "title" in sources[url], url.startswith("https://"), urlsplit(url).hostname.startswith("www."), url,
        ))
        for url in urls:
            if url == keep:
                continue
            gone = sources.pop(url)
            kept = sources[keep]
            for field in ("files", "categories", "alternates"):
                kept[field] |= gone[field]
            for field in ("title", "kind", "button", "button_value"):
                if field in gone:
                    kept.setdefault(field, gone[field])
            kept["alternates"].add(url)
            kept["alternates"].discard(keep)


OVERRIDE_KINDS = {
    "official_mirror": "Official government source replacing a third-party mirror that blocks automated reads",
    "moved": "Current official address of a document that moved",
    "replaced": "Current official document that replaced a retired one",
}


def load_overrides(path):
    """Read and validate scripts/source-overrides.json: {original engine URL: official replacement}."""
    data = json.loads(Path(path).read_text())
    overrides = {}
    for item in data["overrides"]:
        original, replacement = clean_url(item["original"]), clean_url(item["use"])
        if not original or not replacement or original == replacement:
            raise ValueError(f"invalid source override: {item}")
        if item["kind"] not in OVERRIDE_KINDS:
            raise ValueError(f"unknown override kind {item['kind']!r} for {original}")
        if original in overrides:
            raise ValueError(f"duplicate source override for {original}")
        if urlsplit(replacement).scheme != "https":
            raise ValueError(f"override target must be HTTPS: {replacement}")
        phrases = item.get("expect")
        if not phrases or not all(isinstance(phrase, str) and phrase.strip() for phrase in phrases):
            raise ValueError(f"override for {original} needs `expect` phrases the official page must contain")
        overrides[original] = {
            "use": replacement, "kind": item["kind"], "reason": item["reason"],
            "verified": item["verified"], "expect": phrases,
        }
    return overrides


def apply_overrides(sources, overrides):
    """Swap stale engine URLs for verified official ones, keeping the engine's URL on record.

    The replacement inherits the engine files and categories that cited the original, and lists
    the original under `supersedes` so reports keep showing which engine citations are stale.
    Returns the overrides that matched nothing (the engine no longer cites that URL).
    """
    unused = []
    for original, rule in overrides.items():
        if original not in sources:
            unused.append(original)
            continue
        gone = sources.pop(original)
        entry = sources.setdefault(rule["use"], {
            "url": rule["use"], "files": set(), "categories": set(), "alternates": set(),
        })
        for field in ("files", "categories", "alternates"):
            entry[field] |= gone[field]
        for field in ("title", "kind", "button", "button_value"):
            if field in gone:
                entry.setdefault(field, gone[field])
        entry.setdefault("supersedes", []).append({
            "url": original, "kind": rule["kind"], "reason": rule["reason"], "verified": rule["verified"],
        })
        entry["alternates"].discard(rule["use"])
    return unused


def build(sha, rows, supplemental, overrides=None, coverage_extra=None):
    sources = {}
    files = {}
    unused_overrides = []

    def add(value, path=None, title=None, kind=None, alternates=(), button=None, button_value=None):
        url = clean_url(value)
        if url is None:
            return
        entry = sources.setdefault(url, {"url": url, "files": set(), "categories": set(), "alternates": set()})
        if path:
            entry["files"].add(path)
            category = category_for(path)
            if category:
                entry["categories"].add(category)
        if title:
            entry.setdefault("title", title)
        if kind:
            entry["kind"] = kind
        for alt in alternates:
            if clean_url(alt):
                entry["alternates"].add(clean_url(alt))
        if button:
            entry["button"] = button
            entry["button_value"] = button_value
        return entry

    for row in sorted(rows, key=lambda r: r["path"]):
        path = row["path"]
        files[path] = row["sha"]
        for url in row.get("urls", []):
            add(url, path)
        for item in row.get("items", []):
            url = item["url"]
            add(url, path, item.get("title"), item.get("kind"),
                button=item.get("button"), button_value=item.get("button_value"))
            for file in item.get("used_by", []):
                add(url, file)
            for original in item.get("replaces", []):
                add(original, path, alternates=[url])
            if item.get("directory"):
                add(item["directory"], path, kind="index")
    extra = defaultdict(lambda: defaultdict(set))
    for item in supplemental:
        entry = add(item["url"], title=item["title"], kind="index")
        entry["categories"].add(item["category"])
        if item.get("coverage"):
            extra[item["coverage"]["area"]][item["coverage"]["state"]].add(entry["url"])

    merge_host_variants(sources)
    if overrides:
        unused_overrides = apply_overrides(sources, overrides)
    listed = [
        {key: sorted(value) if isinstance(value, set) else value for key, value in entry.items()}
        for _, entry in sorted(sources.items())
    ]
    keyed = {row["path"]: row["by_state"] for row in rows if "by_state" in row}
    if overrides:
        keyed = {
            path: {code: sorted({overrides[url]["use"] if url in overrides else url for url in urls})
                   for code, urls in by_state.items()}
            for path, by_state in keyed.items()
        }
    return {
        "engine_commit": sha, "files": files, "sources": listed,
        "coverage": us_coverage.audit(listed, files, keyed, extra) if files else {"areas": {}, "gaps": 0},
        "overrides": {"applied": sum(1 for entry in listed if entry.get("supersedes")),
                      "unused": sorted(unused_overrides)},
    }


def public_inventory(inventory):
    """Enable engine comparisons without publishing private file names or blob IDs."""
    def opaque(value):
        return hashlib.sha256(value.encode()).hexdigest()

    return {
        **inventory,
        "public": True,
        "files": {opaque(path): opaque(blob) for path, blob in inventory["files"].items()},
        "sources": [{**source, "files": []} for source in inventory["sources"]],
        "coverage": us_coverage.redact(inventory["coverage"]),
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--engine", type=Path)
    parser.add_argument("--seed", type=Path)
    parser.add_argument("--starter", action="store_true")
    parser.add_argument("--commit")
    parser.add_argument("--public", action="store_true")
    parser.add_argument("--no-overrides", action="store_true", help="watch the engine's URLs exactly as cited")
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    if args.engine:
        sha, rows = read_checkout(args.engine)
    elif args.starter:
        sha, rows = None, []
    else:
        if not args.seed or not args.commit:
            parser.error("supply --engine, --starter, or both --seed and --commit")
        sha = args.commit
        rows = [json.loads(line) for line in args.seed.read_text().splitlines()]
    supplemental = json.loads(Path(__file__).with_name("supplemental.json").read_text())
    overrides = None if args.no_overrides else load_overrides(Path(__file__).with_name("source-overrides.json"))
    inventory = build(sha, rows, supplemental, overrides)
    if args.public:
        inventory = public_inventory(inventory)
    args.output.write_text(json.dumps(inventory, ensure_ascii=False, sort_keys=True, indent=2) + "\n")
    print(f"{len(inventory['sources'])} URLs from {len(inventory['files'])} payroll-engine files at {sha}")
    print(f"{inventory['overrides']['applied']} engine URLs replaced by verified official fallbacks")
    for url in inventory["overrides"]["unused"]:
        print(f"::warning::Source override no longer needed, the engine stopped citing {url}")
    for name, area in inventory["coverage"]["areas"].items():
        gaps = area["missing"] or area["files_without_sources"]
        if gaps:
            print(f"::warning::Coverage gap in {name}: {gaps if len(str(gaps)) < 300 else len(gaps)}")


if __name__ == "__main__":
    main()
