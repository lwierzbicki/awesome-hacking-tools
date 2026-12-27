# awesome-hacking-tools Agent Instructions

A curated directory of offensive-security tools: one data file, a generated README, and a generated MkDocs Material site with Pagefind search. The site is not hosted yet (GitHub Pages is off; do not publish it under a `willowrootsec` domain); CI builds it as an artifact.

## Data flow

```mermaid
flowchart LR
  raw["raw lists (not in this repository)"] --> ingest["scripts/ingest.py"] --> cand["candidates.yaml (ignored)"]
  cand --> enrich["scripts/enrich.py (gh api, cached)"] --> cat["scripts/categorize.py"]
  cat --> tools[("data/tools.yaml")]
  tools --> build["scripts/build.py"] --> out["README.md, docs/, mkdocs.yml nav"]
```

## Rules

- `data/tools.yaml` is the source of truth. Edit entries there, and only the curated fields: `name`, `repo`, `category`, `description`, `homepage`, `tags`. The `auto` block belongs to `scripts/enrich.py`.
- `data/excluded.yaml` lists repositories deliberately left out, each with a reason. Remove a tool by adding it there, then delete its entry.
- `category` must be an id from `data/categories.yaml`. Tags are lowercase, at most 8 per tool.
- Never edit generated output by hand: `docs/index.md`, `docs/tags.md`, `docs/categories/*.md`, the README between the `GENERATED` markers, and the `nav` block of `mkdocs.yml`. Run `python -m scripts.build` and commit the result; CI fails when they are stale.
- Links only. No exploit code, proof-of-concept payloads, credentials, or target data. No bulk single-CVE proof-of-concept repositories: an entry is a named, reusable tool.
- Descriptions say what the tool does in one or two plain sentences. No marketing claims and no emoji.
- The raw source lists and the API cache (`.cache/`) are never committed.
- New behavior in `scripts/` is written test-first. Tests are offline; only `scripts/enrich.py` talks to GitHub, through the authenticated `gh` CLI.
- Contributions arrive as issues, not pull requests (see `CONTRIBUTING.md`).

## Commands

Run from the repository root.

| Purpose | Command |
|---|---|
| Setup | `python3 -m venv .venv && .venv/bin/pip install -r requirements.lock` |
| Tests | `.venv/bin/python -m unittest discover -s tests -t .` |
| Regenerate README and site pages | `.venv/bin/python -m scripts.build` |
| Check generated output is current | `.venv/bin/python -m scripts.build --check` |
| Build the site | `.venv/bin/mkdocs build --strict` |
| Build the search index | `npx --yes pagefind@1.6.0` (reads `pagefind.yml`) |
| Refresh GitHub facts | `.venv/bin/python -m scripts.enrich data/tools.yaml --refresh`, then build |
| Import new candidates | `python -m scripts.ingest TOOLS_MD [REGISTRY_MD]`, `python -m scripts.enrich candidates.yaml`, `python -m scripts.categorize candidates.yaml`, then review the new entries by hand |

Full gate: tests, `scripts.build --check`, `mkdocs build --strict`, `git diff --check`.

Search only works on a site built with both `mkdocs build` and `pagefind`; `mkdocs serve` shows the pages without search. To try search locally, serve `site/` with any static file server.
