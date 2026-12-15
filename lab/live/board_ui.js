// Market State Board page: charts (inline SVG with hover) and the trade-plan form. Data: B (view) and CFG (calculator).
const NS = "http://www.w3.org/2000/svg";
const fmt = (x, d = 0) => (x === null || x === undefined || isNaN(x)) ? "–"
  : Number(x).toLocaleString("en-US", { minimumFractionDigits: d, maximumFractionDigits: d });
const pct = (x, d = 0) => (x === null || x === undefined || isNaN(x)) ? "–" : (100 * x).toFixed(d) + "%";
const HOUR = 3600e3;

function el(tag, attrs, parent) {
  const e = document.createElementNS(NS, tag);
  for (const k in attrs) e.setAttribute(k, attrs[k]);
  if (parent) parent.appendChild(e);
  return e;
}

function tip(box) {
  const t = document.createElement("div");
  t.className = "tip";
  box.appendChild(t);
  return t;
}

function niceTicks(lo, hi, n) {
  const raw = (hi - lo) / n, mag = Math.pow(10, Math.floor(Math.log10(raw)));
  const step = [1, 2, 2.5, 5, 10].map(m => m * mag).find(s => s >= raw);
  const out = [];
  for (let v = Math.ceil(lo / step) * step; v <= hi; v += step) out.push(v);
  return out;
}

// History (hourly closes) + simulated quantile bands (Q = 1,5,10,25,50,75,90,95,99 %).
function fanChart(box) {
  const W = 1100, H = 380, L = 12, R = 70, T = 14, Bm = 28;
  const now = Date.parse(B.now), q = B.fan.q, hist = B.recent.close.map((c, i) => [Date.parse(B.recent.t[i]), c]);
  const t0 = hist[0][0], t1 = now + B.fan.hours[B.fan.hours.length - 1] * HOUR;
  let lo = Math.min(...hist.map(p => p[1]), ...q.map(r => r[0])), hi = Math.max(...hist.map(p => p[1]), ...q.map(r => r[8]));
  const pad = (hi - lo) * 0.04; lo -= pad; hi += pad;
  const X = t => L + (t - t0) / (t1 - t0) * (W - L - R), Y = v => T + (hi - v) / (hi - lo) * (H - T - Bm);
  const svg = el("svg", { viewBox: `0 0 ${W} ${H}`, role: "img", "aria-label": "Price history and simulated price bands" }, box);
  for (const v of niceTicks(lo, hi, 6)) {
    el("line", { x1: L, x2: W - R, y1: Y(v), y2: Y(v), stroke: "#2a2e34", "stroke-width": 1 }, svg);
    el("text", { x: W - R + 8, y: Y(v) + 4 }, svg).textContent = fmt(v);
  }
  const day = 24 * HOUR;
  for (let t = Math.ceil(t0 / day) * day; t <= t1; t += day) {
    el("line", { x1: X(t), x2: X(t), y1: T, y2: H - Bm, stroke: "#2a2e34", "stroke-width": 1, "stroke-dasharray": "2 4" }, svg);
    el("text", { x: X(t), y: H - 8, "text-anchor": "middle" }, svg).textContent =
      new Date(t).toLocaleDateString("en-GB", { day: "2-digit", month: "short", timeZone: "UTC" });
  }
  const ft = B.fan.hours.map(h => now + h * HOUR);
  // Paths above the current price in blue, below in red: the split shows the gain and loss side of each band.
  const defs = el("defs", {}, svg), yc = Y(B.close);
  // Decoration only: soft glow on the lines; sparks sit on points the chart already draws.
  const glow = el("filter", { id: "glow", x: "-5%", y: "-30%", width: "110%", height: "160%" }, defs);
  el("feGaussianBlur", { stdDeviation: 2.6, result: "b" }, glow);
  const merge = el("feMerge", {}, glow);
  el("feMergeNode", { in: "b" }, merge); el("feMergeNode", { in: "SourceGraphic" }, merge);
  const spark = (x, y, r, delay) => el("circle", { cx: x, cy: y, r, fill: "#fff", filter: "url(#glow)", class: "spark",
    style: `animation-delay:${delay}s`, "pointer-events": "none" }, svg);
  el("rect", { x: 0, y: 0, width: W, height: yc }, el("clipPath", { id: "above" }, defs));
  el("rect", { x: 0, y: yc, width: W, height: H - yc }, el("clipPath", { id: "below" }, defs));
  for (const [a, b, op] of [[0, 8, .17], [1, 7, .32], [2, 6, .5], [3, 5, .75]]) {
    const up = ft.map((t, i) => `${X(t).toFixed(1)},${Y(q[i][b]).toFixed(1)}`);
    const dn = ft.map((t, i) => `${X(t).toFixed(1)},${Y(q[i][a]).toFixed(1)}`).reverse();
    for (const [clip, col] of [["above", "#338ced"], ["below", "#eb6263"]])
      el("polygon", { points: up.concat(dn).join(" "), fill: col, "fill-opacity": op, "clip-path": `url(#${clip})` }, svg);
  }
  el("line", { x1: X(now), x2: W - R, y1: yc, y2: yc, stroke: "#9aa0a8", "stroke-width": 1, "stroke-dasharray": "2 3" }, svg);
  // Example paths follow EXAMPLE_Q order (10/25/50/75/90%); hues avoid the band blue/red, CVD-checked on the dark surface.
  const PATH_COLORS = ["#e76624", "#00a888", "#d28e05", "#e24d8b", "#9887ef"], PATH_Q = ["10", "25", "50", "75", "90"];
  (B.fan.paths || []).forEach((path, k) => {
    const line = el("polyline", { points: ft.map((tt, i) => `${X(tt).toFixed(1)},${Y(path[i]).toFixed(1)}`).join(" "), fill: "none",
      stroke: PATH_COLORS[k], "stroke-opacity": .95, "stroke-width": 1.6, "stroke-linejoin": "round", filter: "url(#glow)" }, svg);
    el("title", {}, line).textContent = `Example path near the ${PATH_Q[k]}% line, ends at ${fmt(path[path.length - 1])}`;
    spark(X(ft[ft.length - 1]), Y(path[path.length - 1]), 2.2, -k * 0.7);
  });
  el("polyline", { points: ft.map((t, i) => `${X(t).toFixed(1)},${Y(q[i][4]).toFixed(1)}`).join(" "), fill: "none",
    stroke: "#e9eaec", "stroke-width": 1.5, "stroke-dasharray": "5 4", filter: "url(#glow)" }, svg);
  el("polyline", { points: hist.map(p => `${X(p[0]).toFixed(1)},${Y(p[1]).toFixed(1)}`).join(" ") + ` ${X(now)},${Y(B.close)}`,
    fill: "none", stroke: "#f4f5f7", "stroke-width": 2, "stroke-linejoin": "round", filter: "url(#glow)" }, svg);
  el("line", { x1: X(now), x2: X(now), y1: T, y2: H - Bm, stroke: "#9aa0a8", "stroke-width": 1 }, svg);
  el("text", { x: X(now) + 6, y: T + 12, fill: "#9aa0a8" }, svg).textContent = "now";
  el("circle", { cx: X(now), cy: Y(B.close), r: 4, fill: "#fff", stroke: "#0c0e12", "stroke-width": 2, filter: "url(#glow)" }, svg);
  const last = ft.length - 1;
  [["98%", 8], ["90%", 7], ["80%", 6], ["50%", 5]].forEach(([lab, k]) => {
    el("text", { x: W - R - 4, y: Y(q[last][k]) - 4, "text-anchor": "end", fill: "#9aa0a8" }, svg).textContent = lab;
  });

  const cross = el("line", { y1: T, y2: H - Bm, stroke: "#9aa0a8", "stroke-width": 1, visibility: "hidden" }, svg);
  const dot = el("circle", { r: 4, fill: "#338ced", stroke: "#16191d", "stroke-width": 2, visibility: "hidden" }, svg);
  const tp = tip(box);
  const hit = el("rect", { x: L, y: T, width: W - L - R, height: H - T - Bm, fill: "transparent" }, svg);
  hit.addEventListener("mousemove", ev => {
    const r = svg.getBoundingClientRect(), sx = (ev.clientX - r.left) / r.width * W;
    const t = t0 + (sx - L) / (W - L - R) * (t1 - t0);
    let html, x, y;
    if (t <= now) {
      const p = hist.reduce((b, c) => Math.abs(c[0] - t) < Math.abs(b[0] - t) ? c : b);
      x = X(p[0]); y = Y(p[1]);
      html = `<span class="dim">${new Date(p[0]).toISOString().slice(5, 16).replace("T", " ")} UTC</span><br>close <b>${fmt(p[1], 1)}</b>`;
    } else {
      const i = Math.min(Math.max(Math.round((t - now) / HOUR), 1), last), row = q[i];
      x = X(ft[i]); y = Y(row[4]);
      html = `<span class="dim">in ${i} h</span><br>median <b>${fmt(row[4])}</b> (${pct(row[4] / B.close - 1, 1)})`
        + `<br><span class="dim">80% of paths</span> ${fmt(row[2])} – ${fmt(row[6])}<br><span class="dim">98% of paths</span> ${fmt(row[0])} – ${fmt(row[8])}`;
    }
    cross.setAttribute("x1", x); cross.setAttribute("x2", x); cross.setAttribute("visibility", "visible");
    dot.setAttribute("cx", x); dot.setAttribute("cy", y); dot.setAttribute("visibility", "visible");
    tp.innerHTML = html; tp.style.display = "block";
    const px = x / W * r.width, py = y / H * r.height;
    tp.style.left = (px > r.width * 0.7 ? px - tp.offsetWidth - 14 : px + 14) + "px";
    tp.style.top = Math.max(py - tp.offsetHeight / 2, 0) + "px";
  });
  hit.addEventListener("mouseleave", () => { tp.style.display = "none"; cross.setAttribute("visibility", "hidden"); dot.setAttribute("visibility", "hidden"); });
}

// Histogram of the simulated return at one horizon; red below zero, blue above.
function distChart(box, h) {
  box.innerHTML = "";
  const d = B.hist[h], W = 520, H = 250, L = 8, R = 8, T = 10, Bm = 26, n = d.counts.length;
  const total = d.counts.reduce((a, b) => a + b, 0), cmax = Math.max(...d.counts);
  const e0 = d.edges[0], e1 = d.edges[n];
  const X = v => L + (v - e0) / (e1 - e0) * (W - L - R), Y = c => T + (1 - c / cmax) * (H - T - Bm);
  const svg = el("svg", { viewBox: `0 0 ${W} ${H}`, role: "img", "aria-label": `Distribution of the simulated ${h} hour return` }, box);
  el("line", { x1: L, x2: W - R, y1: H - Bm, y2: H - Bm, stroke: "#474b52" }, svg);
  const tp = tip(box);
  for (let k = 0; k < n; k++) {
    const x0 = X(d.edges[k]) + 1, w = Math.max(X(d.edges[k + 1]) - X(d.edges[k]) - 2, 1), mid = (d.edges[k] + d.edges[k + 1]) / 2;
    const hgt = Math.max(H - Bm - Y(d.counts[k]), d.counts[k] ? 1 : 0);
    const bar = el("rect", { x: x0, y: H - Bm - hgt, width: w, height: hgt, rx: 1.5, fill: mid < 0 ? "#eb6263" : "#338ced" }, svg);
    const hitbox = el("rect", { x: x0 - 1, y: T, width: w + 2, height: H - T - Bm, fill: "transparent" }, svg);
    hitbox.addEventListener("mousemove", ev => {
      const r = svg.getBoundingClientRect();
      bar.setAttribute("fill-opacity", .7);
      tp.innerHTML = `${d.edges[k].toFixed(1)}% to ${d.edges[k + 1].toFixed(1)}%<br><b>${pct(d.counts[k] / total, 1)}</b> <span class="dim">of paths</span>`
        + `<br><span class="dim">price</span> ${fmt(B.close * Math.exp(d.edges[k] / 100))} – ${fmt(B.close * Math.exp(d.edges[k + 1] / 100))}`;
      tp.style.display = "block";
      const px = (x0 + w / 2) / W * r.width;
      tp.style.left = (px > r.width * 0.6 ? px - tp.offsetWidth - 10 : px + 10) + "px"; tp.style.top = "10px";
    });
    hitbox.addEventListener("mouseleave", () => { bar.removeAttribute("fill-opacity"); tp.style.display = "none"; });
  }
  if (e0 < 0 && e1 > 0) el("line", { x1: X(0), x2: X(0), y1: T, y2: H - Bm, stroke: "#9aa0a8", "stroke-dasharray": "3 3" }, svg);
  for (const v of niceTicks(e0, e1, 6)) el("text", { x: X(v), y: H - 8, "text-anchor": "middle" }, svg).textContent = (v > 0 ? "+" : "") + v + "%";
  document.getElementById("distcap").innerHTML =
    `Simulated log return after ${h === "24" ? "24 hours" : "5 days"} (5,000 paths). Higher than now in <b>${pct(d.p_up)}</b> of paths: `
    + "the model has no direction, so this stays near 50%. Width is the information.";
}

// Trade plan form (calculator in board_calc.js).
const IDS = ["side", "entry", "entry_type", "sl", "tp", "equity", "risk_pct", "leverage", "holding_hours"];
function inputs() {
  const inp = {};
  for (const id of IDS) { const e = document.getElementById(id); inp[id] = e.type === "number" ? parseFloat(e.value) : e.value; }
  return inp;
}

function update() {
  const inp = inputs();
  if (!inp.side || !inp.sl || !inp.tp) { document.getElementById("out").innerHTML = '<div class="verdict dim">Choose a side, then a stop and a target.</div>'; return; }
  const r = plan(inp, CFG);
  let h = `<div class="verdict ${r.status === "OK" ? "ok" : "bad"}">${r.status === "OK" ? "Plan valid" : "Not valid"}${r.reasons.length ? ": " + r.reasons.join("; ") : ""}</div>`;
  if (r.qty !== undefined) {
    const p = r.probs, cell = (k, v) => `<div><span>${k}</span><b>${v}</b></div>`;
    h += `<div class="results">${cell("Size", fmt(r.qty, 3) + " BTC")}${cell("Notional", fmt(r.notional, 2) + " USDT")}${cell("Margin", fmt(r.margin, 2) + " USDT")}${cell("Liquidation", fmt(r.liq, 1))}`
      + `${cell("Loss at stop, all costs", "−" + fmt(r.risk_usd, 2))}${cell("Gain at target, net", "+" + fmt(r.reward_usd, 2))}${cell("Reward : risk, net", fmt(r.rr_net, 2))}${cell("Win rate needed", pct(r.breakeven_win_rate))}`
      + `${cell("Stop distance", fmt(r.stop_sigma, 2) + " σ")}${cell("Fees + funding", fmt(r.fees_usd + r.funding_usd, 2))}`
      + `${cell("Stop first (sim.)", p ? pct(p.sl_first) : "–")}${cell("Target first (sim.)", p ? pct(p.tp_first) : "–")}</div>`;
  }
  document.getElementById("out").innerHTML = h;
}

function copyPlan() {
  const inp = inputs(), r = plan(inp, CFG), msg = document.getElementById("copied");
  const setup = document.getElementById("setup").value.trim();
  if (r.status !== "OK" || !setup) { msg.textContent = r.status !== "OK" ? "fix the plan first" : "name the setup first"; return; }
  const st = CFG.states;
  const row = { plan_utc: new Date().toISOString(), board_utc: CFG.board_utc, side: inp.side, setup, entry_type: inp.entry_type,
    entry: inp.entry, stop: inp.sl, target: inp.tp, hold_hours: inp.holding_hours, qty: +r.qty.toFixed(3), risk_usd: r.risk_usd,
    rr_net: r.rr_net, breakeven_wr: r.breakeven_win_rate, p_stop_first: r.probs ? r.probs.sl_first : null, stop_sigma: r.stop_sigma,
    atr15: CFG.atr15, funding_rate: CFG.funding_rate, taker: CFG.taker, maker: CFG.maker, slip_entry: CFG.slip_entry,
    slip_stop_frac: CFG.slip_stop_frac, slip_stop_atr: CFG.slip_stop_atr, state_4h: st["4h"], state_24h: st["24h"],
    state_72h: st["72h"], state_14d: st["14d"], state_65d: st["65d"], note: document.getElementById("note").value };
  const text = JSON.stringify(row), box = document.getElementById("plan");
  box.value = text; box.style.display = "block"; box.select();
  const done = () => { msg.textContent = "copied at " + row.plan_utc.slice(11, 19) + " UTC: press 2 in the Trading menu within 10 minutes"; };
  if (navigator.clipboard) navigator.clipboard.writeText(text).then(done, () => { document.execCommand("copy"); done(); });
  else { document.execCommand("copy"); done(); }
}

// Live last and mark price from Binance's public API (CORS open); the model numbers on the page are not recomputed.
async function refreshPrice() {
  const box = document.getElementById("livepx");
  if (!box || !B.symbol) return;
  box.textContent = "asking Binance…";
  try {
    const q = "https://fapi.binance.com/fapi/v1/";
    const [t, m] = await Promise.all([fetch(q + "ticker/price?symbol=" + B.symbol).then(r => r.json()),
                                      fetch(q + "premiumIndex?symbol=" + B.symbol).then(r => r.json())]);
    const last = +t.price, mark = +m.markPrice, at = new Date(+t.time || Date.now()).toISOString().slice(11, 19);
    if (!(last > 0)) throw new Error(t.msg || "no price");
    box.innerHTML = `live <b>${fmt(last, 1)}</b> · mark ${fmt(mark, 1)} · ${pct(last / B.close - 1, 2)} since the board's price`
      + ` · ${at} UTC<br><span class="dim">ranges and probabilities below are from the last build</span>`;
  } catch (e) {
    box.textContent = "price not updated (" + e.message + "): check the internet connection";
  }
}

if (typeof document !== "undefined" && document.getElementById("refresh")) {
  document.getElementById("refresh").addEventListener("click", refreshPrice);
  refreshPrice();
}

if (typeof document !== "undefined" && document.getElementById("fan")) {
  fanChart(document.getElementById("fan"));
  distChart(document.getElementById("dist"), "24");
  document.querySelectorAll("#distseg button").forEach(b => b.addEventListener("click", () => {
    document.querySelectorAll("#distseg button").forEach(x => x.classList.toggle("on", x === b));
    distChart(document.getElementById("dist"), b.dataset.h);
  }));
  document.querySelectorAll(".form input, .form select").forEach(e => e.addEventListener("input", update));
  document.getElementById("copy").addEventListener("click", copyPlan);
  update();
}
