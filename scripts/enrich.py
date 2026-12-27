"""Refresh GitHub metadata for every record of a YAML file, in place.

Usage (from the repository root):

    python -m scripts.enrich candidates.yaml          # first run
    python -m scripts.enrich data/tools.yaml --refresh  # re-fetch everything

Reads through the authenticated ``gh`` CLI, so no token is stored here. API
answers are cached under ``.cache/gh/`` (git-ignored). Curated fields are never
overwritten: only ``auto`` is replaced, and an empty ``description`` or
``homepage`` is filled in.
"""

import argparse
import json
import re
import subprocess
import sys
from pathlib import Path

from scripts.lib import norm

CACHE_DIR = norm.ROOT / ".cache" / "gh"
_SHORTCODE_RE = re.compile(r":[a-z0-9_+-]+:")
# Emoji, pictographs, dingbats, variation selectors and CJK corner brackets.
_DECORATION_RE = re.compile(
    "[\U0001f000-\U0001faff\u2190-\u21ff\u2300-\u23ff\u2600-\u27bf\u2b00-\u2bff"
    "\ufe0f\u200d\u300c\u300d]"
)


def clean_text(text):
    """Collapse whitespace and drop emoji and shortcodes such as ``:mag:``."""
    text = _DECORATION_RE.sub(" ", _SHORTCODE_RE.sub(" ", text or ""))
    return re.sub(r"\s+", " ", text).strip()


def map_repo(payload):
    """Map a ``GET /repos/{owner}/{repo}`` answer to the ``auto`` block."""
    if payload.get("_status") == 404:
        return {"status": "gone"}
    auto = {
        "status": "ok",
        "stars": payload.get("stargazers_count", 0),
        "language": payload.get("language"),
        "pushed_at": (payload.get("pushed_at") or "")[:10] or None,
        "archived": bool(payload.get("archived")),
        "fork": bool(payload.get("fork")),
        "license": (payload.get("license") or {}).get("spdx_id"),
        "topics": sorted({t.lower() for t in payload.get("topics") or []}),
    }
    return {k: v for k, v in auto.items() if v is not None}


def gh_fetch(key):
    """Return the API answer for ``owner/repo``, or ``{"_status": 404}``."""
    result = subprocess.run(
        ["gh", "api", f"repos/{key}"], capture_output=True, text=True, check=False
    )
    if result.returncode == 0:
        return json.loads(result.stdout)
    # Deleted, taken down (451) or disabled by GitHub ("access blocked").
    gone = ("HTTP 404", "HTTP 451", "Repository access blocked")
    if any(marker in result.stderr for marker in gone):
        return {"_status": 404}
    raise RuntimeError(f"gh api repos/{key} failed: {result.stderr.strip()}")


def _cached(key, cache_dir, fetch, refresh=False):
    path = Path(cache_dir) / (key.replace("/", "__") + ".json")
    if path.exists() and not refresh:
        return json.loads(path.read_text(encoding="utf-8"))
    payload = fetch(key)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload), encoding="utf-8")
    return payload


def enrich(records, cache_dir=CACHE_DIR, fetch=gh_fetch, refresh=False, progress=None):
    """Return the records with a fresh ``auto`` block, following renames and
    collapsing records that now point at the same repository."""
    out = []
    for index, record in enumerate(records, 1):
        record = dict(record)
        key = norm.normalize_repo(record["repo"])
        payload = _cached(key, cache_dir, fetch, refresh)
        record["auto"] = map_repo(payload)
        if record["auto"]["status"] == "ok":
            current = payload.get("html_url")
            if current and norm.normalize_repo(current) != key:
                record["repo"] = norm.canonical_url(current)
            if not record.get("description"):
                description = clean_text(payload.get("description"))
                if description:
                    record["description"] = description
            homepage = (payload.get("homepage") or "").strip()
            if not record.get("homepage") and homepage.startswith(("http://", "https://")):
                record["homepage"] = homepage
        out.append(record)
        if progress and index % 25 == 0:
            progress(index, len(records))
    return norm.dedupe(out)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("path", help="YAML file of records to enrich in place")
    parser.add_argument("--refresh", action="store_true", help="ignore the cache")
    args = parser.parse_args(argv)
    records = norm.load_yaml(args.path)
    enriched = enrich(
        records, refresh=args.refresh,
        progress=lambda i, n: print(f"  {i}/{n}", file=sys.stderr),
    )
    norm.dump_yaml(enriched, args.path)
    gone = sum(1 for r in enriched if r["auto"]["status"] == "gone")
    archived = sum(1 for r in enriched if r["auto"].get("archived"))
    print(f"{len(enriched)} records ({len(records) - len(enriched)} merged, {gone} gone, {archived} archived)")


if __name__ == "__main__":
    main()
