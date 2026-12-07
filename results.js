// Results page. Everything is drawn from results.json (written by scripts/export_site_results.py).
const NS = "http://www.w3.org/2000/svg";
const YEARS = ["2023", "2024", "2025", "2026"];
const state = { view: "teams", year: "2026" };
let DATA;

function el(tag, attrs = {}, text) {
  const node = document.createElement(tag);
  for (const [k, v] of Object.entries(attrs)) node.setAttribute(k, v);
  if (text !== undefined) node.textContent = text;
  return node;
}
function svg(tag, attrs = {}, text) {
  const node = document.createElementNS(NS, tag);
  for (const [k, v] of Object.entries(attrs)) node.setAttribute(k, v);
  if (text !== undefined) node.textContent = text;
  return node;
}

const cr = (v) => `₹${v.toFixed(2)} Cr`;
const f3 = (v) => v.toFixed(3);
const pct = (v) => `${Math.round(v * 100)}%`;
const ROLE = { Batter: "Batter", Wicketkeeper: "Keeper", Bowler: "Bowler", "All-Rounder": "All-rounder" };
const ROLE_CLASS = { Batter: "bat", Wicketkeeper: "bat", Bowler: "bowl", "All-Rounder": "all" };

const VIEWS = {
  teams: { label: "Teams" },
  batters: { label: "Batters", blurb: "Batters and wicketkeepers", test: (p) => p.role === "Batter" || p.role === "Wicketkeeper" },
  bowlers: { label: "Bowlers", blurb: "Bowlers", test: (p) => p.role === "Bowler" },
  allrounders: { label: "All-rounders", blurb: "All-rounders", test: (p) => p.role === "All-Rounder" },
  indian: { label: "Indian", blurb: "Indian players", test: (p) => p.origin === "indian" },
  overseas: { label: "Overseas", blurb: "Overseas players", test: (p) => p.origin === "overseas" },
};

function players(year) {
  const years = year === "all" ? YEARS : [year];
  return years.flatMap((y) => DATA.auctions[y].players.map((p) => ({ ...p, year: y })));
}

function picker(root, items, current, onPick) {
  root.replaceChildren();
  items.forEach(([key, label]) => {
    const b = el("button", { type: "button", "aria-pressed": String(key === current) }, label);
    b.addEventListener("click", () => onPick(key));
    root.append(b);
  });
}

function stat(label, value, sub) {
  const d = el("div", { class: "stat" });
  d.append(el("span", { class: "stat-label" }, label), el("span", { class: "stat-value" }, value));
  if (sub) d.append(el("span", { class: "stat-sub" }, sub));
  return d;
}

function summary(list) {
  const total = list.reduce((s, p) => s + p.price, 0);
  const atBase = list.filter((p) => p.price === p.base).length;
  const top = list.reduce((a, b) => (b.price > a.price ? b : a), list[0]);
  const inBand = list.filter((p) => bandStatus(p)[0] === "in").length;
  return { n: list.length, total, avg: total / list.length, atBase: atBase / list.length, top, inBand: inBand / list.length };
}

function renderStats(list) {
  const root = document.querySelector("[data-stats]");
  root.replaceChildren();
  if (!list.length) return;
  const s = summary(list);
  root.append(
    stat("Players sold", String(s.n)),
    stat("Total spent", cr(s.total)),
    stat("Average price", cr(s.avg)),
    stat("Sold at base price", pct(s.atBase)),
    stat("Inside the model band", pct(s.inBand), "target is 80%"),
    stat("Biggest buy", cr(s.top.price), `${s.top.name}, ${s.top.team}`),
  );
}

function roleChip(p) {
  return el("span", { class: `chip chip--${ROLE_CLASS[p.role]}` }, ROLE[p.role] + (p.origin === "overseas" ? " · OS" : ""));
}

function multiple(p) {
  if (p.price === p.base) return "at base";
  return `${(p.price / p.base).toFixed(1)}× base`;
}

function bandStatus(p) {
  const [lo, , hi] = p.band;
  if (p.price > hi) return ["above", "above band"];
  if (p.price < lo) return ["below", "below band"];
  return ["in", "in band"];
}

// A local-scale track: shaded model band (10th to 90th percentile), median tick, actual price dot.
function bandTrack(p) {
  const [lo, mid, hi] = p.band;
  const from = Math.min(lo, p.price), to = Math.max(hi, p.price);
  const pad = (to - from || 0.1) * 0.08;
  const x = (v) => ((v - from + pad) / (to - from + 2 * pad)) * 100;
  const [kind, word] = bandStatus(p);
  const track = el("div", { class: "track", role: "img",
    "aria-label": `Model band ${cr(lo)} to ${cr(hi)}, median ${cr(mid)}. Actual ${cr(p.price)}, ${word}.` });
  const band = el("span", { class: "track-band" });
  band.style.left = `${x(lo)}%`;
  band.style.width = `${Math.max(1, x(hi) - x(lo))}%`;
  const tick = el("span", { class: "track-mid" });
  tick.style.left = `${x(mid)}%`;
  const dot = el("span", { class: `track-dot track-dot--${kind}` });
  dot.style.left = `${x(p.price)}%`;
  track.append(band, tick, dot);
  const wrap = el("div", { class: "trackwrap" });
  wrap.append(track, el("span", { class: "track-range" }, `Band ${cr(lo)} to ${cr(hi)}`));
  return wrap;
}

function playerRow(p, max, showTeam, showYear, compact) {
  const li = el("li", { class: "prow" });
  const name = el("div", { class: "prow-name" });
  name.append(el("strong", {}, p.name), roleChip(p));
  const meta = [];
  if (showTeam) meta.push(p.team);
  if (showYear) meta.push(p.year);
  if (meta.length) name.append(el("span", { class: "prow-meta" }, meta.join(" · ")));
  const price = el("div", { class: "prow-price" });
  const [kind, word] = bandStatus(p);
  price.append(el("strong", {}, cr(p.price)), el("span", {}, multiple(p)),
    el("span", { class: `status status--${kind}` }, word));
  li.append(name);
  if (!compact) li.append(bandTrack(p));
  li.append(price);
  return li;
}

function playerList(list, { showTeam, showYear, limit = 15, compact = false }) {
  const sorted = [...list].sort((a, b) => b.price - a.price);
  const max = sorted[0].price;
  const ol = el("ol", { class: "plist" });
  sorted.slice(0, limit).forEach((p) => ol.append(playerRow(p, max, showTeam, showYear, compact)));
  const wrap = el("div");
  wrap.append(ol);
  if (sorted.length > limit) {
    const det = el("details", { class: "more" });
    det.append(el("summary", {}, `Show all ${sorted.length}`));
    const rest = el("ol", { class: "plist", start: String(limit + 1) });
    sorted.slice(limit).forEach((p) => rest.append(playerRow(p, max, showTeam, showYear, compact)));
    det.append(rest);
    wrap.append(det);
  }
  return wrap;
}

function renderTeams(root, list, year) {
  const teams = {};
  list.forEach((p) => (teams[p.team] ??= []).push(p));
  const rows = Object.entries(teams)
    .map(([code, ps]) => ({ code, ps, total: ps.reduce((s, p) => s + p.price, 0) }))
    .sort((a, b) => b.total - a.total);
  const maxTotal = rows[0].total;
  const grid = el("div", { class: "teamgrid" });
  rows.forEach(({ code, ps, total }) => {
    const card = el("section", { class: "team" });
    const head = el("header", { class: "team-head" });
    head.append(el("h3", {}, code), el("span", { class: "team-total" }, cr(total)));
    const spend = el("div", { class: "bar bar--team", role: "presentation" });
    const fill = el("span", { class: "bar-fill" });
    fill.style.width = `${(total / maxTotal) * 100}%`;
    spend.append(fill);
    const os = ps.filter((p) => p.origin === "overseas").length;
    const roles = { bat: 0, bowl: 0, all: 0 };
    ps.forEach((p) => roles[ROLE_CLASS[p.role]]++);
    card.append(
      head,
      spend,
      el("p", { class: "team-sub" },
        `${ps.length} players · ${os} overseas · ${roles.bat} batters/keepers, ${roles.bowl} bowlers, ${roles.all} all-rounders`),
      playerList(ps, { showTeam: false, showYear: year === "all", limit: 4, compact: true }),
    );
    grid.append(card);
  });
  root.append(grid);
}

function bandNote() {
  const note = el("div", { class: "bandnote" });
  note.append(
    el("p", {}, `Model band: the range the model expects a player to sell for, from the 10th to the 90th percentile, using ${DATA.band_model}. It is built only from the other auctions, never the one being shown. The shaded strip is the band, the tick is the median, and the dot is the real price.`),
  );
  return note;
}

function renderView() {
  const view = VIEWS[state.view];
  const root = document.querySelector("[data-view]");
  root.replaceChildren();
  const yearLabel = state.year === "all" ? "2023 to 2026" : state.year;
  const kind = state.year !== "all" ? DATA.auctions[state.year].type : null;

  let list = players(state.year);
  if (view.test) list = list.filter(view.test);

  renderStats(list);
  const title = state.view === "teams"
    ? `What each team bought, ${yearLabel}`
    : `${view.blurb}, ${yearLabel}`;
  const h = el("h2", {}, title);
  root.append(h);
  if (kind) root.append(el("p", { class: "lead-in" },
    `${state.year} was a ${kind} auction. Retained players are not listed.${state.view === "teams" ? " Each price is tagged against the model band." : ""}`));

  if (!list.length) {
    root.append(el("p", {}, "No players in this view."));
  } else if (state.view === "teams") {
    renderTeams(root, list, state.year);
  } else {
    root.append(bandNote());
    root.append(playerList(list, { showTeam: true, showYear: state.year === "all" }));
  }
}

function renderPickers() {
  picker(document.querySelector("[data-views]"),
    Object.entries(VIEWS).map(([k, v]) => [k, v.label]), state.view,
    (k) => { state.view = k; update(); });
  const years = [...YEARS.map((y) => [y, y])];
  if (state.view !== "teams") years.push(["all", "All years"]);
  picker(document.querySelector("[data-years]"), years, state.year,
    (y) => { state.year = y; update(); });
}

function update() {
  if (state.view === "teams" && state.year === "all") state.year = "2026";
  renderPickers();
  renderView();
}

/* ---------- Model results ---------- */

const STATUS = {
  usable: "Usable",
  baseline: "Baseline used",
  unknown: "Not testable",
};
function sentence(s) { return s.charAt(0).toUpperCase() + s.slice(1); }

function renderVerdicts(root, verdicts) {
  verdicts.filter((v) => v.status !== "note").forEach((v) => {
    const card = el("article", { class: `verdict verdict--${v.status}` });
    card.append(el("span", { class: "badge" }, STATUS[v.status]));
    card.append(el("h4", {}, v.name));
    card.append(el("p", {}, sentence(v.reason)));
    root.append(card);
  });
}

// One dot plot: a row per fold, model (blue circle) against baseline (orange diamond).
function dotPlot({ rows, lowerBetter, fmt, label }) {
  const W = 640, left = 110, right = 200, rowH = 46, top = 28, bottom = 30;
  const H = top + rows.length * rowH + bottom;
  const values = rows.flatMap((r) => [r.model, r.baseline]);
  let lo = Math.min(...values), hi = Math.max(...values);
  const pad = (hi - lo || 0.01) * 0.25;
  lo -= pad; hi += pad;
  const x = (v) => left + ((v - lo) / (hi - lo)) * (W - left - right);
  const diamond = (cx, cy, r) => `${cx},${cy - r} ${cx + r},${cy} ${cx},${cy + r} ${cx - r},${cy}`;

  const chart = svg("svg", { viewBox: `0 0 ${W} ${H}`, role: "img", class: "dotplot" });
  const spoken = rows.map((r) => `${r.year}: model ${fmt(r.model)}, baseline ${fmt(r.baseline)}`).join("; ");
  chart.append(svg("title", {}, `${label}. ${lowerBetter ? "Lower" : "Higher"} is better. ${spoken}.`));
  chart.append(svg("text", { x: left, y: 14, class: "axis-note" },
    lowerBetter ? "← better (lower)" : "better (higher) →"));

  rows.forEach((r, i) => {
    const y = top + i * rowH + rowH / 2;
    const g = svg("g", { class: r.diagnostic ? "row row--diag" : "row" });
    g.append(svg("text", { x: 0, y: y + 5, class: "row-label" }, r.diagnostic ? `${r.year} mega` : String(r.year)));
    g.append(svg("line", { x1: left, x2: W - right, y1: y, y2: y, class: "grid" }));
    g.append(svg("line", { x1: x(r.model), x2: x(r.baseline), y1: y, y2: y, class: "link" }));
    g.append(svg("polygon", { points: diamond(x(r.baseline), y, 8), class: "mark-baseline" }));
    g.append(svg("circle", { cx: x(r.model), cy: y, r: 7, class: "mark-model" }));
    const diff = r.model - r.baseline;
    const better = lowerBetter ? diff < 0 : diff > 0;
    const tie = Math.abs(diff) < 0.0005;
    const word = tie ? "tie" : better ? "model better" : "model worse";
    const sign = diff > 0 ? "+" : diff < 0 ? "−" : "";
    g.append(svg("text", { x: W - right + 14, y: y - 2, class: "val" }, `${fmt(r.model)} vs ${fmt(r.baseline)}`));
    g.append(svg("text", { x: W - right + 14, y: y + 14, class: `gap gap--${tie ? "tie" : better ? "good" : "bad"}` },
      `${word} (${sign}${fmt(Math.abs(diff))})`));
    chart.append(g);
  });

  const key = svg("g", { class: "key", transform: `translate(${left}, ${H - 8})` });
  key.append(svg("circle", { cx: 6, cy: -4, r: 5, class: "mark-model" }));
  key.append(svg("text", { x: 18, y: 0 }, "model"));
  key.append(svg("polygon", { points: diamond(86, -4, 6), class: "mark-baseline" }));
  key.append(svg("text", { x: 98, y: 0 }, "baseline"));
  chart.append(key);
  return chart;
}

function table(headers, body) {
  const t = el("table", { class: "rules-table rules-table--data" });
  const head = el("tr");
  headers.forEach((h) => head.append(el("th", { scope: "col" }, h)));
  const thead = el("thead");
  thead.append(head);
  t.append(thead);
  const tb = el("tbody");
  body.forEach((cells) => {
    const tr = el("tr");
    cells.forEach((c) => tr.append(el("td", {}, c)));
    tb.append(tr);
  });
  t.append(tb);
  return t;
}

function renderMarket(root, models) {
  const info = {
    price: "Pinball loss on the 10th, 50th and 90th percentile price (lower is better)",
    price_hurdle: "Pinball loss, two-part model (lower is better)",
    buyer: "Log loss over teams that could buy (lower is better; 2.303 is guessing)",
  };
  models.forEach((m) => {
    const sec = el("section", { class: "result" });
    sec.append(el("h4", {}, m.title), el("p", { class: "metric" }, info[m.key]));
    sec.append(dotPlot({ rows: m.folds, lowerBetter: true, fmt: f3, label: m.title }));
    const extra = m.key === "buyer" ? "Real buyer in top 3" : "Share inside 80% band";
    const rows = m.folds.map((f) => {
      const c = m.key === "buyer" ? f.top3 : f.coverage;
      return [f.diagnostic ? `${f.year} (mega)` : String(f.year), String(f.rows),
        `${f3(f.model)} / ${f3(f.baseline)}`, c ? `${pct(c.model)} / ${pct(c.baseline)}` : ""];
    });
    const det = el("details", { class: "more" });
    det.append(el("summary", {}, "Show the numbers"));
    det.append(table(["Test year", "Sold players", "Score, model / baseline", `${extra}, model / baseline`], rows));
    sec.append(det);
    root.append(sec);
  });
}

function renderValuation(root, v) {
  document.querySelector("[data-valuation-verdict]").textContent = v.verdict;
  [
    ["Rank correlation of predicted and actual points", "Spearman, higher is better", "spearman", false, 3],
    ["Error in matches played", "Mean absolute error in matches, lower is better", "mae", true, 2],
  ].forEach(([title, metric, key, lower, digits]) => {
    const rows = v.folds.map((f) => ({ year: f.year, model: f[key].model, baseline: f[key].baseline }));
    const sec = el("section", { class: "result" });
    sec.append(el("h4", {}, title), el("p", { class: "metric" }, metric));
    sec.append(dotPlot({ rows, lowerBetter: lower, fmt: (n) => n.toFixed(digits), label: title }));
    root.append(sec);
  });
}

function renderReplay(root, replay) {
  Object.entries(replay).forEach(([k, v]) => {
    const wrap = el("div");
    wrap.append(el("dt", {}, k), el("dd", {}, v));
    root.append(wrap);
  });
}

fetch("results.json")
  .then((r) => r.json())
  .then((d) => {
    DATA = d;
    document.querySelector("[data-meta]").textContent = `Generated ${d.generated} from commit ${d.commit}.`;
    update();
    renderVerdicts(document.querySelector("[data-verdicts]"), d.market_verdicts);
    renderMarket(document.querySelector("[data-market]"), d.market_models);
    renderValuation(document.querySelector("[data-valuation]"), d.valuation);
    renderReplay(document.querySelector("[data-replay]"), d.replay);
  })
  .catch((e) => {
    document.querySelector("[data-meta]").textContent = "Could not load results.json.";
    console.error(e);
  });
