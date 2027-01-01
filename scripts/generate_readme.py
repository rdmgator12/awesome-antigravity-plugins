#!/usr/bin/env python3
"""Emit README.md (and optional categories/*.md / HELD.md) from data/plugins.json.

Usage:
    python3 scripts/generate_readme.py            # regenerate README.md (+ split pages if enabled)
    python3 scripts/generate_readme.py --check    # CI: verify every generated file matches data/
    python3 scripts/generate_readme.py --selftest # CI: prove every validator and renderer rule

data/plugins.json is the single source of truth. Render switches live in
data/plugins.json meta.render so flagless CI --check is deterministic against
versioned input. The featured Splice in README.md is rendered automatically from
the newest file in docs/stacks/*.md (when present), keeping README.template.md
free of sweep-specific copy. Stdlib only.
"""

import datetime
import json
import re
import sys
import unicodedata
from collections import Counter
from pathlib import Path
from urllib.parse import urlsplit

REPO = Path(__file__).resolve().parent.parent
DATA = REPO / "data" / "plugins.json"
TEMPLATE = REPO / "README.template.md"
README = REPO / "README.md"
HELD_PAGE = REPO / "HELD.md"
CATEGORIES_DIR = REPO / "categories"
STACKS_DIR = REPO / "docs" / "stacks"

REPO_URL = "https://github.com/rdmgator12/awesome-antigravity-plugins"
MARKETPLACE_WEB_URL = "https://antigravity.google/docs/marketplace/"

# GitHub truncates markdown rendering at ~512 KB; fail well before it.
RENDER_CEILING = 500_000
# Move the Held table to HELD.md once it grows past 50 rows so README.md stays compact.
HELD_SPLIT_THRESHOLD = 50

TERMINAL = (".", "。", "!")
INDEX_SECTION = "Categories"
HELD_SECTION_TITLE = "Held for Verification"
RELATED_SECTION_TITLE = "Related"

STRUCTURAL_TOKENS = {
    "{{TOC}}",
    "{{PLUGINS_BODY}}",
    "{{HELD_SECTION}}",
    "{{SPLICE_BLOCK}}",
}
SIMPLE_TOKENS = {
    "{{LISTED}}",
    "{{HELD_SUMMARY}}",
    "{{TRACKED_SUMMARY}}",
    "{{NCAT}}",
    "{{LAST_UPDATED}}",
    "{{CAPTURE_DATE}}",
    "{{GOOGLE_COUNT}}",
    "{{PARTNER_COUNT}}",
}
KNOWN_TOKENS = STRUCTURAL_TOKENS | SIMPLE_TOKENS

ENTRY_KEYS = {
    "name",
    "plugin_id",
    "marketplace",
    "shelf",
    "marker",
    "url",
    "category",
    "description",
    "use_case",
}
OPTIONAL_ENTRY_KEYS = {
    "repository",
    "author",
    "keywords",
    "alternate_plugin_ids",
    "subcategory",
}
HELD_KEYS = {"name", "plugin_id", "catalog_description", "why_held"}
HELD_HEADER = ("Plugin", "Plugin ID", "Catalog description", "Why held")
INDEX_HEADER = ("Category", "Plugins")
HUB_HEADER = ("Subcategory", "Plugins")

MARKETPLACES = (
    "antigravity-plugins-official",
    "antigravity-plugins-partners",
)
KNOWN_SHELVES = (
    "build-with-google",
    "business",
    "cloud",
    "design",
    "developer-tools",
    "google-workspace",
    "productivity",
    "science",
)
SHELF_LABELS = {
    "build-with-google": "Build with Google",
    "business": "Business",
    "cloud": "Cloud Hosting & Deployment",
    "design": "Design, Creative & Media",
    "developer-tools": "Developer Tools",
    "google-workspace": "Google Workspace",
    "productivity": "Productivity & Project Management",
    "science": "Science",
}

# Strict prose / link / Unicode guards (no markup, links, entities, emails, or invisible chars).
UNSAFE_TEXT = ("<", ">", "`", "](", "://", "\\")
ENTITY = re.compile(r"&(?:#[0-9]+|#[xX][0-9A-Fa-f]+|[A-Za-z][A-Za-z0-9]*);")
EMAIL = re.compile(r"[A-Za-z0-9._+-]@(?=[A-Za-z0-9._-]*\.[A-Za-z0-9_-])")
NAME_UNSAFE = ("<", ">", "`", "://")
NAME_ESCAPE = re.compile(r"\\(?:\S|$)")
URL_UNSAFE = '"\\<>{}|^`('
URL_HOST = re.compile(r"https://([^/?#]*)")
PLUGIN_ID_RE = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.-]*")
HEADING = re.compile(r"[A-Za-z0-9 ]+")
LAST_UPDATED = re.compile(r"[A-Z][a-z]+ [0-9]{1,2}, [0-9]{4}")
CAPTURE_DATE = re.compile(r"[0-9]{4}-[0-9]{2}-[0-9]{2}")

IGNORABLE = (
    (0x034F, 0x034F),
    (0x115F, 0x1160),
    (0x17B4, 0x17B5),
    (0x180B, 0x180F),
    (0x3164, 0x3164),
    (0xFE00, 0xFE0F),
    (0xFFA0, 0xFFA0),
    (0xE0100, 0xE01EF),
)
BLANK = {0x2800, 0xFFFC, 0x16FE4, 0x1D159}

# Allowlists live in scripts/, not data/, so a data-only PR cannot weaken its own guard.
# Official Google plugins published in antigravity-plugins-official (carry marker "G").
GOOGLE_OFFICIAL = {
    "android-cli-plugin",
    "blender",
    "boost",
    "cad",
    "chemistry",
    "chrome-devtools-plugin",
    "data-agent-kit-plugin",
    "deep-review",
    "earth-science",
    "egm",
    "firebase",
    "flutter",
    "gcalendar",
    "gdocs",
    "gdrive",
    "gemini-api",
    "genomics",
    "github",
    "gmail",
    "google-antigravity-sdk",
    "google-cloud-developer",
    "google-developer-knowledge",
    "google-health-developer",
    "google-home-developer",
    "google_maps_platform",
    "gsheets",
    "gslides",
    "human-robot-interaction",
    "looker",
    "mass-spectrometry",
    "modern-web-guidance-plugin",
    "robotics-hardware-design",
    "robotics-overview",
    "robotics-planning-and-control",
    "robotics-simulation",
    "science-overview",
    "scientific-literature",
    "stitch",
    "structural-biology",
}

# Subcategory allowlist for split-category mode when a category grows large enough to subdivide.
SUBCATEGORIES: dict[str, tuple[str, ...]] = {}

STACK_FILENAME = re.compile(r"(\d{4}-\d{2}-\d{2})-([a-z0-9-]+)\.md")
STACK_LINK = re.compile(r"\*\*\[([^\]]+)\]\((https://[^)]+)\)\*\*( \*\(new\)\*)?")
ORDINALS = {
    "debut": 1, "first": 1, "second": 2, "third": 3, "fourth": 4, "fifth": 5,
    "sixth": 6, "seventh": 7, "eighth": 8, "ninth": 9, "tenth": 10,
    "eleventh": 11, "twelfth": 12, "thirteenth": 13, "fourteenth": 14, "fifteenth": 15,
    "sixteenth": 16, "seventeenth": 17, "eighteenth": 18, "nineteenth": 19, "twentieth": 20,
    "twenty-first": 21, "twenty-second": 22, "twenty-third": 23, "twenty-fourth": 24,
    "twenty-fifth": 25, "twenty-sixth": 26, "twenty-seventh": 27, "twenty-eighth": 28,
    "twenty-ninth": 29, "thirtieth": 30,
}
NUMERIC_ORDINAL = re.compile(r"([1-9][0-9]*)(?:st|nd|rd|th)")


def unsafe_chars(value):
    """Return sorted U+XXXX strings for hidden, control, bidi, non-ASCII space, or blank chars."""
    return sorted(
        {
            f"U+{ord(c):04X}"
            for c in value
            if unicodedata.category(c) in ("Cc", "Cf", "Co", "Cs", "Cn", "Zl", "Zp")
            or (unicodedata.category(c) == "Zs" and c != " ")
            or ord(c) in BLANK
            or any(lo <= ord(c) <= hi for lo, hi in IGNORABLE)
        }
    )


def text_problems(value):
    """Return list of prose elements that would render as a link or markup."""
    found = [repr(token) for token in UNSAFE_TEXT if token in value]
    if "www." in value.lower():
        found.append(repr("www."))
    if ENTITY.search(value):
        found.append("a character reference such as '&#58;'")
    if EMAIL.search(value):
        found.append("an email address")
    return found


def url_problem(url):
    """Why a link host is refused, or None."""
    m = URL_HOST.match(url)
    if not m:
        return "has no host"
    host = m.group(1)
    if "@" in host:
        return "carries userinfo before the host"
    if ":" in host:
        return "carries a port"
    if not re.fullmatch(r"[a-z0-9.-]+", host):
        return "host is not lowercase ASCII"
    if "" in host.split("."):
        return "host has an empty label (a leading, trailing or doubled dot)"
    if any(lbl.startswith("-") or lbl.endswith("-") for lbl in host.split(".")):
        return "host has a label starting or ending with a hyphen"
    if host.startswith("xn--") or ".xn--" in host:
        return "host is punycode (an internationalized domain needs a deliberate exception here)"
    if "." not in host or not re.fullmatch(r"[a-z]+", host.rsplit(".", 1)[1]):
        return "host is not a domain name"
    return None


def url_errors(url):
    """Why a link URL is refused (single reason string), or None. Shared by export_site_data."""
    if not isinstance(url, str) or not url.startswith("https://"):
        return "url must start with https://"
    if ")" in url or " " in url or "\n" in url or "\r" in url:
        return "url must not contain ')', spaces, or newlines"
    if any(c in url for c in URL_UNSAFE):
        return f"url must not contain any of {' '.join(URL_UNSAFE)}: {url}"
    if ENTITY.search(url):
        return f"url must not contain a character reference: {url}"
    if unsafe_chars(url):
        return f"url contains unsafe characters {unsafe_chars(url)}: {url}"
    prob = url_problem(url)
    if prob:
        return f"url {prob}: {url}"
    return None


def normalized_url(url):
    """Canonical key for duplicate and rename checks (ignores www. and trailing '/')."""
    sp = urlsplit(url)
    host = sp.netloc.lower()
    if host.startswith("www."):
        host = host[4:]
    return (host, sp.path.rstrip("/"), sp.query, sp.fragment)


def valid_calendar_date(key, value):
    """True if value is a real calendar date matching the meta.<key> display format."""
    if key == "last_updated":
        try:
            parsed = datetime.datetime.strptime(value, "%B %d, %Y")
        except ValueError:
            return False
        return parsed.strftime("%B %d, %Y").replace(" 0", " ") == value
    if key == "capture_date":
        try:
            return datetime.date.fromisoformat(value).isoformat() == value
        except ValueError:
            return False
    return False


def slugify(title):
    return re.sub(r"[^a-z0-9 -]", "", title.lower()).replace(" ", "-")


def parse_ordinal(word):
    low = word.lower()
    if low in ORDINALS:
        return ORDINALS[low]
    m = NUMERIC_ORDINAL.fullmatch(low)
    return int(m.group(1)) if m else None


def install_command(plugin_id, marketplace):
    if marketplace == "antigravity-plugins-official":
        return f"agy plugin install {plugin_id}"
    return f"agy plugin install {plugin_id}@{marketplace}"


def deep_link(plugin_id, marketplace):
    return f"antigravity://customizations/marketplaces/{marketplace}/plugins/{plugin_id}"


def render_entry(entry):
    mk = f" **`{entry['marker']}`**" if entry.get("marker") else ""
    return (
        f"- [{entry['name']}]({entry['url']}){mk}"
        f" - {entry['description']} *Use case: {entry['use_case']}*"
    )


def category_path(cat):
    return f"categories/{slugify(cat)}.md"


def subcategory_path(cat, sub):
    return f"categories/{slugify(cat)}.{slugify(sub)}.md"


def file_name(path):
    return path.rsplit("/", 1)[1]


def plugin_count(n):
    return f"{n:,} plugin{'s' if n != 1 else ''}"


def render_table(header, rows):
    widths = [
        max(len(header[i]), max((len(r[i]) for r in rows), default=0))
        for i in range(len(header))
    ]

    def line(cells):
        return "| " + " | ".join(c.ljust(w) for c, w in zip(cells, widths)) + " |"

    sep = "| " + " | ".join("-" * w for w in widths) + " |"
    return "\n".join([line(header), sep] + [line(r) for r in rows])


def render_held_table(rows):
    rows = sorted(rows, key=lambda r: r["name"].lower())
    keys = ("name", "plugin_id", "catalog_description", "why_held")
    return render_table(HELD_HEADER, [tuple(r[k] for k in keys) for r in rows])


def load_latest_splice(stacks_dir=STACKS_DIR):
    """Parse the newest docs/stacks/*.md for the README tip block, or return None."""
    if not stacks_dir.exists():
        return None
    files = sorted(stacks_dir.glob("*.md"))
    if not files:
        return None
    path = files[-1]
    raw = path.read_text(encoding="utf-8")
    lines = raw.splitlines()
    if len(lines) < 5:
        return None
    m_title = re.match(r"# Splice — (.+)$", lines[0])
    m_meta = re.match(r"\*(\d{4}-\d{2}-\d{2}) · ([A-Za-z0-9-]+) Splice\*$", lines[2])
    if not (m_title and m_meta):
        return None
    combo = lines[4]
    client = re.search(r"— running in \*\*([^*]+)\*\*\s*$", combo)
    links = STACK_LINK.findall(combo)
    if not (client and links):
        return None
    body = [ln for ln in lines[5:] if ln.strip()]
    prose = " ".join(ln.strip("*") if ln.startswith("*Status:") else ln for ln in body)
    date_obj = datetime.date.fromisoformat(m_meta.group(1))
    nice_date = date_obj.strftime("%B %d, %Y").replace(" 0", " ")
    names = " · ".join(f"{n}{' *(new)*' if new else ''}" for n, _u, new in links)
    return {
        "title": m_title.group(1).strip(),
        "nice_date": nice_date,
        "names": names,
        "client": client.group(1).strip(),
        "prose": prose,
    }


def render_splice_block(splice):
    if not splice:
        return ""
    return (
        "\n\n"
        "> [!TIP]\n"
        f"> ### Splice — {splice['nice_date']}\n"
        ">\n"
        "> Each sweep can feature a Splice: a real workflow combining several Antigravity plugins for one job. "
        "Past Splices are archived in [docs/stacks](docs/stacks/); sweep history lives in the [changelog](docs/CHANGELOG.md).\n"
        ">\n"
        f"> **{splice['title']}** — {splice['names']} · running in **{splice['client']}**\n"
        ">\n"
        f"> {splice['prose']}"
    )


def page_subcategories(data, entries):
    if not data["meta"]["render"]["subcategory_headings"]:
        return []
    return sorted(
        {e["subcategory"] for e in entries if e.get("subcategory")}, key=str.lower
    )


ALL_CATEGORIES = f"[All categories](../README.md#{slugify(INDEX_SECTION)})"


def page_top(data, title, trail, count):
    header = list(trail)
    if data["meta"]["render"]["category_counts"]:
        header.append(plugin_count(count))
    header.append(f"Last updated {data['meta']['last_updated']}")
    header.append(f"[Star the list]({REPO_URL}) if it helped")
    return [
        "<!-- Generated from data/plugins.json by scripts/generate_readme.py. Edit the data, not this file. -->",
        "",
        f"# {title}",
        "",
        " · ".join(header),
        "",
        "Plugins marked **`G`** are official Google plugins (`antigravity-plugins-official`); "
        "unmarked entries are verified partner plugins (`antigravity-plugins-partners`). "
        "Methodology and the held-entry policy are in the [README](../README.md) and [CONTRIBUTING.md](../CONTRIBUTING.md).",
        "",
    ]


def render_category_page(data, cat, entries):
    lines = page_top(data, cat, [ALL_CATEGORIES], len(entries))
    lines += [render_entry(e) for e in entries] + [""]
    return "\n".join(lines)


def render_hub_page(data, cat, groups):
    lines = page_top(data, cat, [ALL_CATEGORIES], sum(len(g) for g in groups.values()))
    rows = [
        (f"[{sub}]({file_name(subcategory_path(cat, sub))})", f"{len(group):,}")
        for sub, group in groups.items()
    ]
    lines += [
        "This category is split by subcategory, one page each.",
        "",
        render_table(HUB_HEADER, rows),
        "",
    ]
    return "\n".join(lines)


def render_subcategory_page(data, cat, sub, groups):
    trail = [ALL_CATEGORIES, f"[{cat}]({file_name(category_path(cat))})"]
    lines = page_top(data, f"{cat}: {sub}", trail, len(groups[sub]))
    siblings = [
        f"**{s}**" if s == sub else f"[{s}]({file_name(subcategory_path(cat, s))})"
        for s in groups
    ]
    lines += [" · ".join(siblings), ""]
    lines += [render_entry(e) for e in groups[sub]] + [""]
    return "\n".join(lines)


def category_pages(data, cat, entries):
    entries = sorted(entries, key=lambda e: e["name"].lower())
    subs = page_subcategories(data, entries)
    if not subs:
        return {category_path(cat): render_category_page(data, cat, entries)}
    groups = {s: [e for e in entries if e.get("subcategory") == s] for s in subs}
    pages = {category_path(cat): render_hub_page(data, cat, groups)}
    for sub in subs:
        pages[subcategory_path(cat, sub)] = render_subcategory_page(
            data, cat, sub, groups
        )
    return pages


def render_held_page(data):
    lines = [
        "<!-- Generated from data/plugins.json by scripts/generate_readme.py. Edit the data, not this file. -->",
        "",
        f"# {HELD_SECTION_TITLE}",
        "",
        f"[Back to README](README.md) · {len(data['held']):,} held · Last updated {data['meta']['last_updated']}",
        "",
        "These plugins appear in Google's Antigravity Marketplace catalog, but no canonical vendor page or repository URL "
        "could be confirmed yet. They are listed here without a link rather than with a guessed URL. Open an issue or PR "
        "with a verifiable product or repository URL to graduate an entry.",
        "",
        render_held_table(data["held"]),
        "",
    ]
    return "\n".join(lines)


def render_toc(data, split_categories, has_held):
    items = []
    if split_categories:
        items.append(INDEX_SECTION)
    else:
        items.extend(data["categories"])
    if has_held:
        items.append(HELD_SECTION_TITLE)
    items.append(RELATED_SECTION_TITLE)
    return "\n".join(f"- [{t}](#{slugify(t)})" for t in items)


def render_single_page_body(data, by_cat):
    sections = []
    for cat in data["categories"]:
        entries = sorted(by_cat[cat], key=lambda e: e["name"].lower())
        lines = [f"## {cat}", ""]
        subs = page_subcategories(data, entries)
        if subs:
            for sub in subs:
                group = [e for e in entries if e.get("subcategory") == sub]
                lines.append(f"### {sub}")
                lines.append("")
                lines.extend(render_entry(e) for e in group)
                lines.append("")
            sections.append("\n".join(lines).rstrip())
        else:
            lines.extend(render_entry(e) for e in entries)
            sections.append("\n".join(lines))
    return "\n\n".join(sections)


def render_split_index_body(data, by_cat):
    rows = [
        (f"[{cat}]({category_path(cat)})", f"{len(by_cat[cat]):,}")
        for cat in data["categories"]
    ]
    return (
        f"## {INDEX_SECTION}\n\n"
        "Each category has its own page; large categories are split again by subcategory.\n\n"
        + render_table(INDEX_HEADER, rows)
    )


def render_held_section(held):
    if not held:
        return ""
    if len(held) > HELD_SPLIT_THRESHOLD:
        return (
            f"\n\n## {HELD_SECTION_TITLE}\n\n"
            f"{len(held):,} Marketplace plugins are currently held pending vendor URL verification — "
            "see [HELD.md](HELD.md) for the full table and how to graduate an entry."
        )
    return (
        f"\n\n## {HELD_SECTION_TITLE}\n\n"
        "Every link above was fetched live and verified against the product or official plugin repository. "
        "These Marketplace plugins could not be confirmed yet and are listed here without a link rather than with a guessed URL. "
        "Open an issue or PR with a verifiable canonical URL to graduate an entry.\n\n"
        + render_held_table(held)
    )


def build_outputs(data, template, splice=None):
    """Return {relative_path: utf8_bytes} for README.md plus any generated split pages."""
    by_cat = {c: [] for c in data["categories"]}
    for e in data["plugins"]:
        by_cat[e["category"]].append(e)

    split_categories = data["meta"]["render"]["split_categories"]
    held = data["held"]
    n_listed = len(data["plugins"])
    n_held = len(held)
    n_google = sum(1 for e in data["plugins"] if e["marketplace"] == "antigravity-plugins-official")
    n_partner = sum(1 for e in data["plugins"] if e["marketplace"] == "antigravity-plugins-partners")

    held_summary = f", plus {n_held:,} held pending verification" if n_held else ""
    tracked_summary = f"{n_listed:,} listed + {n_held:,} held" if n_held else f"{n_listed:,} listed"

    body = (
        render_split_index_body(data, by_cat)
        if split_categories
        else render_single_page_body(data, by_cat)
    )
    subs = {
        "{{LAST_UPDATED}}": data["meta"]["last_updated"],
        "{{CAPTURE_DATE}}": data["meta"]["capture_date"],
        "{{LISTED}}": f"{n_listed:,}",
        "{{HELD_SUMMARY}}": held_summary,
        "{{TRACKED_SUMMARY}}": tracked_summary,
        "{{NCAT}}": str(len(data["categories"])),
        "{{GOOGLE_COUNT}}": f"{n_google:,}",
        "{{PARTNER_COUNT}}": f"{n_partner:,}",
        "{{SPLICE_BLOCK}}": render_splice_block(splice),
        "{{TOC}}": render_toc(data, split_categories, bool(held)),
        "{{PLUGINS_BODY}}": body,
        "{{HELD_SECTION}}": render_held_section(held),
    }

    out = template
    for k, v in subs.items():
        out = out.replace(k, v)
    leftover = re.findall(r"\{\{[^}]*\}\}", out)
    if leftover:
        sys.exit(f"UNFILLED placeholders: {sorted(set(leftover))}")

    outputs = {"README.md": out.encode("utf-8")}
    if split_categories:
        for cat in data["categories"]:
            for path, text in category_pages(data, cat, by_cat[cat]).items():
                outputs[path] = text.encode("utf-8")
    if len(held) > HELD_SPLIT_THRESHOLD:
        outputs["HELD.md"] = render_held_page(data).encode("utf-8")
    return outputs


def oversize(outputs):
    return [
        f"{path} ({len(b):,} bytes)"
        for path, b in outputs.items()
        if len(b) > RENDER_CEILING
    ]


def validate(data, template):
    errors = []
    add = errors.append

    if not isinstance(data, dict) or set(data) != {"meta", "categories", "plugins", "held"}:
        return ["top-level keys must be exactly meta/categories/plugins/held"]

    meta = data["meta"]
    subheadings_on = False
    split_on = False
    if not isinstance(meta, dict) or set(meta) != {"last_updated", "capture_date", "render"}:
        add("meta keys must be exactly last_updated/capture_date/render")
    else:
        for k, shape, like in (
            ("last_updated", LAST_UPDATED, "December 15, 2026"),
            ("capture_date", CAPTURE_DATE, "2026-12-15"),
        ):
            if (
                not isinstance(meta[k], str)
                or not shape.fullmatch(meta[k])
                or not valid_calendar_date(k, meta[k])
            ):
                add(f"meta.{k} must read like {like!r}, got {meta[k]!r}")
        render = meta["render"]
        if not isinstance(render, dict) or set(render) != {
            "category_counts",
            "subcategory_headings",
            "split_categories",
        }:
            add("meta.render keys must be exactly category_counts/subcategory_headings/split_categories")
        elif not all(isinstance(v, bool) for v in render.values()):
            add("meta.render values must be booleans")
        else:
            subheadings_on = render["subcategory_headings"]
            split_on = render["split_categories"]

    cats = data["categories"]
    if (
        not isinstance(cats, list)
        or not cats
        or not all(isinstance(c, str) and c and c == c.strip() for c in cats)
    ):
        add("categories must be a non-empty list of non-empty stripped strings")
        cats = [c for c in cats if isinstance(c, str)] if isinstance(cats, list) else []
    for _low, group in _grouped(cats, str.lower):
        if len(group) > 1:
            add(f"duplicate category (case-insensitive): {group}")
    for heading in cats + [s for subs in SUBCATEGORIES.values() for s in subs]:
        if not HEADING.fullmatch(heading):
            add(
                f"category or subcategory {heading!r} must be letters, digits and spaces only"
            )

    catset = set(cats)
    names, urls, all_pids = {}, {}, {}
    listed_official_pids = set()

    if not isinstance(data["plugins"], list) or not data["plugins"]:
        add("plugins must be a non-empty list")

    for e in data["plugins"] if isinstance(data["plugins"], list) else []:
        if not isinstance(e, dict):
            add(f"plugin is not an object: {e!r}")
            continue
        label = (
            e.get("name")
            if isinstance(e.get("name"), str) and e.get("name")
            else repr(e)[:80]
        )
        missing = ENTRY_KEYS - set(e)
        unknown = set(e) - ENTRY_KEYS - OPTIONAL_ENTRY_KEYS
        if missing:
            add(f"{label}: missing key(s) {sorted(missing)}")
        if unknown:
            add(f"{label}: unknown key(s) {sorted(unknown)}")

        name = e.get("name")
        if not isinstance(name, str) or not name or name != name.strip():
            add(f"{label}: name must be a non-empty stripped string")
        elif "[" in name or "]" in name or "\n" in name or "\r" in name:
            add(f"{label}: name must not contain square brackets or newlines")
        elif any(token in name for token in NAME_UNSAFE):
            add(
                f"{label}: name must not contain any of {' '.join(NAME_UNSAFE)} "
                "(it would render as a second link or markup)"
            )
        elif ENTITY.search(name) or NAME_ESCAPE.search(name):
            add(
                f"{label}: name must not contain a character reference or a backslash escape"
            )
        else:
            names.setdefault(name.lower(), []).append(name)

        pid = e.get("plugin_id")
        if not isinstance(pid, str) or not PLUGIN_ID_RE.fullmatch(pid):
            add(f"{label}: plugin_id must match [A-Za-z0-9][A-Za-z0-9_.-]*, got {pid!r}")
        else:
            all_pids.setdefault(pid.lower(), []).append((pid, label))

        mp = e.get("marketplace")
        if mp not in MARKETPLACES:
            add(f"{label}: marketplace must be one of {MARKETPLACES}, got {mp!r}")

        shelf = e.get("shelf")
        if shelf not in KNOWN_SHELVES:
            add(f"{label}: unknown shelf {shelf!r} (expected one of {KNOWN_SHELVES})")

        marker = e.get("marker")
        if marker not in ("G", None):
            add(f'{label}: marker must be "G" or null, got {marker!r}')
        else:
            is_official = isinstance(pid, str) and pid in GOOGLE_OFFICIAL
            if (marker == "G") != is_official:
                add(
                    f"{label}: marker {marker!r} disagrees with GOOGLE_OFFICIAL "
                    '(scripts/generate_readme.py): "G" goes on exactly the plugin_ids listed there'
                )
            if (marker == "G") != (mp == "antigravity-plugins-official"):
                add(
                    f"{label}: marker {marker!r} disagrees with marketplace {mp!r}"
                )
            if is_official:
                listed_official_pids.add(pid)

        url = e.get("url")
        uerr = url_errors(url)
        if uerr:
            add(f"{label}: {uerr}")
        else:
            urls.setdefault(normalized_url(url), []).append((label, url))

        if "repository" in e and e["repository"] is not None:
            rerr = url_errors(e["repository"])
            if rerr:
                add(f"{label}: repository {rerr}")

        if "author" in e and e["author"] is not None:
            author = e["author"]
            if not isinstance(author, str) or not author or author != author.strip() or "\n" in author:
                add(f"{label}: author must be null or a single-line stripped string")
            else:
                for found in text_problems(author):
                    add(f"{label}: author must not contain {found}")

        if "keywords" in e and e["keywords"] is not None:
            kws = e["keywords"]
            if not isinstance(kws, list) or not all(
                isinstance(k, str) and k and k == k.strip() and "\n" not in k for k in kws
            ):
                add(f"{label}: keywords must be a list of non-empty single-line strings")
            else:
                for k in kws:
                    for found in text_problems(k):
                        add(f"{label}: keyword {k!r} must not contain {found}")

        if "alternate_plugin_ids" in e and e["alternate_plugin_ids"] is not None:
            alts = e["alternate_plugin_ids"]
            if not isinstance(alts, list) or not all(
                isinstance(a, str) and PLUGIN_ID_RE.fullmatch(a) for a in alts
            ):
                add(f"{label}: alternate_plugin_ids must be a list of valid plugin_ids")
            else:
                for a in alts:
                    all_pids.setdefault(a.lower(), []).append((a, label))

        cat = e.get("category")
        if not isinstance(cat, str) or cat not in catset:
            add(f"{label}: unknown category {cat!r}")

        for field in ("description", "use_case"):
            v = e.get(field)
            if not isinstance(v, str) or not v or v != v.strip():
                add(f"{label}: {field} must be a non-empty stripped string")
                continue
            if "\n" in v or "\r" in v:
                add(f"{label}: {field} must not contain newlines")
            if "*" in v:
                add(f"{label}: {field} must not contain '*' (breaks the italic wrapper)")
            for found in text_problems(v):
                add(
                    f"{label}: {field} must not contain {found} (it would render as a link or markup)"
                )
            if not v.endswith(TERMINAL):
                add(
                    f"{label}: {field} must end with one of {'/'.join(TERMINAL)}, got ...{v[-15:]!r}"
                )
            if field == "description" and not re.match(r"[A-Z]", v):
                add(
                    f"{label}: description must start with an uppercase Latin letter [A-Z] "
                    "(required by awesome-lint and to prevent silent badge suppression)"
                )

        if "subcategory" in e:
            sub = e["subcategory"]
            if sub is not None and (
                not isinstance(sub, str)
                or not sub
                or sub != sub.strip()
                or "\n" in sub
                or "\r" in sub
            ):
                add(f"{label}: subcategory must be null or a non-empty stripped string")
            elif isinstance(sub, str):
                if sub not in SUBCATEGORIES.get(cat if isinstance(cat, str) else "", ()):
                    add(
                        f"{label}: subcategory {sub!r} is not a heading of {cat!r} "
                        "in SUBCATEGORIES (scripts/generate_readme.py)"
                    )

    for _low, group in names.items():
        if len(group) > 1:
            add(f"duplicate plugin name (case-insensitive): {group}")
    for _norm, group in urls.items():
        if len(group) > 1:
            shown_url = group[0][1]
            labels = [lbl for lbl, _ in group]
            add(f"duplicate URL {shown_url}: {labels}")
    for _low, group in all_pids.items():
        if len(group) > 1:
            add(f"duplicate plugin_id (case-insensitive): {group}")

    for stale in sorted(GOOGLE_OFFICIAL - listed_official_pids):
        add(f"GOOGLE_OFFICIAL names no listed plugin_id: {stale!r}")

    if isinstance(data["plugins"], list):
        used = Counter(
            e.get("category")
            for e in data["plugins"]
            if isinstance(e, dict) and isinstance(e.get("category"), str) and e.get("category") in catset
        )
        for c in cats:
            if not used[c]:
                add(f"category has no plugins: {c}")
        if subheadings_on:
            for c in cats:
                entries = [
                    e for e in data["plugins"] if isinstance(e, dict) and e.get("category") == c
                ]
                unfiled = [
                    e["name"]
                    for e in entries
                    if not e.get("subcategory") and isinstance(e.get("name"), str)
                ]
                if unfiled and len(unfiled) != len(entries):
                    add(
                        f"category {c!r} is partially subcategorized — assign these or "
                        f"none: {unfiled[:5]}{' ...' if len(unfiled) > 5 else ''}"
                    )

    # Held may legitimately be empty ([]) when every catalog entry is verified.
    held_names, held_pids = {}, {}
    if not isinstance(data["held"], list):
        add("held must be a list")
    for h in data["held"] if isinstance(data["held"], list) else []:
        if not isinstance(h, dict) or set(h) != HELD_KEYS:
            add(f"held row keys must be exactly {sorted(HELD_KEYS)}: {h!r}"[:200])
            continue
        hlabel = h["name"] if isinstance(h["name"], str) and h["name"] else repr(h)[:80]
        for k in HELD_KEYS:
            v = h[k]
            if not isinstance(v, str) or not v or v != v.strip():
                add(f"held {hlabel}: {k} must be a non-empty stripped string")
            elif "|" in v or "\n" in v or "\r" in v:
                add(f"held {hlabel}: {k} must not contain '|' or newlines")
            else:
                for found in text_problems(v):
                    add(
                        f"held {hlabel}: {k} must not contain {found} (it would render as a link or markup)"
                    )
        if isinstance(h["plugin_id"], str) and not PLUGIN_ID_RE.fullmatch(h["plugin_id"]):
            add(f"held {hlabel}: plugin_id must match [A-Za-z0-9][A-Za-z0-9_.-]*")
        if isinstance(h["name"], str) and h["name"]:
            held_names.setdefault(h["name"].lower(), []).append(h["name"])
        if isinstance(h["plugin_id"], str) and h["plugin_id"]:
            held_pids.setdefault(h["plugin_id"].lower(), []).append(h["plugin_id"])
    for _low, group in held_names.items():
        if len(group) > 1:
            add(f"duplicate held name (case-insensitive): {group}")
    for _low, group in held_pids.items():
        if len(group) > 1:
            add(f"duplicate held plugin_id (case-insensitive): {group}")
    for low in set(held_names) & set(names):
        add(f"name appears both listed and held: {held_names[low]} / {names[low]}")
    for low in set(held_pids) & set(all_pids):
        add(f"plugin_id appears both listed and held: {held_pids[low]} / {all_pids[low]}")

    def walk(x, path):
        if isinstance(x, str):
            if "{{" in x or "}}" in x:
                add(f"'{{{{' / '}}}}' not allowed in data ({path}): {x[:60]!r}")
            if unsafe_chars(x):
                add(
                    f"control, invisible, unassigned or non-ASCII space character {unsafe_chars(x)} in data ({path}): {x[:60]!r}"
                )
        elif isinstance(x, list):
            for i, v in enumerate(x):
                walk(v, f"{path}[{i}]")
        elif isinstance(x, dict):
            for k, v in x.items():
                walk(v, f"{path}.{k}")

    walk(data, "data")

    # Anchor uniqueness in README.md
    headings = ["Contents"] + ([INDEX_SECTION] if split_on else list(cats)) + [
        HELD_SECTION_TITLE,
        RELATED_SECTION_TITLE,
    ]
    slugs = {}
    for title in headings:
        slugs.setdefault(slugify(title), []).append(title)
    for sl, group in slugs.items():
        if len(group) > 1:
            add(f"headings collide on GitHub anchor #{sl} in README.md: {group}")

    # Category page path uniqueness (when split)
    paths = {}
    for c in cats:
        paths.setdefault(category_path(c), []).append(c)
        if subheadings_on and isinstance(data["plugins"], list):
            subs = {
                e["subcategory"]
                for e in data["plugins"]
                if isinstance(e, dict) and e.get("category") == c and isinstance(e.get("subcategory"), str)
            }
            for s in sorted(subs):
                paths.setdefault(subcategory_path(c, s), []).append(f"{c} / {s}")
    for path, group in paths.items():
        if len(group) > 1:
            add(f"pages collide on {path}: {group}")

    tokens = Counter(re.findall(r"\{\{[^}]*\}\}", template))
    for t in tokens:
        if t not in KNOWN_TOKENS:
            add(f"template has unknown placeholder {t}")
    for t in STRUCTURAL_TOKENS:
        if tokens[t] != 1:
            add(f"template must contain {t} exactly once (found {tokens[t]})")
    for t in SIMPLE_TOKENS:
        if not tokens[t]:
            add(f"template missing placeholder {t}")

    return errors


def _grouped(items, key):
    groups = {}
    for it in items:
        groups.setdefault(key(it), []).append(it)
    return groups.items()


def _fixture():
    """Minimal self-contained valid catalog built from GOOGLE_OFFICIAL; last entry is the probe."""
    plain = "Zz Plain"
    plugins = []

    def entry(name, pid, category, marketplace="antigravity-plugins-partners", marker=None, **extra):
        plugins.append(
            {
                "name": name,
                "plugin_id": pid,
                "marketplace": marketplace,
                "shelf": "developer-tools",
                "marker": marker,
                "url": f"https://example.com/{len(plugins)}",
                "category": category,
                "description": "Does one concrete thing.",
                "use_case": "Doing that one concrete thing in Antigravity.",
                **extra,
            }
        )

    for pid in sorted(GOOGLE_OFFICIAL):
        entry(
            f"Google {pid}",
            pid,
            plain,
            marketplace="antigravity-plugins-official",
            marker="G",
        )
    entry("Zz Probe", "zz-probe", plain)
    data = {
        "meta": {
            "last_updated": "December 15, 2026",
            "capture_date": "2026-12-15",
            "render": {
                "category_counts": True,
                "subcategory_headings": True,
                "split_categories": False,
            },
        },
        "categories": [plain],
        "plugins": plugins,
        "held": [],
    }
    return data, " ".join(sorted(KNOWN_TOKENS))


def _render_cases():
    data, template = _fixture()
    if validate(data, template):
        sys.exit("validator self-test failed -- clean render fixture refused")

    single = {p: b.decode("utf-8") for p, b in build_outputs(data, template).items()}
    yield ("single-page mode writes only README.md when held is empty", sorted(single), ["README.md"])
    yield ("empty held omits Held for Verification heading", HELD_SECTION_TITLE in single["README.md"], False)

    data["held"] = [
        {
            "name": "Zz Held",
            "plugin_id": "zz-held",
            "catalog_description": "A held plugin.",
            "why_held": "No verified vendor URL.",
        }
    ]
    inline_held = {p: b.decode("utf-8") for p, b in build_outputs(data, template).items()}
    yield ("small held list stays inline in README.md", sorted(inline_held), ["README.md"])
    yield ("small held list renders Held heading", HELD_SECTION_TITLE in inline_held["README.md"], True)

    data["held"] = [
        {
            "name": f"Zz Held {i}",
            "plugin_id": f"zz-held-{i}",
            "catalog_description": "A held plugin.",
            "why_held": "No verified vendor URL.",
        }
        for i in range(HELD_SPLIT_THRESHOLD + 1)
    ]
    split_held = {p: b.decode("utf-8") for p, b in build_outputs(data, template).items()}
    yield ("held past threshold splits out HELD.md", sorted(split_held), ["HELD.md", "README.md"])
    yield ("README links HELD.md when split", "[HELD.md](HELD.md)" in split_held["README.md"], True)

    data["held"] = []
    data["meta"]["render"]["split_categories"] = True
    split_cats = {p: b.decode("utf-8") for p, b in build_outputs(data, template).items()}
    yield (
        "split-category mode writes README.md and categories/<slug>.md",
        sorted(split_cats),
        ["README.md", "categories/zz-plain.md"],
    )

    data, template = _fixture()
    data["plugins"][-1]["description"] = "A" + "x" * RENDER_CEILING + "."
    yield (
        "a page over the render ceiling is reported",
        [o.split(" ")[0] for o in oversize(build_outputs(data, template))],
        ["README.md"],
    )


def selftest():
    """Plant one defect per rule and require that rule's error message, then test legal edge cases."""
    if validate(*_fixture()):
        sys.exit("validator self-test failed -- its own clean fixture is refused")

    def probe(**fields):
        return lambda d: d["plugins"][-1].update(fields)

    def meta(key, value):
        return lambda d: d["meta"].update({key: value})

    def add_held(row):
        return lambda d: d["held"].append(row)

    def new_category(name):
        def plant(d):
            d["categories"].append(name)
            d["plugins"][-1]["category"] = name

        return plant

    def unmark_google(d):
        next(e for e in d["plugins"] if e["marker"] == "G")["marker"] = None

    def unlist_google(d):
        d["plugins"].remove(next(e for e in d["plugins"] if e["marker"] == "G"))

    link = "https://evil.example"
    cases = [
        ("a name carrying an HTML link", probe(name=f'Zz <a href="{link}">X</a>'), "name must not contain any of"),
        ("a name carrying a code span", probe(name="Zz `Probe`"), "name must not contain any of"),
        ("a name carrying a bare URL", probe(name=f"Zz {link}"), "name must not contain any of"),
        ("a name spelling a character reference", probe(name="Zz Prob&#101;"), "character reference or a backslash"),
        ("a name ending in a backslash", probe(name="Zz Probe\\"), "character reference or a backslash"),
        ("a category name carrying a link", new_category(f"Zz [x]({link})"), "letters, digits and spaces only"),
        ("a category that is not a string", probe(category=["Zz Plain"]), "unknown category"),
        ('marker "G" on a non-official plugin', probe(marker="G"), "disagrees with GOOGLE_OFFICIAL"),
        ('a GOOGLE_OFFICIAL plugin without marker "G"', unmark_google, "disagrees with GOOGLE_OFFICIAL"),
        ("a GOOGLE_OFFICIAL plugin_id not listed", unlist_google, "GOOGLE_OFFICIAL names no listed"),
        ("an unknown shelf", probe(shelf="not-a-shelf"), "unknown shelf"),
        ("an unknown marketplace", probe(marketplace="random-mp"), "marketplace must be one of"),
        ("a duplicate plugin_id via alternate_plugin_ids", probe(alternate_plugin_ids=["firebase"]), "duplicate plugin_id"),
        ("a lowercase-initial description", probe(description="starts lowercase."), "uppercase Latin letter"),
        ("a description carrying an asterisk", probe(description="Has *bold* text."), "must not contain '*'"),
        ("a description carrying an ftp link", probe(description="See ftp://evil.example/x."), "must not contain '://'"),
        ("a description hiding a link in an entity", probe(description="See https&#58;//evil.example/x."), "a character reference"),
        ("a description hiding www. behind a backslash", probe(description="See www\\.evil.example today."), "must not contain '\\\\'"),
        ("a description with WWW. in capitals", probe(description="See WWW.evil.example today."), "must not contain 'www.'"),
        ("a use case carrying an email address", probe(use_case="Write to sales@evil.example."), "an email address"),
        ("a use case missing terminal punctuation", probe(use_case="Missing period"), "must end with one of"),
        ("a bad repository URL", probe(repository="http://insecure.example/repo"), "repository url must start with https://"),
        ("a held row carrying an email address", add_held({"name": "H", "plugin_id": "h-id", "catalog_description": "Desc.", "why_held": "Ask a@evil.example."}), "an email address"),
        ("a held row colliding with a listed plugin_id", add_held({"name": "H", "plugin_id": "firebase", "catalog_description": "Desc.", "why_held": "No page."}), "appears both listed and held"),
        ("a URL host ending in a dot", probe(url="https://evil.example./x"), "empty label"),
        ("a URL host label starting with a hyphen", probe(url="https://-evil.example/x"), "starting or ending with a hyphen"),
        ("a URL host label ending with a hyphen", probe(url="https://evil-.example/x"), "starting or ending with a hyphen"),
        ("a URL host written in hex IP", probe(url="https://0x7f.0.0.1/x"), "host is not a domain name"),
        ("a URL carrying credentials", probe(url="https://user:pass@evil.example/x"), "carries userinfo"),
        ("a URL carrying a port", probe(url="https://evil.example:8443/x"), "carries a port"),
        ("a punycode URL host", probe(url="https://xn--e1afmkfd.example/"), "host is punycode"),
        ("a URL carrying a character reference", probe(url="https://example.com/&#64;x"), "character reference"),
        ("a URL carrying an opening parenthesis", probe(url="https://example.com/a(b"), "url must not contain any of"),
        ("duplicate URL differing only by trailing slash", lambda d: d["plugins"][-1].update(url=d["plugins"][0]["url"] + "/"), "duplicate URL"),
        ("duplicate URL differing only by www.", lambda d: d["plugins"][-1].update(url=d["plugins"][0]["url"].replace("https://", "https://www.", 1)), "duplicate URL"),
        ("invalid calendar date in last_updated", meta("last_updated", "February 30, 2026"), "meta.last_updated must read like"),
        ("invalid calendar date in capture_date", meta("capture_date", "2026-02-30"), "meta.capture_date must read like"),
        ("template token smuggled in data", probe(description="Uses {{LISTED}} tokens."), "not allowed in data"),
    ]
    for cp, what in [
        (0x007F, "delete"),
        (0x0085, "next line"),
        (0x00A0, "no-break space"),
        (0x034F, "combining grapheme joiner"),
        (0x17B4, "Khmer inherent vowel"),
        (0x180B, "Mongolian variation selector"),
        (0x180F, "Mongolian variation selector four"),
        (0x200B, "zero-width space"),
        (0x202E, "right-to-left override"),
        (0x2028, "line separator"),
        (0x2029, "paragraph separator"),
        (0x2800, "braille blank"),
        (0x3164, "Hangul filler"),
        (0xFE0F, "variation selector 16"),
        (0xFFFC, "object replacement character"),
        (0xFFFE, "noncharacter"),
        (0x16FE4, "Khitan filler"),
        (0x1D159, "null notehead"),
        (0xE0100, "variation selector 17"),
    ]:
        cases.append(
            (
                f"U+{cp:04X} ({what}) in a description",
                probe(description=f"Hidden{chr(cp)}character."),
                f"U+{cp:04X}",
            )
        )
    cases += [
        ("a name with lowercase brand spelling", probe(name="invideo"), None),
        ("an @handle in a use case", probe(use_case="Following @handle mentions in chat."), None),
        ("a price in a description", probe(description="Costs $5 a month."), None),
        ("R&D in a use case", probe(use_case="Planning R&D sprints; and more."), None),
        ("same base URL with a distinct query parameter", lambda d: d["plugins"][-1].update(url=d["plugins"][0]["url"] + "?plugin=other"), None),
        ("same base URL with a distinct fragment anchor", lambda d: d["plugins"][-1].update(url=d["plugins"][0]["url"] + "#distinct"), None),
    ]

    failed = 0
    for why, plant, want in cases:
        data, template = _fixture()
        plant(data)
        errors = validate(data, template)
        ok = not errors if want is None else any(want in e for e in errors)
        failed += not ok
        must = "accepted" if want is None else "refused"
        print(f"  {'ok  ' if ok else 'FAIL'} {why}: must be {must}")
        if not ok:
            print(f"       want {want!r}\n       got  {errors}")
    for why, got, want in _render_cases():
        ok = got == want
        failed += not ok
        print(f"  {'ok  ' if ok else 'FAIL'} {why}")
        if not ok:
            print(f"       want {str(want)[:300]}\n       got  {str(got)[:300]}")
    if failed:
        sys.exit("validator self-test failed -- do not trust this check")
    print("  self-test passed")


def main():
    if "--selftest" in sys.argv:
        selftest()
        return

    data = json.loads(DATA.read_text(encoding="utf-8"))
    template = TEMPLATE.read_text(encoding="utf-8")

    errors = validate(data, template)
    if errors:
        for e in errors:
            print(f"ERROR: {e}", file=sys.stderr)
        sys.exit(f"{len(errors)} validation error(s) in data/plugins.json")

    splice = load_latest_splice(STACKS_DIR)
    built = build_outputs(data, template, splice=splice)
    too_big = oversize(built)
    if too_big:
        sys.exit(
            f"OVER THE RENDER CEILING ({RENDER_CEILING:,} bytes; GitHub truncates at ~512 KB): "
            + ", ".join(too_big)
            + ". Enable meta.render.split_categories or add subcategories in SUBCATEGORIES."
        )

    outputs = {REPO / path: b for path, b in built.items()}
    stray = sorted(
        str(p.relative_to(REPO))
        for p in (list(CATEGORIES_DIR.glob("*.md")) if CATEGORIES_DIR.exists() else [])
        + ([HELD_PAGE] if HELD_PAGE.exists() else [])
        if p not in outputs
    )

    largest = max(outputs.items(), key=lambda kv: len(kv[1]))
    summary = (
        f"{len(data['plugins']):,} listed + {len(data['held'])} held | "
        f"{len(data['categories'])} categories | {len(outputs)} file(s), "
        f"README {len(outputs[README]):,} bytes, largest {largest[0].relative_to(REPO)} "
        f"{len(largest[1]):,} bytes"
    )
    if "--check" in sys.argv:
        stale = [
            str(p.relative_to(REPO))
            for p, b in outputs.items()
            if not p.exists() or p.read_bytes() != b
        ]
        if stale or stray:
            if stale:
                print(f"OUT OF DATE: {', '.join(stale)}", file=sys.stderr)
            if stray:
                print(f"NOT GENERATED from data (delete them): {', '.join(stray)}", file=sys.stderr)
            sys.exit("edit data/plugins.json, then run: python3 scripts/generate_readme.py")
        print(f"generated files match data/plugins.json — {summary}")
    else:
        for p, b in outputs.items():
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_bytes(b)
        print(f"wrote {len(outputs)} file(s) — {summary}")
        if stray:
            sys.exit(f"NOT GENERATED from data (delete them, then re-run --check): {', '.join(stray)}")

    near = [
        f"{path} {len(b) * 100 // RENDER_CEILING}%"
        for path, b in sorted(built.items(), key=lambda kv: -len(kv[1]))
        if len(b) > RENDER_CEILING * 0.8
    ]
    if near:
        print(f"note: {len(near)} page(s) past 80% of render ceiling: {', '.join(near)}")


if __name__ == "__main__":
    main()
