"""Turn the raw research lists into candidate records.

Usage (from the repository root):

    python -m scripts.ingest TOOLS_MD [REGISTRY_MD] [-o candidates.yaml]

Only the curated sections of TOOLS_MD are read. The raw inputs are not part of
this repository and are never committed; the output is git-ignored.
"""

import argparse
import re
import sys

from scripts.lib import norm

# Section heading in the raw list -> source id. Any other section is skipped.
CURATED_SECTIONS = {
    "OffSec.tools": "offsec-tools",
    "Awesome Bug Bounty Tools": "awesome-bugbounty-tools",
    "BountyOS Tools": "bountyos",
}

_ENTRY_RE = re.compile(
    r"^\s*(?:\d+\.|[-*])\s+\*\*(?P<name>[^*]+)\*\*\s*(?:\([^)]*\))?\s*[-–—:]\s+(?P<desc>\S.*)$"
)
_BANNED_RE = re.compile(
    r"\$\s?\d|\bARR\b|valuation|opportunit|\bLOC\b|\bnew\s+CVEs?\b|CVEs?\s+(?:discovered|found)"
    r"|discovery rate|market",
    re.IGNORECASE,
)


def clean_description(text):
    """Keep only the sentences that describe the tool."""
    pieces = re.split(r"(?<=[.;!?])\s+", text.strip())
    kept = [p for p in pieces if p and not _BANNED_RE.search(p)]
    return " ".join(kept).rstrip(";").strip()


def parse_registry(path):
    """Return ``{lower-case tool name: description}`` from the registry log."""
    descriptions = {}
    with open(path, encoding="utf-8", errors="replace") as handle:
        for line in handle:
            match = _ENTRY_RE.match(line)
            if not match:
                continue
            description = clean_description(match.group("desc"))
            if description:
                descriptions.setdefault(match.group("name").strip().lower(), description)
    return descriptions


def parse_tools(path):
    """Return ``(records, rejected_urls)`` from the curated sections only."""
    records, rejected = [], []
    source = None
    with open(path, encoding="utf-8", errors="replace") as handle:
        for line in handle:
            line = line.strip()
            if line.startswith("## "):
                source = CURATED_SECTIONS.get(line[3:].strip())
                continue
            if source is None or not line.startswith("http"):
                continue
            if norm.normalize_repo(line) is None:
                rejected.append(line)
                continue
            records.append({
                "name": norm.display_name(line),
                "repo": norm.canonical_url(line),
                "sources": [source],
            })
    return norm.dedupe(records), rejected


def ingest(tools_path, registry_path=None):
    records, rejected = parse_tools(tools_path)
    descriptions = parse_registry(registry_path) if registry_path else {}
    for record in records:
        description = descriptions.get(record["name"].lower())
        if description:
            record["description"] = description
    return records, rejected


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("tools_md")
    parser.add_argument("registry_md", nargs="?")
    parser.add_argument("-o", "--output", default="candidates.yaml")
    args = parser.parse_args(argv)
    records, rejected = ingest(args.tools_md, args.registry_md)
    norm.dump_yaml(records, args.output)
    described = sum(1 for r in records if r.get("description"))
    print(f"{len(records)} candidates ({described} with a registry description) -> {args.output}")
    for url in rejected:
        print(f"rejected (not a GitHub repository): {url}", file=sys.stderr)


if __name__ == "__main__":
    main()
