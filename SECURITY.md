# Security

This repository is a curated directory of links and metadata for Google Antigravity Marketplace plugins. Nothing here is executed on your machine when browsing the list, so the risks worth reporting are about where the links lead, plugin impersonation, and how the list is built.

## What to report

- **A listed link that has gone bad.** A vendor homepage or repository now serves malware, credential phishing, or a scam, or a domain has changed hands and no longer belongs to the plugin named in the entry.
- **An entry that impersonates someone.** A plugin presenting itself as a company, product, or public body it is not.
- **A flaw in the tooling.** Anything in `scripts/` or `.github/workflows/` that would let a pull request, issue, or catalog feed text alter the published list unexpectedly, run CI with elevated privileges, or plant an unreviewed link.

Ordinary link rot (a 404 or parked/expired domain with no malicious content) is not sensitive — open a regular issue or pull request for those.

## How to report

Use GitHub's private vulnerability reporting channel with the plugin name, plugin ID, URL, what you observed, and when:

- **GitHub:** the repository's Security tab → **Report a vulnerability** ([direct link](https://github.com/rdmgator12/awesome-antigravity-plugins/security/advisories/new)). Only you and the maintainer see it.

Please do not open a public issue for an actively harmful link: a public issue advertises the link to everyone who reads it.

A report gets an acknowledgement, verification from a second network, and one of three outcomes: the entry is re-pointed to a verified canonical page, moved to **Held for Verification** with the reason and date, or removed. The outcome is recorded in [docs/CHANGELOG.md](docs/CHANGELOG.md).

## What a listing does and does not mean

A listing means the plugin appeared in Google's official Antigravity Marketplace catalog (`antigravity-plugins-official` or `antigravity-plugins-partners`) and that, when added, its linked page was fetched live and confirmed to identify the product or official plugin repository. It is not a security audit of the plugin's MCP server, hooks, scripts, or vendor, and it is not an endorsement.

- Entries marked **`G`** are published in Google's official first-party marketplace (`antigravity-plugins-official`).
- Unmarked entries are published in the partner marketplace (`antigravity-plugins-partners`) and are built and maintained by third-party vendors.
- This list is independent and community-maintained. It is not affiliated with, endorsed by, or sponsored by Google LLC.
- Before installing or enabling any plugin — especially one that runs local `stdio` MCP servers, lifecycle hooks, or requests OAuth/API credentials — inspect its manifest and permissions. That decision is yours.

## What the list checks

- **At each sweep:** every new candidate URL and repository URL is fetched live with strict TLS verification and checked to confirm the page identifies the plugin itself. Candidates are screened for brand impersonation, lookalike domains, and catalog text written to steer an AI assistant. Any unverified entry is held without a link rather than listed with a guess.
- **Weekly:** a link check (`lychee`) over every generated Markdown page and Splice archive, filed as an issue on failures, and an automated diff against the live Antigravity Marketplace API (`https://antigravity.google/api/marketplace`) and web catalog (`https://antigravity.google/docs/marketplace.md`).
- **On every commit and pull request:** the generator rejects any text field containing links, markup, character references, or invisible/BiDi characters; rejects any URL carrying credentials, a port, an IP address, punycode, malformed DNS labels, or non-HTTPS schemes; rejects duplicate URLs across categories even when differing only by `www.` or a trailing slash; enforces exact `plugin_id` uniqueness and `GOOGLE_OFFICIAL` allowlist matching for `G` badges; validates `data/editorial.json`, `docs/stacks/*.md`, and `data/changes.json` under the same rules; and proves every validator against planted hostile cases (`--selftest`) before trusting `--check`. `scripts/name_url_check.py` flags URLs that look like misspellings of their own entry's name (including multi-part ccTLDs and shared PaaS subdomains).

Workflows default to a read-only `contents: read` token, `persist-credentials: false`, SHA-pinned actions, and no secrets. Scheduled jobs hold `issues: write` to file drift and link-rot reports, and the `main`-only GitHub Pages deploy job holds `pages: write` and `id-token: write`; no workflow can push to the repository.
