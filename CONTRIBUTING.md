# Contributing

This list tracks the plugins published in Google's official [Antigravity Marketplace](https://antigravity.google/docs/marketplace/) across both official Google plugins (`antigravity-plugins-official`) and verified partner plugins (`antigravity-plugins-partners`). Contributions are welcome.

> This is an independent, community-maintained project. Not affiliated with, endorsed by, or sponsored by Google LLC.

## How This Repo Works (Data-First)

`data/plugins.json` is the single source of truth. `README.md`, optional `categories/` pages (when `meta.render.split_categories` is `true`), optional `HELD.md` (when held entries exceed the inline threshold), and `site-data/` are all generated from it. Never hand-edit generated files — CI rejects any generated file out of sync with `data/` (`generated-in-sync` job).

Every page is size-checked against a 500,000-byte render ceiling because GitHub truncates Markdown rendering around ~512 KB. Today the full catalog fits cleanly on a single `README.md`; if the catalog outgrows the ceiling, flipping `meta.render.split_categories` to `true` splits categories into `categories/<slug>.md` (and `categories/<category>.<subcategory>.md` for subcategorized categories) automatically.

To add or update a plugin:

1. Edit `data/plugins.json` (order does not matter — entries sort alphabetically within categories).
2. Run:
   ```bash
   python3 scripts/generate_readme.py
   python3 scripts/export_site_data.py
   ```
   Both scripts are Python stdlib-only.
3. Verify everything passes locally:
   ```bash
   python3 scripts/generate_readme.py --selftest
   python3 scripts/generate_readme.py --check
   python3 scripts/export_site_data.py --selftest
   python3 scripts/export_site_data.py --check
   python3 scripts/name_url_check.py --selftest
   python3 scripts/feed_diff.py --selftest
   .github/lint/node_modules/.bin/awesome-lint
   bash scripts/lint_category_pages.sh
   ```
4. Commit `data/plugins.json`, `README.md`, `site-data/`, and `data/changes.json` (plus `categories/` or `HELD.md` if generated) together.

### `site-data/` and `data/changes.json`

`site-data/` is a deterministic, read-only JSON feed designed for web directories and search interfaces:

- `site-data/index.json` — catalog metadata, marker definitions, categories, official Marketplace shelves, and file pointers.
- `site-data/search.json` — compact search index with stable `id`, `plugin_id`, `marketplace`, `shelf`, `marker`, and `added` (first-seen date).
- `site-data/categories/<slug>.json` — full plugin records per category, including `install_command`, `deep_link`, `repository`, `author`, and `keywords`.
- `site-data/held.json` — plugins currently in Held for Verification.
- `site-data/editorial.json` — featured picks and curated collections from `data/editorial.json`.
- `site-data/stacks.json` — Splices parsed from `docs/stacks/*.md`.
- `site-data/changes.json` — reverse-chronological history of additions, removals, and renames from `data/changes.json`.

When `export_site_data.py` sees additions, removals, or renames relative to `data/changes.json`, it appends a UTC-dated entry (detecting renames via normalized URL or stable `plugin_id` continuity so renamed entries preserve their original first-seen date).

## What You Can Contribute

### New Marketplace Plugins
When Google publishes a new plugin to `antigravity-plugins-official` or `antigravity-plugins-partners`, open a PR adding it to `data/plugins.json` with a verified canonical URL, concise description, concrete use case, and category.

### Improved Descriptions and Use Cases
Submit a PR tightening a description or making a use case more specific and actionable.

### Category Corrections
If a plugin fits a different category better, open a PR moving it.

### Field Reports
Tested a plugin in Antigravity App, CLI, or an IDE extension? Open an issue with a short, specific note on what worked, auth/setup gotchas, and what surprised you.

## Editorial Guidelines

- **One concern per PR.** Keep data updates separate from script, template, or workflow changes.
- **Concise prose.** One sentence for `description`, one sentence for `use_case`, both ending in terminal punctuation (`.` / `!` / `。`). Descriptions must start with an uppercase Latin letter so provenance badges always render consistently between Markdown and `site-data/`.
- **Concrete use cases.** Write 1–3 comma-separated tasks a developer or researcher actually performs in Antigravity (for example: *"Initializing a Firebase project, auditing Firestore security rules, or deploying a Next.js app to Firebase App Hosting."*). Do not restate the description, avoid vendor voice (`your`/`our`) and marketing hype, and only cite capabilities supported by the plugin's description.
- **Provenance markers:**
  - **`G`** — Official first-party plugins published by Google in `antigravity-plugins-official`. Allowed plugin IDs are hardcoded in `GOOGLE_OFFICIAL` in `scripts/generate_readme.py`; the generator rejects `G` on any other entry and rejects an unmarked entry listed in `GOOGLE_OFFICIAL`. Adding a new Google plugin requires a maintainer allowlist PR.
  - **Unmarked** — Verified partner plugins published in `antigravity-plugins-partners`.
- **Official Marketplace scope.** Only list plugins present in Google's Antigravity Marketplace (`antigravity-plugins-official` or `antigravity-plugins-partners`). Regional pairs sharing a single vendor homepage and identical functionality (such as `solve-us` and `solve-eu`) are folded into one entry with `alternate_plugin_ids` so every listed URL stays unique.
- **Strict text and URL hygiene.** Prose cannot contain links, raw HTML, backticks, asterisks, character references, email addresses, or hidden/BiDi Unicode characters. URLs must be HTTPS with plain lowercase ASCII domain names (no userinfo, ports, IPs, or punycode).

## Weekly Sync Methodology

### Two catalog surfaces

This repository tracks the official Antigravity Marketplace across two public surfaces:

1. **Marketplace JSON API** — `https://antigravity.google/api/marketplace` (live machine-readable catalog of all official and partner plugins, shelves, descriptions, homepages, repositories, and keywords).
2. **Marketplace Docs Catalog** — `https://antigravity.google/docs/marketplace.md` (raw Markdown mirror of the public web catalog with `antigravity://` deep links and Build with Google guide pointers).

`python3 scripts/feed_diff.py` diffs both surfaces against `data/plugins.json`, and the weekly `feed-diff` GitHub Action files the report as an issue every Friday.

**Two-surface removal rule:** Only remove a plugin when it is absent from **both** `api/marketplace` and `docs/marketplace.md`. Absence from a single surface is treated as upstream drift or caching lag, not a delisting.

### Verification & Held Entries

Every `url` (and `repository`, when present) must be fetched live with strict TLS verification and confirmed to identify the product or official plugin repository. A `200 OK` alone is not proof of identity. If a catalog plugin has no confirmable live page, add it to `held` (with `name`, `plugin_id`, `catalog_description`, and `why_held`) rather than guessing a URL or silently omitting it.

### Splices

Each sweep can feature a **Splice** in `docs/stacks/YYYY-MM-DD-<slug>.md`: a realistic job combining 2–4 Antigravity plugins in one workflow. Unlike hand-edited templates, `generate_readme.py` automatically renders the newest Splice from `docs/stacks/` into `README.md`, while `export_site_data.py` validates every referenced plugin name and URL against `data/plugins.json`. Mark untested Splices clearly as composed until a Field Report verifies them.
