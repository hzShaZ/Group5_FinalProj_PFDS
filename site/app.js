(function () {
  "use strict";
  const D = window.DATA;
  const $ = (id) => document.getElementById(id);
  if (!D || !window.Plotly || !window.Core) {
    $("load-error").hidden = false;
    return;
  }
  const C = window.Core;
  const N = D.regions.length;
  const INK = "#111827";
  const PAPER = "#fbf6ea";
  const PINK = "#f237a1";
  /* series order checked for colour-blind separation and 3:1 contrast on the paper colour */
  const SERIES = ["#3a55c9", PINK, "#c77700", "#0f9d8a"];
  const BLUES = ["#d9def2", "#a3afe3", "#6a7cd1", "#3a55c9", "#1e2c74"];
  const PINKS = ["#fbd5e9", "#f795c9", PINK, "#b8187a", "#6e0f4a"];
  const DIVERGE = ["#1e2c74", "#6a7cd1", "#e9e0ca", "#f57ac0", "#a3136a"];
  const MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"];
  const LAST_YEAR = Number(D.meta.last.slice(0, 4));
  const LAST_MONTH = Number(D.meta.last.slice(5));

  /* ---------- small helpers; all names go in through textContent ---------- */
  function el(tag, props, ...children) {
    const node = document.createElement(tag);
    Object.entries(props || {}).forEach(([k, v]) => {
      if (k.startsWith("on")) node.addEventListener(k.slice(2), v);
      else if (k === "text") node.textContent = v;
      else node.setAttribute(k, v);
    });
    node.append(...children.filter((c) => c !== null && c !== undefined));
    return node;
  }
  const SVG = "http://www.w3.org/2000/svg";
  function svg(tag, attrs) {
    const node = document.createElementNS(SVG, tag);
    Object.entries(attrs).forEach(([k, v]) => node.setAttribute(k, v));
    return node;
  }
  const missing = (v) => v === null || v === undefined;
  const peso = (v) => (missing(v) ? "no data" : "₱" + v.toFixed(2));
  const signed = (v, digits = 1) => {
    if (missing(v)) return "no data";
    const shown = Math.abs(v).toFixed(digits);
    return (Number(shown) === 0 ? "" : v > 0 ? "+" : "−") + shown + "%";
  };
  const monthName = (ym) => `${MONTHS[Number(ym.slice(5, 7)) - 1]} ${ym.slice(0, 4)}`;
  const regionIndex = (pcode) => D.regions.findIndex((r) => r.pcode === pcode);
  const regionName = (pcode) => D.regions[regionIndex(pcode)].name;
  const foodLabel = (f) => `${f.name} (per ${f.unit === "KG" ? "kg" : f.unit === "Unit" ? "piece" : f.unit})`;

  function colour(stops, share) {
    const x = Math.min(1, Math.max(0, share)) * (stops.length - 1);
    const i = Math.min(stops.length - 2, Math.floor(x));
    const mix = (k) => {
      const a = parseInt(stops[i].substr(k, 2), 16);
      const b = parseInt(stops[i + 1].substr(k, 2), 16);
      return Math.round(a + (b - a) * (x - i)).toString(16).padStart(2, "0");
    };
    return "#" + mix(1) + mix(3) + mix(5);
  }

  /* ink or white, whichever has the higher WCAG contrast on this fill */
  function luminance(hex) {
    const [r, g, b] = [1, 3, 5].map((k) => parseInt(hex.substr(k, 2), 16) / 255)
      .map((c) => (c <= 0.04045 ? c / 12.92 : ((c + 0.055) / 1.055) ** 2.4));
    return 0.2126 * r + 0.7152 * g + 0.0722 * b;
  }
  const contrast = (a, b) => (Math.max(luminance(a), luminance(b)) + 0.05) / (Math.min(luminance(a), luminance(b)) + 0.05);
  const readableOn = (fill) => (contrast(fill, "#ffffff") > contrast(fill, INK) ? "#ffffff" : INK);

  /* Scale for a set of values. kind: "magnitude" (one hue) or "change" (zero is meaningful). */
  function scaleFor(values, kind, format) {
    const known = values.filter((v) => !missing(v));
    if (!known.length) return { of: () => null, stops: BLUES, lo: "no data", hi: "" };
    let lo = Math.min(...known);
    let hi = Math.max(...known);
    let stops = BLUES;
    if (kind === "diverging" || (kind === "change" && lo < 0 && hi > 0)) {
      hi = Math.max(5, ...known.map(Math.abs));
      lo = -hi;
      stops = DIVERGE;
    } else if (kind === "change") {
      stops = hi <= 0 ? BLUES.slice().reverse() : PINKS;
    }
    const span = hi - lo || 1;
    return { of: (v) => (missing(v) ? null : colour(stops, (v - lo) / span)), stops, lo: format(lo), hi: format(hi) };
  }

  /* ---------- tooltip ---------- */
  const tip = $("tip");
  function showTip(text, x, y) {
    tip.textContent = text;
    tip.hidden = false;
    tip.style.left = Math.min(x + 14, window.innerWidth - tip.offsetWidth - 8) + "px";
    tip.style.top = Math.min(y + 14, window.innerHeight - tip.offsetHeight - 8) + "px";
  }
  const hideTip = () => { tip.hidden = true; };

  /* ---------- map ---------- */
  let mapCount = 0;
  function drawMap(host, values, scale, describe, onPick, picked) {
    const id = "nodata" + ++mapCount;
    const root = svg("svg", { class: "map", viewBox: `-60 0 ${D.map.width + 70} ${D.map.height}`, role: "group", "aria-label": "Map of Philippine regions" });
    const defs = svg("defs", {});
    const hatch = svg("pattern", { id, width: 6, height: 6, patternUnits: "userSpaceOnUse", patternTransform: "rotate(45)" });
    hatch.append(svg("rect", { width: 6, height: 6, fill: PAPER }), svg("rect", { width: 2, height: 6, fill: "#bcb095" }));
    defs.append(hatch);
    root.append(defs);

    function mark(node, i) {
      node.setAttribute("data-region", D.regions[i].pcode);
      node.setAttribute("fill", scale.of(values[i]) || `url(#${id})`);
      node.setAttribute("tabindex", "0");
      node.setAttribute("aria-label", describe(i));
      if (picked && picked.includes(i)) node.classList.add("picked");
      node.addEventListener("pointermove", (e) => showTip(describe(i), e.clientX, e.clientY));
      node.addEventListener("pointerleave", hideTip);
      node.addEventListener("focus", () => {
        const box = node.getBoundingClientRect();
        showTip(describe(i), box.right, box.top);
      });
      node.addEventListener("blur", hideTip);
      if (onPick && !missing(values[i])) {
        node.setAttribute("role", "button");
        node.addEventListener("click", () => onPick(i));
        node.addEventListener("keydown", (e) => {
          if (e.key === "Enter" || e.key === " ") { e.preventDefault(); onPick(i); }
        });
      }
      root.append(node);
    }
    D.regions.forEach((region, i) => mark(svg("path", { d: region.path }), i));

    /* NCR is too small to see or click, so it also gets a call-out dot. */
    const ncr = regionIndex("PH13");
    const { x, y } = D.regions[ncr];
    root.append(svg("line", { x1: x, y1: y, x2: x - 95, y2: y }));
    mark(svg("circle", { cx: x - 95, cy: y, r: 17 }), ncr);
    const label = svg("text", { x: x - 95, y: y + 36, "text-anchor": "middle" });
    label.textContent = "NCR";
    root.append(label);

    const bar = el("i", {});
    bar.style.background = `linear-gradient(90deg, ${scale.stops.join(",")})`;
    host.replaceChildren(root, el("div", { class: "scale" }, el("span", { text: scale.lo }), bar, el("span", { text: scale.hi })));
  }

  /* ---------- charts and tables ---------- */
  function plot(id, traces, layout) {
    Plotly.react($(id), traces, Object.assign({
      autosize: true, /* without it a redraw keeps the width from before the window was resized */
      font: { family: '"Space Grotesk", system-ui, "Segoe UI", sans-serif', size: 13, color: "#4b5563" },
      margin: { l: 56, r: 16, t: 8, b: 40 }, paper_bgcolor: "rgba(0,0,0,0)", plot_bgcolor: "rgba(0,0,0,0)",
      hoverlabel: { bgcolor: INK, font: { color: PAPER } },
      legend: { orientation: "h", y: 1.12, x: 0 },
    }, layout), { displayModeBar: false, responsive: true });
  }
  const axis = (extra) => Object.assign({ gridcolor: "#e9e0ca", linecolor: "#bcb095", zerolinecolor: INK, automargin: true }, extra);
  const line = (name, x, y, color, extra) => Object.assign({ type: "scatter", mode: "lines+markers", name, x, y, connectgaps: false, line: { color, width: 2 }, marker: { color, size: 5 } }, extra);
  const hbar = (labels, values, colors, extra) => Object.assign({ type: "bar", orientation: "h", y: labels, x: values, marker: { color: colors } }, extra);

  /* columns: [title, value(row), format?]; click a heading to sort */
  function table(id, columns, rows, options = {}) {
    const host = $(id);
    let sort = options.sort || null;
    function draw() {
      const ordered = rows.slice();
      if (sort) {
        const get = columns[sort.col][1];
        ordered.sort((a, b) => {
          const x = get(a), y = get(b);
          if (missing(x)) return 1;
          if (missing(y)) return -1;
          return (typeof x === "string" ? x.localeCompare(y) : x - y) * sort.dir;
        });
      }
      const head = el("tr", {}, ...columns.map(([title], col) => el("th", {
        scope: "col", "aria-sort": sort && sort.col === col ? (sort.dir > 0 ? "ascending" : "descending") : "none",
      }, el("button", { type: "button", text: title, onclick: () => {
        sort = { col, dir: sort && sort.col === col ? -sort.dir : -1 };
        draw();
        host.querySelectorAll("th button")[col].focus();
      } }))));
      const body = ordered.map((row) => {
        const tr = el("tr", {}, ...columns.map(([, get, format]) => {
          const v = get(row);
          const td = el("td", { text: format ? format(v, row) : missing(v) ? "no data" : String(v) });
          if (missing(v)) td.className = "none";
          if (options.paint) options.paint(td, v, row);
          return td;
        }));
        if (options.onRow) {
          tr.setAttribute("data-pick", "");
          tr.tabIndex = 0;
          tr.addEventListener("click", () => options.onRow(row));
          tr.addEventListener("keydown", (e) => { if (e.key === "Enter") options.onRow(row); });
        }
        return tr;
      });
      host.replaceChildren(el("thead", {}, head), el("tbody", {}, ...body));
    }
    draw();
  }
  const stat = (label, value, note) => el("div", { class: "stat" }, el("span", { text: label }), el("b", { text: value }), el("span", { text: note || "" }));

  /* ---------- shared answers ---------- */
  const q1 = D.q1, q2 = D.q2.summary, q3 = D.q3;
  const combined = q1.headline.find((r) => r.market === "Combined");
  const top = q2.slice(0, 3);
  const bottom = q2.slice(-3).reverse();
  const volatile = q2.slice().sort((a, b) => b.volatility_pct - a.volatility_pct);
  const tied = (list) => list.filter((r) => Math.abs(r.level_pct - list[0].level_pct) < 0.05).map((r) => regionName(r.adm1_pcode)).join(" and ");
  const named = (list, key) => list.map((r) => `${regionName(r.adm1_pcode)} (${signed(r[key])})`).join(", ");

  /* ---------- overview ---------- */
  /* The map printed twice, slightly off register, like a two-ink risograph. Decoration only. */
  function heroArt() {
    const root = svg("svg", { viewBox: `-40 -10 ${D.map.width + 80} ${D.map.height + 30}`, focusable: "false" });
    root.append(svg("circle", { cx: D.map.width * 0.18, cy: D.map.height * 0.3, r: 105, fill: PINK, opacity: 0.18 }),
      svg("circle", { cx: D.map.width * 0.82, cy: D.map.height * 0.66, r: 135, fill: "#2c40a7", opacity: 0.1 }));
    [[PINK, "translate(11 9)"], ["#2c40a7", "translate(0 0)"]].forEach(([fill, transform]) => {
      const layer = svg("g", { fill, transform, opacity: fill === PINK ? 1 : 0.86 });
      layer.append(...D.regions.map((r) => svg("path", { d: r.path })));
      root.append(layer);
    });
    $("hero-art").replaceChildren(root);
  }

  function overview() {
    heroArt();
    $("facts").replaceChildren(...[
      ["Price rows", D.meta.rows.toLocaleString("en")], ["Markets", D.markets.length],
      ["Regions", D.regions.length], ["Foods", new Set(D.foods.map((f) => f.name)).size],
    ].map(([name, value]) => el("div", {}, el("dt", { text: name }), el("dd", { text: String(value) }))));
    const answer = (title, hero, lines, href, action) => el("article", { class: "answer" },
      el("h2", { text: title }), el("div", { class: "hero-number", text: hero }), ...lines.map((t) => el("p", { text: t })),
      el("a", { href, class: "btn solid", text: action }));
    $("answers").replaceChildren(
      answer(`Q1 · Rice in ${q1.markets.length} long-running markets`, signed(combined.change_pct, 0), [
        `${peso(combined.start_price)} → ${peso(combined.end_price)} per kg, Jan–Jun 2000 to Jan–Jun ${LAST_YEAR}.`,
        `Only ${q1.markets.join(", ")}. Not a national figure.`,
      ], "#rice", "See the rice trend"),
      answer("Q2 · Highest staple prices since 2020", signed(top[0].level_pct), [
        `${regionName(top[0].adm1_pcode)} is highest against the national median; ${tied(bottom)} lowest at ${signed(bottom[0].level_pct)}.`,
        `Most volatile month to month: ${regionName(volatile[0].adm1_pcode)} (${volatile[0].volatility_pct.toFixed(1)}%).`,
      ], "#regions", "Explore the regions"),
      answer("Q3 · Biggest rise, 2021 → 2025", signed(q3.foods[0].change_pct, 0), [
        `${q3.foods[0].commodity}, median of ${q3.foods[0].markets} matched markets.`,
        `Top category: ${q3.categories[0].category} (${signed(q3.categories[0].change_pct)}).`,
      ], "#inflation", "See what rose"));
    plot("coverage-overview", [{ type: "bar", x: D.quality.coverage.map((r) => r.year), y: D.quality.coverage.map((r) => r.markets), marker: { color: SERIES[0] }, hovertemplate: "%{x}: %{y} markets<extra></extra>" }],
      { xaxis: axis({ dtick: 2 }), yaxis: axis({ title: { text: "markets" } }) });
  }

  /* ---------- compare ---------- */
  let picks = [{ region: regionIndex("PH13"), slot: 0 }, { region: regionIndex("PH11"), slot: 1 }];
  const picked = () => picks.map((p) => p.region);

  /* the requested selection; compare() moves it to the nearest valid one if needed */
  const wanted = { food: D.foods.findIndex((f) => f.name === "Rice (regular, milled)"), a: "2021,year", b: "2025,year" };
  const availabilities = new Map();
  const availabilityOf = (i) => {
    if (!availabilities.has(i)) availabilities.set(i, C.availability(D.foods[i]));
    return availabilities.get(i);
  };
  const partsOf = (key) => key.split(",");
  const periodOf = (key) => C.period(Number(partsOf(key)[0]), partsOf(key)[1]);
  const keyName = (key) => periodName(...partsOf(key));
  const partLabel = (part) => (part === "year" ? "Full year" : part === "h1" ? "Jan–Jun" : MONTHS[part - 1]);

  function fillSelect(select, options, value) {
    select.replaceChildren(...options.map(([v, text]) => el("option", { value: v, text })));
    select.value = value;
  }

  function fillPeriod(side, keys, current) {
    const [year, part] = partsOf(current);
    const years = [...new Set(keys.map((k) => partsOf(k)[0]))];
    fillSelect($(side + "-year"), years.map((y) => [y, y]), year);
    fillSelect($(side + "-part"), keys.map(partsOf).filter(([y]) => y === year).map(([, p]) => [p, partLabel(p)]), part);
  }

  /* make food, A and B valid, refresh every control, and return a note for each thing that had to move */
  function reconcile(matched) {
    const notes = [];
    const valid = D.foods.map((_, i) => i).filter((i) => C.selectable(availabilityOf(i), matched).length);
    if (!valid.includes(wanted.food)) {
      const category = D.foods[wanted.food].category;
      const rank = (i) => (D.foods[i].category === category ? 0 : D.foods.length) + Math.abs(i - wanted.food);
      const old = wanted.food;
      wanted.food = valid.reduce((best, i) => (rank(i) < rank(best) ? i : best));
      notes.push(`${foodLabel(D.foods[old])} has no valid comparison here, so the food is now ${foodLabel(D.foods[wanted.food])}.`);
    }
    const groups = {};
    valid.forEach((i) => {
      const f = D.foods[i];
      groups[f.category] = groups[f.category] || el("optgroup", { label: f.category });
      groups[f.category].append(el("option", { value: i, text: foodLabel(f) }));
    });
    $("food").replaceChildren(...Object.values(groups));
    $("food").value = wanted.food;

    const av = availabilityOf(wanted.food);
    const move = (side, label, keys) => {
      if (!keys.includes(wanted[side])) {
        const next = C.nearest(keys, wanted[side]);
        notes.push(`Period ${label}: ${keyName(wanted[side])} is not available, so it is now ${keyName(next)}.`);
        wanted[side] = next;
      }
      fillPeriod(side, keys, wanted[side]);
    };
    move("a", "A", C.selectable(av, matched));
    move("b", "B", C.partners(av, wanted.a, matched));

    document.querySelectorAll("[data-preset]").forEach((button) => {
      const [ay, ap, by, bp] = button.dataset.preset.split(",");
      const a = `${ay},${ap}`, b = `${by},${bp}`;
      button.disabled = !C.partners(av, a, matched).includes(b);
      button.setAttribute("aria-pressed", String(a === wanted.a && b === wanted.b));
    });
    return notes;
  }

  /* the user picked a year: keep their part of the year if it is valid there, else the nearest one */
  function pickYear(side) {
    const av = availabilityOf(wanted.food), matched = $("matched").checked;
    const keys = side === "a" ? C.selectable(av, matched) : C.partners(av, wanted.a, matched);
    const year = $(side + "-year").value;
    const want = `${year},${partsOf(wanted[side])[1]}`;
    const next = C.nearest(keys.filter((k) => partsOf(k)[0] === year), want);
    wanted[side] = next;
    compare(next === want ? [] : [`${keyName(want)} is not available, so period ${side.toUpperCase()} is now ${keyName(next)}.`]);
  }

  function togglePick(region) {
    if (picked().includes(region)) picks = picks.filter((p) => p.region !== region);
    else if (picks.length < SERIES.length) {
      /* a region keeps its colour while it stays selected */
      const slot = SERIES.findIndex((_, s) => !picks.some((p) => p.slot === s));
      picks.push({ region, slot });
    } else {
      showTip("Four regions at most. Remove one first.", window.innerWidth / 2 - 120, 90);
      setTimeout(hideTip, 2200);
      return;
    }
    compare();
  }

  function fillControls() {
    $("food").addEventListener("change", () => { wanted.food = Number($("food").value); compare(); });
    ["a", "b"].forEach((side) => {
      $(side + "-year").addEventListener("change", () => pickYear(side));
      $(side + "-part").addEventListener("change", () => { wanted[side] = `${$(side + "-year").value},${$(side + "-part").value}`; compare(); });
    });
    ["matched", "map-mode", "step"].forEach((id) => $(id).addEventListener("change", () => compare()));
    $("controls").addEventListener("submit", (e) => e.preventDefault());
    $("add-region").addEventListener("change", (e) => {
      const i = e.target.value;
      e.target.value = "";
      if (i !== "" && !picked().includes(Number(i))) togglePick(Number(i));
    });
    document.querySelectorAll("[data-preset]").forEach((button) => button.addEventListener("click", () => {
      const [ay, ap, by, bp] = button.dataset.preset.split(",");
      wanted.a = `${ay},${ap}`; wanted.b = `${by},${bp}`;
      compare();
    }));
  }

  function periodName(year, part) {
    if (part === "h1") return `Jan–Jun ${year}`;
    if (part !== "year") return `${MONTHS[part - 1]} ${year}`;
    return Number(year) === LAST_YEAR && LAST_MONTH < 12 ? `${year} (Jan–${MONTHS[LAST_MONTH - 1]})` : String(year);
  }

  function compare(extraNotes = []) {
    hideTip();
    const matched = $("matched").checked;
    const notes = [...extraNotes, ...reconcile(matched)];
    const food = D.foods[wanted.food];
    const result = C.compare(food, D.markets, N, periodOf(wanted.a), periodOf(wanted.b), matched);
    const nameA = keyName(wanted.a), nameB = keyName(wanted.b);
    /* only regions with a value in both periods are offered or coloured */
    const both = result.regions.map((r) => !missing(r.a) && !missing(r.b));
    const dropped = picks.filter((p) => !both[p.region]).map((p) => D.regions[p.region].name);
    picks = picks.filter((p) => both[p.region]);
    if (dropped.length) notes.push(`Removed from the chart, no data in both periods: ${dropped.join(", ")}.`);
    $("adjusted").textContent = notes.join(" ");
    $("adjusted").hidden = !notes.length;
    fillSelect($("add-region"), [["", "Choose…"], ...D.regions.map((r, i) => [i, r.name]).filter(([i]) => both[i])], "");
    const nat = result.national;
    const used = matched ? nat.n : Math.min(nat.na, nat.nb);

    /* a handful of markets must never be presented as "the nation" */
    const whole = used < 10 ? "All-region median" : "National median";
    const who = nat.used.length && nat.used.length <= 7
      ? `Only ${nat.used.map((m) => D.markets[m].name).join(", ")}. This is not a national figure.` : "";
    $("compare-warning").textContent = who;
    $("compare-warning").hidden = !who;
    $("summary").replaceChildren(
      stat(`${whole}, ${nameA}`, peso(nat.a), `${nat.na} markets`),
      stat(`${whole}, ${nameB}`, peso(nat.b), `${nat.nb} markets`),
      stat("Change", signed(nat.change), matched ? "median market's own change" : "includes changes in which markets report"),
      stat(matched ? "Markets in both periods" : "Smaller market count", String(used),
        used === 0 ? "Nothing to compare. Try another period or food." : used < 10 ? "Thin evidence: read with caution" : "enough for a regional view"));

    const mode = $("map-mode").value;
    const relative = (v, base) => (missing(v) || missing(base) ? null : 100 * (v / base - 1));
    const side = (key) => result.regions.map((r, i) => (!both[i] ? null : mode === "price" ? r[key] : relative(r[key], nat[key])));
    const mapA = side("a"), mapB = side("b");
    const shared = scaleFor([...mapA, ...mapB], mode === "price" ? "magnitude" : "diverging", mode === "price" ? peso : signed);
    const describe = (period, key, countKey) => (i) => {
      const r = result.regions[i];
      if (!both[i]) return `${D.regions[i].name}\nNo comparison: needs data in both periods`;
      return `${D.regions[i].name}\n${period}: ${peso(r[key])}\n${signed(relative(r[key], nat[key]))} from all-region median\n${r[countKey]} market(s)`;
    };
    $("map-a-title").textContent = `A · ${nameA}`;
    $("map-b-title").textContent = `B · ${nameB}`;
    drawMap($("map-a"), mapA, shared, describe(nameA, "a", "na"), togglePick, picked());
    drawMap($("map-b"), mapB, shared, describe(nameB, "b", "nb"), togglePick, picked());
    const changes = result.regions.map((r) => r.change);
    drawMap($("map-c"), changes, scaleFor(changes, "change", signed),
      (i) => `${D.regions[i].name}\n${nameA} → ${nameB}: ${signed(changes[i])}`, togglePick, picked());

    $("chips").replaceChildren(...picks.map((p) => {
      const swatch = el("span", { class: "swatch" });
      swatch.style.background = SERIES[p.slot];
      return el("button", { type: "button", class: "chip", "aria-label": `Remove ${D.regions[p.region].name}`, onclick: () => togglePick(p.region) },
        swatch, el("span", { text: `${D.regions[p.region].name} ✕` }));
    }));

    const step = $("step").value;
    const years = [D.meta.base_year, LAST_YEAR];
    const national = C.series(food, D.markets, N, null, step, ...years);
    const traces = [line("Median of reporting regions", national.x, national.y, INK, { line: { color: INK, width: 2, dash: "dot" }, customdata: national.n })];
    picks.forEach((p) => {
      const s = C.series(food, D.markets, N, p.region, step, ...years);
      traces.push(line(D.regions[p.region].name, s.x, s.y, SERIES[p.slot], { customdata: s.n }));
    });
    /* show only the span that has data; markers keep a lone period between two gaps visible */
    const have = national.y.map((v, i) => (missing(v) ? -1 : i)).filter((i) => i >= 0);
    const span = have.length ? [have[0], have[have.length - 1] + 1] : [0, 0];
    traces.forEach((t, i) => {
      ["x", "y", "customdata"].forEach((k) => { t[k] = t[k].slice(...span); });
      if (step === "month") t.marker = { color: t.line.color, size: 4 };
      t.hovertemplate = i === 0 ? "₱%{y:.2f}" : "₱%{y:.2f} · %{customdata} market(s)";
    });
    $("series-title").textContent = `${foodLabel(food)}, PHP, ${step === "year" ? "annual" : "monthly"} regional median` +
      (have.length ? "" : " · no full year has enough months; choose Monthly");
    plot("series", traces, {
      hovermode: "x unified",
      xaxis: axis(step === "year" ? { type: "category", categoryorder: "array", categoryarray: traces[0].x } : { type: "date" }),
      yaxis: axis({ title: { text: "PHP (nominal)" } }),
    });

    const rows = result.regions.map((r, i) => Object.assign({ i, name: D.regions[i].name }, r)).filter((r) => both[r.i]);
    table("region-table", [
      ["Region", (r) => r.name],
      [`A: ${nameA}`, (r) => r.a, peso],
      ["A markets", (r) => r.na],
      [`B: ${nameB}`, (r) => r.b, peso],
      ["B markets", (r) => r.nb],
      ["Change", (r) => r.change, (v) => signed(v)],
      ["A vs all-region median", (r) => relative(r.a, nat.a), (v) => signed(v)],
      ["B vs all-region median", (r) => relative(r.b, nat.b), (v) => signed(v)],
    ], rows, { sort: { col: 5, dir: -1 }, onRow: (r) => togglePick(r.i) });
    if (!rows.length) $("region-table").replaceChildren(el("caption", { text: "No region has data in both periods." }));
  }

  /* ---------- Q1 ---------- */
  function rice() {
    const full = q1.markets.filter((m) => q1.annual[m].every((v) => !missing(v)));
    $("q1-title").textContent = `Rice price trend in ${q1.markets.length} markets that kept reporting`;
    $("q1-warning").textContent =
      `This is not a Philippine rice price trend. It follows only ${q1.markets.join(", ")}: the ${q1.markets.length} of ${q1.original_markets} ` +
      `markets present in 2000–2007 that still report regular milled rice after 2022. ` +
      (full.length ? `Only ${full.join(" and ")} qualifies in every year; gaps below are real gaps.` : "None of them qualifies in every year.");
    $("q1-stats").replaceChildren(...q1.headline.map((r) => stat(
      r.market === "Combined" ? `Average of the ${q1.markets.length}` : r.market, signed(r.change_pct, 0),
      `${peso(r.start_price)} → ${peso(r.end_price)} · ${signed(r.per_year_pct)} a year · Jan–Jun 2000 vs ${LAST_YEAR}`)));

    const monthly = $("q1-step").value === "month";
    const traces = q1.markets.map((m, i) => {
      if (!monthly) return line(m, q1.years, q1.annual[m], SERIES[i], { marker: { symbol: ["circle", "square", "triangle-up"][i % 3], size: 7, color: SERIES[i] } });
      const x = [], y = [];
      q1.monthly[m].x.forEach((date, k) => {
        if (k && new Date(date) - new Date(q1.monthly[m].x[k - 1]) > 45 * 864e5) { x.push(date); y.push(null); }
        x.push(date); y.push(q1.monthly[m].y[k]);
      });
      return line(m, x, y, SERIES[i], { mode: "lines" });
    });
    if (!monthly) traces.push({ type: "scatter", mode: "markers", name: `Average of all ${q1.markets.length}`, x: q1.years, y: q1.combined, marker: { symbol: "diamond", size: 11, color: INK } });
    traces.forEach((t) => { t.hovertemplate = "₱%{y:.2f}"; });
    plot("q1-chart", traces, { hovermode: "x unified", xaxis: axis(monthly ? { type: "date" } : { dtick: 2 }), yaxis: axis({ title: { text: "PHP per kg" } }) });

    table("q1-months", [["Year", (r) => r.year], ...q1.markets.map((m) => [m, (r) => r[m]])],
      q1.years.map((year, i) => Object.assign({ year }, Object.fromEntries(q1.markets.map((m) => [m, q1.months[m][i]])))),
      { paint: (td, v, row) => { if (v !== row.year && v < 6) { td.style.background = "#fbd5e9"; td.textContent = `${v} · too few`; } } });

    const both = q1.side.filter((r) => !missing(r.small_panel) && !missing(r.wider_panel));
    const gap = Math.max(...both.map((r) => Math.abs(100 * (r.small_panel / r.wider_panel - 1))));
    $("q1-side-text").textContent = `Since 2021 we can compare with ${q1.side_markets} markets that report every year. ` +
      `In ${both.map((r) => r.year).join(", ")} the ${q1.markets.length}-market average stays within ${gap.toFixed(1)}% of their median. ` +
      "That supports the recent level only; it says nothing about how typical the three were before 2021.";
    plot("q1-side", [
      line(`${q1.side_markets}-market median`, q1.side.map((r) => r.year), q1.side.map((r) => r.wider_panel), INK),
      line(`${q1.markets.length}-market average`, q1.side.map((r) => r.year), q1.side.map((r) => r.small_panel), SERIES[0]),
    ].map((t) => Object.assign(t, { hovertemplate: "₱%{y:.2f}" })), { hovermode: "x unified", xaxis: axis({ dtick: 1 }), yaxis: axis({ title: { text: "PHP per kg" }, rangemode: "tozero" }) });
  }

  /* ---------- Q2 ---------- */
  function regions() {
    $("q2-answer").textContent = `Highest: ${named(top, "level_pct")}. Lowest: ${named(bottom, "level_pct")}. ` +
      `Most volatile: ${volatile.slice(0, 3).map((r) => `${regionName(r.adm1_pcode)} (${r.volatility_pct.toFixed(1)}%)`).join(", ")}.`;
    const asc = q2.slice().reverse();
    plot("q2-level", [hbar(asc.map((r) => regionName(r.adm1_pcode)), asc.map((r) => r.level_pct), asc.map((r) => (r.level_pct >= 0 ? PINK : SERIES[0])),
      { text: asc.map((r) => signed(r.level_pct)), textposition: "outside", cliponaxis: false, hovertemplate: "%{y}: %{x:.1f}%<extra></extra>" })],
      /* padded range keeps the value labels of negative bars clear of the region names */
      { margin: { l: 150, r: 16, t: 8, b: 40 }, xaxis: axis({ title: { text: "% above or below" }, range: [Math.min(...asc.map((r) => r.level_pct)) - 3, Math.max(...asc.map((r) => r.level_pct)) + 3] }), yaxis: axis({}) });
    const swing = volatile.slice().reverse();
    plot("q2-vol", [hbar(swing.map((r) => regionName(r.adm1_pcode)), swing.map((r) => r.volatility_pct), SERIES[0],
      { text: swing.map((r) => r.volatility_pct.toFixed(1) + "%"), textposition: "outside", cliponaxis: false, hovertemplate: "%{y}: %{x:.2f}%<extra></extra>" })],
      { margin: { l: 150, r: 48, t: 8, b: 40 }, xaxis: axis({ title: { text: "standard deviation of monthly change" } }), yaxis: axis({}) });

    const levels = D.regions.map((r) => q2.find((s) => s.adm1_pcode === r.pcode).level_pct);
    drawMap($("q2-map"), levels, scaleFor(levels, "diverging", signed), (i) => `${D.regions[i].name}\n${signed(levels[i])} from national median`);

    const byMedian = q2.slice().sort((a, b) => b.level_median_pct - a.level_median_pct);
    const carried = q2.slice().sort((a, b) => b.unchanged_pct - a.unchanged_pct)[0];
    const single = q2.filter((r) => r.markets === 1).map((r) => regionName(r.adm1_pcode));
    const spread = q2[0].level_pct - q2[q2.length - 1].level_pct;
    $("q2-caveats").replaceChildren(...[
      `The whole spread between highest and lowest region is ${spread.toFixed(1)} percentage points. Single foods differ far more (see the grid below).`,
      `Averaging the eight foods by median instead of mean: highest is ${regionName(byMedian[0].adm1_pcode)}, lowest is ${regionName(byMedian[byMedian.length - 1].adm1_pcode)}. Middle ranks move, so do not over-read them.`,
      `${single.join(", ") || "No region"} has only one market.`,
      `${regionName(carried.adm1_pcode)} repeats last month's price ${carried.unchanged_pct.toFixed(0)}% of the time. Repeated prices can make a region look calmer than it is.`,
      "Staples: regular milled rice, pork, whole chicken, eggs, tomatoes, red onions, roundscad, milkfish.",
    ].map((t) => el("li", { text: t })));
    grid();
    table("q2-table", [
      ["Region", (r) => regionName(r.adm1_pcode)],
      ["Level vs national", (r) => r.level_pct, (v) => signed(v)],
      ["Level (median of foods)", (r) => r.level_median_pct, (v) => signed(v)],
      ["Volatility", (r) => r.volatility_pct, (v) => v.toFixed(2) + "%"],
      ["Unchanged months", (r) => r.unchanged_pct, (v) => v.toFixed(0) + "%"],
      ["Markets", (r) => r.markets],
    ], q2, { sort: { col: 1, dir: -1 } });
  }

  function grid() {
    const measure = $("q2-measure").value;
    const staples = D.foods.filter((f) => f.staple);
    const lookup = new Map(D.q2.by_food.map((r) => [`${r.adm1_pcode}|${r.commodity}`, r[measure]]));
    const level = measure === "level_pct";
    const scale = scaleFor([...lookup.values()], level ? "diverging" : "magnitude", signed);
    table("q2-grid", [["Region", (r) => regionName(r.adm1_pcode)], ...staples.map((f) => [f.name, (r) => lookup.get(`${r.adm1_pcode}|${f.name}`),
      (v) => (missing(v) ? "no data" : level ? signed(v, 0) : v.toFixed(1) + "%")])], q2, {
      paint: (td, v) => {
        if (typeof v !== "number") return;
        td.style.background = scale.of(v);
        td.style.color = readableOn(scale.of(v));
      },
    });
  }

  /* ---------- Q3 ---------- */
  function inflation() {
    const first = q3.foods.slice(0, 3).map((f) => `${f.commodity} (${signed(f.change_pct)})`).join(", ");
    const riceRow = q3.foods.find((f) => f.commodity === "Rice (regular, milled)");
    $("q3-answer").textContent = `Sharpest rises: ${first}. By category, ${q3.categories[0].category} led at ${signed(q3.categories[0].change_pct)}` +
      (riceRow ? `; regular milled rice rose ${signed(riceRow.change_pct)}.` : ".");
    const cats = q3.categories.slice().reverse();
    plot("q3-cats", [hbar(cats.map((c) => `${c.category} (${c.foods} foods)`), cats.map((c) => c.change_pct), SERIES[0],
      { text: cats.map((c) => signed(c.change_pct)), textposition: "outside", cliponaxis: false, hovertemplate: "%{y}: %{x:.1f}%<extra></extra>" })],
      { margin: { l: 220, r: 56, t: 8, b: 32 }, xaxis: axis({}), yaxis: axis({}) });
    const chosen = $("q3-filter").value;
    const rows = q3.foods.filter((f) => !chosen || f.category === chosen);
    const bars = rows.slice().reverse();
    $("q3-foods").style.height = Math.max(160, bars.length * 24 + 60) + "px";
    plot("q3-foods", [hbar(bars.map((f) => `${f.commodity}${f.unit === "KG" ? "" : ` (${f.unit})`}`), bars.map((f) => f.change_pct), SERIES[0],
      { text: bars.map((f) => signed(f.change_pct)), textposition: "outside", cliponaxis: false, customdata: bars.map((f) => f.markets), hovertemplate: "%{y}: %{x:.1f}% · %{customdata} markets<extra></extra>" })],
      { margin: { l: 220, r: 56, t: 8, b: 32 }, xaxis: axis({}), yaxis: axis({}) });
    table("q3-table", [
      ["Food", (f) => f.commodity], ["Unit", (f) => f.unit], ["Category", (f) => f.category],
      ["Matched change", (f) => f.change_pct, (v) => signed(v)], ["Markets", (f) => f.markets],
      ["Plain average", (f) => f.naive_change_pct, (v) => signed(v)],
      ["Without aggregate rows", (f) => f.change_without_aggregates_pct, (v) => signed(v)],
    ], rows, { sort: { col: 3, dir: -1 } });
    table("q3-excluded", [["Food", (f) => f.commodity], ["Unit", (f) => f.unit], ["Category", (f) => f.category], ["Matched markets", (f) => f.markets]], q3.excluded);
  }

  /* ---------- data and method ---------- */
  function method() {
    const Q = D.quality, I = Q.integration;
    const count = (o) => Object.entries(o).map(([k, v]) => `${k}: ${v.toLocaleString("en")}`).join(" · ");
    plot("coverage-rows", [{ type: "bar", x: Q.coverage.map((r) => r.year), y: Q.coverage.map((r) => r.rows), marker: { color: SERIES[0] }, hovertemplate: "%{x}: %{y:,} rows<extra></extra>" }],
      { xaxis: axis({ dtick: 2 }), yaxis: axis({ title: { text: "rows" } }) });
    $("quality").replaceChildren(
      stat("Price rows", D.meta.rows.toLocaleString("en"), `${monthName(D.meta.first)} to ${monthName(D.meta.last)}`),
      stat("Flagged spikes", Q.spike_rows.toLocaleString("en"), "kept, shown below"),
      stat("Price types", Object.keys(Q.pricetypes).length.toString(), count(Q.pricetypes)),
      stat("Units", Object.keys(Q.units).length.toString(), count(Q.units)),
      stat("WFP price flags", Object.keys(Q.flags).length.toString(), count(Q.flags)));
    table("spikes", [["Month", (s) => s.month], ["Market", (s) => s.market], ["Food", (s) => s.commodity], ["Unit", (s) => s.unit],
      ["Price", (s) => s.price, peso], ["× that month's median", (s) => s.times_median, (v) => v.toFixed(1)]], Q.spikes);
    $("integration").textContent = `All ${I.rows_after_join.toLocaleString("en")} price rows joined to a market (${I.markets_with_prices} of ${I.markets_listed} listed markets have prices). ` +
      `Region codes matched ${I.region_match_pct}%, province codes ${I.province_match_pct}%. Not matched at province level, so used at region level: ${I.unmatched_provinces.join(", ")}.`;
    table("sources", [["File", (s) => s.file], ["Retrieved", (s) => s.retrieved], ["SHA-256 (start)", (s) => s.sha256.slice(0, 16)]], D.quality.sources);
  }

  /* ---------- tabs ---------- */
  const tabs = { overview, compare, rice, regions, inflation, method };
  function route() {
    const name = tabs[location.hash.slice(1)] ? location.hash.slice(1) : "overview";
    if (location.hash === "#main") return;
    hideTip();
    document.querySelectorAll(".tab").forEach((s) => s.classList.toggle("active", s.id === name));
    document.querySelectorAll("nav a").forEach((a) => {
      if (a.hash === "#" + name) a.setAttribute("aria-current", "page");
      else a.removeAttribute("aria-current");
    });
    tabs[name]();
    window.scrollTo(0, 0);
  }

  $("range").textContent = `${monthName(D.meta.first)} – ${monthName(D.meta.last)}`;
  fillControls();
  $("q3-filter").append(el("option", { value: "", text: "All categories" }), ...q3.categories.map((c) => el("option", { value: c.category, text: c.category })));
  $("q3-filter").addEventListener("change", inflation);
  $("q1-step").addEventListener("change", rice);
  $("q2-measure").addEventListener("change", grid);
  window.addEventListener("hashchange", route);
  route();
  /* charts measure their labels, so draw them again once the bundled font has arrived */
  document.fonts.load('16px "Space Grotesk"').then(route);
})();
