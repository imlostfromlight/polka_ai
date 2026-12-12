import { useEffect, useMemo, useRef, useState } from "react";
import { api, fmt } from "./api.js";
import DistrictGrid from "./DistrictGrid.jsx";

const EMPTY = { type: "магазин у дома", area_m2: 60, checkouts: 1, district: "Р01", locality: "город",
  is_key_account: false, is_new: false, products: {} };

export default function ShopTab({ meta }) {
  const [shop, setShop] = useState(EMPTY);
  const [lookup, setLookup] = useState("O0002");
  const [res, setRes] = useState(null);
  const [ms, setMs] = useState(null);
  const [err, setErr] = useState("");
  const [districts, setDistricts] = useState([]);
  const timer = useRef();
  const groups = useMemo(() => {
    const g = {};
    meta.skus.forEach((s) => (g[s.group] ||= []).push(s));
    return g;
  }, [meta]);
  const skuName = Object.fromEntries(meta.skus.map((s) => [s.id, s.name]));

  // recompute as the form changes: the server answers in milliseconds
  useEffect(() => {
    clearTimeout(timer.current);
    timer.current = setTimeout(() => {
      api("/api/recommend", shop).then((r) => { setRes(r.data); setMs(r); setErr(""); }).catch((e) => setErr(e.message));
    }, 150);
  }, [shop]);
  const top = res?.recommend?.[0]?.sku_id;
  useEffect(() => { if (top) api(`/api/districts?sku_id=${top}`).then((r) => setDistricts(r.data)); }, [top]);

  const set = (k, v) => setShop((s) => ({ ...s, [k]: v, edited: true }));
  const toggle = (id) => setShop((s) => {
    const p = { ...s.products };
    if (id in p) delete p[id]; else p[id] = 10;
    return { ...s, products: p, edited: true };
  });
  const units = (id, v) => setShop((s) => ({ ...s, products: { ...s.products, [id]: Number(v) }, edited: true }));
  const load = () => api(`/api/shop/${lookup.trim()}`)
    .then((r) => setShop({ ...r.data, outlet_id: lookup.trim(), edited: false, is_new: false }))
    .catch((e) => setErr(e.message));

  return (
    <div className="two">
      <section className="card form">
        <h2>Точка</h2>
        <div className="row">
          <input value={lookup} onChange={(e) => setLookup(e.target.value)} placeholder="O0002" />
          <button onClick={load}>Загрузить из базы</button>
          <button className="ghost" onClick={() => setShop(EMPTY)}>Новая</button>
        </div>
        <label>Тип
          <select value={shop.type} onChange={(e) => set("type", e.target.value)} disabled={shop.is_key_account}>
            {meta.types.map((t) => <option key={t}>{t}</option>)}
          </select></label>
        <div className="row">
          <label>Площадь, м²<input type="number" value={shop.area_m2 ?? ""} onChange={(e) => set("area_m2", e.target.value === "" ? null : Number(e.target.value))} /></label>
          <label>Кассы<input type="number" value={shop.checkouts ?? ""} onChange={(e) => set("checkouts", e.target.value === "" ? null : Number(e.target.value))} /></label>
        </div>
        <div className="row">
          <label>Район<select value={shop.district} onChange={(e) => set("district", e.target.value)}>
            {meta.districts.map((d) => <option key={d}>{d}</option>)}</select></label>
          <label>Местность<select value={shop.locality} onChange={(e) => set("locality", e.target.value)}>
            {meta.localities.map((d) => <option key={d}>{d}</option>)}</select></label>
        </div>
        <div className="row checks">
          <label><input type="checkbox" checked={shop.is_key_account} onChange={(e) => set("is_key_account", e.target.checked)} /> сеть</label>
          <label><input type="checkbox" checked={shop.is_new} onChange={(e) => set("is_new", e.target.checked)} /> открылась недавно</label>
        </div>
        <h3>Что уже берёт, шт. в месяц</h3>
        {Object.entries(groups).map(([g, list]) => (
          <details key={g} open={list.some((s) => s.id in shop.products)}>
            <summary>{g} <span className="muted">{list.filter((s) => s.id in shop.products).length}/{list.length}</span></summary>
            {list.map((s) => (
              <div key={s.id} className="prod">
                <label><input type="checkbox" checked={s.id in shop.products} onChange={() => toggle(s.id)} /> {s.name}</label>
                {s.id in shop.products && <input type="number" min="0" value={shop.products[s.id]} onChange={(e) => units(s.id, e.target.value)} />}
              </div>))}
          </details>))}
      </section>

      <section className="results">
        {err && <div className="error">{err}</div>}
        {res && <>
          <div className="status">
            <span>Посчитано за <b>{ms?.ms?.toFixed(0)} мс</b> на сервере</span>
            <span className={"badge " + (res.confidence === "низкая" ? "warn" : "ok")}>Надёжность прогноза: {res.confidence}</span>
          </div>

          <div className="card">
            <h2>Что поставить</h2>
            <table><thead><tr><th>Товар</th><th>Шт./мес</th><th>₸ за 2 мес</th><th>Шанс продать коробку</th><th>Почему</th></tr></thead>
              <tbody>{res.recommend.map((r) => (
                <tr key={r.sku_id}>
                  <td><b>{r.name}</b><div className="muted">{r.category}{r.risky && <span className="tag">риск</span>}</div></td>
                  <td className="num">{r.units}</td><td className="num">{fmt(r.kzt_2m)}</td>
                  <td><div className="bar"><i style={{ width: `${r.chance * 100}%` }} /></div>{Math.round(r.chance * 100)}%</td>
                  <td className="why">{r.reason}</td>
                </tr>))}</tbody></table>
          </div>

          <div className="two-small">
            <div className="card">
              <h2>Связки</h2>
              {res.bundles.map((b, i) => (
                <div key={i} className="bundle"><span>{b.have}</span><span className="plus">+</span><b>{b.add}</b><span className="link">связь {b.link}</span></div>))}
              <p className="muted">Связь: насколько товары продаются вместе по всем 3000 точкам (1 = всегда вместе).</p>
            </div>
            <div className="card">
              <h2>Сюда не ставить</h2>
              {res.avoid.length === 0 && <p className="muted">Нет товаров, которые точно не разойдутся.</p>}
              {res.avoid.slice(0, 6).map((r) => (
                <div key={r.sku_id} className="avoid"><b>{r.name}</b><div className="muted">{r.reason}</div></div>))}
            </div>
          </div>

          <div className="card">
            <h2>Похожие магазины</h2>
            <div className="similar">{res.similar.map((s) => (
              <div key={s.outlet_id} className="sim">
                <div><b>{s.outlet_id}</b> · {s.type} · {s.district}{s.area_m2 ? ` · ${s.area_m2} м²` : ""}</div>
                <div className="bar"><i style={{ width: `${s.similarity * 100}%` }} /></div>
                <div className="muted">Лучше всего берут: {s.top.join(", ")}</div>
              </div>))}</div>
          </div>

          <div className="card">
            <h2>Районы: {skuName[top]}</h2>
            <p className="muted">Медианный прогноз по точкам района. Ваш район обведён. Координат в данных нет, поэтому это схема районов, а не карта.</p>
            <DistrictGrid rows={districts} selected={shop.district} onPick={(d) => set("district", d)} />
          </div>
        </>}
      </section>
    </div>
  );
}
