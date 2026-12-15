#!/usr/bin/env python3
"""Flag listed plugins whose domain looks like a misspelling of their own name.

Usage:
    python3 scripts/name_url_check.py              # report to stdout, exit 1 if anything is flagged
    python3 scripts/name_url_check.py --selftest   # prove the detector on known cases, then scan data/
    python3 scripts/name_url_check.py --quiet      # exit code only

A link checker only catches a wrong URL when it happens to be dead. A typo that lands
on a live domain (a parking page, squatter, or unrelated company) passes HTTP checks.
This script is a REPORT, never an autofix: every hit needs a human to inspect the live
site and either fix the URL or record the evidence in VERIFIED below. Stdlib only.
"""

import argparse
import json
import re
import sys
import unicodedata
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
DATA = REPO / "data" / "plugins.json"

MIN_LEN = 5   # below this, edit distance is noisy
MAX_DIST = 2  # a typo is 1-2 edits; more is a different brand

# Shared code-hosting or catalog platform hosts where the path/query identifies the plugin,
# not the registrable domain root.
PLATFORM_HOSTS = {
    "github.com",
    "gitlab.com",
    "antigravity.google",
    "workspace.google.com",
    "cloud.google.com",
    "developers.google.com",
    "developer.android.com",
    "developer.chrome.com",
    "aistudio.google.com",
}

# Pairs a human has opened and confirmed are NOT typos, with direct evidence.
VERIFIED: dict[tuple[str, str], str] = {}

MULTI_PART_SUFFIXES = (
    ".co.uk", ".org.uk", ".ac.uk", ".gov.uk",
    ".com.au", ".net.au", ".org.au",
    ".com.br", ".org.br", ".net.br",
    ".co.jp", ".ne.jp", ".or.jp",
    ".co.kr", ".or.kr",
    ".co.in", ".co.nz", ".co.za", ".co.il", ".co.id", ".co.th",
    ".com.sg", ".com.tw", ".com.hk", ".com.mx", ".com.tr", ".com.ar",
    ".com.co", ".com.pl", ".com.ua", ".com.vn", ".com.my", ".com.ph",
    ".com.cn", ".com.es", ".com.pe", ".com.sa", ".com.eg",
    ".vercel.app", ".netlify.app", ".pages.dev", ".github.io",
    ".workers.dev", ".onrender.com", ".fly.dev", ".herokuapp.com",
    ".web.app", ".firebaseapp.com", ".railway.app", ".replit.app",
    ".lovable.app", ".azurewebsites.net", ".run.app", ".streamlit.app",
)


def norm(s: str) -> str:
    s = unicodedata.normalize("NFKD", s).encode("ascii", "ignore").decode()
    return re.sub(r"[^a-z0-9]", "", s.lower())


def lev(a: str, b: str) -> int:
    if a == b:
        return 0
    prev = list(range(len(b) + 1))
    for i, ca in enumerate(a, 1):
        cur = [i]
        for j, cb in enumerate(b, 1):
            cur.append(min(prev[j] + 1, cur[j - 1] + 1, prev[j - 1] + (ca != cb)))
        prev = cur
    return prev[-1]


def domain_root(host: str) -> str:
    host = re.sub(r"^www\.", "", host.lower())
    for suf in MULTI_PART_SUFFIXES:
        if host.endswith(suf) and len(host) > len(suf):
            return host[: -len(suf)].split(".")[-1]
    return host.rsplit(".", 1)[0].split(".")[-1]


def suspicious(name: str, host: str):
    bare_host = re.sub(r"^www\.", "", host.lower())
    if bare_host in PLATFORM_HOSTS:
        return None
    n, r = norm(name), norm(domain_root(host))
    if len(n) < MIN_LEN or len(r) < MIN_LEN:
        return None
    if n in r or r in n:
        return None
    d = lev(n, r)
    return d if 0 < d <= MAX_DIST else None


def selftest() -> None:
    cases = [
        ("BirdSift", "www.birsift.com", 1, "single-character domain typo"),
        ("Datadog", "www.datadoghq.com", None, "brand + hq suffix"),
        ("Kinetik", "kineto.app", 2, "near-miss requiring human verification"),
        ("BirdSift", "www.birsift.co.uk", 1, "typo under multi-part ccTLD"),
        ("BirdSift", "birsift.vercel.app", 1, "typo under PaaS hosting suffix"),
        ("GitHub", "github.com", None, "platform host skipped"),
        ("Subframe", "subframe.com", None, "exact match"),
    ]
    for name, host, want, why in cases:
        got = suspicious(name, host)
        status = "ok " if got == want else "FAIL"
        print(f"  {status} {name:12s} {host:22s} want={want} got={got}   ({why})")
        if got != want:
            sys.exit("detector self-test failed -- do not trust this run")
    print("  self-test passed\n")


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--selftest", action="store_true", help="run detector self-test first")
    ap.add_argument("--quiet", action="store_true", help="exit code only, no report")
    args = ap.parse_args()

    if args.selftest:
        selftest()

    data = json.loads(DATA.read_text(encoding="utf-8"))
    items = data.get("plugins", [])

    hits = []
    flagged_keys = set()
    for p in items:
        m = re.match(r"https?://([^/?#]+)", p.get("url") or "")
        if not m:
            continue
        host = m.group(1)
        d = suspicious(p.get("name", ""), host)
        if not d:
            continue
        key = (p.get("name"), host)
        flagged_keys.add(key)
        note = VERIFIED.get(key)
        hits.append((d, p.get("name"), p.get("url"), note))

    stale_verified = sorted(set(VERIFIED) - flagged_keys)
    hits.sort(key=lambda h: (h[3] is not None, h[0], h[1]))
    new_hits = [h for h in hits if h[3] is None]

    if not args.quiet:
        print(
            f"scanned {len(items)} listings -- typo-shaped pairs: {len(hits)} "
            f"({len(new_hits)} unverified, {len(hits) - len(new_hits)} previously verified)"
        )
        for d, name, url, note in hits:
            if note is None:
                print(f"  NEW    d={d}  {name:34s} {url}")
        for d, name, url, note in hits:
            if note is not None:
                print(f"  ok     d={d}  {name:34s} {url}\n           verified: {note}")
        if stale_verified:
            print("\nSTALE VERIFIED entries (no longer listed or no longer flagged):")
            for name, host in stale_verified:
                print(f"  STALE  {name:34s} {host}")
    return 1 if (new_hits or stale_verified) else 0


if __name__ == "__main__":
    sys.exit(main())
