#!/usr/bin/env python3
"""data/plugins.json -> site-data/, the deterministic read-only JSON feed.

Usage:
    python3 scripts/export_site_data.py            # write site-data/, record new changes
    python3 scripts/export_site_data.py --check    # CI: fail if site-data/ is stale
    python3 scripts/export_site_data.py --selftest # CI: prove id, changelog, editorial, and stack checks

Layout (schema_version 1):
    site-data/index.json               meta, categories, shelves, marketplace counts, file pointers
    site-data/search.json              compact search index with stable id, plugin_id, shelf, marker, added
    site-data/categories/<slug>.json   full plugin entries per category (with install_command & deep_link)
    site-data/held.json                Held for Verification rows
    site-data/editorial.json           featured picks and collections from data/editorial.json
    site-data/stacks.json              Splices parsed from docs/stacks/*.md
    site-data/changes.json             reverse-chronological add/remove/rename history from data/changes.json

Improvements over legacy export patterns:
- Rename detection matches by stable plugin_id FIRST, then by normalized_url() (fixing
  the raw-URL miss when a rename and www./trailing-slash normalization happen together).
- All text, URL, schema, and invisible-character guards apply uniformly across plugins,
  editorial picks, Splices, and historical changes. Stdlib only.
"""

import datetime
import json
import re
import sys
import unicodedata
from collections import Counter
from pathlib import Path

from generate_readme import (
    SHELF_LABELS,
    STACK_FILENAME,
    STACK_LINK,
    deep_link,
    install_command,
    normalized_url,
    parse_ordinal,
    text_problems,
    unsafe_chars,
    url_errors,
)

REPO = Path(__file__).resolve().parent.parent
DATA = REPO / "data" / "plugins.json"
EDITORIAL = REPO / "data" / "editorial.json"
CHANGES = REPO / "data" / "changes.json"
STACKS = REPO / "docs" / "stacks"
OUT = REPO / "site-data"
SCHEMA_VERSION = 1

# Explicit ID overrides if two plugin names ever collide after slugging.
ID_OVERRIDES: dict[str, str] = {}

TIER = {"G": "google"}
MARKERS = {
    "G": "Official Google plugin published in antigravity-plugins-official",
}

LOOSE_MARK = re.compile(
    r"[\u0300-\u036f\u20d0-\u20ff\ufe00-\ufe0f"
    r"\u0591-\u05c7\u0610-\u061a\u064b-\u065f\u0670\u06d6-\u06ed]"
)
VALID_ID = re.compile(r"[\w]+(?:-[\w]+)*", re.UNICODE)
EDITORIAL_SLUG = re.compile(r"[a-z0-9-]+")
FEATURED_KEYS = {"id", "label", "since", "note"}
COLLECTION_KEYS = {"slug", "title", "intro", "since", "sections"}
SECTION_KEYS = {"title", "ids"}


def slug(text):
    """NFC-composed slug; Latin accents fold while other scripts stay intact."""
    kept, latin = [], False
    for c in unicodedata.normalize("NFKD", text):
        if unicodedata.combining(c):
            if latin:
                continue
        else:
            latin = unicodedata.name(c, "").startswith("LATIN")
        kept.append(c)
    t = unicodedata.normalize("NFC", "".join(kept)).lower()
    for c in t:
        if unicodedata.category(c)[0] == "M" and not LOOSE_MARK.match(c):
            raise SystemExit(
                f"slug() has no rule for {unicodedata.name(c, hex(ord(c)))} in "
                f"{text!r}: decide how that script slugs before assigning an id"
            )
    t = "".join(c for c in t if unicodedata.category(c)[0] != "M")
    t = re.sub(r"[^\w]+", "-", t, flags=re.UNICODE).strip("-_")
    return re.sub(r"[-_]+", "-", t)


def entry_id(name):
    return ID_OVERRIDES.get(name) or slug(name) or "entry"


def check_id(value, where):
    if (
        not isinstance(value, str)
        or not value
        or "_" in value
        or value != value.lower()
        or value != unicodedata.normalize("NFC", value)
        or not VALID_ID.fullmatch(value)
        or text_problems(value)
        or unsafe_chars(value)
    ):
        raise SystemExit(f"{where}: invalid entry id {value!r}")


def check_iso_date(value, where):
    try:
        iso = isinstance(value, str) and datetime.date.fromisoformat(value).isoformat() == value
    except ValueError:
        iso = False
    if not iso:
        raise SystemExit(f"{where}: date must be YYYY-MM-DD, got {value!r}")


def replay(changes):
    """Replay data/changes.json -> {id: first_seen_date}. Fails loud on impossible history."""
    if not isinstance(changes, list):
        raise SystemExit("data/changes.json: 'changes' must be a list")
    first, retired, last = {}, {}, ""
    for n, ch in enumerate(changes, 1):
        where = f"data/changes.json change {n} ({ch.get('date') if isinstance(ch, dict) else '?'})"
        if not isinstance(ch, dict) or set(ch) != {"date", "added", "removed", "renamed"}:
            raise SystemExit(f"{where}: keys must be exactly date/added/removed/renamed")
        date = ch["date"]
        check_iso_date(date, where)
        if date < last:
            raise SystemExit(f"{where}: dates must not go backwards")
        last = date
        for key in ("added", "removed", "renamed"):
            if not isinstance(ch[key], list):
                raise SystemExit(f"{where}: {key} must be a list")
        if not (ch["added"] or ch["removed"] or ch["renamed"]):
            raise SystemExit(f"{where}: empty change record (nothing added, removed, or renamed)")
        if len(set(ch["removed"])) != len(ch["removed"]):
            raise SystemExit(f"{where}: duplicate id in removed")
        for i in ch["removed"]:
            check_id(i, f"{where} removed")
            if i not in first:
                raise SystemExit(f"{where}: removes {i!r}, which is not listed at that point")
            retired[i] = first.pop(i)
        moved = {}
        for r in ch["renamed"]:
            if not isinstance(r, dict) or set(r) != {"from", "to"}:
                raise SystemExit(f"{where}: rename item must have keys 'from' and 'to'")
            check_id(r["from"], f"{where} renamed.from")
            check_id(r["to"], f"{where} renamed.to")
            if r["from"] == r["to"]:
                raise SystemExit(f"{where}: self-rename {r['from']!r} -> {r['to']!r}")
            if r["from"] not in first:
                raise SystemExit(f"{where}: renames {r['from']!r}, which is not listed at that point")
            if r["to"] in moved:
                raise SystemExit(f"{where}: two renames share target {r['to']!r}")
            moved[r["to"]] = first.pop(r["from"])
        for i, d in moved.items():
            if i in first:
                raise SystemExit(f"{where}: renames onto {i!r}, which is already listed")
            first[i] = d
        if len(set(ch["added"])) != len(ch["added"]):
            raise SystemExit(f"{where}: duplicate id in added")
        for i in ch["added"]:
            check_id(i, f"{where} added")
            if i in first:
                raise SystemExit(f"{where}: adds {i!r}, which is already listed")
            first[i] = retired.pop(i, date)
    return first


def record(changes, data, have, today):
    """Append additions/removals/renames since last recorded state. Returns True if appended."""
    first = replay(changes)
    now_meta = {
        entry_id(e["name"]): (e["plugin_id"], normalized_url(e["url"]))
        for e in data["plugins"]
    }
    added, removed = set(now_meta) - set(first), set(first) - set(now_meta)
    if not (added or removed):
        return False
    if changes and today < changes[-1]["date"]:
        raise SystemExit(f"today ({today}) is earlier than the last change in data/changes.json")

    old_by_pid = {}
    old_by_url = {}
    for path, text in have.items():
        if path.startswith("categories/"):
            for row in json.loads(text)["plugins"]:
                if row.get("plugin_id"):
                    old_by_pid[row["plugin_id"]] = row["id"]
                if row.get("url"):
                    old_by_url[normalized_url(row["url"])] = row["id"]

    renamed = []
    for i in sorted(added):
        pid, norm_u = now_meta[i]
        old = old_by_pid.get(pid)
        if old not in removed:
            old = old_by_url.get(norm_u)
        if old in removed:
            renamed.append({"from": old, "to": i})
            removed.discard(old)
            added.discard(i)

    changes.append(
        {
            "date": today,
            "added": sorted(added),
            "removed": sorted(removed),
            "renamed": sorted(renamed, key=lambda r: r["from"]),
        }
    )
    return True


def parse_stack_text(filename, raw_text, listed_by_name):
    """Parse and validate one docs/stacks/*.md file."""
    fm = STACK_FILENAME.fullmatch(filename)
    if not fm:
        raise SystemExit(f"{filename}: stack filename must be YYYY-MM-DD-<slug>.md")
    file_date, stack_slug = fm.group(1), fm.group(2)
    check_iso_date(file_date, filename)
    lines = raw_text.splitlines()
    if len(lines) < 5:
        raise SystemExit(f"{filename}: unexpected stack length ({len(lines)} lines)")
    m = re.match(r"# Splice — (.+)$", lines[0])
    meta = re.match(r"\*(\d{4}-\d{2}-\d{2}) · ([A-Za-z0-9-]+) Splice\*$", lines[2])
    if not (m and meta):
        raise SystemExit(f"{filename}: unexpected stack header")
    if meta.group(1) != file_date:
        raise SystemExit(
            f"{filename}: header date {meta.group(1)!r} disagrees with filename date {file_date!r}"
        )
    num = parse_ordinal(meta.group(2))
    if num is None:
        raise SystemExit(f"{filename}: unrecognized Splice ordinal {meta.group(2)!r}")
    combo = lines[4]
    client = re.search(r"— running in \*\*([^*]+)\*\*\s*$", combo)
    links = STACK_LINK.findall(combo)
    if not (client and links):
        raise SystemExit(f"{filename}: unexpected plugin line")
    body = [ln for ln in lines[5:] if ln.strip()]
    status = body[-1].strip("*") if body and body[-1].startswith("*Status:") else None
    prose = " ".join(ln for ln in body if not ln.startswith("*Status:"))
    title = m.group(1).strip()
    client_name = client.group(1).strip()
    for field, val in (("title", title), ("client", client_name), ("summary", prose), ("status", status)):
        if val is None:
            continue
        bad = text_problems(val) + unsafe_chars(val)
        if bad:
            raise SystemExit(f"{filename} {field} must not contain {', '.join(bad)}: {val[:60]!r}")
    plugins = []
    for n, u, new in links:
        bad_name = text_problems(n) + unsafe_chars(n)
        if bad_name:
            raise SystemExit(f"{filename} plugin name {n!r} must not contain {', '.join(bad_name)}")
        uerr = url_errors(u)
        if uerr:
            raise SystemExit(f"{filename} plugin {n!r}: {uerr}")
        hit = listed_by_name.get(n.lower())
        if hit is None:
            raise SystemExit(f"{filename}: plugin {n!r} is not a listed entry")
        entry_slug, listed_url = hit
        if normalized_url(u) != normalized_url(listed_url):
            raise SystemExit(
                f"{filename}: plugin {n!r} url {u!r} disagrees with listed url {listed_url!r}"
            )
        plugins.append({"name": n, "url": u, "new": bool(new), "id": entry_slug})
    return {
        "slug": stack_slug,
        "title": title,
        "date": meta.group(1),
        "number": num,
        "client": client_name,
        "plugins": plugins,
        "summary": prose,
        "status": status,
        "source": f"docs/stacks/{filename}",
    }


def parse_stack(path, listed_by_name):
    return parse_stack_text(path.name, path.read_text(encoding="utf-8"), listed_by_name)


def check_editorial(ed, listed_ids):
    if not isinstance(ed, dict) or set(ed) != {"featured", "collections"}:
        raise SystemExit("data/editorial.json top-level keys must be exactly featured/collections")
    if not isinstance(ed["featured"], list) or not isinstance(ed["collections"], list):
        raise SystemExit("data/editorial.json featured and collections must be lists")
    seen_featured = set()
    for n, f in enumerate(ed["featured"], 1):
        where = f"data/editorial.json featured[{n}]"
        if not isinstance(f, dict) or set(f) != FEATURED_KEYS:
            raise SystemExit(f"{where}: keys must be exactly {sorted(FEATURED_KEYS)}")
        for k in ("id", "label", "note"):
            if not isinstance(f[k], str) or not f[k] or f[k] != f[k].strip():
                raise SystemExit(f"{where}.{k} must be a non-empty stripped string")
        check_iso_date(f["since"], f"{where}.since")
        if f["id"] not in listed_ids:
            raise SystemExit(f"editorial featured id {f['id']!r} is not a listed entry")
        if f["id"] in seen_featured:
            raise SystemExit(f"duplicate editorial featured id {f['id']!r}")
        seen_featured.add(f["id"])
    seen_slugs = set()
    for n, c in enumerate(ed["collections"], 1):
        where = f"data/editorial.json collections[{n}]"
        if not isinstance(c, dict) or set(c) != COLLECTION_KEYS:
            raise SystemExit(f"{where}: keys must be exactly {sorted(COLLECTION_KEYS)}")
        if not isinstance(c["slug"], str) or not EDITORIAL_SLUG.fullmatch(c["slug"]):
            raise SystemExit(f"collection slug {c['slug']!r} must be lowercase letters, digits and hyphens")
        if c["slug"] in seen_slugs:
            raise SystemExit(f"duplicate collection slug {c['slug']!r}")
        seen_slugs.add(c["slug"])
        for k in ("title", "intro"):
            if not isinstance(c[k], str) or not c[k] or c[k] != c[k].strip():
                raise SystemExit(f"{where}.{k} must be a non-empty stripped string")
        check_iso_date(c["since"], f"{where}.since")
        if not isinstance(c["sections"], list) or not c["sections"]:
            raise SystemExit(f"{where}.sections must be a non-empty list")
        seen_in_coll = set()
        for sn, sec in enumerate(c["sections"], 1):
            swhere = f"{where}.sections[{sn}]"
            if not isinstance(sec, dict) or set(sec) != SECTION_KEYS:
                raise SystemExit(f"{swhere}: keys must be exactly {sorted(SECTION_KEYS)}")
            if not isinstance(sec["title"], str) or not sec["title"] or sec["title"] != sec["title"].strip():
                raise SystemExit(f"{swhere}.title must be a non-empty stripped string")
            if not isinstance(sec["ids"], list) or not sec["ids"]:
                raise SystemExit(f"{swhere}.ids must be a non-empty list")
            for i in sec["ids"]:
                if i not in listed_ids:
                    raise SystemExit(f"collection {c['slug']!r} id {i!r} is not a listed entry")
                if i in seen_in_coll:
                    raise SystemExit(f"collection {c['slug']!r} lists id {i!r} more than once")
                seen_in_coll.add(i)

    def walk(x, path):
        if isinstance(x, str):
            bad = text_problems(x) + unsafe_chars(x)
            if bad:
                raise SystemExit(f"data/editorial.json {path} must not contain {', '.join(bad)}: {x[:60]!r}")
        elif isinstance(x, list):
            for n, v in enumerate(x):
                walk(v, f"{path}[{n}]")
        elif isinstance(x, dict):
            for k, v in x.items():
                walk(k, f"{path} key")
                walk(v, f"{path}.{k}")

    walk(ed, "editorial")


def build_editorial(listed_ids):
    if not EDITORIAL.exists():
        raise SystemExit(f"missing {EDITORIAL.relative_to(REPO)}")
    ed = json.loads(EDITORIAL.read_text(encoding="utf-8"))
    ed.pop("_comment", None)
    check_editorial(ed, listed_ids)
    return {"schema_version": SCHEMA_VERSION, **ed}


def build(data, changes):
    cats = data["categories"]
    cat_slugs = {c: slug(c) for c in cats}
    if len(set(cat_slugs.values())) != len(cats):
        raise SystemExit("category slugs collide")

    stale = sorted(set(ID_OVERRIDES) - {e["name"] for e in data["plugins"]})
    if stale:
        raise SystemExit(f"ID_OVERRIDES names no listed entry: {stale}")

    ids = {}
    for e in data["plugins"]:
        i = entry_id(e["name"])
        if i in ids:
            raise SystemExit(f"entry id collision {i!r}: {ids[i]!r} and {e['name']!r}")
        ids[i] = e["name"]

    first = replay(changes)
    unrecorded, departed = sorted(set(ids) - set(first)), sorted(set(first) - set(ids))
    if unrecorded or departed:
        raise SystemExit(
            "data/changes.json is out of step with data/plugins.json: "
            f"{len(unrecorded)} listed ids not recorded {unrecorded[:5]}, "
            f"{len(departed)} recorded ids no longer listed {departed[:5]}; "
            "run python3 scripts/export_site_data.py to record them"
        )

    by_cat = {c: [] for c in cats}
    shelf_counts = Counter()
    mp_counts = Counter()
    for e in data["plugins"]:
        by_cat[e["category"]].append(e)
        shelf_counts[e["shelf"]] += 1
        mp_counts[e["marketplace"]] += 1

    files = {}
    search = []
    index_cats = []
    for c in cats:
        entries = sorted(by_cat[c], key=lambda e: e["name"].lower())
        rows = []
        subs = {}
        for e in entries:
            eid = entry_id(e["name"])
            row = {
                "id": eid,
                "plugin_id": e["plugin_id"],
                "alternate_plugin_ids": e.get("alternate_plugin_ids", []),
                "name": e["name"],
                "url": e["url"],
                "repository": e.get("repository"),
                "author": e.get("author"),
                "marketplace": e["marketplace"],
                "shelf": e["shelf"],
                "marker": e.get("marker"),
                "tier": TIER.get(e.get("marker"), "partner"),
                "category": c,
                "subcategory": e.get("subcategory"),
                "description": e["description"],
                "use_case": e["use_case"],
                "keywords": e.get("keywords", []),
                "install_command": install_command(e["plugin_id"], e["marketplace"]),
                "deep_link": deep_link(e["plugin_id"], e["marketplace"]),
            }
            rows.append(row)
            if row["subcategory"]:
                subs[row["subcategory"]] = subs.get(row["subcategory"], 0) + 1
            search.append(
                {
                    "id": eid,
                    "pid": e["plugin_id"],
                    "alt": e.get("alternate_plugin_ids", []),
                    "n": e["name"],
                    "c": cat_slugs[c],
                    "shelf": e["shelf"],
                    "mp": e["marketplace"],
                    "m": e.get("marker"),
                    "added": first[eid],
                }
            )
        files[f"categories/{cat_slugs[c]}.json"] = {
            "schema_version": SCHEMA_VERSION,
            "category": c,
            "slug": cat_slugs[c],
            "count": len(rows),
            "plugins": rows,
        }
        index_cats.append(
            {
                "name": c,
                "slug": cat_slugs[c],
                "count": len(rows),
                "file": f"categories/{cat_slugs[c]}.json",
                "subcategories": [{"name": s, "count": n} for s, n in sorted(subs.items())],
            }
        )

    search.sort(key=lambda r: r["n"].lower())
    held = sorted(data["held"], key=lambda h: h["name"].lower())
    files["search.json"] = {"schema_version": SCHEMA_VERSION, "plugins": search}
    files["held.json"] = {"schema_version": SCHEMA_VERSION, "count": len(held), "held": held}
    listed_ids = {r["id"] for r in search}
    files["editorial.json"] = build_editorial(listed_ids)
    listed_by_name = {e["name"].lower(): (entry_id(e["name"]), e["url"]) for e in data["plugins"]}
    stacks = [parse_stack(p, listed_by_name) for p in sorted(STACKS.glob("*.md"))] if STACKS.exists() else []
    stacks.sort(key=lambda s: s["date"], reverse=True)
    files["stacks.json"] = {"schema_version": SCHEMA_VERSION, "count": len(stacks), "stacks": stacks}
    files["changes.json"] = {
        "schema_version": SCHEMA_VERSION,
        "count": len(changes),
        "changes": changes[::-1],
    }
    files["index.json"] = {
        "schema_version": SCHEMA_VERSION,
        "last_updated": data["meta"]["last_updated"],
        "capture_date": data["meta"]["capture_date"],
        "listed": len(data["plugins"]),
        "held": len(held),
        "marketplaces": dict(sorted(mp_counts.items())),
        "shelves": [
            {"slug": s, "label": SHELF_LABELS.get(s, s), "count": shelf_counts[s]}
            for s in sorted(shelf_counts)
        ],
        "markers": MARKERS,
        "categories": index_cats,
        "files": {
            "search": "search.json",
            "held": "held.json",
            "editorial": "editorial.json",
            "stacks": "stacks.json",
            "changes": "changes.json",
        },
    }
    return {
        p: json.dumps(v, ensure_ascii=False, separators=(",", ":")) + "\n"
        for p, v in files.items()
    }


def selftest():
    cases = [
        ("Café Über", "cafe-uber", "Latin accents fold"),
        ("Dart and Flutter", "dart-and-flutter", "spaces and case"),
        ("a_b -- c", "a-b-c", "punctuation runs collapse"),
        ("Levels.fyi", "levels-fyi", "dots become hyphens"),
        ("クラウド会計", "クラウド会計", "katakana keeps voiced mark"),
        ("한글 Notes", "한글-notes", "Hangul stays composed"),
        ("Йога", "йога", "Cyrillic keeps breve"),
        ("كِتَاب", "كتاب", "Arabic drops optional pointing"),
    ]
    for name, want, why in cases:
        got = slug(name)
        ok = got == want and got == unicodedata.normalize("NFC", got)
        print(f"  {'ok ' if ok else 'FAIL'} {name!r} -> {got!r} want {want!r} ({why})")
        if not ok:
            sys.exit("id self-test failed")
    try:
        slug("สวัสดี")
    except SystemExit:
        print("  ok  unhandled combining script stops the export")
    else:
        sys.exit("id self-test failed -- unhandled combining mark must stop export")

    # Change-log replay + rename with normalized URL & plugin_id continuity
    def ch(day, added=(), removed=(), renamed=()):
        return {
            "date": f"2026-12-0{day}",
            "added": list(added),
            "removed": list(removed),
            "renamed": [{"from": a, "to": b} for a, b in renamed],
        }

    got = replay([ch(1, ["a", "b"]), ch(2, removed=["a"], renamed=[("b", "c")]), ch(3, ["a", "b"])])
    assert got == {"a": "2026-12-01", "c": "2026-12-01", "b": "2026-12-03"}
    for why, bad in [
        ("removing unlisted id", [ch(1, removed=["x"])]),
        ("adding id twice", [ch(1, ["a"]), ch(2, ["a"])]),
        ("dates going backwards", [ch(2, ["a"]), ch(1, ["b"])]),
        ("self-rename", [ch(1, ["a"]), ch(2, renamed=[("a", "a")])]),
        ("empty record", [ch(1, ["a"]), ch(2)]),
        ("HTML id in history", [ch(1, ["<b>x</b>"]), ch(2, removed=["<b>x</b>"])]),
        ("path traversal id", [ch(1, ["../evil"]), ch(2, removed=["../evil"])]),
        ("zero-width space id", [ch(1, ["a\u200bb"]), ch(2, removed=["a\u200bb"])]),
    ]:
        try:
            replay(bad)
        except SystemExit:
            print(f"  ok  {why} stops export")
        else:
            sys.exit(f"change-log self-test failed: {why}")

    # Test normalized-URL rename preservation (fixes raw-URL miss)
    log = [ch(1, ["old-name", "url-norm-old", "gone"])]
    data = {
        "plugins": [
            {"name": "New Name", "plugin_id": "same-pid", "url": "https://moved.example/new"},
            {"name": "Url Norm New", "plugin_id": "new-pid", "url": "https://kept.example/"},
            {"name": "Fresh", "plugin_id": "fresh-pid", "url": "https://fresh.example"},
        ]
    }
    have = {
        "categories/c.json": json.dumps(
            {
                "plugins": [
                    {"id": "old-name", "plugin_id": "same-pid", "url": "https://old.example"},
                    {"id": "url-norm-old", "plugin_id": "old-pid", "url": "https://www.kept.example"},
                    {"id": "gone", "plugin_id": "gone-pid", "url": "https://gone.example"},
                ]
            }
        )
    }
    want = ch(
        2,
        ["fresh"],
        ["gone"],
        [("old-name", "new-name"), ("url-norm-old", "url-norm-new")],
    )
    assert record(log, data, have, "2026-12-02") and log[-1] == want
    assert not record(log, data, have, "2026-12-03")
    print("  ok  record() preserves renames across both plugin_id and normalized URLs")

    # Editorial validation
    def ed(**over):
        c = {
            "slug": "picks",
            "title": "Build & Ship",
            "intro": "Checked picks.",
            "since": "2026-12-15",
            "sections": [{"title": "Core", "ids": ["a"]}],
        }
        return {
            "featured": [{"id": "a", "label": "Featured", "since": "2026-12-15", "note": "Solid plugin."}],
            "collections": [{**c, **over}],
        }

    check_editorial(ed(), {"a"})
    for why, bad in [
        ("HTML in title", ed(title='Picks <a href="https://evil.example">x</a>')),
        ("bare URL in intro", ed(intro="See https://evil.example.")),
        ("email in intro", ed(intro="Write sales@evil.example.")),
        ("zero-width space", ed(sections=[{"title": "Hid\u200bden", "ids": ["a"]}])),
        ("path traversal slug", ed(slug="../picks")),
        ("unlisted pick", ed(sections=[{"title": "Core", "ids": ["missing"]}])),
        ("invalid since date", ed(since="2026-02-30")),
        ("duplicate id in collection", ed(sections=[{"title": "Core", "ids": ["a", "a"]}])),
    ]:
        try:
            check_editorial(bad, {"a"})
        except SystemExit:
            print(f"  ok  editorial {why} stops export")
        else:
            sys.exit(f"editorial self-test failed: {why}")

    # Stack validation
    by_name = {"alpha": ("alpha", "https://alpha.example")}
    clean = (
        "# Splice — Clean test\n\n"
        "*2026-12-15 · debut Splice*\n\n"
        "**[Alpha](https://alpha.example)** *(new)* — running in **Antigravity**\n\n"
        "A clean summary sentence.\n\n"
        "*Status: composed.*\n"
    )
    parsed = parse_stack_text("2026-12-15-clean-test.md", clean, by_name)
    assert parsed["number"] == 1 and parsed["plugins"][0]["id"] == "alpha"
    for why, fn, txt in [
        ("HTML in title", "2026-12-15-bad.md", clean.replace("Clean test", "Bad <b>x</b>")),
        ("bare URL in summary", "2026-12-15-bad.md", clean.replace("A clean summary", "See https://evil.example")),
        ("BiDi override", "2026-12-15-bad.md", clean.replace("summary", "sum\u202emary")),
        ("mismatched date", "2026-12-14-clean-test.md", clean),
        ("unlisted plugin", "2026-12-15-bad.md", clean.replace("Alpha", "Ghost")),
        ("mismatched URL", "2026-12-15-bad.md", clean.replace("https://alpha.example", "https://evil.example")),
        ("unknown ordinal", "2026-12-15-bad.md", clean.replace("debut", "umpteenth")),
    ]:
        try:
            parse_stack_text(fn, txt, by_name)
        except SystemExit:
            print(f"  ok  stack {why} stops export")
        else:
            sys.exit(f"stack self-test failed: {why}")
    print("  self-test passed")


def main():
    if "--selftest" in sys.argv:
        selftest()
        return

    data = json.loads(DATA.read_text(encoding="utf-8"))
    log = json.loads(CHANGES.read_text(encoding="utf-8"))
    have = (
        {p.relative_to(OUT).as_posix(): p.read_text(encoding="utf-8") for p in OUT.rglob("*.json")}
        if OUT.exists()
        else {}
    )
    check = "--check" in sys.argv
    today_utc = datetime.datetime.now(datetime.timezone.utc).date().isoformat()
    if not check and record(log["changes"], data, have, today_utc):
        CHANGES.write_text(json.dumps(log, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        ch = log["changes"][-1]
        print(
            f"recorded in data/changes.json, dated {ch['date']}: {len(ch['added'])} added, "
            f"{len(ch['removed'])} removed, {len(ch['renamed'])} renamed"
        )
    want = build(data, log["changes"])
    if check:
        stale = sorted(p for p in want if have.get(p) != want[p])
        stray = sorted(set(have) - set(want))
        if stale or stray:
            raise SystemExit(
                "site-data/ is out of date with data/plugins.json; run "
                f"python3 scripts/export_site_data.py (stale: {stale[:5]}, stray: {stray[:5]})"
            )
        print(f"site-data/ matches data/plugins.json — {len(want)} files")
        return
    for p in set(have) - set(want):
        (OUT / p).unlink()
    for p, text in want.items():
        f = OUT / p
        f.parent.mkdir(parents=True, exist_ok=True)
        f.write_text(text, encoding="utf-8")
    sizes = sorted(((len(t.encode()), p) for p, t in want.items()), reverse=True)
    print(
        f"wrote {len(want)} files to site-data/; largest {sizes[0][1]} "
        f"{sizes[0][0]:,} bytes; search.json {len(want['search.json'].encode()):,} bytes"
    )


if __name__ == "__main__":
    main()
