# Changelog

Counting convention: **listed** = entries in category sections; **held** = rows in Held for Verification; **tracked** = listed + held. Regional pairs sharing one vendor homepage and identical functionality are folded into one listing with both Marketplace plugin IDs preserved in `data/plugins.json` and `site-data/`.

## 2027-01-01 — detect newly added upstream `repository` URLs in `feed_diff.py`

Tooling fix in `scripts/feed_diff.py` (no change to `data/`, `README.md`, or `site-data/`):

- **Metadata drift detection:** `diff_catalog()` now flags upstream `repository` URLs added to plugins whose local entry currently omits `repository` (reporting `(none)` → `<feed_repo>`), in addition to detecting changed repository URLs. Added a `--selftest` case covering the new-repository transition.

**Checked.** `generate_readme.py --selftest` and `--check`, `export_site_data.py --selftest` and `--check`, `name_url_check.py --selftest`, `feed_diff.py --selftest`, live `python3 scripts/feed_diff.py` (0 metadata drift), `.github/lint/node_modules/.bin/awesome-lint`, `bash scripts/lint_category_pages.sh`, and `node --check site/app.js` all pass.

## 2027-01-01 — update Antigravity App menu label to `Plugins → Marketplace`

Template/README wording update aligning `README.template.md` and regenerated `README.md` with current upstream `antigravity.google/docs/marketplace.md` (`Plugins → Marketplace`, formerly `Customizations → Marketplace`). Catalog counts unchanged (`177` listed, `0` held).

**Checked.** `generate_readme.py --selftest` and `--check`, `export_site_data.py --selftest` and `--check`, `name_url_check.py --selftest`, `feed_diff.py --selftest`, `.github/lint/node_modules/.bin/awesome-lint`, `bash scripts/lint_category_pages.sh`, and `node --check site/app.js` all pass.

## 2027-01-01 — render removed and renamed plugins in web directory Changelog view

Frontend fix in `site/app.js` and `site/styles.css` (no change to `data/`, `README.md`, or `site-data/`):

- **Changelog rendering:** `renderChanges()` now renders `removed` entries as non-interactive pills (`− <id>`) and `renamed` entries (`from → to`, clickable when the target is listed), groups mixed updates with `Added` / `Removed` / `Renamed` labels, and renders retired IDs in historical `added` lists (such as `robotics` on `2026-12-15`) as non-clickable muted pills instead of broken jump buttons.

**Checked.** `generate_readme.py --selftest` and `--check`, `export_site_data.py --selftest` and `--check`, `name_url_check.py --selftest`, `feed_diff.py --selftest`, `.github/lint/node_modules/.bin/awesome-lint`, `bash scripts/lint_category_pages.sh`, and `node --check site/app.js` all pass.

## 2027-01-01 — handle featured-subset `docs/marketplace.md` parity in `feed_diff.py`

Tooling update in `scripts/feed_diff.py` (no change to `data/`, `README.md`, or `site-data/`):

- **Featured-subset detection:** When `docs/marketplace.md` yields fewer than half as many plugin deep links as the Marketplace API (`docs_is_subset = bool(docs_ids) and len(api_by_key) > 2 * len(docs_ids)`), the summary labels the Docs line `(featured subset; API is full catalog)` and Section 6 omits expected API-only rows while emitting an explanatory note and continuing to report any `docs only` / `in docs, missing in API` discrepancies.
- **Two-surface removal rule unchanged:** Removals still require absence from both `api/marketplace` and `docs/marketplace.md`, and full two-way parity reporting remains intact whenever the Docs surface holds at least half the API catalog.
- **Tests:** Added a `--selftest` case covering featured-subset mode (`10` API vs. `2` docs links, verifying `docs_is_subset`, preserved two-surface removal detection, omitted API-only rows, and retained docs-only discrepancies).

**Checked.** `generate_readme.py --selftest` and `--check`, `export_site_data.py --selftest` and `--check`, `name_url_check.py --selftest`, `feed_diff.py --selftest`, live `python3 scripts/feed_diff.py`, `.github/lint/node_modules/.bin/awesome-lint`, `bash scripts/lint_category_pages.sh`, and `node --check site/app.js` all pass.

## 2027-01-01 — third Splice (`Verify a technical report and ship the repo PR`)

Added the third curated Splice in `docs/stacks/2027-01-01-verify-research-and-ship-a-pr.md` highlighting four newly listed January 1 plugins (**Deep Review**, **Perplexity API**, **Boost**, and **GitHub**), and regenerated `README.md` (featured Splice callout) and `site-data/stacks.json`. Catalog counts unchanged (`177` listed, `0` held).

**Checked.** `generate_readme.py --selftest` and `--check`, `export_site_data.py --selftest` and `--check`, `name_url_check.py --selftest`, `feed_diff.py --selftest`, `.github/lint/node_modules/.bin/awesome-lint`, `bash scripts/lint_category_pages.sh`, and `node --check site/app.js` all pass.

## 2027-01-01 — GOOGLE_OFFICIAL allowlist update and official marketplace sync (177 listed, 0 held; covers all 178 live Marketplace plugins)

Maintainer allowlist update in `scripts/generate_readme.py` (`GOOGLE_OFFICIAL`) paired with the corresponding `antigravity-plugins-official` catalog additions (`capture_date` updated to `2027-01-01`):

- **`GOOGLE_OFFICIAL` allowlist (`scripts/generate_readme.py`):** Added `blender`, `boost`, `deep-review`, and `github` (35 → 39 official plugins total). No validation rules or selftests weakened.
- **Added (4 official plugins in `Build with Google`, 23 → 27):** **Blender** (`blender`), **Boost** (`boost`), **Deep Review** (`deep-review`), and **GitHub** (`github`).
- **Live surface status:** `https://antigravity.google/api/marketplace` reports **178** plugins (`antigravity-plugins-official` 39, `antigravity-plugins-partners` 139; `solve-us`/`solve-eu` remain folded into one listing, giving 177 listed entries and 0 held), with `0` candidate adds, `0` two-surface removals, `0` marker drift, and `0` metadata drift. `https://antigravity.google/docs/marketplace.md` now statically embeds 12 featured plugin cards; handling that featured-subset parity output in `scripts/feed_diff.py` is deferred to a separate tooling PR.

**Checked.** `generate_readme.py --selftest` and `--check`, `export_site_data.py --selftest` and `--check`, `name_url_check.py --selftest`, `feed_diff.py --selftest`, live `python3 scripts/feed_diff.py` (0 candidate adds, 0 removals, 0 drift), `.github/lint/node_modules/.bin/awesome-lint`, `bash scripts/lint_category_pages.sh`, and `node --check site/app.js` all pass.

## 2027-01-01 — partner marketplace sweep (173 listed, 0 held; +12 partner plugins)

Data-only sweep adding 12 verified `antigravity-plugins-partners` plugins from the 2027-01-01 Marketplace diff (`capture_date` remains `2026-12-18` pending the separate `GOOGLE_OFFICIAL` allowlist PR for the 4 new official plugins; `last_updated` set to `January 1, 2027`):

- **Added (12 partner plugins):**
  - `Developer Tools` (+2 → 31): **Bright Data** (`bright-data`), **Perplexity API** (`perplexity`)
  - `Legal` (+8 → 30): **Clarivate IPOne** (`ipone`), **Datasite** (`datasite`), **DeepJudge** (`deepjudge`), **Juro contracts** (`juro-contracts`), **LegalZoom** (`legalzoom`), **Lloyd by The L Suite** (`lloyd`), **NetDocuments** (`netdocuments`), **Relativity aiR** (`relativity`)
  - `Marketing and Business` (+2 → 17): **Bigdata.com** (`bigdata-com`), **Laurel** (`laurel`)
- **URL verification & fallbacks:** All 12 canonical URLs and attached repositories returned strict-TLS HTTP `200` and passed `name_url_check.py` with 0 flagged domains. `lloyd` links its verified official repository (`https://github.com/TechGC/antigravity-plugin-lsuite`) because `https://www.lsuite.co/` returned HTTP `403`; `relativity` links its verified official repository (`https://github.com/relativitydev/relativity-antigravity-plugin`) because `https://help.relativity.com/RelativityaiR/Content/Relativity/MCP/Google_Gemini.htm` failed strict TLS (self-signed certificate in chain); `deepjudge` omits API homepage/repository and links verified `https://www.deepjudge.ai/`.
- **Deferred (one concern per PR):** The 4 new `antigravity-plugins-official` plugins (`blender`, `boost`, `deep-review`, `github`) require updating `GOOGLE_OFFICIAL` in `scripts/generate_readme.py` and are handled in a separate allowlist PR.

**Checked.** `generate_readme.py --selftest` and `--check`, `export_site_data.py --selftest` and `--check`, `name_url_check.py --selftest`, `feed_diff.py --selftest`, `.github/lint/node_modules/.bin/awesome-lint`, `bash scripts/lint_category_pages.sh`, and `node --check site/app.js` all pass.

## 2026-12-18 — second Splice (`Design, verify, and share a live web prototype`)

Added the second curated Splice in `docs/stacks/2026-12-18-design-verify-share-prototype.md` highlighting three newly listed December 18 plugins alongside `Chrome DevTools` (**Stitch Design**, **Algolia DocSearch**, **Chrome DevTools**, and **Tiiny Host**), and regenerated `README.md` (featured Splice callout) and `site-data/stacks.json`. Catalog counts unchanged (`161` listed, `0` held).

**Checked.** `generate_readme.py --selftest` and `--check`, `export_site_data.py --selftest` and `--check`, `name_url_check.py --selftest`, `feed_diff.py --selftest`, `.github/lint/node_modules/.bin/awesome-lint`, and `bash scripts/lint_category_pages.sh` all pass.

## 2026-12-18 — GOOGLE_OFFICIAL allowlist update and official marketplace sync (161 listed, 0 held; covers all 162 live Marketplace plugins)

Maintainer allowlist update in `scripts/generate_readme.py` (`GOOGLE_OFFICIAL`) paired with the corresponding `antigravity-plugins-official` catalog changes (stacked on `sweep/2026-12-18-marketplace-diff-5`; `capture_date` updated to `2026-12-18`):

- **`GOOGLE_OFFICIAL` allowlist (`scripts/generate_readme.py`):** Removed `robotics`; added `earth-science`, `human-robot-interaction`, `robotics-hardware-design`, `robotics-overview`, `robotics-planning-and-control`, `robotics-simulation`, and `stitch` (35 official plugins total). No validation rules or selftests weakened.
- **Added (7 official plugins in `Build with Google`, 17 → 23):** **Earth Science** (`earth-science`), **Human-Robot Interaction** (`human-robot-interaction`), **Robotics Hardware Design** (`robotics-hardware-design`), **Robotics Overview** (`robotics-overview`), **Robotics Planning & Control** (`robotics-planning-and-control`), **Robotics Simulation (MuJoCo)** (`robotics-simulation`), and **Stitch Design** (`stitch`).
- **Removed (1 official plugin, two-surface rule):** **Robotics** (`robotics`) is absent from both `api/marketplace` and `docs/marketplace.md` after `google-deepmind/robotics-antigravity-plugin` split into the 5 sub-plugins above. Zero references remained in `data/editorial.json` or `docs/stacks/`.
- **Live surface parity:** Both `https://antigravity.google/api/marketplace` and `https://antigravity.google/docs/marketplace.md` report **162** plugins (`antigravity-plugins-official` 35, `antigravity-plugins-partners` 127) with 0 parity mismatches (`solve-us`/`solve-eu` remain folded into one listing, giving 161 listed entries and 0 held).

**Checked.** `generate_readme.py --selftest` and `--check`, `export_site_data.py --selftest` and `--check`, `name_url_check.py --selftest`, `feed_diff.py --selftest`, `python3 scripts/feed_diff.py` (0 candidate adds, 0 removals, 0 drift), `.github/lint/node_modules/.bin/awesome-lint`, and `bash scripts/lint_category_pages.sh` all pass.

## 2026-12-18 — partner marketplace sweep (155 listed, 0 held; +11 partner plugins)

Data-only sweep adding 11 verified `antigravity-plugins-partners` plugins from the 2026-12-18 Marketplace diff (`capture_date` remains `2026-12-15` pending the separate `GOOGLE_OFFICIAL` allowlist PR for official plugins; `last_updated` set to `December 18, 2026`):

- **Added (11 partner plugins):**
  - `Cloud and Deployment` (+1 → 9): **Tiiny Host** (`tiiny-host`)
  - `Design and Creative` (+3 → 13): **Designkit** (`designkit`), **Framer** (`framer`), **Mint** (`mint`)
  - `Developer Tools` (+4 → 29): **Algolia DocSearch** (`algolia-docsearch`), **Learnosity Build Aide** (`learnosity-build-aide`), **Matrixify** (`matrixify`), **Mozark** (`mozark`)
  - `Legal` (+3 → 22): **Alizé** (`alize`), **GC AI** (`gc-ai`), **Lawstronaut Legal Research** (`lawstronaut`)
- **Surface parity:** The `alize` API-vs-docs mismatch reported in Issue #5 has resolved upstream; `alize` appears on both `api/marketplace` and `docs/marketplace.md`.
- **Verification:** All 11 partner homepages and repositories returned strict-TLS HTTP `200` (with browser UA for `help.learnosity.com` and `curl` for `matrixify.app`) and passed `name_url_check.py` with 0 flagged domains.
- **Deferred (one concern per PR):** The 7 new `antigravity-plugins-official` plugins (`earth-science`, `human-robot-interaction`, `robotics-hardware-design`, `robotics-overview`, `robotics-planning-and-control`, `robotics-simulation`, `stitch`) and the two-surface removal of `robotics` require updating `GOOGLE_OFFICIAL` in `scripts/generate_readme.py` and are handled in a separate allowlist branch (`fix/google-official-allowlist-2026-12-18`).

**Checked.** `generate_readme.py --selftest` and `--check`, `export_site_data.py --selftest` and `--check`, `name_url_check.py --selftest`, `feed_diff.py --selftest`, `.github/lint/node_modules/.bin/awesome-lint`, and `bash scripts/lint_category_pages.sh` all pass.

## 2026-12-15 — security hardening for web directory, Pages workflow, and tooling (144 listed, 0 held, unchanged)

Security and tooling hardening (no change to `data/plugins.json`, `README.md`, or `site-data/`):

- **Web directory CSP & referrer policy:** Added `<meta http-equiv="Content-Security-Policy">` (`default-src 'self'`, no inline scripts/styles, `object-src 'none'`, `form-action 'none'`) and `<meta name="referrer" content="no-referrer">` in `site/index.html`, and moved clipboard fallback styling to `.copy-fallback` in `site/styles.css`.
- **Frontend defensive checks:** Tightened `safeDeepLink()` in `site/app.js` to an anchored regex matching the exact Antigravity Marketplace deep-link schema, added `safeRelJsonPath()` validation in `fetchJson()`, and wrapped `localStorage.getItem()` in `initTheme()` inside `try/catch`.
- **Pages workflow least privilege:** Scoped `pages: write` and `id-token: write` strictly to the `deploy` job in `.github/workflows/pages.yml` (`build` holds `contents: read` + `pages: read`), and aligned `SECURITY.md`.
- **Tooling fail-closed hardening:** Removed the unverified `npx --yes` fallback from `scripts/lint_category_pages.sh` and replaced `|` with `¦` in `scripts/feed_diff.py` `md_cell()` to prevent `\\|` GFM table-cell splitting (with an updated `--selftest` assertion).

## 2026-12-15 — link live web directory in README and rename lint package (144 listed, 0 held, unchanged)

Tooling/template polish (no change to `data/plugins.json` or `site-data/`):

- **README:** Added a top link to the live GitHub Pages [Searchable Web Directory](https://rdmgator12.github.io/awesome-antigravity-plugins/) in `README.template.md` and regenerated `README.md`.
- **Lint lockfile:** Renamed `.github/lint/package.json` and `.github/lint/package-lock.json` package name to `awesome-antigravity-plugins-lint`.

## 2026-12-15 — searchable static web directory on top of `site-data/` (144 listed, 0 held, unchanged)

Tooling/frontend addition (no change to `data/plugins.json` or generated `README.md`/`site-data/`):

- **Frontend (`site/`):** Added a zero-dependency static directory web app ([index.html](../site/index.html), [styles.css](../site/styles.css), [app.js](../site/app.js), [favicon.svg](../site/favicon.svg)) powered directly by `site-data/` (`index.json`, `search.json`, `categories/*.json`, `editorial.json`, `stacks.json`, `changes.json`). Features instant `/` keyboard search with weighted ranking, dynamic cross-filtered counts across publisher tiers (`G` Official Google vs Partner), all 12 categories, and all 8 official Marketplace shelves, one-click `agy plugin install` clipboard copy, `antigravity://` desktop app deep links, expandable inline plugin details with clickable keyword tags and direct permalinks, Collections, Splices (with full-bundle install command copy), Changelog view, and light/dark themes. All data renders strictly through DOM `textContent` with `https://` and `antigravity://` protocol allowlists.
- **Deployment & CI:** Added SHA-pinned GitHub Pages workflow (`.github/workflows/pages.yml`) staging `site/` + `site-data/` into `_site/`, and added `node --check site/app.js` to `.github/workflows/main.yml`.

## 2026-12-15 — initial catalog launch and data-first pipeline (144 listed, 0 held; covers all 145 live Marketplace plugins)

Initial build of `awesome-antigravity-plugins` against both official Google Antigravity Marketplace surfaces captured on `2026-12-15`:

- **Marketplace API (`https://antigravity.google/api/marketplace`):** **145** plugins (`antigravity-plugins-official` 29, `antigravity-plugins-partners` 116) across 8 official shelves (`developer-tools` 59, `business` 30, `build-with-google` 17, `productivity` 11, `design` 9, `cloud` 7, `science` 6, `google-workspace` 6).
- **Marketplace Web Docs (`https://antigravity.google/docs/marketplace.md`):** **145** plugin deep links (100% parity with API; 0 API-only, 0 docs-only).
- **Listed entries:** **144** across 12 curated semantic categories (`Google Workspace` 6, `Build with Google` 17, `Science` 6, `Cloud and Deployment` 8, `Databases and Data` 5, `Design and Creative` 10, `Developer Tools` 25, `Legal` 19, `Marketing and Business` 15, `Observability and Monitoring` 9, `Productivity and Knowledge` 14, `Security and Identity` 10), preserving exact upstream `shelf`, `marketplace`, `plugin_id`, `repository`, `author`, and `keywords` fields in `data/plugins.json` and `site-data/`.
- **Regional fold:** `Solve Intelligence (US)` (`solve-us`) and `Solve Intelligence (EU)` (`solve-eu`) share identical descriptions and homepage (`https://www.solveintelligence.com/`) and are folded into a single **Solve Intelligence** entry with `"alternate_plugin_ids": ["solve-eu"]`.

**Live URL verification.** All 262 candidate URLs (`homepage`, `repository`, and official fallback links for the 20 entries omitting both in the API) were fetched directly with strict TLS verification on `2026-12-15`:
- Every listed entry points to a live HTTP `200` verified URL (`144/144`).
- 8 partner homepages returning non-200 (`boardwise` 405, `levels-fyi` 405, `notion` 404, `spacefast` 403, `wordpress` 403, and `zoho.com` Books/Desk/Projects SSL chain errors) and 3 generic parent portals (`courtlistener`, `ping-identity-pingone`, `sonarqube`) were pointed to their live HTTP `200` official GitHub plugin repositories.
- Official Google plugins without API homepages link to verified Google product, Build with Google guide, official DeepMind repository, or official Antigravity Marketplace deep-link pages (`200`).
- Zero unverified near-miss domains (`name_url_check.py --selftest`: 0 flagged across 144 listings).

**Architecture & tooling.** Stdlib-only Python pipeline (`scripts/generate_readme.py`, `scripts/export_site_data.py`, `scripts/name_url_check.py`, `scripts/feed_diff.py`) with self-proving `--selftest` suites, single-page README mode with automatic split-category and `HELD.md` scaling support, dynamic featured Splice rendering from `docs/stacks/`, normalized-URL + `plugin_id` rename tracking in `data/changes.json`, integrity-locked `awesome-lint@2.3.0`, and SHA-pinned GitHub Actions (`main.yml`, `feed-diff.yml`, `linkcheck.yml`).

**Checked.** `generate_readme.py --selftest` and `--check`, `export_site_data.py --selftest` and `--check`, `name_url_check.py --selftest`, `feed_diff.py --selftest` (plus offline diff against the 2026-12-15 capture showing 0 candidate adds, 0 removals, and 0 drift), `.github/lint/node_modules/.bin/awesome-lint`, and `bash scripts/lint_category_pages.sh` all pass.
