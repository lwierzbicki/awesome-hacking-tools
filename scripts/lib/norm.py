"""Shared helpers: repository URL normalization, YAML I/O, record validation."""

import json
import re
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[2]
DATA = ROOT / "data"

_REPO_RE = re.compile(
    r"^https?://(?:www\.)?github\.com/([A-Za-z0-9][A-Za-z0-9-]*)/([A-Za-z0-9._-]+?)(?:\.git)?(?:[/?#].*)?$",
    re.IGNORECASE,
)


def _split(url):
    match = _REPO_RE.match(str(url).strip())
    if not match:
        return None
    owner, repo = match.group(1), match.group(2)
    if repo in (".", ".."):
        return None
    return owner, repo


def normalize_repo(url):
    """Return the identity key ``owner/repo`` in lower case, or None when the
    URL is not a GitHub repository URL."""
    parts = _split(url)
    if not parts:
        return None
    return f"{parts[0]}/{parts[1]}".lower()


def canonical_url(url):
    """Return ``https://github.com/Owner/Repo`` with the original spelling."""
    parts = _split(url)
    if not parts:
        return None
    return f"https://github.com/{parts[0]}/{parts[1]}"


def display_name(url):
    """Return the repository segment as the tool's display name."""
    parts = _split(url)
    return parts[1] if parts else None


def slug(text):
    """Return a lower-case, URL-safe anchor for ``text``."""
    value = re.sub(r"[^a-z0-9]+", "-", str(text).lower()).strip("-")
    return value or "tool"


def dedupe(records):
    """Collapse records that name the same repository. The first one seen is
    kept and gains the sources of the later ones."""
    seen = {}
    out = []
    for record in records:
        key = normalize_repo(record.get("repo", ""))
        if key is None:
            continue
        if key in seen:
            kept = seen[key]
            for source in record.get("sources", []):
                if source not in kept.setdefault("sources", []):
                    kept["sources"].append(source)
            continue
        kept = dict(record)
        kept["repo"] = canonical_url(record["repo"])
        kept["sources"] = list(record.get("sources", []))
        seen[key] = kept
        out.append(kept)
    return out


def load_yaml(path):
    with open(path, encoding="utf-8") as handle:
        return yaml.safe_load(handle)


def dump_yaml(data, path):
    with open(path, "w", encoding="utf-8") as handle:
        yaml.safe_dump(
            data, handle, sort_keys=False, allow_unicode=True, width=10000,
            default_flow_style=False,
        )


def load_categories(path=None):
    """Return the taxonomy as a list of dicts ordered by ``order``."""
    categories = load_yaml(path or DATA / "categories.yaml")
    return sorted(categories, key=lambda c: c["order"])


def load_schema(path=None):
    with open(path or DATA / "schema.json", encoding="utf-8") as handle:
        return json.load(handle)


def sort_records(records, categories):
    """Order records by taxonomy order, then case-insensitive name."""
    order = {c["id"]: c["order"] for c in categories}
    return sorted(
        records,
        key=lambda r: (order.get(r.get("category"), 10**6), str(r.get("name", "")).lower()),
    )


def validate_records(records, schema=None, categories=None):
    """Return a list of human-readable problems; empty means valid."""
    from jsonschema import Draft202012Validator

    validator = Draft202012Validator(schema or load_schema())
    known = {c["id"] for c in (categories or load_categories())}
    problems, seen = [], {}
    for index, record in enumerate(records or []):
        label = record.get("name") if isinstance(record, dict) else None
        label = f"{label or '?'} (record {index + 1})"
        schema_errors = sorted(validator.iter_errors(record), key=lambda e: list(e.path))
        for error in schema_errors:
            where = "/".join(str(p) for p in error.path) or "record"
            problems.append(f"{label}: {where}: {error.message}")
        if schema_errors:
            continue
        if record["category"] not in known:
            problems.append(f"{label}: unknown category '{record['category']}'")
        key = normalize_repo(record["repo"])
        if key in seen:
            problems.append(f"{label}: duplicate of {seen[key]} ({record['repo']})")
        else:
            seen[key] = label
    return problems
