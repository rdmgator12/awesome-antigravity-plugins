#!/usr/bin/env bash
# Lint any generated split pages (categories/*.md and HELD.md) with awesome-lint.
# Uses the integrity-locked install in .github/lint/ when present.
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

fail=0
for page in "${pages[@]}"; do
  out="$(npx --yes awesome-lint@2.3.0 "$page" 2>&1)"
  if [[ "$page" == categories/* ]] && ! grep -q "awesome-contributing" <<<"$out"; then
    echo "$page: awesome-lint did not run its rules:" >&2
    echo "$out" >&2
    fail=1
    continue
  fi
  errors="$(grep "✖" <<<"$out" | grep "remark-lint:" | grep -vE "remark-lint:awesome-(contributing|heading)" || true)"
  if [ -n "$errors" ]; then
    echo "$page:" >&2
    echo "$errors" >&2
    fail=1
  fi
done

if [ $fail -eq 0 ]; then
  echo "split pages: ${#pages[@]} linted, 0 entry-level errors"
fi
exit $fail
