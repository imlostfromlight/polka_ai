import { useEffect, useMemo, useRef, useState } from "react";
import L from "leaflet";
import "leaflet/dist/leaflet.css";
import { api, fmt } from "./api.js";
import { Chance } from "./ShopTab.jsx";

// Real streets, buildings, schools and kindergartens of central Almaty (Overture Maps, built on OpenStreetMap).
// Real shops of a few blocks with their catchment areas from site/tools/build_shops.py. The case has no addresses,
// so their sales are unknown: the forecast comes from the shop type and what is inside the catchment.
const TYPES = {
  "киоск": ["#d9822b", 120], "кафе": ["#c2185b", 150], "магазин у дома": ["#0b5d63", 250], "продуктовый": ["#2e7d32", 350],
  "АЗС": ["#6b5ca5", 500], "супермаркет": ["#1565c0", 600], "сеть": ["#455a64", 600],
};
const KINDS = {
  school: { label: "Школы", buyer: "дети", boost: 0.2, color: "#d9822b" },
  kinder: { label: "Детские сады", buyer: "дети", boost: 0.15, color: "#e6b33c" },
  home: { label: "Жилые дома", buyer: "домой для семьи", boost: 0.01, color: "#8ea3b5" },
  uni: { label: "Вузы", buyer: "перекус на ходу", boost: 0.05, color: "#8e24aa" },
  road: { label: "Магистраль рядом", buyer: "перекус на ходу", boost: 0.25, color: "#e8711a" },
  office: { label: "Офисы", buyer: "премиум", boost: 0.04, color: "#6b5ca5" },
  pet: { label: "Зоотовары и ветклиники", buyer: "хозяева животных", boost: 0.25, color: "#6aa36f" },
};
const MAX_BOOST = 1.0;

const kindOf = (s) => s.type;
const passport = (s) => ({ type: s.type === "сеть" ? "магазин у дома" : s.type, is_key_account: s.type === "сеть", district: "*", locality: "город", area_m2: null, is_new: false, products: {} });
const factorOf = (around, buyer) => 1 + Math.min(MAX_BOOST, Object.entries(KINDS).reduce((a, [k, v]) => a + (v.buyer === buyer ? v.boost * (around[k] || 0) : 0), 0));
const whyOf = (around, buyer) => Object.entries(KINDS).filter(([k, v]) => v.buyer === buyer && around[k]).map(([k, v]) => (k === "road" ? "большая улица" : `${v.label.toLowerCase()}: ${around[k]}`)).join(", ");
const rank = (recs, around) => recs.map((r) => ({ ...r, f: factorOf(around, r.buyer) })).map((r) => ({ ...r, adj: r.units * r.f, adjKzt: r.kzt_month * r.f }))
  .sort((a, b) => b.money * b.f - a.money * a.f); // expected money, so a risky placement ranks lower

export default function MapTab({ meta }) {
  const box = useRef(), mapRef = useRef(), layers = useRef({});
  const [geo, setGeo] = useState(null);
  const [shops, setShops] = useState(null);
  const [plans, setPlans] = useState(null);
  const [sel, setSel] = useState(null);
  const [res, setRes] = useState(null);
  const [off, setOff] = useState(new Set());
  const groups = useRef({});
  const flip = (k) => setOff((s) => { const n = new Set(s); n.has(k) ? n.delete(k) : n.add(k); return n; });
  useEffect(() => {
    fetch("almaty.json").then((r) => r.json()).then((g) => {
      g.homes = g.buildings.filter((b) => b[0] === "home" || b[0] === "house").map((b) => b[1][0]);
      g.major = g.roads.filter((r) => r[0] === 3).flatMap((r) => r[1]);
      setGeo(g);
    });
    fetch("real_shops.json").then((r) => r.json()).then(async (d) => {
      // one forecast per shop type (district unknown), then each shop gets its own surroundings
      const base = {};
      for (const s of d.shops) { const k = s.type; if (!base[k]) base[k] = (await api("/api/recommend", passport(s))).data.recommend; }
      setPlans(Object.fromEntries(d.shops.map((s) => { const r = rank(base[s.type], s.around); return [s.id, { top: r.slice(0, 4), kzt: r.slice(0, 4).reduce((a, x) => a + x.adjKzt, 0) }]; })));
      setShops(d);
    });
  }, []);
  const placed = shops?.shops ?? [];

  useEffect(() => {
    if (!geo || !shops || mapRef.current) return;
    const [x0, y0, x1, y1] = shops.box;
    const map = L.map(box.current, { preferCanvas: true, zoomControl: true, attributionControl: true, minZoom: 14, maxBounds: [[y0 - 0.01, x0 - 0.015], [y1 + 0.01, x1 + 0.015]] }).fitBounds([[y0, x0], [y1, x1]]);
    setTimeout(() => { map.invalidateSize(); map.fitBounds([[y0, x0], [y1, x1]], { padding: [10, 10] }); }, 50);
    map.attributionControl.setPrefix(false).addAttribution("Карта: © участники OpenStreetMap, Overture Maps Foundation");
    const canvas = L.canvas({ padding: 0.3 }), ll = (ring) => ring.map(([x, y]) => [y, x]);
    const AREA = { res: "#e0dfdf", school: "#ffffe5", green: "#c8e6b0" };
    ["res", "school", "green"].forEach((k) => geo.areas.filter((a) => a[0] === k).forEach(([, ring]) =>
      L.polygon(ll(ring), { renderer: canvas, stroke: false, fillColor: AREA[k], fillOpacity: 1, interactive: false }).addTo(map)));
    geo.water.forEach((ring) => L.polygon(ll(ring), { renderer: canvas, stroke: false, fillColor: "#aad3df", fillOpacity: 1, interactive: false }).addTo(map));
    geo.rivers.forEach((line) => L.polyline(ll(line), { renderer: canvas, color: "#aad3df", weight: 3, interactive: false }).addTo(map));
    geo.buildings.forEach(([k, ring]) => L.polygon(ll(ring), {
      renderer: canvas, color: "#c4b6ab", weight: 0.6, fillColor: k === "school" || k === "kinder" ? "#e9d8b8" : "#d9d0c9", fillOpacity: 1, interactive: false }).addTo(map));
    const ROAD = [["#ffffff", 3, "#cfc8c0", 4.5], ["#ffffff", 5, "#c9c0b5", 7], ["#f7fabf", 7, "#c6bb8f", 9], ["#fcd6a4", 9, "#c79a6b", 11]];
    [0, 1, 2, 3].forEach((c) => geo.roads.filter((r) => r[0] === c).forEach(([, line]) =>
      L.polyline(ll(line), { renderer: canvas, color: ROAD[c][2], weight: ROAD[c][3], interactive: false, lineCap: "round" }).addTo(map)));
    [0, 1, 2, 3].forEach((c) => geo.roads.filter((r) => r[0] === c).forEach(([, line]) =>
      L.polyline(ll(line), { renderer: canvas, color: ROAD[c][0], weight: ROAD[c][1], interactive: false, lineCap: "round" }).addTo(map)));
    const names = L.layerGroup();
    geo.labels.forEach(([n, x, y, a]) => L.marker([y, x], { interactive: false, icon: L.divIcon({ className: "street",
      html: `<span style="transform:translate(-50%,-50%) rotate(${a}deg)">${n.replace(/[&<>"']/g, "")}</span>`, iconSize: [0, 0] }) }).addTo(names));
    const showNames = () => (map.getZoom() >= 15 ? map.addLayer(names) : map.removeLayer(names));
    map.on("zoomend", showNames); showNames();
    Object.keys(KINDS).forEach((k) => (groups.current["poi:" + k] = L.layerGroup().addTo(map)));
    Object.keys(TYPES).forEach((t) => (groups.current[t] = L.layerGroup().addTo(map)));
    geo.roads.filter((r) => r[0] === 3).forEach(([, line]) =>
      L.polyline(ll(line), { renderer: canvas, color: KINDS.road.color, weight: 4, opacity: 0.8, interactive: false }).addTo(groups.current["poi:road"]));
    geo.pois.filter((p) => p[0] in KINDS).forEach(([k, x, y, name]) => L.circleMarker([y, x], {
      renderer: canvas, radius: 4, color: "#fff", weight: 1, fillColor: KINDS[k].color, fillOpacity: 1 })
      .bindTooltip(`${KINDS[k].label}${name ? ": " + name : ""}`).addTo(groups.current["poi:" + k]));
    L.rectangle([[y0, x0], [y1, x1]], { color: "#1b2433", weight: 1.5, dashArray: "4 4", fill: false, interactive: false }).addTo(map);
    placed.forEach((p) => {
      const t = p.type, [color] = TYPES[t], cafe = t === "кафе";
      const area = L.polygon(p.zone.map(([x, y]) => [y, x]), { color, weight: 1.5, fillColor: color, fillOpacity: 0, opacity: 0, interactive: false }).addTo(groups.current[t]);
      const dot = L.circleMarker([p.lat, p.lng], { radius: cafe ? 5 : 8, color: "#fff", weight: cafe ? 1.5 : 2.5, fillColor: color, fillOpacity: 1 })
        .bindTooltip(`${p.name}: ${t}`).on("click", () => setSel(p)).addTo(groups.current[t]);
      layers.current[p.id] = { area, dot, cafe };
    });
    mapRef.current = map;
    setSel(placed.find((p) => p.type === "продуктовый") ?? placed[0]);
  }, [geo, shops]);

  useEffect(() => {
    const map = mapRef.current; if (!map) return;
    Object.entries(groups.current).forEach(([k, g]) => (off.has(k) ? map.removeLayer(g) : map.addLayer(g)));
  }, [off, geo, shops]);

  useEffect(() => {
    if (!sel) return;
    Object.entries(layers.current).forEach(([id, l]) => {
      const on = id === sel.id;
      l.area.setStyle({ weight: on ? 2.5 : 1.5, opacity: on ? 1 : 0, fillOpacity: on ? 0.22 : 0, dashArray: on ? "6 4" : null });
      l.dot.setRadius(on ? 11 : l.cafe ? 5 : 8);
    });
    mapRef.current?.panTo([sel.lat, sel.lng]);
  }, [sel]);

  const plan = sel && plans?.[sel.id];
  const list = useMemo(() => (plans ? placed.filter((p) => p.type !== "кафе").sort((a, b) => plans[b.id].kzt - plans[a.id].kzt) : []), [plans, placed]);
  const ha = (m2) => (m2 >= 1e4 ? `${(m2 / 1e4).toFixed(1).replace(".", ",")} га` : `${Math.round(m2)} м²`);

  return (
    <div className="screen mapscreen">
      <div className="mapbox">
        <div ref={box} className="leaf" />
        {!geo && <p className="loading">Загружаю карту Алматы…</p>}
        <div className="legend">
          <span className="lt">Магазины</span>
          {Object.entries(TYPES).map(([t, [c]]) => (
            <button key={t} className={off.has(t) ? "off" : ""} onClick={() => flip(t)} aria-pressed={!off.has(t)}><i style={{ background: c }} />{t}</button>))}
          <span className="lt">Вокруг</span>
          {Object.entries(KINDS).filter(([k]) => k !== "home").map(([k, v]) => (
            <button key={k} className={off.has("poi:" + k) ? "off" : ""} onClick={() => flip("poi:" + k)} aria-pressed={!off.has("poi:" + k)}><i style={{ background: v.color }} />{v.label}</button>))}
        </div>
      </div>
      <aside className="side">
        <p className="demo">Настоящие магазины и кафе нескольких кварталов центра Алматы (Overture Maps, OpenStreetMap), {placed.length} точек в пунктирной рамке.
          <b> Их продаж мы не знаем</b>: прогноз по типу точки из нашей модели и по тому, что попало в зону охвата. Поправка от окружения условная.</p>
        {sel && plan && <>
          <h2>{sel.name}</h2>
          <p className="hint">{sel.type}{sel.addr ? `, ${sel.addr}` : ""}</p>
          <p className="hint">Зона охвата {ha(sel.zone_m2)}: до {sel.walk} м пешком, без зон ближайших конкурентов{sel.walk <= 500 ? " и без другой стороны больших улиц" : ""}. Внутри:</p>
          <div className="around">{Object.entries(KINDS).map(([k, v]) => <span key={k}>{k === "road" ? "На большой улице" : v.label}: <b>{k === "road" ? (sel.around.road ? "да" : "нет") : sel.around[k] ?? 0}</b></span>)}</div>
          <h3 className="sub">Что поставить · +{fmt(plan.kzt)} ₸ в месяц</h3>
          <div className="rows">{plan.top.map((r, i) => (
            <div key={r.sku_id} className="line">
              <b className="n">{i + 1}</b>
              <div><div className="nm">{r.name}</div>
                <div className="mini">{Math.round(r.adj)} шт./мес · +{fmt(r.adjKzt)} ₸ · <Chance p={r.chance} short /></div>
                <div className="mini muted">{r.f > 1.001 ? `Рядом ${whyOf(sel.around, r.buyer)}: +${Math.round((r.f - 1) * 100)}%` : "Окружение не меняет прогноз"}</div></div>
            </div>))}</div>
        </>}
        {list.length > 0 && <>
          <h3 className="sub">Все магазины квартала · {list.length}</h3>
          <div className="rows">{list.map((p, i) => (
            <button key={p.id} className={"line pick" + (sel?.id === p.id ? " on" : "")} onClick={() => setSel(p)}>
              <b className="n">{i + 1}</b>
              <div className="nm">{p.name} <span className="muted">· {p.type}</span></div>
              <div className="mini">+{fmt(plans[p.id].kzt)} ₸ в месяц · лучший товар: {plans[p.id].top[0]?.name}</div>
            </button>))}</div>
          <p className="mini muted">Кафе на карте тоже можно нажать. Шанс продажи взят из модели без поправки от окружения.</p>
        </>}
      </aside>
    </div>
  );
}
