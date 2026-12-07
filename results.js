// Draws the results page from results.json (written by scripts/export_site_results.py).
const NS = "http://www.w3.org/2000/svg";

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

const STATUS = {
  usable: { label: "Usable", note: "Beats its baseline in both folds" },
  baseline: { label: "Baseline used", note: "Did not beat its baseline" },
  unknown: { label: "Not testable", note: "Not enough data yet" },
  note: { label: "Note", note: "" },
};

function sentence(s) {
  return s.charAt(0).toUpperCase() + s.slice(1);
}

function renderVerdicts(root, verdicts) {
  verdicts.forEach((v) => {
    const s = STATUS[v.status];
    const card = el("article", { class: `verdict verdict--${v.status}` });
    card.append(el("span", { class: "badge" }, s.label));
    card.append(el("h3", {}, v.name));
    card.append(el("p", {}, sentence(v.reason)));
    root.append(card);
  });
}

// One dot plot: a row per fold, model (filled) against baseline (ring).
function dotPlot({ rows, lowerBetter, fmt, label }) {
  const W = 640, left = 110, right = 190, rowH = 46, top = 28, bottom = 26;
  const H = top + rows.length * rowH + bottom;
  const values = rows.flatMap((r) => [r.model, r.baseline]);
  let lo = Math.min(...values), hi = Math.max(...values);
  const pad = (hi - lo || 0.01) * 0.25;
  lo -= pad; hi += pad;
  const x = (v) => left + ((v - lo) / (hi - lo)) * (W - left - right);

  const chart = svg("svg", { viewBox: `0 0 ${W} ${H}`, role: "img", class: "dotplot" });
  const summary = rows
    .map((r) => `${r.year}: model ${fmt(r.model)}, baseline ${fmt(r.baseline)}`)
    .join("; ");
  chart.append(svg("title", {}, `${label}. ${lowerBetter ? "Lower" : "Higher"} is better. ${summary}.`));

  chart.append(svg("text", { x: left, y: 14, class: "axis-note" },
    lowerBetter ? "← better (lower)" : "better (higher) →"));

  rows.forEach((r, i) => {
    const y = top + i * rowH + rowH / 2;
    const g = svg("g", { class: r.diagnostic ? "row row--diag" : "row" });
    g.append(svg("text", { x: 0, y: y + 5, class: "row-label" },
      r.diagnostic ? `${r.year} mega` : String(r.year)));
    g.append(svg("line", { x1: left, x2: W - right, y1: y, y2: y, class: "grid" }));
    g.append(svg("line", { x1: x(r.model), x2: x(r.baseline), y1: y, y2: y, class: "link" }));
    g.append(svg("circle", { cx: x(r.baseline), cy: y, r: 7, class: "dot-baseline" }));
    g.append(svg("circle", { cx: x(r.model), cy: y, r: 7, class: "dot-model" }));
    const diff = r.model - r.baseline;
    const better = lowerBetter ? diff < 0 : diff > 0;
    const verdict = Math.abs(diff) < 0.0005 ? "tie" : better ? "model better" : "model worse";
    const sign = diff > 0 ? "+" : diff < 0 ? "−" : "";
    g.append(svg("text", { x: W - right + 14, y: y - 2, class: "val" },
      `${fmt(r.model)} vs ${fmt(r.baseline)}`));
    g.append(svg("text", { x: W - right + 14, y: y + 14, class: `gap gap--${verdict === "tie" ? "tie" : better ? "good" : "bad"}` },
      `${verdict} (${sign}${fmt(Math.abs(diff))})`));
    chart.append(g);
  });

  const key = svg("g", { class: "key", transform: `translate(${left}, ${H - 6})` });
  key.append(svg("circle", { cx: 6, cy: -4, r: 5, class: "dot-model" }));
  key.append(svg("text", { x: 18, y: 0 }, "model"));
  key.append(svg("circle", { cx: 86, cy: -4, r: 5, class: "dot-baseline" }));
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

const f3 = (v) => v.toFixed(3);
const pct = (v) => `${Math.round(v * 100)}%`;

function renderMarket(root, models) {
  const info = {
    price: { metric: "Pinball loss on the 10th, 50th and 90th percentile price (lower is better)", lower: true },
    price_hurdle: { metric: "Pinball loss, two-part model (lower is better)", lower: true },
    buyer: { metric: "Log loss over teams that could buy (lower is better; 2.303 is guessing)", lower: true },
  };
  models.forEach((m) => {
    const sec = el("section", { class: "result" });
    sec.append(el("h3", {}, m.title));
    sec.append(el("p", { class: "metric" }, info[m.key].metric));
    sec.append(dotPlot({ rows: m.folds, lowerBetter: info[m.key].lower, fmt: f3, label: m.title }));
    const extra = m.key === "buyer" ? "Real buyer in top 3" : "Share inside 80% band";
    const rows = m.folds.map((f) => {
      const c = m.key === "buyer" ? f.top3 : f.coverage;
      return [
        f.diagnostic ? `${f.year} (mega)` : String(f.year),
        String(f.rows),
        `${f3(f.model)} / ${f3(f.baseline)}`,
        c ? `${pct(c.model)} / ${pct(c.baseline)}` : "",
      ];
    });
    const det = el("details");
    det.append(el("summary", {}, "Show the numbers"));
    det.append(table(["Test year", "Sold players", "Score, model / baseline", `${extra}, model / baseline`], rows));
    sec.append(det);
    root.append(sec);
  });
}

function renderValuation(root, v) {
  document.querySelector("[data-valuation-verdict]").textContent = v.verdict;
  const spearman = v.folds.map((f) => ({ year: f.year, model: f.spearman.model, baseline: f.spearman.baseline }));
  const mae = v.folds.map((f) => ({ year: f.year, model: f.mae.model, baseline: f.mae.baseline }));
  [
    ["Rank correlation of predicted and actual points", "Spearman, higher is better", spearman, false],
    ["Error in matches played", "Mean absolute error in matches, lower is better", mae, true],
  ].forEach(([title, metric, rows, lower]) => {
    const sec = el("section", { class: "result" });
    sec.append(el("h3", {}, title));
    sec.append(el("p", { class: "metric" }, metric));
    sec.append(dotPlot({ rows, lowerBetter: lower, fmt: (n) => n.toFixed(lower ? 2 : 3), label: title }));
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
    document.querySelector("[data-meta]").textContent =
      `Generated ${d.generated} from commit ${d.commit}.`;
    renderVerdicts(document.querySelector("[data-verdicts]"),
      d.market_verdicts.filter((v) => v.status !== "note"));
    renderMarket(document.querySelector("[data-market]"), d.market_models);
    renderValuation(document.querySelector("[data-valuation]"), d.valuation);
    renderReplay(document.querySelector("[data-replay]"), d.replay);
  })
  .catch(() => {
    document.querySelector("[data-meta]").textContent = "Could not load results.json.";
  });
