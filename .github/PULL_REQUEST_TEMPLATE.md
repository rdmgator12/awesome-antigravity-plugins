<!--
Thanks for contributing! Please confirm the checklist below before submitting.
-->

## What you're changing

<!-- One-line summary -->

## Entry format

All listings live in `data/plugins.json`. `README.md`, `site-data/`, and any split pages are generated from it — do not edit generated files by hand.

```json
{
  "name": "Plugin Name",
  "plugin_id": "plugin-slug",
  "marketplace": "antigravity-plugins-partners",
  "shelf": "developer-tools",
  "marker": null,
  "url": "https://canonical-product-or-repo-url",
  "repository": "https://github.com/org/repo",
  "author": "Vendor Name",
  "category": "Developer Tools",
  "description": "One neutral third-person sentence starting uppercase and ending with a period.",
  "use_case": "One concrete sentence listing 1-3 real tasks performed in Antigravity.",
  "keywords": ["keyword1", "keyword2"]
}
```

Then regenerate and verify:

```bash
python3 scripts/generate_readme.py
python3 scripts/export_site_data.py
python3 scripts/generate_readme.py --selftest
python3 scripts/generate_readme.py --check
python3 scripts/export_site_data.py --selftest
python3 scripts/export_site_data.py --check
python3 scripts/name_url_check.py --selftest
python3 scripts/feed_diff.py --selftest
.github/lint/node_modules/.bin/awesome-lint
bash scripts/lint_category_pages.sh
```

## Checklist

- [ ] Plugin is published in Google's Antigravity Marketplace (`antigravity-plugins-official` or `antigravity-plugins-partners`)
- [ ] Entry edited in `data/plugins.json` (not hand-edited in `README.md` or `site-data/`)
- [ ] `url` (and `repository`, if present) uses HTTPS, was opened live, and confirms the product or official plugin repo
- [ ] `description` starts with an uppercase Latin letter, uses neutral third-person voice, and ends with a period
- [ ] `use_case` describes concrete Antigravity tasks grounded in the description (no `"your"`/`"our"`)
- [ ] All Python selftests, `--check` commands, and `awesome-lint` pass locally

## Notes

<!-- Anything reviewers should know -->
