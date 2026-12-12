// The same calculation as site/backend/engine.py, run in the browser on parameters exported from the model.
let D = null;
export async function load(onProgress) {
  if (D) return D;
  const res = await fetch("data.json");
  const reader = res.body.getReader();
  const chunks = []; let got = 0;
  for (;;) {
    const { done, value } = await reader.read();
    if (done) break;
    chunks.push(value); got += value.length; onProgress?.(got);
  }
  const buf = new Uint8Array(got); let o = 0;
  for (const c of chunks) { buf.set(c, o); o += c.length; }
  D = JSON.parse(new TextDecoder().decode(buf));
  D.skuIndex = Object.fromEntries(D.meta.skus.map((s, i) => [s.id, i]));
  D.outIndex = Object.fromEntries(D.outlets.id.map((id, i) => [id, i]));
  D.typical = D.meta.skus.map((_, c) => {
    const v = D.mean.map((r) => r[c]).sort((a, b) => a - b);
    return Math.max(1, Math.round(expm1(v[Math.floor(v.length / 2)])));
  });
  return D;
}

const num = (x) => Math.round(x).toLocaleString("ru-RU").replace(/[\s,]/g, " ");
const expm1 = (x) => Math.exp(x) - 1;

function invert(a) {
  const n = a.length, m = a.map((r, i) => [...r, ...Array.from({ length: n }, (_, j) => (i === j ? 1 : 0))]);
  for (let c = 0; c < n; c++) {
    let p = c; for (let r = c + 1; r < n; r++) if (Math.abs(m[r][c]) > Math.abs(m[p][c])) p = r;
    [m[c], m[p]] = [m[p], m[c]];
    const v = m[c][c]; for (let j = 0; j < 2 * n; j++) m[c][j] /= v;
    for (let r = 0; r < n; r++) if (r !== c) { const f = m[r][c]; if (f) for (let j = 0; j < 2 * n; j++) m[r][j] -= f * m[c][j]; }
  }
  return m.map((r) => r.slice(n));
}

function passport(p) {
  const type = p.is_key_account ? "сеть" : p.type;
  const area = p.area_m2 ?? D.area_median_by_type[type] ?? D.area_median_all;
  const ra = Math.log(area) - (D.logmean_by_type[type] ?? 0);
  const on = new Set([`type_${type}`, `locality_${p.locality}`, `district_${p.district}`]);
  // district "*" is a shop whose case district is unknown (a real shop on the map): the average of all districts
  const share = 1 / D.meta.districts.length;
  return [1, ra, ...D.dummies.map((d) => (on.has(d) ? 1 : p.district === "*" && d.startsWith("district_") ? share : 0))];
}

function money(units, spread, price, pack) {
  let total = 0, sold = 0;
  for (const step of D.scenarios) {
    const u = Math.max(expm1(Math.max(Math.log1p(units) + step * spread, 0)), 0);
    const sells = (2 * u) / pack >= 1;
    // one month of sales, or minus the pack when it does not sell in two months (metrix/money.py)
    total += sells ? u * price : -pack * price; sold += sells ? 1 : 0;
  }
  return [total / D.scenarios.length, sold / D.scenarios.length];
}

export function recommend(p) {
  const skus = D.meta.skus, n = skus.length, cov = D.cov, isKa = !!p.is_key_account;
  const f = passport(p);
  const expected = Array.from({ length: n }, (_, c) => f.reduce((a, x, i) => a + x * D.weights[i][c], 0));
  const products = Object.fromEntries(Object.entries(p.products || {}).filter(([k]) => k in D.skuIndex).map(([k, v]) => [k, Number(v)]));
  const known = Object.keys(products).map((k) => D.skuIndex[k]).sort((a, b) => a - b);
  const signal = Array(n).fill(NaN);
  for (const [k, v] of Object.entries(products)) signal[D.skuIndex[k]] = Math.log1p(Math.max(v, 0));
  let gain = null, mean = expected.slice(), vari = cov.map((r, i) => r[i]);
  if (known.length) {
    const inv = invert(known.map((i) => known.map((j) => cov[i][j] + (i === j ? D.noise : 0))));
    gain = cov.map((row) => known.map((_, b) => known.reduce((a, k, x) => a + row[k] * inv[x][b], 0)));
    const resid = known.map((k) => signal[k] - expected[k]);
    mean = expected.map((e, c) => e + gain[c].reduce((a, g, x) => a + g * resid[x], 0));
    vari = cov.map((row, c) => row[c] - gain[c].reduce((a, g, x) => a + g * cov[c][known[x]], 0));
  }
  let spread = vari.map((v) => Math.sqrt(Math.max(v, 1e-6)));
  let units = skus.map((s, c) => {
    const lg = Math.max(mean[c], 0);
    const x = [lg, lg * lg, spread[c], Math.log1p(known.length), 0, D.fail_by_product[c], p.is_new ? 1 : 0,
      Math.log(s.pack), Math.log(s.price), ...D.groups[c]];
    const y = x.reduce((a, v, i) => a + ((v - D.scaler_mean[i]) / D.scaler_scale[i]) * D.coef[i], D.intercept);
    return expm1(Math.max(y, 0));
  });
  spread = spread.map((s) => s * D.spread_scale);
  if (p.outlet_id && p.outlet_id in D.outIndex && !p.edited) {
    const r = D.outIndex[p.outlet_id];
    units = D.fc_units[r].slice(); spread = D.fc_spread[r].slice();
  }
  const generic = (c) => `Точки такого типа и района обычно берут этот товар, ждём ${num(units[c])} шт. в месяц.`;
  const why = (c) => {
    if (!gain) return generic(c);
    const votes = known.map((k, x) => gain[c][x] * (signal[k] - expected[k]));
    const order = votes.map((v, x) => [v, x]).sort((a, b) => b[0] - a[0]).slice(0, 2)
      .filter(([v, x]) => v > D.noticeable && signal[known[x]] > expected[known[x]]).map(([, x]) => x);
    if (!order.length) return generic(c);
    const proof = order.map((x) => `${skus[known[x]].name} (${num(products[skus[known[x]].id])} шт.)`).join(" и ");
    return `Вы хорошо берёте ${proof}. Покупатели те же, ждём ${num(units[c])} шт. в месяц.`;
  };
  const category = (c) => {
    if (isKa) return "сеть";
    const v = Math.log1p(units[c]); let best = 0;
    D.centres[c].forEach((x, t) => { if (Math.abs(v - x) < Math.abs(v - D.centres[c][best])) best = t; });
    return `${D.buyer[c]}: ${D.levels[best]}`;
  };
  const rows = [];
  skus.forEach((s, c) => {
    if (s.id in products) return;
    const [m, chance] = money(units[c], spread[c], s.price, s.pack);
    const hopeless = (2 * units[c]) / s.pack < D.hopeless;
    rows.push({
      sku_id: s.id, name: s.name, group: s.group, buyer: D.buyer[c], units: Math.round(units[c] * 10) / 10,
      kzt_month: Math.round(units[c] * s.price), money: Math.round(m), chance: Math.round(chance * 100) / 100,
      pack: s.pack, pack_kzt: s.pack * s.price, category: category(c), hopeless,
      reason: hopeless ? `Ждём ${units[c].toFixed(1)} шт. в месяц, партия ${s.pack} шт. не разойдётся за 2 месяца. Заморозите ${num(s.pack * s.price)} ₸.` : why(c),
      risky: s.group === "Корма для животных" || isKa || !!p.is_new,
    });
  });
  const recs = rows.filter((r) => !r.hopeless && r.money > 0).sort((a, b) => b.money - a.money).slice(0, 10);
  const avoid = rows.filter((r) => r.hopeless).sort((a, b) => b.pack_kzt - a.pack_kzt).slice(0, 10);
  return { recommend: recs, avoid, bundles: bundles(known), similar: similar(mean, p),
    confidence: isKa || p.is_new || known.length < 3 ? "низкая" : "обычная" };
}

function bundles(known) {
  const skus = D.meta.skus;
  const src = known.length ? known : D.cov.map((r, i) => [r[i], i]).sort((a, b) => b[0] - a[0]).slice(0, 3).map(([, i]) => i);
  const out = src.map((k) => {
    let best = -1, j = -1;
    D.links[k].forEach((v, c) => { if (c !== k && !known.includes(c) && v > best) { best = v; j = c; } });
    return { have: skus[k].name, add: skus[j].name, add_id: skus[j].id, link: Math.round(best * 100) / 100 };
  });
  return out.sort((a, b) => b.link - a.link).slice(0, 6);
}

function similar(mean, p) {
  const O = D.outlets, type = p.is_key_account ? "сеть" : p.type;
  const dist = D.mean.map((row, r) => Math.sqrt(row.reduce((a, v, c) => a + (v - mean[c]) ** 2, 0)) + (O.type[r] === type ? 0 : 1));
  return dist.map((d, r) => [d, r]).sort((a, b) => a[0] - b[0]).slice(0, 6).map(([d, r]) => ({
    outlet_id: O.id[r], type: O.type[r], district: O.district[r], area_m2: O.area[r],
    similarity: Math.round(Math.exp(-d / 4) * 100) / 100, top: O.top[r],
  }));
}

export function shop(id) { const s = D.shops[id]; if (!s) throw new Error(`Нет точки ${id}`); return s; }
export const allShops = () => D.shops;
export const districts = (sku) => D.districts[sku || ""];
export const rep = (id) => D.reps[id];
const totals = () => {
  const r = Object.values(D.reps);
  return { current: r.reduce((a, x) => a + x.current.kzt, 0), fresh: r.reduce((a, x) => a + x.new.reduce((b, y) => b + y.amount_kzt, 0), 0),
    placements: r.reduce((a, x) => a + x.new.length, 0), stops: r.reduce((a, x) => a + x.do_not_sell_total, 0), shops: D.outlets.id.length };
};
export const meta = () => ({ ...D.meta, findings: D.findings, methods: D.methods, totals: totals(), typical: D.typical, repNames: Object.fromEntries(Object.entries(D.reps).map(([k, v]) => [k, v.rep_name])) });
