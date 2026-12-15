#!/usr/bin/env bash
# Lint any generated split pages (categories/*.md and HELD.md) with awesome-lint.
# Requires the integrity-locked install in .github/lint/ (never falls back to unverified npx).
set -uo pipefail

cd "$(dirname "$0")/.."
if [ -f ".github/lint/node_modules/awesome-lint/index.js" ]; then
  exec node scripts/lint_category_pages.mjs
fi

shopt -s nullglob
pages=(categories/*.md)
if [ -f "HELD.md" ]; then
  pages+=(HELD.md)
fi
if [ ${#pages[@]} -eq 0 ]; then
  echo "split pages: 0 pages to lint (single-file README mode)"
  exit 0
fi

echo "ERROR: integrity-locked awesome-lint not installed under .github/lint/node_modules." >&2
echo "Run: npm ci --prefix .github/lint --ignore-scripts" >&2
exit 1
