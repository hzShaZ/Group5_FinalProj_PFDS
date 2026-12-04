// node --test tests/site_core.test.js
const test = require("node:test");
const assert = require("node:assert");
const core = require("../site/core.js");

// two regions; market 0 and 1 in region 0, market 2 in region 1
const markets = [{ r: 0 }, { r: 0 }, { r: 1 }];
function food(rows) {
  return { m: rows.map((r) => r[0]), t: rows.map((r) => r[1]), p: rows.map((r) => r[2]) };
}
const year = (m, y, price, months = 12) =>
  Array.from({ length: months }, (_, i) => [m, (y - 2000) * 12 + i, price]);

const A = core.period(2021, "year");
const B = core.period(2025, "year");

test("a newcomer market does not move the matched change", () => {
  const f = food([...year(0, 2021, 100), ...year(0, 2025, 110), ...year(1, 2025, 500)]);
  const out = core.compare(f, markets, 2, A, B, true);
  assert.strictEqual(out.regions[0].a, 100);
  assert.strictEqual(out.regions[0].b, 110);
  assert.ok(Math.abs(out.regions[0].change - 10) < 1e-9);
  assert.strictEqual(out.regions[0].nb, 1);
});

test("without matching, the newcomer is included", () => {
  const f = food([...year(0, 2021, 100), ...year(0, 2025, 110), ...year(1, 2025, 500)]);
  const out = core.compare(f, markets, 2, A, B, false);
  assert.strictEqual(out.regions[0].b, 305);
  assert.strictEqual(out.regions[0].nb, 2);
});

test("no data is null, never zero", () => {
  const out = core.compare(food(year(0, 2021, 100)), markets, 2, A, B, false);
  assert.strictEqual(out.regions[1].a, null);
  assert.strictEqual(out.regions[0].b, null);
  assert.strictEqual(out.regions[0].change, null);
  assert.strictEqual(out.national.change, null);
});

test("a year with five months does not count", () => {
  const out = core.compare(food(year(0, 2021, 100, 5)), markets, 2, A, B, false);
  assert.strictEqual(out.regions[0].a, null);
});

test("national value is the median of region medians", () => {
  const f = food([...year(0, 2021, 10), ...year(1, 2021, 20), ...year(2, 2021, 100)]);
  const out = core.compare(f, markets, 2, A, A, false);
  assert.strictEqual(out.national.a, 57.5);
});

test("series leaves missing periods as null", () => {
  const f = food([...year(0, 2021, 10), ...year(0, 2023, 30)]);
  const s = core.series(f, markets, 2, 0, "year", 2021, 2023);
  assert.deepStrictEqual(s.x, ["2021", "2022", "2023"]);
  assert.deepStrictEqual(s.y, [10, null, 30]);
});

test("real data: rice 2021 to 2025 matches the Python Q3 figure", () => {
  global.window = {};
  require("../site/data.js");
  const data = global.window.DATA;
  const rice = data.foods.find((f) => f.name === "Rice (regular, milled)");
  const out = core.compare(rice, data.markets, data.regions.length, A, B, true);
  const q3 = data.q3.foods.find((f) => f.commodity === "Rice (regular, milled)");
  assert.ok(Math.abs(out.national.change - q3.change_pct) < 0.01, `${out.national.change} vs ${q3.change_pct}`);
  assert.strictEqual(out.national.n, q3.markets);
});

test("the markets behind a comparison are listed so a tiny panel can be named", () => {
  const f = food([...year(0, 2021, 100), ...year(0, 2025, 110), ...year(2, 2025, 90)]);
  assert.deepStrictEqual(core.compare(f, markets, 2, A, B, true).national.used, [0]);
  assert.deepStrictEqual(core.compare(f, markets, 2, A, B, false).national.used, [0, 2]);
});
