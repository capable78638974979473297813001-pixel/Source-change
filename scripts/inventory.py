"""Build the watch list from payroll-engine citations and watch registries."""

import argparse
import hashlib
import html
import json
import re
import subprocess
from pathlib import Path
from urllib.parse import urlsplit, urlunsplit

DATA = {
    "employer-thresholds", "federal", "filing", "garnishment", "local",
    "minimum-wage", "pension", "sources", "states", "territories",
}
REGISTRIES = {
    "watcher/curated.json", "watcher/sources.json",
    "watcher/extractors.json", "watcher/autoupdate.json",
}
CURATED = {"watcher/curated.json", "watcher/sources.json"}
URL = re.compile(r"""https?://[^\s<>"'`\\|]+""", re.I)
CATEGORIES = {
    "federal": "federal taxes", "states": "state taxes", "local": "local taxes",
    "minimum-wage": "minimum wage", "garnishment": "garnishments",
    "filing": "payroll filing", "pension": "pension withholding",
    "employer-thresholds": "employer thresholds", "territories": "territory taxes",
    "sources": "tax registry",
}


def clean_url(value):
    value = html.unescape(value).rstrip(".,;:")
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


def read_checkout(root):
    def git(*args):
        return subprocess.check_output(["git", "-C", str(root), *args]).decode()

    rows = []
    for row in git("ls-tree", "-rz", "HEAD", "data", "watcher").split("\0"):
        if not row:
            continue
        meta, path = row.split("\t", 1)
        mode, kind, sha = meta.split()
        if kind != "blob" or mode == "120000":
            continue
        parts = Path(path).parts
        if path not in REGISTRIES and (
            parts[0] != "data" or parts[1] not in DATA or Path(path).suffix not in {".json", ".md"}
        ):
            continue
        raw = (root / path).read_text(encoding="utf-8-sig")
        parsed = json.loads(raw) if path.endswith(".json") else raw
        if path in CURATED:
            rows.append({"path": path, "sha": sha, "items": parsed["sources"]})
        else:
            rows.append({"path": path, "sha": sha, "urls": sorted({
                match.group() for value in strings(parsed) for match in URL.finditer(value)
            })})
    if not rows or not any(row["path"] == "watcher/curated.json" for row in rows):
        raise ValueError("Payroll checkout is missing the source registry")
    return git("rev-parse", "HEAD").strip(), rows


def build(sha, rows, supplemental):
    sources = {}
    files = {}

    def add(value, path=None, title=None, kind=None, alternates=(), button=None, button_value=None):
        url = clean_url(value)
        if url is None:
            return
        entry = sources.setdefault(url, {"url": url, "files": set(), "categories": set(), "alternates": set()})
        if path:
            entry["files"].add(path)
            category = path.split("/")[1] if path.startswith("data/") else ""
            if category in CATEGORIES:
                entry["categories"].add(CATEGORIES[category])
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
    for item in supplemental:
        entry = add(item["url"], title=item["title"], kind="index")
        entry["categories"].add(item["category"])

    return {
        "engine_commit": sha, "files": files,
        "sources": [
            {key: sorted(value) if isinstance(value, set) else value for key, value in entry.items()}
            for _, entry in sorted(sources.items())
        ],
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
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--engine", type=Path)
    parser.add_argument("--seed", type=Path)
    parser.add_argument("--starter", action="store_true")
    parser.add_argument("--commit")
    parser.add_argument("--public", action="store_true")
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
    inventory = build(sha, rows, supplemental)
    if args.public:
        inventory = public_inventory(inventory)
    args.output.write_text(json.dumps(inventory, ensure_ascii=False, sort_keys=True, indent=2) + "\n")
    print(f"{len(inventory['sources'])} URLs from {len(inventory['files'])} payroll-engine files at {sha}")


if __name__ == "__main__":
    main()
