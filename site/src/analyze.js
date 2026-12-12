// Analysis of the user's own CSV files in the browser, with the model trained on the case data.
import { load, recommend } from "./engine.js";

export function parseCsv(text) {
  const lines = text.replace(/^﻿/, "").split(/\r?\n/).filter((l) => l.trim());
  if (!lines.length) return [];
  const sep = lines[0].includes(";") && !lines[0].includes(",") ? ";" : ",";
  const split = (l) => { const out = []; let cur = "", q = false;
    for (const ch of l) { if (ch === '"') q = !q; else if (ch === sep && !q) { out.push(cur); cur = ""; } else cur += ch; }
    out.push(cur); return out.map((x) => x.trim()); };
  const head = split(lines[0]);
  return lines.slice(1).map((l) => Object.fromEntries(split(l).map((v, i) => [head[i], v])));
}

const need = (rows, cols, file) => {
  const miss = cols.filter((c) => !(rows[0] && c in rows[0]));
  if (miss.length) throw new Error(`В файле ${file} нет колонок: ${miss.join(", ")}`);
};
const monthIndex = (m) => { const [y, mo] = m.slice(0, 7).split("-").map(Number); return y * 12 + mo - 1; };

export async function analyze({ outlets, shipments, reps }, onProgress) {
  const D = await load();
  need(outlets, ["outlet_id", "type", "district", "locality"], "outlets.csv");
  const isDaily = shipments[0] && "date" in shipments[0];
  need(shipments, [isDaily ? "date" : "month", "outlet_id", "sku_id", "units"], "shipments");
  const skus = D.meta.skus, price = Object.fromEntries(skus.map((s) => [s.id, s])), names = {};
  (reps || []).forEach((r) => (names[r.rep_id] = r.rep_name));
  const known = new Set(D.meta.types.concat(["сеть"])), districts = new Set(D.meta.districts);
  const warn = new Set();
  // pairs: monthly units
  const pairs = new Map(); let last = -Infinity, unknownSku = 0;
  for (const r of shipments) {
    if (!(r.sku_id in price)) { unknownSku++; continue; }
    const m = monthIndex(isDaily ? r.date : r.month); if (!Number.isFinite(m)) continue;
    const u = Number(r.units) * (r.doc_type === "возврат" && Number(r.units) > 0 ? -1 : 1);
    const k = r.outlet_id + "|" + r.sku_id;
    const p = pairs.get(k) || { months: new Map() }; p.months.set(m, (p.months.get(m) || 0) + u); pairs.set(k, p);
    if (m > last) last = m;
  }
  if (unknownSku) warn.add(`${unknownSku} строк с товарами, которых нет в справочнике кейса, пропущены`);
  const byShop = new Map();
  for (const [k, p] of pairs) {
    const [o, s] = k.split("|"); const ms = [...p.months.keys()].sort((a, b) => a - b);
    const total = [...p.months.values()].reduce((a, b) => a + b, 0);
    const shipped = [...p.months.values()].filter((v) => v > 0).length;
    const perMonth = Math.max(total, 0) / (last - ms[0] + 1);
    const e = byShop.get(o) || { standing: {}, dead: [] };
    if (shipped >= 2) e.standing[s] = perMonth;
    else if (shipped === 1 && last - ms[ms.length - 1] >= 2) e.dead.push({ sku_id: s, silence: last - ms[ms.length - 1] });
    byShop.set(o, e);
  }
  const out = { shops: outlets.length, placements: [], dead: [], currentKzt: 0, warn: [] };
  for (let i = 0; i < outlets.length; i++) {
    const o = outlets[i], e = byShop.get(o.outlet_id) || { standing: {}, dead: [] };
    const isKa = o.is_key_account === "1" || o.is_key_account === "true";
    let type = o.type;
    if (!known.has(type)) { warn.add(`неизвестный тип точки «${type}» заменён на «магазин у дома»`); type = "магазин у дома"; }
    let district = o.district;
    if (!districts.has(district)) { warn.add(`неизвестный район «${district}» заменён на ${D.meta.districts[0]}`); district = D.meta.districts[0]; }
    const area = o.area_m2 === "" || o.area_m2 == null ? null : Number(o.area_m2);
    const res = recommend({ type, district, locality: o.locality || "город", area_m2: Number.isFinite(area) ? area : null,
      is_key_account: isKa, is_new: Object.keys(e.standing).length === 0, products: e.standing });
    out.currentKzt += Object.entries(e.standing).reduce((a, [s, u]) => a + u * price[s].price, 0);
    res.recommend.slice(0, isKa ? 10 : 3).forEach((r) => out.placements.push({ rep_id: o.rep_id || "—", outlet_id: o.outlet_id, sku_id: r.sku_id, name: r.name,
      units: r.units, amount_kzt: Math.round(r.units * price[r.sku_id].price), money: r.money, chance: r.chance, reason: r.reason }));
    e.dead.forEach((d) => out.dead.push({ rep_id: o.rep_id || "—", outlet_id: o.outlet_id, sku_id: d.sku_id, name: price[d.sku_id].name,
      frozen: price[d.sku_id].pack * price[d.sku_id].price, reason: `Завезли один раз, второго заказа нет уже ${d.silence} мес. Лежит партия на ${Math.round(price[d.sku_id].pack * price[d.sku_id].price).toLocaleString("ru-RU")} ₸.` }));
    if (i % 50 === 49) { onProgress?.((i + 1) / outlets.length); await new Promise((r) => setTimeout(r, 0)); }
  }
  // plan: 15 best per rep, at most 3 new products per ordinary shop and no limit for chains, as metrix/plan.py
  const byRep = new Map();
  out.placements.sort((a, b) => b.money - a.money).forEach((p) => { const l = byRep.get(p.rep_id) || []; if (l.length < 15) l.push(p); byRep.set(p.rep_id, l); });
  out.plan = [...byRep.values()].flat();
  out.reps = [...byRep.keys()].sort().map((r) => ({ rep_id: r, rep_name: names[r] || r, kzt: byRep.get(r).reduce((a, p) => a + p.amount_kzt, 0),
    count: byRep.get(r).length, dead: out.dead.filter((d) => d.rep_id === r).length }));
  out.dead.sort((a, b) => b.frozen - a.frozen);
  out.warn = [...warn];
  out.months = Number.isFinite(last) ? `${Math.floor(last / 12)}-${String((last % 12) + 1).padStart(2, "0")}` : "—";
  onProgress?.(1);
  return out;
}
