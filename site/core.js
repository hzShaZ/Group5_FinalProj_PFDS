/* Comparison maths shared by the page and the node test. Same rules as foodprices/analysis.py:
   market first (a market needs enough months), then the median market, then the median region. */
(function (exports) {
  "use strict";
  const BASE = 2000;

  function median(values) {
    if (!values.length) return null;
    const s = values.slice().sort((a, b) => a - b);
    const mid = s.length >> 1;
    return s.length % 2 ? s[mid] : (s[mid - 1] + s[mid]) / 2;
  }

  /* part: "year" (needs 6 months), "h1" = Jan-Jun (needs 4), or a month number 1-12 */
  function period(year, part) {
    const start = (year - BASE) * 12;
    if (part === "year") return { from: start, to: start + 11, min: 6 };
    if (part === "h1") return { from: start, to: start + 5, min: 4 };
    return { from: start + Number(part) - 1, to: start + Number(part) - 1, min: 1 };
  }

  const cache = new WeakMap(); /* food -> period -> market means; callers must not change the map */
  function marketMeans(food, p) {
    if (!cache.has(food)) cache.set(food, new Map());
    const id = `${p.from},${p.to},${p.min}`;
    if (!cache.get(food).has(id)) cache.get(food).set(id, computeMeans(food, p));
    return cache.get(food).get(id);
  }

  function computeMeans(food, p) {
    const sums = new Map();
    for (let i = 0; i < food.t.length; i++) {
      const t = food.t[i];
      if (t < p.from || t > p.to) continue;
      const s = sums.get(food.m[i]) || [0, 0];
      s[0] += food.p[i];
      s[1] += 1;
      sums.set(food.m[i], s);
    }
    const out = new Map();
    sums.forEach(([total, count], market) => {
      if (count >= p.min) out.set(market, total / count);
    });
    return out;
  }

  function byRegion(means, markets, n) {
    const lists = Array.from({ length: n }, () => []);
    means.forEach((value, market) => lists[markets[market].r].push(value));
    return lists;
  }

  const medianOfRegions = (lists) => median(lists.map(median).filter((v) => v !== null));
  const pct = (from, to) => (from === null || to === null ? null : 100 * (to / from - 1));
  const pctOfRatio = (ratios) => (ratios.length ? 100 * (median(ratios) - 1) : null);

  /* matched: use only markets present in both periods, and measure each market against itself. */
  function compare(food, markets, n, periodA, periodB, matched) {
    let a = marketMeans(food, periodA);
    let b = marketMeans(food, periodB);
    const ratios = new Map();
    a.forEach((value, market) => {
      if (b.has(market)) ratios.set(market, b.get(market) / value);
    });
    if (matched) {
      a = new Map([...a].filter(([m]) => ratios.has(m)));
      b = new Map([...b].filter(([m]) => ratios.has(m)));
    }
    const la = byRegion(a, markets, n);
    const lb = byRegion(b, markets, n);
    const lr = byRegion(ratios, markets, n);
    const regions = la.map((list, i) => {
      const va = median(list);
      const vb = median(lb[i]);
      return {
        a: va, na: list.length, b: vb, nb: lb[i].length,
        change: matched ? pctOfRatio(lr[i]) : pct(va, vb),
      };
    });
    const na = medianOfRegions(la);
    const nb = medianOfRegions(lb);
    return {
      regions,
      national: {
        a: na, b: nb,
        change: matched ? pctOfRatio([...ratios.values()]) : pct(na, nb),
        n: matched ? ratios.size : null, na: a.size, nb: b.size,
        used: [...new Set([...a.keys(), ...b.keys()])].sort((x, y) => x - y),
      },
    };
  }

  function rowsBy(food, size) {
    const buckets = new Map();
    for (let i = 0; i < food.t.length; i++) {
      const key = Math.floor(food.t[i] / size);
      if (!buckets.has(key)) buckets.set(key, { m: [], t: [], p: [] });
      const bucket = buckets.get(key);
      bucket.m.push(food.m[i]);
      bucket.t.push(food.t[i]);
      bucket.p.push(food.p[i]);
    }
    return buckets;
  }

  /* ---------- which periods can be compared. A period key is "year,part", e.g. "2021,h1". ---------- */
  const PARTS = ["year", "h1", "1", "2", "3", "4", "5", "6", "7", "8", "9", "10", "11", "12"];

  /* markets: key -> markets with a valid value; byMarket: market -> its valid keys. Only recorded rows count. */
  function availability(food) {
    const markets = new Map();
    const byMarket = new Map();
    [...rowsBy(food, 12)].sort((a, b) => a[0] - b[0]).forEach(([offset, rows]) => PARTS.forEach((part) => {
      const key = `${BASE + offset},${part}`;
      const found = marketMeans(rows, period(BASE + offset, part));
      if (!found.size) return;
      markets.set(key, new Set(found.keys()));
      found.forEach((_, m) => {
        if (!byMarket.has(m)) byMarket.set(m, []);
        byMarket.get(m).push(key);
      });
    }));
    return { markets, byMarket };
  }

  /* Valid choices for period B once A is chosen. matched: B must share a market with A. */
  function partners(av, a, matched) {
    if (!av.markets.has(a)) return [];
    const shared = new Set();
    if (matched) av.markets.get(a).forEach((m) => av.byMarket.get(m).forEach((key) => shared.add(key)));
    return [...av.markets.keys()].filter((key) => key !== a && (!matched || shared.has(key)));
  }

  /* Valid choices for period A: every one has at least one valid B. */
  function selectable(av, matched) {
    const keys = [...av.markets.keys()];
    if (!matched) return keys.length > 1 ? keys : [];
    return keys.filter((key) => [...av.markets.get(key)].some((m) => av.byMarket.get(m).length > 1));
  }

  /* The key closest in time to `want`, keeping the same kind (full year, Jan-Jun, month) when possible. */
  function nearest(keys, want) {
    const info = (key) => {
      const [year, part] = key.split(",");
      const p = period(Number(year), part);
      return { kind: part === "year" || part === "h1" ? part : "month", mid: (p.from + p.to) / 2 };
    };
    const target = info(want);
    const rank = (key) => {
      const i = info(key);
      return (i.kind === target.kind ? 0 : 1e6) + Math.abs(i.mid - target.mid);
    };
    return keys.reduce((best, key) => (best === null || rank(key) < rank(best) ? key : best), null);
  }

  /* region = null gives the national line (median of region medians). */
  function series(food, markets, n, region, step, fromYear, toYear) {
    const x = [];
    const y = [];
    const counts = [];
    const size = step === "year" ? 12 : 1;
    const buckets = rowsBy(food, size);
    const empty = { m: [], t: [], p: [] };
    for (let year = fromYear; year <= toYear; year++) {
      const parts = step === "year" ? ["year"] : [1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12];
      for (const part of parts) {
        const p = period(year, part);
        const lists = byRegion(marketMeans(buckets.get(Math.floor(p.from / size)) || empty, p), markets, n);
        x.push(step === "year" ? String(year) : `${year}-${String(part).padStart(2, "0")}-15`);
        y.push(region === null ? medianOfRegions(lists) : median(lists[region]));
        counts.push(region === null ? lists.reduce((s, l) => s + l.length, 0) : lists[region].length);
      }
    }
    return { x, y, n: counts };
  }

  Object.assign(exports, { median, period, marketMeans, compare, series, availability, partners, selectable, nearest });
})(typeof module === "object" ? module.exports : (window.Core = {}));
