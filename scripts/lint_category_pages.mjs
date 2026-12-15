#!/usr/bin/env node
// Run awesome-lint entry rules across any generated split pages (categories/*.md and HELD.md)
// in a single Node process using the integrity-locked install in .github/lint/.
//
// In single-file README mode (when categories/ has no generated pages), exits cleanly with 0.
// For every split page, verifies awesome-contributing is reported as proof the rule set ran.

import { existsSync, readdirSync } from 'node:fs';
import path from 'node:path';
import process from 'node:process';
import { fileURLToPath } from 'node:url';
import lint from '../.github/lint/node_modules/awesome-lint/index.js';
import config from '../.github/lint/node_modules/awesome-lint/config.js';

const repo = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..');
const categoriesDir = path.join(repo, 'categories');
const pages = [];

if (existsSync(categoriesDir)) {
  for (const f of readdirSync(categoriesDir).filter(x => x.endsWith('.md')).sort()) {
    pages.push(path.join(categoriesDir, f));
  }
}
const heldPath = path.join(repo, 'HELD.md');
if (existsSync(heldPath)) {
  pages.push(heldPath);
}

if (pages.length === 0) {
  console.log('split pages: 0 pages to lint (single-file README mode)');
  process.exit(0);
}

const IGNORED_RULES = new Set(['awesome-contributing', 'awesome-heading']);

const directRuleIds = new Set();
const warnRuleIds = new Set();
for (const plugin of config) {
  const rule = Array.isArray(plugin) ? plugin[0] : plugin;
  const ruleId = rule?.name?.replace(/^remark-lint:/, '');
  if (!ruleId) continue;
  directRuleIds.add(ruleId);
  if (Array.isArray(plugin) && Array.isArray(plugin[1]) && plugin[1][0] === 'warn') {
    warnRuleIds.add(ruleId);
  }
}

const isError = msg => {
  if (msg.fatal === true) return true;
  if (warnRuleIds.has(msg.ruleId)) return false;
  if (msg.fatal === false && !directRuleIds.has(msg.ruleId)) return false;
  return true;
};

let fail = 0;
for (const page of pages) {
  const rel = path.relative(repo, page);
  const vfiles = await lint({ filename: page, config });
  const messages = vfiles.flatMap(vf => vf.messages);
  const isSubdir = rel.startsWith('categories/');
  if (isSubdir) {
    const sawContributing = messages.some(
      m => m.source === 'remark-lint' && m.ruleId === 'awesome-contributing',
    );
    if (!sawContributing) {
      console.error(`${rel}: awesome-lint did not run its rules (missing awesome-contributing proof)`);
      fail = 1;
      continue;
    }
  }
  const errors = messages.filter(
    m => isError(m) && !(m.source === 'remark-lint' && IGNORED_RULES.has(m.ruleId)),
  );
  if (errors.length > 0) {
    console.error(`${rel}:`);
    for (const e of errors) {
      const loc = e.line ? `${e.line}:${e.column ?? 1}` : '1:1';
      console.error(`  ✖  ${loc}  ${e.reason}  ${e.source}:${e.ruleId}`);
    }
    fail = 1;
  }
}

if (fail === 0) {
  console.log(`split pages: ${pages.length} linted, 0 entry-level errors`);
}
process.exit(fail);
