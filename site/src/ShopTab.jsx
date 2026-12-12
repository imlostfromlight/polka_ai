import { useEffect, useMemo, useRef, useState } from "react";
import { api, fmt } from "./api.js";

const START = { type: "магазин у дома", area_m2: null, district: "Р01", locality: "город", is_key_account: false, is_new: false, products: {} };
const LEVELS = [["средне", 1], ["много", 2.5], ["мало", 0.4]];

export function Chance({ p, short }) {
  const [cls, text] = p >= 0.8 ? ["good", "почти точно продастся"] : p >= 0.6 ? ["ok", "скорее продастся"] : ["risk", "есть риск"];
  const v = Math.min(99, Math.round(p * 100));
  return <span className={"chance " + cls} title={`Вероятность продажи: ${v}%, ${text}`}><i />{short ? `шанс ${v}%` : `${v}% · ${text}`}</span>;
}

export default function ShopTab({ meta }) {
  const [shop, setShop] = useState(START);
  const [lookup, setLookup] = useState("");
  const [res, setRes] = useState(null);
  const [err, setErr] = useState("");
  const [group, setGroup] = useState(meta.skus[0].group);
  const [extra, setExtra] = useState("avoid");
  const timer = useRef();
  const groups = useMemo(() => [...new Set(meta.skus.map((s) => s.group))], [meta]);
  const typical = Object.fromEntries(meta.skus.map((s, i) => [s.id, meta.typical[i]]));

  useEffect(() => {
    clearTimeout(timer.current);
    timer.current = setTimeout(() => api("/api/recommend", shop).then((r) => { setRes(r.data); setErr(""); }).catch((e) => setErr(e.message)), 100);
  }, [shop]);
  const set = (k, v) => setShop((s) => ({ ...s, [k]: v, edited: true }));
  const level = (id) => { const v = shop.products[id]; if (v == null) return -1; const k = v / typical[id]; return k < 0.7 ? 2 : k < 1.6 ? 0 : 1; };
  const cycle = (id) => setShop((s) => {
    const p = { ...s.products }, l = level(id);
    if (l === 2) delete p[id]; else p[id] = Math.round(typical[id] * LEVELS[l + 1][1] * 10) / 10;
    return { ...s, products: p, edited: true };
  });
  const load = (e) => {
    e.preventDefault();
    const id = lookup.trim().toUpperCase();
    api(`/api/shop/${id}`).then((r) => { setShop({ ...r.data, outlet_id: id, edited: false, is_new: false }); setErr(""); }).catch((x) => setErr(x.message));
  };
  const top = (res?.recommend ?? []).slice(0, 5);
  const gain = top.reduce((a, r) => a + r.kzt_month, 0);
  const inGroup = (g) => meta.skus.filter((s) => s.group === g && s.id in shop.products).length;

  return (
    <div className="screen shop3">
      <section className="col">
        <h2><b className="num">1</b>Магазин</h2>
        <form className="find" onSubmit={load}>
          <input value={lookup} onChange={(e) => setLookup(e.target.value)} placeholder="Из базы: O0002" aria-label="Номер точки" />
          <button>Загрузить</button>
        </form>
        <div className="chips">{[...meta.types, "сеть"].map((t) => {
          const on = t === "сеть" ? shop.is_key_account : !shop.is_key_account && shop.type === t;
          return <button key={t} className={"chip" + (on ? " on" : "")}
            onClick={() => setShop((s) => ({ ...s, edited: true, is_key_account: t === "сеть", type: t === "сеть" ? s.type : t }))}>{t}</button>;
        })}</div>
        <div className="pair">
          <label>Район<select value={shop.district} onChange={(e) => set("district", e.target.value)}>
            {meta.districts.map((d) => <option key={d}>{d}</option>)}</select></label>
          <label>Площадь, м²<input type="number" min="1" placeholder="не знаю" value={shop.area_m2 ?? ""}
            onChange={(e) => set("area_m2", e.target.value === "" ? null : Number(e.target.value))} /></label>
        </div>
        <div className="chips">{meta.localities.map((l) => (
          <button key={l} className={"chip" + (shop.locality === l ? " on" : "")} onClick={() => set("locality", l)}>{l}</button>))}
          <button className={"chip" + (shop.is_new ? " on" : "")} onClick={() => set("is_new", !shop.is_new)}>новый</button>
        </div>
      </section>

      <section className="col">
        <h2><b className="num">2</b>Что уже продаётся</h2>
        <p className="hint">Нажмите один раз: продаётся средне. Ещё раз: много, потом мало, потом убрать.</p>
        <div className="seg tabs">{groups.map((g) => (
          <button key={g} className={g === group ? "on" : ""} onClick={() => setGroup(g)}>{g.split(" ")[0]}{inGroup(g) ? ` ${inGroup(g)}` : ""}</button>))}</div>
        <div className="chips prods">{meta.skus.filter((s) => s.group === group).map((s) => {
          const l = level(s.id);
          return <button key={s.id} className={"chip small" + (l >= 0 ? " on" : "")} onClick={() => cycle(s.id)}>
            {s.name}{l >= 0 && <em>{LEVELS[l][0]}</em>}</button>;
        })}</div>
      </section>

      <section className="col result">
        {err && <p className="error">{err}</p>}
        {res && <>
          <div className="hero">
            <small>5 лучших товаров дадут</small>
            <div className="big">+{fmt(gain)} ₸</div>
            <small>продаж в месяц, январь–февраль 2027{res.confidence === "низкая" ? " · прогноз примерный" : ""}</small>
          </div>
          <div className="rows">{top.map((r, i) => (
            <div key={r.sku_id} className="line" title={r.reason}>
              <b className="n">{i + 1}</b>
              <div><div className="nm">{r.name}</div>
                <div className="mini">{Math.round(r.units)} шт./мес · +{fmt(r.kzt_month)} ₸ · <Chance p={r.chance} short /></div></div>
            </div>))}</div>
          <div className="seg tabs">{[["avoid", "Не ставить"], ["pairs", "Вместе"], ["similar", "Похожие"]].map(([k, l]) => (
            <button key={k} className={extra === k ? "on" : ""} onClick={() => setExtra(k)}>{l}</button>))}</div>
          <div className="extra">
            {extra === "avoid" && (res.avoid.length ? res.avoid.slice(0, 3).map((r) => (
              <div key={r.sku_id} className="mini"><b>{r.name}</b>: партия {r.pack} шт. не разойдётся, заморозит {fmt(r.pack_kzt)} ₸</div>))
              : <div className="mini muted">Всё, что не стоит, хоть немного продастся.</div>)}
            {extra === "pairs" && res.bundles.slice(0, 3).map((b, i) => <div key={i} className="mini">{b.have} <b className="plus">+</b> <b>{b.add}</b></div>)}
            {extra === "similar" && res.similar.slice(0, 3).map((s) => <div key={s.outlet_id} className="mini"><b>{s.outlet_id}</b> ({s.type}, {s.district}): {s.top.slice(0, 2).join(", ")}</div>)}
          </div>
        </>}
      </section>
    </div>
  );
}
