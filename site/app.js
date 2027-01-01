// Zero-dependency searchable web directory for Awesome Antigravity Plugins.
// Consumes the deterministic JSON feed in site-data/ with strict DOM textContent rendering
// and protocol-validated links (https:// for web/repo links, antigravity:// for app deep links).

const VALID_VIEWS = new Set(["directory", "collections", "splices", "changes"]);

const state = {
  basePath: "./site-data",
  index: null,
  searchRows: [],
  editorial: null,
  stacks: null,
  changes: null,
  pluginsById: new Map(),
  allPlugins: [],
  view: "directory",
  q: "",
  tier: "all", // all | google | partner
  category: "",
  shelf: "",
  sort: "name", // name | google-first | newest
  expandedId: "",
  highlightedId: "",
};

const els = {
  shell: document.getElementById("app-shell"),
  searchInput: document.getElementById("search-input"),
  searchKbd: document.getElementById("search-kbd"),
  searchClear: document.getElementById("search-clear"),
  themeToggle: document.getElementById("theme-toggle"),
  brandHome: document.getElementById("brand-home"),
  metaSummary: document.getElementById("meta-summary"),
  errorBanner: document.getElementById("error-banner"),
  mobileFilterToggle: document.getElementById("mobile-filter-toggle"),
  mobileCount: document.getElementById("mobile-count"),
  sidebarBody: document.getElementById("sidebar-body"),
  resetFiltersBtn: document.getElementById("reset-filters-btn"),
  tierAllCount: document.getElementById("tier-all-count"),
  tierGoogleCount: document.getElementById("tier-google-count"),
  tierPartnerCount: document.getElementById("tier-partner-count"),
  categoryList: document.getElementById("category-list"),
  shelfList: document.getElementById("shelf-list"),
  directoryHeading: document.getElementById("directory-heading"),
  resultCount: document.getElementById("result-count"),
  sortSelect: document.getElementById("sort-select"),
  activeChips: document.getElementById("active-chips"),
  featuredBand: document.getElementById("featured-band"),
  featuredGrid: document.getElementById("featured-grid"),
  viewCollectionsLink: document.getElementById("view-collections-link"),
  pluginList: document.getElementById("plugin-list"),
  emptyState: document.getElementById("empty-state"),
  emptyStateCopy: document.getElementById("empty-state-copy"),
  emptyResetBtn: document.getElementById("empty-reset-btn"),
  viewDirectory: document.getElementById("view-directory"),
  viewCollections: document.getElementById("view-collections"),
  viewSplices: document.getElementById("view-splices"),
  viewChanges: document.getElementById("view-changes"),
  collectionsCount: document.getElementById("collections-count"),
  collectionsContainer: document.getElementById("collections-container"),
  splicesCount: document.getElementById("splices-count"),
  splicesContainer: document.getElementById("splices-container"),
  changesCount: document.getElementById("changes-count"),
  changesContainer: document.getElementById("changes-container"),
  toast: document.getElementById("toast"),
};

// ---------------- Security helpers ----------------

function safeHttpsUrl(url) {
  if (typeof url !== "string") return null;
  try {
    const parsed = new URL(url);
    return parsed.protocol === "https:" ? parsed.href : null;
  } catch {
    return null;
  }
}

const DEEP_LINK_RE =
  /^antigravity:\/\/customizations\/marketplaces\/(antigravity-plugins-official|antigravity-plugins-partners)\/plugins\/[A-Za-z0-9][A-Za-z0-9_.-]*$/;
const REL_JSON_RE = /^[a-z0-9][a-z0-9/_-]*\.json$/;

function safeDeepLink(url) {
  if (typeof url !== "string") return null;
  return DEEP_LINK_RE.test(url) ? url : null;
}

function safeRelJsonPath(relPath) {
  if (typeof relPath !== "string" || relPath.includes("..") || relPath.includes("//")) return null;
  return REL_JSON_RE.test(relPath) ? relPath : null;
}

function el(tag, attrs = {}, ...children) {
  const node = document.createElement(tag);
  for (const [k, v] of Object.entries(attrs)) {
    if (v === null || v === undefined || v === false) continue;
    if (k === "class") node.className = v;
    else if (k === "text") node.textContent = v;
    else if (k.startsWith("on") && typeof v === "function") {
      node.addEventListener(k.slice(2).toLowerCase(), v);
    } else if (v === true) {
      node.setAttribute(k, "");
    } else {
      node.setAttribute(k, String(v));
    }
  }
  for (const child of children) {
    if (child === null || child === undefined || child === false) continue;
    node.append(typeof child === "string" ? document.createTextNode(child) : child);
  }
  return node;
}

function svgIcon(pathD, size = 14) {
  const svg = document.createElementNS("http://www.w3.org/2000/svg", "svg");
  svg.setAttribute("viewBox", "0 0 16 16");
  svg.setAttribute("width", String(size));
  svg.setAttribute("height", String(size));
  svg.setAttribute("fill", "none");
  svg.setAttribute("stroke", "currentColor");
  svg.setAttribute("stroke-width", "1.6");
  svg.setAttribute("aria-hidden", "true");
  const path = document.createElementNS("http://www.w3.org/2000/svg", "path");
  path.setAttribute("d", pathD);
  path.setAttribute("stroke-linecap", "round");
  path.setAttribute("stroke-linejoin", "round");
  svg.appendChild(path);
  return svg;
}

const ICONS = {
  copy: "M5.5 5.5h7v8h-7z M3.5 10.5v-7h7",
  check: "M3 8.5 6.5 12 13 4.5",
  external: "M6.5 3.5H3.5v9h9v-3M9.5 2.5h4v4M13.5 2.5 7.5 8.5",
  spark: "M8 2.5 9.6 6.4 13.5 8 9.6 9.6 8 13.5 6.4 9.6 2.5 8 6.4 6.4Z",
  code: "M5.5 4.5 2 8l3.5 3.5M10.5 4.5 14 8l-3.5 3.5",
  chevronDown: "M4 6l4 4 4-4",
  chevronUp: "M4 10l4-4 4 4",
};

// ---------------- Theme ----------------

function initTheme() {
  let saved = null;
  try {
    saved = localStorage.getItem("agp-theme");
  } catch {
    // Ignore storage failures in restricted contexts.
  }
  const prefersDark = window.matchMedia && window.matchMedia("(prefers-color-scheme: dark)").matches;
  const theme = saved === "dark" || saved === "light" ? saved : (prefersDark ? "dark" : "light");
  document.documentElement.dataset.theme = theme;
}

function toggleTheme() {
  const next = document.documentElement.dataset.theme === "dark" ? "light" : "dark";
  document.documentElement.dataset.theme = next;
  try {
    localStorage.setItem("agp-theme", next);
  } catch {
    // Ignore storage failures in restricted contexts.
  }
}

// ---------------- Toast & Clipboard ----------------

let toastTimer = null;

function showToast(msg) {
  els.toast.textContent = msg;
  els.toast.hidden = false;
  clearTimeout(toastTimer);
  toastTimer = setTimeout(() => {
    els.toast.hidden = true;
  }, 2200);
}

async function copyText(text, triggerBtn, feedbackMsg) {
  try {
    await navigator.clipboard.writeText(text);
  } catch {
    const ta = document.createElement("textarea");
    ta.value = text;
    ta.className = "copy-fallback";
    document.body.appendChild(ta);
    ta.select();
    document.execCommand("copy");
    ta.remove();
  }
  if (triggerBtn) {
    triggerBtn.classList.add("is-copied");
    const origTitle = triggerBtn.title;
    triggerBtn.title = "Copied to clipboard";
    setTimeout(() => {
      triggerBtn.classList.remove("is-copied");
      triggerBtn.title = origTitle;
    }, 1500);
  }
  showToast(feedbackMsg || "Copied to clipboard");
}

// ---------------- URL State Sync ----------------

function readUrlState() {
  const params = new URLSearchParams(window.location.search);
  const view = params.get("view") || "directory";
  state.view = VALID_VIEWS.has(view) ? view : "directory";
  state.q = params.get("q") || "";
  const tier = params.get("tier") || "all";
  state.tier = ["all", "google", "partner"].includes(tier) ? tier : "all";
  state.category = params.get("cat") || "";
  state.shelf = params.get("shelf") || "";
  const sort = params.get("sort") || "name";
  state.sort = ["name", "google-first", "newest"].includes(sort) ? sort : "name";
  const pluginParam = params.get("plugin") || "";
  const hashMatch = window.location.hash.match(/^#plugin\/([a-z0-9-]+)$/i);
  state.expandedId = pluginParam || (hashMatch ? hashMatch[1] : "");
  state.highlightedId = state.expandedId;
}

function writeUrlState(replace = true) {
  const params = new URLSearchParams();
  if (state.view !== "directory") params.set("view", state.view);
  if (state.q.trim()) params.set("q", state.q.trim());
  if (state.tier !== "all") params.set("tier", state.tier);
  if (state.category) params.set("cat", state.category);
  if (state.shelf) params.set("shelf", state.shelf);
  if (state.sort !== "name") params.set("sort", state.sort);
  if (state.expandedId) params.set("plugin", state.expandedId);
  const qs = params.toString();
  const url = `${window.location.pathname}${qs ? "?" + qs : ""}`;
  if (replace) {
    window.history.replaceState(null, "", url);
  } else {
    window.history.pushState(null, "", url);
  }
}

// ---------------- Data Loading ----------------

async function fetchJson(relPath) {
  const clean = safeRelJsonPath(relPath);
  if (!clean) {
    throw new Error(`Invalid relative JSON path: ${String(relPath)}`);
  }
  const resp = await fetch(`${state.basePath}/${clean}`, { cache: "no-cache" });
  if (!resp.ok) {
    throw new Error(`HTTP ${resp.status} loading ${clean}`);
  }
  return resp.json();
}

async function resolveDataBase() {
  const candidates = window.location.pathname.endsWith("/site/") || window.location.pathname.endsWith("/site/index.html")
    ? ["../site-data", "./site-data"]
    : ["./site-data", "../site-data"];
  for (const candidate of candidates) {
    try {
      const resp = await fetch(`${candidate}/index.json`, { cache: "no-cache" });
      if (resp.ok) {
        state.basePath = candidate;
        return await resp.json();
      }
    } catch {
      // Try next candidate path.
    }
  }
  throw new Error("Could not locate site-data/index.json at ./site-data or ../site-data.");
}

async function loadCatalog() {
  const index = await resolveDataBase();
  state.index = index;

  const [searchDoc, editorialDoc, stacksDoc, changesDoc, ...catDocs] = await Promise.all([
    fetchJson(index.files.search),
    fetchJson(index.files.editorial),
    fetchJson(index.files.stacks),
    fetchJson(index.files.changes),
    ...index.categories.map((c) => fetchJson(c.file)),
  ]);

  state.searchRows = searchDoc.plugins || [];
  state.editorial = editorialDoc;
  state.stacks = stacksDoc;
  state.changes = changesDoc;

  const addedById = new Map(state.searchRows.map((r) => [r.id, r.added]));
  const catSlugByName = new Map(index.categories.map((c) => [c.name, c.slug]));
  const shelfLabelBySlug = new Map(index.shelves.map((s) => [s.slug, s.label]));

  const all = [];
  for (const catDoc of catDocs) {
    for (const row of catDoc.plugins || []) {
      const enriched = {
        ...row,
        cat_slug: catSlugByName.get(row.category) || catDoc.slug,
        shelf_label: shelfLabelBySlug.get(row.shelf) || row.shelf,
        added: addedById.get(row.id) || index.capture_date,
        _searchBlob: [
          row.name,
          row.plugin_id,
          ...(row.alternate_plugin_ids || []),
          row.author || "",
          row.category,
          row.shelf,
          row.description,
          row.use_case,
          ...(row.keywords || []),
        ].join(" ").toLowerCase(),
      };
      all.push(enriched);
      state.pluginsById.set(row.id, enriched);
    }
  }
  all.sort((a, b) => a.name.localeCompare(b.name, undefined, { sensitivity: "base" }));
  state.allPlugins = all;
}

// ---------------- Filtering & Scoring ----------------

function scoreQuery(plugin, terms, fullQuery) {
  if (!terms.length) return 1;
  for (const t of terms) {
    if (!plugin._searchBlob.includes(t)) return 0;
  }
  let score = 10;
  const nameLow = plugin.name.toLowerCase();
  const pidLow = plugin.plugin_id.toLowerCase();
  if (nameLow === fullQuery || pidLow === fullQuery) score += 200;
  else if (nameLow.startsWith(fullQuery) || pidLow.startsWith(fullQuery)) score += 100;
  else if (nameLow.includes(fullQuery) || pidLow.includes(fullQuery)) score += 60;
  if ((plugin.keywords || []).some((k) => k.toLowerCase().includes(fullQuery))) score += 25;
  if ((plugin.author || "").toLowerCase().includes(fullQuery)) score += 15;
  return score;
}

function filterPlugins({ ignoreCategory = false, ignoreShelf = false, ignoreTier = false } = {}) {
  const fullQuery = state.q.trim().toLowerCase();
  const terms = fullQuery ? fullQuery.split(/\s+/).filter(Boolean) : [];
  const matches = [];

  for (const p of state.allPlugins) {
    if (!ignoreTier) {
      if (state.tier === "google" && p.tier !== "google") continue;
      if (state.tier === "partner" && p.tier === "google") continue;
    }
    if (!ignoreCategory && state.category && p.cat_slug !== state.category) continue;
    if (!ignoreShelf && state.shelf && p.shelf !== state.shelf) continue;

    const score = scoreQuery(p, terms, fullQuery);
    if (score === 0) continue;
    matches.push({ plugin: p, score });
  }

  matches.sort((a, b) => {
    if (fullQuery && b.score !== a.score) return b.score - a.score;
    if (state.sort === "google-first") {
      const ag = a.plugin.tier === "google" ? 0 : 1;
      const bg = b.plugin.tier === "google" ? 0 : 1;
      if (ag !== bg) return ag - bg;
    } else if (state.sort === "newest") {
      if (b.plugin.added !== a.plugin.added) return b.plugin.added.localeCompare(a.plugin.added);
    }
    return a.plugin.name.localeCompare(b.plugin.name, undefined, { sensitivity: "base" });
  });

  return matches.map((m) => m.plugin);
}

// ---------------- Rendering Helpers ----------------

function makeCliButton(plugin) {
  const btn = el(
    "button",
    {
      type: "button",
      class: "cli-copy-btn",
      title: `Copy CLI install command: ${plugin.install_command}`,
      onClick: () => copyText(plugin.install_command, btn, `Copied: ${plugin.install_command}`),
    },
    svgIcon(ICONS.copy, 13),
    el("span", { class: "cli-copy-text", text: plugin.install_command })
  );
  return btn;
}

function makePluginRow(plugin) {
  const isExpanded = state.expandedId === plugin.id;
  const isHighlighted = state.highlightedId === plugin.id;
  const safeUrl = safeHttpsUrl(plugin.url);
  const safeRepo = safeHttpsUrl(plugin.repository);
  const deepUrl = safeDeepLink(plugin.deep_link);

  const titleEl = safeUrl
    ? el("a", {
        class: "plugin-title",
        href: safeUrl,
        target: "_blank",
        rel: "noopener noreferrer",
        text: plugin.name,
      })
    : el("span", { class: "plugin-title", text: plugin.name });

  const identity = el(
    "div",
    { class: "row-identity" },
    titleEl,
    plugin.marker === "G"
      ? el("span", { class: "badge-g", title: "Official Google plugin (antigravity-plugins-official)", text: "G" })
      : null,
    plugin.author ? el("span", { class: "plugin-author", text: `by ${plugin.author}` }) : null
  );

  const tags = el(
    "div",
    { class: "row-tags" },
    el("span", { class: "meta-pill", text: plugin.category }),
    plugin.alternate_plugin_ids && plugin.alternate_plugin_ids.length > 0
      ? el("span", { class: "meta-pill", text: `${1 + plugin.alternate_plugin_ids.length} regional IDs` })
      : null
  );

  const detailsId = `details-${plugin.id}`;
  const detailsBtn = el(
    "button",
    {
      type: "button",
      class: "action-btn",
      "aria-expanded": String(isExpanded),
      "aria-controls": detailsId,
      onClick: () => {
        state.expandedId = state.expandedId === plugin.id ? "" : plugin.id;
        state.highlightedId = state.expandedId;
        writeUrlState(true);
        renderDirectory();
      },
    },
    svgIcon(isExpanded ? ICONS.chevronUp : ICONS.chevronDown, 13),
    el("span", { text: isExpanded ? "Less" : "Details" })
  );

  const actions = el(
    "div",
    { class: "row-actions" },
    makeCliButton(plugin),
    deepUrl
      ? el(
          "a",
          {
            class: "action-link action-link-primary",
            href: deepUrl,
            title: "Open plugin detail page directly in the Antigravity desktop app",
          },
          svgIcon(ICONS.spark, 13),
          el("span", { text: "Open in Antigravity" })
        )
      : null,
    safeRepo
      ? el(
          "a",
          {
            class: "action-link",
            href: safeRepo,
            target: "_blank",
            rel: "noopener noreferrer",
          },
          svgIcon(ICONS.code, 13),
          el("span", { text: "Source" })
        )
      : null,
    detailsBtn
  );

  const detailPanel = el(
    "dl",
    { class: "row-details", id: detailsId, hidden: !isExpanded },
    el(
      "div",
      { class: "detail-item" },
      el("dt", { text: "Plugin ID" }),
      el(
        "dd",
        {},
        el("code", { text: plugin.plugin_id }),
        ...(plugin.alternate_plugin_ids || []).map((alt) =>
          el("span", {}, " · ", el("code", { text: alt }))
        )
      )
    ),
    el(
      "div",
      { class: "detail-item" },
      el("dt", { text: "Marketplace" }),
      el("dd", {}, el("code", { text: plugin.marketplace }))
    ),
    el(
      "div",
      { class: "detail-item" },
      el("dt", { text: "Official Shelf" }),
      el("dd", { text: plugin.shelf_label })
    ),
    el(
      "div",
      { class: "detail-item" },
      el("dt", { text: "First Listed" }),
      el("dd", { text: plugin.added })
    ),
    el(
      "div",
      { class: "detail-item" },
      el("dt", { text: "Share Link" }),
      el(
        "dd",
        {},
        el("button", {
          type: "button",
          class: "text-btn",
          text: "Copy direct permalink",
          onClick: () => {
            const link = `${window.location.origin}${window.location.pathname}?plugin=${encodeURIComponent(plugin.id)}`;
            copyText(link, null, `Copied permalink for ${plugin.name}`);
          },
        })
      )
    ),
    plugin.keywords && plugin.keywords.length > 0
      ? el(
          "div",
          { class: "detail-item keyword-row" },
          el("dt", { text: "Keywords (click to filter)" }),
          el(
            "dd",
            { class: "kw-list" },
            ...plugin.keywords.map((kw) =>
              el("button", {
                type: "button",
                class: "kw-tag",
                text: kw,
                onClick: () => {
                  state.q = kw;
                  els.searchInput.value = kw;
                  state.expandedId = "";
                  syncAndRender();
                },
              })
            )
          )
        )
      : null
  );

  return el(
    "article",
    {
      class: `plugin-row${isHighlighted ? " is-highlighted" : ""}`,
      id: `plugin-row-${plugin.id}`,
      role: "listitem",
    },
    el("div", { class: "row-head" }, identity, tags),
    el("p", { class: "plugin-desc", text: plugin.description }),
    el(
      "p",
      { class: "plugin-usecase" },
      el("span", { class: "usecase-label", text: "Use case: " }),
      plugin.use_case
    ),
    actions,
    detailPanel
  );
}

// ---------------- Sidebar & Directory ----------------

function renderSidebar() {
  const tierScoped = filterPlugins({ ignoreTier: true });
  const nGoogle = tierScoped.filter((p) => p.tier === "google").length;
  const nPartner = tierScoped.length - nGoogle;
  els.tierAllCount.textContent = String(tierScoped.length);
  els.tierGoogleCount.textContent = String(nGoogle);
  els.tierPartnerCount.textContent = String(nPartner);

  document.querySelectorAll(".seg-btn").forEach((btn) => {
    btn.classList.toggle("is-active", btn.dataset.tier === state.tier);
  });

  // Categories with dynamic counts under current search + tier + shelf
  const catScoped = filterPlugins({ ignoreCategory: true });
  const catCounts = new Map();
  for (const p of catScoped) {
    catCounts.set(p.cat_slug, (catCounts.get(p.cat_slug) || 0) + 1);
  }
  els.categoryList.replaceChildren(
    ...state.index.categories.map((cat) => {
      const cnt = catCounts.get(cat.slug) || 0;
      const isActive = state.category === cat.slug;
      const btn = el(
        "button",
        {
          type: "button",
          class: `filter-btn${isActive ? " is-active" : ""}${cnt === 0 && !isActive ? " is-zero" : ""}`,
          onClick: () => {
            state.category = isActive ? "" : cat.slug;
            state.expandedId = "";
            syncAndRender();
          },
        },
        el("span", { class: "filter-label", text: cat.name }),
        el("span", { class: "count", text: String(cnt) })
      );
      return el("li", {}, btn);
    })
  );

  // Official Marketplace Shelves with dynamic counts under current search + tier + category
  const shelfScoped = filterPlugins({ ignoreShelf: true });
  const shelfCounts = new Map();
  for (const p of shelfScoped) {
    shelfCounts.set(p.shelf, (shelfCounts.get(p.shelf) || 0) + 1);
  }
  els.shelfList.replaceChildren(
    ...state.index.shelves.map((shelf) => {
      const cnt = shelfCounts.get(shelf.slug) || 0;
      const isActive = state.shelf === shelf.slug;
      const btn = el(
        "button",
        {
          type: "button",
          class: `filter-btn${isActive ? " is-active" : ""}${cnt === 0 && !isActive ? " is-zero" : ""}`,
          onClick: () => {
            state.shelf = isActive ? "" : shelf.slug;
            state.expandedId = "";
            syncAndRender();
          },
        },
        el("span", { class: "filter-label", text: shelf.label }),
        el("span", { class: "count", text: String(cnt) })
      );
      return el("li", {}, btn);
    })
  );

  const hasFilters = Boolean(state.q.trim() || state.tier !== "all" || state.category || state.shelf);
  els.resetFiltersBtn.hidden = !hasFilters;
}

function renderActiveChips() {
  const chips = [];
  if (state.q.trim()) {
    chips.push({
      label: `Search: "${state.q.trim()}"`,
      clear: () => {
        state.q = "";
        els.searchInput.value = "";
      },
    });
  }
  if (state.tier !== "all") {
    chips.push({
      label: state.tier === "google" ? "Publisher: Official Google (G)" : "Publisher: Partner",
      clear: () => {
        state.tier = "all";
      },
    });
  }
  if (state.category) {
    const cat = state.index.categories.find((c) => c.slug === state.category);
    chips.push({
      label: `Category: ${cat ? cat.name : state.category}`,
      clear: () => {
        state.category = "";
      },
    });
  }
  if (state.shelf) {
    const shelf = state.index.shelves.find((s) => s.slug === state.shelf);
    chips.push({
      label: `Shelf: ${shelf ? shelf.label : state.shelf}`,
      clear: () => {
        state.shelf = "";
      },
    });
  }

  if (!chips.length) {
    els.activeChips.hidden = true;
    els.activeChips.replaceChildren();
    return;
  }

  els.activeChips.hidden = false;
  els.activeChips.replaceChildren(
    ...chips.map((c) =>
      el(
        "span",
        { class: "chip" },
        el("span", { text: c.label }),
        el("button", {
          type: "button",
          class: "chip-remove",
          "aria-label": `Remove filter ${c.label}`,
          text: "×",
          onClick: () => {
            c.clear();
            syncAndRender();
          },
        })
      )
    )
  );
}

function renderFeaturedBand() {
  const isUnfiltered = !state.q.trim() && state.tier === "all" && !state.category && !state.shelf;
  const picks = (state.editorial && state.editorial.featured) || [];
  if (!isUnfiltered || !picks.length) {
    els.featuredBand.hidden = true;
    return;
  }
  els.featuredBand.hidden = false;
  els.featuredGrid.replaceChildren(
    ...picks
      .map((pick) => {
        const plugin = state.pluginsById.get(pick.id);
        if (!plugin) return null;
        return el(
          "div",
          { class: "featured-item" },
          el(
            "div",
            { class: "featured-item-head" },
            el("button", {
              type: "button",
              class: "text-btn featured-item-name",
              text: plugin.name,
              onClick: () => jumpToPlugin(plugin.id),
            }),
            plugin.marker === "G" ? el("span", { class: "badge-g", text: "G" }) : null,
            el("span", { class: "meta-pill", text: plugin.category })
          ),
          el("p", { class: "featured-item-note", text: pick.note }),
          el("div", { class: "featured-item-actions" }, makeCliButton(plugin))
        );
      })
      .filter(Boolean)
  );
}

function renderDirectory() {
  renderSidebar();
  renderActiveChips();
  renderFeaturedBand();

  const list = filterPlugins();
  const catObj = state.category && state.index.categories.find((c) => c.slug === state.category);
  const shelfObj = state.shelf && state.index.shelves.find((s) => s.slug === state.shelf);

  if (catObj) els.directoryHeading.textContent = catObj.name;
  else if (shelfObj) els.directoryHeading.textContent = shelfObj.label;
  else if (state.tier === "google") els.directoryHeading.textContent = "Official Google plugins";
  else if (state.tier === "partner") els.directoryHeading.textContent = "Partner plugins";
  else els.directoryHeading.textContent = "All plugins";

  const countLabel = `${list.length} of ${state.allPlugins.length} plugin${state.allPlugins.length === 1 ? "" : "s"}`;
  els.resultCount.textContent = countLabel;
  els.mobileCount.textContent = countLabel;

  if (list.length === 0) {
    els.pluginList.hidden = true;
    els.emptyState.hidden = false;
    els.emptyStateCopy.textContent = state.q.trim()
      ? `No plugins matched "${state.q.trim()}" under the active filters. Clear the query or broaden category and shelf filters.`
      : "No plugins match this combination of publisher, category, and shelf filters.";
    return;
  }

  els.emptyState.hidden = true;
  els.pluginList.hidden = false;
  els.pluginList.replaceChildren(...list.map(makePluginRow));
}

// ---------------- Secondary Views ----------------

function renderCollections() {
  const cols = (state.editorial && state.editorial.collections) || [];
  els.collectionsCount.textContent = `${cols.length} collection${cols.length === 1 ? "" : "s"}`;
  els.collectionsContainer.replaceChildren(
    ...cols.map((col) =>
      el(
        "article",
        { class: "collection-block" },
        el(
          "div",
          { class: "collection-head" },
          el("h2", { text: col.title }),
          el("span", { class: "meta-pill", text: `Updated ${col.since}` })
        ),
        el("p", { class: "collection-intro", text: col.intro }),
        ...col.sections.map((sec) =>
          el(
            "div",
            { class: "collection-section" },
            el("h3", { text: sec.title }),
            el(
              "div",
              { class: "compact-list" },
              ...sec.ids
                .map((id) => state.pluginsById.get(id))
                .filter(Boolean)
                .map((plugin) =>
                  el(
                    "div",
                    { class: "compact-row" },
                    el(
                      "div",
                      { class: "compact-row-main" },
                      el(
                        "div",
                        { class: "compact-row-title" },
                        el("button", {
                          type: "button",
                          class: "text-btn",
                          text: plugin.name,
                          onClick: () => jumpToPlugin(plugin.id),
                        }),
                        plugin.marker === "G" ? el("span", { class: "badge-g", text: "G" }) : null
                      ),
                      el("p", { class: "compact-row-desc", text: plugin.description })
                    ),
                    makeCliButton(plugin)
                  )
                )
            )
          )
        )
      )
    )
  );
}

function renderSplices() {
  const stacks = (state.stacks && state.stacks.stacks) || [];
  els.splicesCount.textContent = `${stacks.length} Splice${stacks.length === 1 ? "" : "s"}`;
  els.splicesContainer.replaceChildren(
    ...stacks.map((s) => {
      const resolved = (s.plugins || [])
        .map((sp) => state.pluginsById.get(sp.id))
        .filter(Boolean);
      const bundleCmd = resolved.map((p) => p.install_command).join(" && ");
      const copyBundleBtn = el(
        "button",
        {
          type: "button",
          class: "btn-secondary",
          onClick: () => copyText(bundleCmd, copyBundleBtn, `Copied ${resolved.length}-plugin Splice install command`),
        },
        svgIcon(ICONS.copy, 13),
        el("span", { text: `Copy all ${resolved.length} install commands` })
      );

      return el(
        "article",
        { class: "splice-block" },
        el(
          "div",
          { class: "splice-head" },
          el("h2", { text: s.title }),
          el("span", { class: "meta-pill", text: `${s.date} · ${s.client}` })
        ),
        el("p", { class: "splice-summary", text: s.summary }),
        el(
          "div",
          { class: "splice-plugins" },
          ...resolved.map((plugin) =>
            el(
              "button",
              {
                type: "button",
                class: "action-btn",
                onClick: () => jumpToPlugin(plugin.id),
              },
              el("span", { text: plugin.name }),
              plugin.marker === "G" ? el("span", { class: "badge-g-mini", text: "G" }) : null
            )
          )
        ),
        resolved.length ? copyBundleBtn : null,
        s.status ? el("p", { class: "splice-status", text: s.status }) : null
      );
    })
  );
}

function renderChanges() {
  const list = (state.changes && state.changes.changes) || [];
  els.changesCount.textContent = `${list.length} dated update${list.length === 1 ? "" : "s"}`;
  els.changesContainer.replaceChildren(
    ...list.map((ch) => {
      const added = ch.added || [];
      const removed = ch.removed || [];
      const renamed = ch.renamed || [];
      const summary = `${added.length} added · ${removed.length} removed · ${renamed.length} renamed`;
      const showLabels = removed.length > 0 || renamed.length > 0;

      const addedPills = added.map((id) => {
        const p = state.pluginsById.get(id);
        if (p) {
          return el("button", {
            type: "button",
            class: "change-pill",
            text: p.name,
            onClick: () => jumpToPlugin(id),
          });
        }
        return el("span", {
          class: "change-pill change-pill-static",
          title: "No longer listed in the current catalog",
          text: id,
        });
      });

      const removedPills = removed.map((id) =>
        el("span", {
          class: "change-pill change-pill-removed",
          title: "Removed from the catalog",
          text: `− ${id}`,
        })
      );

      const renamedPills = renamed.map((r) => {
        const p = state.pluginsById.get(r.to);
        const label = `${r.from} → ${p ? p.name : r.to}`;
        if (p) {
          return el("button", {
            type: "button",
            class: "change-pill change-pill-renamed",
            text: label,
            onClick: () => jumpToPlugin(r.to),
          });
        }
        return el("span", {
          class: "change-pill change-pill-renamed change-pill-static",
          text: label,
        });
      });

      const sections = [];
      if (addedPills.length) {
        sections.push(
          showLabels
            ? el(
                "div",
                { class: "change-group" },
                el("h3", { class: "change-group-label", text: "Added" }),
                el("div", { class: "change-pills" }, ...addedPills)
              )
            : el("div", { class: "change-pills" }, ...addedPills)
        );
      }
      if (removedPills.length) {
        sections.push(
          el(
            "div",
            { class: "change-group" },
            el("h3", { class: "change-group-label", text: "Removed" }),
            el("div", { class: "change-pills" }, ...removedPills)
          )
        );
      }
      if (renamedPills.length) {
        sections.push(
          el(
            "div",
            { class: "change-group" },
            el("h3", { class: "change-group-label", text: "Renamed" }),
            el("div", { class: "change-pills" }, ...renamedPills)
          )
        );
      }

      return el(
        "article",
        { class: "change-block" },
        el(
          "div",
          { class: "change-head" },
          el("h2", { text: ch.date }),
          el("span", { class: "meta-pill", text: summary })
        ),
        ...sections
      );
    })
  );
}

// ---------------- Navigation & Orchestration ----------------

function jumpToPlugin(id) {
  state.view = "directory";
  state.q = "";
  state.tier = "all";
  state.category = "";
  state.shelf = "";
  state.expandedId = id;
  state.highlightedId = id;
  els.searchInput.value = "";
  syncAndRender(false);
  const row = document.getElementById(`plugin-row-${id}`);
  if (row) {
    row.scrollIntoView({ behavior: "smooth", block: "center" });
  }
}

function resetAllFilters() {
  state.q = "";
  state.tier = "all";
  state.category = "";
  state.shelf = "";
  state.expandedId = "";
  state.highlightedId = "";
  els.searchInput.value = "";
  syncAndRender();
}

function renderView() {
  document.querySelectorAll(".nav-tab").forEach((tab) => {
    const active = tab.dataset.view === state.view;
    tab.classList.toggle("is-active", active);
    tab.setAttribute("aria-current", active ? "page" : "false");
  });

  const showDir = state.view === "directory";
  els.shell.classList.toggle("no-sidebar", !showDir);
  els.viewDirectory.hidden = !showDir;
  els.viewCollections.hidden = state.view !== "collections";
  els.viewSplices.hidden = state.view !== "splices";
  els.viewChanges.hidden = state.view !== "changes";

  els.searchClear.hidden = !state.q;
  els.searchKbd.hidden = Boolean(state.q);
  els.sortSelect.value = state.sort;

  if (showDir) renderDirectory();
  else if (state.view === "collections") renderCollections();
  else if (state.view === "splices") renderSplices();
  else if (state.view === "changes") renderChanges();
}

function syncAndRender(replace = true) {
  writeUrlState(replace);
  renderView();
}

function wireEvents() {
  els.themeToggle.addEventListener("click", toggleTheme);

  els.brandHome.addEventListener("click", (ev) => {
    ev.preventDefault();
    state.view = "directory";
    resetAllFilters();
  });

  els.searchInput.addEventListener("input", () => {
    state.q = els.searchInput.value;
    if (state.view !== "directory") state.view = "directory";
    state.expandedId = "";
    state.highlightedId = "";
    syncAndRender();
  });

  els.searchClear.addEventListener("click", () => {
    state.q = "";
    els.searchInput.value = "";
    els.searchInput.focus();
    syncAndRender();
  });

  document.querySelectorAll(".nav-tab").forEach((tab) => {
    tab.addEventListener("click", () => {
      state.view = tab.dataset.view;
      syncAndRender(false);
    });
  });

  document.querySelectorAll(".seg-btn").forEach((btn) => {
    btn.addEventListener("click", () => {
      state.tier = btn.dataset.tier;
      state.expandedId = "";
      syncAndRender();
    });
  });

  els.sortSelect.addEventListener("change", () => {
    state.sort = els.sortSelect.value;
    syncAndRender();
  });

  els.resetFiltersBtn.addEventListener("click", resetAllFilters);
  els.emptyResetBtn.addEventListener("click", resetAllFilters);

  els.viewCollectionsLink.addEventListener("click", () => {
    state.view = "collections";
    syncAndRender(false);
  });

  els.mobileFilterToggle.addEventListener("click", () => {
    const open = els.sidebarBody.classList.toggle("is-open");
    els.mobileFilterToggle.setAttribute("aria-expanded", String(open));
  });

  document.addEventListener("keydown", (ev) => {
    if (ev.key === "/" && document.activeElement !== els.searchInput && !ev.metaKey && !ev.ctrlKey && !ev.altKey) {
      const tag = document.activeElement ? document.activeElement.tagName : "";
      if (tag !== "INPUT" && tag !== "TEXTAREA" && tag !== "SELECT") {
        ev.preventDefault();
        els.searchInput.focus();
        els.searchInput.select();
      }
    } else if (ev.key === "Escape") {
      if (document.activeElement === els.searchInput && state.q) {
        state.q = "";
        els.searchInput.value = "";
        syncAndRender();
      } else if (state.expandedId) {
        state.expandedId = "";
        state.highlightedId = "";
        syncAndRender();
      }
    }
  });

  window.addEventListener("popstate", () => {
    readUrlState();
    els.searchInput.value = state.q;
    renderView();
  });
}

async function boot() {
  initTheme();
  readUrlState();
  els.searchInput.value = state.q;
  wireEvents();

  try {
    await loadCatalog();
    const mp = state.index.marketplaces || {};
    const g = mp["antigravity-plugins-official"] || 0;
    const p = mp["antigravity-plugins-partners"] || 0;
    els.metaSummary.textContent =
      `${state.index.listed} verified plugins (${g} official Google · ${p} partner) · ` +
      `${state.index.categories.length} categories · Captured ${state.index.capture_date}`;
    renderView();
    if (state.expandedId) {
      const row = document.getElementById(`plugin-row-${state.expandedId}`);
      if (row) row.scrollIntoView({ block: "center" });
    }
  } catch (err) {
    els.pluginList.hidden = true;
    els.errorBanner.hidden = false;
    els.errorBanner.textContent =
      `Failed to load catalog feed (${err.message}). If opening locally, serve the repository over HTTP (e.g. python3 -m http.server 8000) rather than file://.`;
    els.metaSummary.textContent = "Catalog feed unavailable";
  }
}

boot();
