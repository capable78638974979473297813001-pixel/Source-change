"""Audit that every US jurisdiction the engine needs has official sources in the watch list."""

import re
from collections import defaultdict

STATES = (
    "AL AK AZ AR CA CO CT DE FL GA HI ID IL IN IA KS KY LA ME MD MA MI MN MS MO MT NE NV NH NJ NM NY NC ND "
    "OH OK OR PA RI SC SD TN TX UT VT VA WA WV WI WY DC"
).split()
TERRITORIES = "AS GU MP PR VI".split()
ALL_JURISDICTIONS = STATES + TERRITORIES

JURISDICTION_FILE = re.compile(r"^data/(?P<folder>[^/]+(?:/[^/]+)?)/(?P<code>[A-Z]{2})-(?:[a-z-]+-)?\d{4}\.json$")

# Each area: which data folders hold its files and which jurisdictions it must cover.
AREAS = {
    "state tax rates": {"folders": {"states"}, "required": STATES},
    "territory tax rates": {"folders": {"territories"}, "required": TERRITORIES},
    "state minimum wage": {"folders": {"minimum-wage/states"}, "required": STATES},
    "territory minimum wage": {"folders": {"minimum-wage/territories"}, "required": TERRITORIES},
}
# Files that are not per-jurisdiction but must each cite at least one official source.
SINGLETONS = {
    "federal tax rates": re.compile(r"^data/federal/\d{4}\.json$"),
    "federal minimum wage": re.compile(r"^data/minimum-wage/federal-\d{4}\.json$"),
    "federal garnishment limits": re.compile(r"^data/garnishment/federal-\d{4}\.json$"),
    "IRS levy exempt amounts": re.compile(r"^data/garnishment/irs-levy-\d{4}\.json$"),
    "local tax rates": re.compile(r"^data/local/[^/]+\.json$"),
    "local minimum wage": re.compile(r"^data/minimum-wage/(?:local|sectoral)/[^/]+\.json$"),
    "employer thresholds": re.compile(r"^data/employer-thresholds/[^/]+\.json$"),
}
# State-keyed files: the states inside them each need a source beneath their own key.
KEYED = {
    "state garnishment overrides": re.compile(r"^data/garnishment/state-overrides-\d{4}\.json$"),
    "state pension withholding": re.compile(r"^data/pension/state-withholding-\d{4}\.json$"),
}


def audit(sources, files, keyed=None, extra=None):
    """Summarise coverage by area. `keyed` maps a state-keyed file path to {state: [urls]}.

    `extra` maps a KEYED area name to {state: urls} verified outside the engine (supplemental
    official sources), which fill states the engine file lists without any citation.
    """
    urls_by_file = defaultdict(set)
    for source in sources:
        for path in source.get("files", []):
            urls_by_file[path].add(source["url"])
    keyed = keyed or {}
    areas = {}
    for name, rule in AREAS.items():
        covered = defaultdict(set)
        pending = []
        for path in files:
            match = JURISDICTION_FILE.match(path)
            if match and match["folder"] in rule["folders"]:
                code = match["code"]
                if urls_by_file.get(path):
                    covered[code] |= urls_by_file[path]
                else:
                    pending.append(path)
        areas[name] = {
            "required": len(rule["required"]),
            "covered": sorted(code for code in rule["required"] if covered.get(code)),
            "missing": sorted(code for code in rule["required"] if not covered.get(code)),
            "sources": len(set().union(*covered.values())) if covered else 0,
            "files_without_sources": sorted(pending),
        }
    for name, pattern in SINGLETONS.items():
        matching = [path for path in files if pattern.match(path)]
        areas[name] = {
            "files": len(matching),
            "sources": len(set().union(*(urls_by_file.get(path, set()) for path in matching))) if matching else 0,
            "missing": [] if matching else ["no data file"],
            "files_without_sources": sorted(path for path in matching if not urls_by_file.get(path)),
        }
    for name, pattern in KEYED.items():
        matching = [path for path in keyed if pattern.match(path)]
        states = defaultdict(set)
        for path in matching:
            for code, urls in keyed[path].items():
                states[code].update(urls)
        for code, urls in (extra or {}).get(name, {}).items():
            if matching:
                states[code].update(urls)
        areas[name] = {
            "states": sorted(states),
            "sources": len(set().union(*states.values())) if states else 0,
            "missing": sorted(code for code, urls in states.items() if not urls),
            "files_without_sources": [],
        }
    return {
        "areas": areas,
        "gaps": sum(len(area["missing"]) + len(area["files_without_sources"]) for area in areas.values()),
    }


def redact(coverage):
    """Public copy: counts only, no engine file names."""
    areas = {}
    for name, area in coverage["areas"].items():
        areas[name] = {**area, "files_without_sources": len(area["files_without_sources"])}
    return {**coverage, "areas": areas}
