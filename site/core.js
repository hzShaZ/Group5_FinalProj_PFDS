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

  function marketMeans(food, p) {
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

  /* region = null gives the national line (median of region medians). */
  function series(food, markets, n, region, step, fromYear, toYear) {
    const x = [];
    const y = [];
    const counts = [];
    const buckets = new Map();
    const size = step === "year" ? 12 : 1;
    for (let i = 0; i < food.t.length; i++) {
      const key = Math.floor(food.t[i] / size);
      if (!buckets.has(key)) buckets.set(key, { m: [], t: [], p: [] });
      const bucket = buckets.get(key);
      bucket.m.push(food.m[i]);
      bucket.t.push(food.t[i]);
      bucket.p.push(food.p[i]);
    }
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

  Object.assign(exports, { median, period, marketMeans, compare, series });
})(typeof module === "object" ? module.exports : (window.Core = {}));
