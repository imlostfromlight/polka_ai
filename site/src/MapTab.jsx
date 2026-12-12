import { useEffect, useMemo, useRef, useState } from "react";
import L from "leaflet";
import "leaflet/dist/leaflet.css";
import { api, fmt } from "./api.js";
import { Chance } from "./ShopTab.jsx";

// Real streets, buildings, schools and kindergartens of central Almaty (Overture Maps, built on OpenStreetMap).
// The shops are real rows of the case data placed at made-up addresses: the case has no coordinates.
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
function rng(seed) { let s = seed >>> 0; return () => ((s = (s * 1664525 + 1013904223) >>> 0) / 2 ** 32); }
const meters = (a, b) => { const k = 111320, dx = (a[0] - b[0]) * k * Math.cos((a[1] * Math.PI) / 180), dy = (a[1] - b[1]) * k; return Math.hypot(dx, dy); };
const kindOf = (s) => (s.is_key_account ? "сеть" : s.type);

function placeShops(geo, shops) {
  const r = rng(12), spots = geo.roads.filter((x) => x[0] <= 1).flatMap((x) => x[1]);
  const byType = {};
  Object.entries(shops).forEach(([id, s]) => (byType[kindOf(s)] ||= []).push(id));
  const want = { "магазин у дома": 2, "продуктовый": 2, "киоск": 1, "кафе": 1, "АЗС": 1, "супермаркет": 1, "сеть": 2 };
  const out = [];
  for (const [t, n] of Object.entries(want)) for (let i = 0; i < n; i++) {
    const ids = byType[t]; const id = ids[Math.floor(r() * ids.length)];
    let p, tries = 0;
    do { p = spots[Math.floor(r() * spots.length)]; tries++; }
    while (tries < 200 && (out.some((o) => meters([o.lng, o.lat], p) < 700) || p[1] < 43.222 || p[1] > 43.258 || p[0] < 76.875 || p[0] > 76.955));
    if (!out.some((o) => o.id === id)) out.push({ id, lng: p[0], lat: p[1] });
  }
  return out;
}

export default function MapTab({ meta }) {
  const box = useRef(), mapRef = useRef(), layers = useRef({});
  const [geo, setGeo] = useState(null);
  const [shops, setShops] = useState(null);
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
    api("/api/shops").then((r) => setShops(r.data));
  }, []);
  const placed = useMemo(() => (geo && shops ? placeShops(geo, shops) : []), [geo, shops]);
  const radiusOf = (p) => { const s = shops[p.id]; return Math.round(TYPES[kindOf(s)][1] * Math.max(0.6, Math.min(1.6, Math.sqrt((s.area_m2 ?? 80) / 80)))); };

  useEffect(() => {
    if (!geo || !shops || mapRef.current) return;
    const map = L.map(box.current, { preferCanvas: true, zoomControl: true, attributionControl: true, minZoom: 13, maxBounds: [[43.2, 76.85], [43.28, 76.98]] }).setView([43.24, 76.915], 14);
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
    placed.forEach((p) => {
      const t = kindOf(shops[p.id]), [color] = TYPES[t];
      const area = L.circle([p.lat, p.lng], { radius: radiusOf(p), color, weight: 1.5, fillColor: color, fillOpacity: 0.12, interactive: false }).addTo(groups.current[t]);
      const dot = L.circleMarker([p.lat, p.lng], { radius: 8, color: "#fff", weight: 2.5, fillColor: color, fillOpacity: 1 })
        .bindTooltip(`${p.id}: ${kindOf(shops[p.id])}`).on("click", () => setSel(p)).addTo(groups.current[t]);
      layers.current[p.id] = { area, dot };
    });
    mapRef.current = map;
    setSel(placed.find((p) => kindOf(shops[p.id]) === "магазин у дома") ?? placed[0]);
  }, [geo, shops, placed]);

  useEffect(() => {
    const map = mapRef.current; if (!map) return;
    Object.entries(groups.current).forEach(([k, g]) => (off.has(k) ? map.removeLayer(g) : map.addLayer(g)));
  }, [off, geo, shops]);

  useEffect(() => {
    if (!sel) return;
    Object.entries(layers.current).forEach(([id, l]) => {
      const on = id === sel.id;
      l.area.setStyle({ weight: on ? 3 : 1.5, fillOpacity: on ? 0.28 : 0.1, dashArray: on ? "6 4" : null });
      l.dot.setRadius(on ? 11 : 8);
    });
    mapRef.current?.panTo([sel.lat, sel.lng]);
    const s = shops[sel.id];
    api("/api/recommend", { ...s, outlet_id: sel.id }).then((r) => setRes(r.data));
  }, [sel]);

  const shop = sel && shops?.[sel.id];
  const radius = sel ? radiusOf(sel) : 0;
  const here = [sel?.lng, sel?.lat];
  const counts = useMemo(() => {
    if (!sel || !geo) return {};
    const c = Object.fromEntries(Object.keys(KINDS).map((k) => [k, 0]));
    geo.pois.forEach(([k, x, y]) => { if (k in c && k !== "home" && meters([x, y], here) <= radius) c[k]++; });
    c.home = geo.homes.filter((p) => meters(p, here) <= radius).length;
    c.road = geo.major.some((p) => meters(p, here) <= Math.max(radius, 150)) ? 1 : 0;
    return c;
  }, [sel, geo, radius]);
  const factor = (b) => 1 + Math.min(MAX_BOOST, Object.entries(KINDS).reduce((a, [k, v]) => a + (v.buyer === b ? v.boost * (counts[k] || 0) : 0), 0));
  const why = (b) => Object.entries(KINDS).filter(([k, v]) => v.buyer === b && counts[k]).map(([k, v]) => (k === "road" ? "магистраль" : `${v.label.toLowerCase()}: ${counts[k]}`)).join(", ");
  const ranked = (res?.recommend ?? []).map((r) => ({ ...r, f: factor(r.buyer) })).map((r) => ({ ...r, adj: r.units * r.f, adjKzt: r.kzt_month * r.f }))
    .sort((a, b) => b.adjKzt - a.adjKzt).slice(0, 4);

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
        <p className="demo">Карта, улицы, школы, садики и вузы настоящие (Алматы, OpenStreetMap). <b>Магазины выдуманы</b>: в данных кейса нет адресов. Поправка «от окружения» условная.</p>
        {shop && <>
          <h2>{sel.id}: {kindOf(shop)}, {shop.area_m2 ? `${shop.area_m2} м²` : "площадь неизвестна"}</h2>
          <p className="hint">Зона охвата {radius} м. Внутри:</p>
          <div className="around">{Object.entries(KINDS).map(([k, v]) => <span key={k}>{v.label}: <b>{k === "road" ? (counts.road ? "да" : "нет") : counts[k] ?? 0}</b></span>)}</div>
          <h3 className="sub">Что поставить</h3>
          <div className="rows">{ranked.map((r, i) => (
            <div key={r.sku_id} className="line">
              <b className="n">{i + 1}</b>
              <div><div className="nm">{r.name}</div>
                <div className="mini">{Math.round(r.adj)} шт./мес · +{fmt(r.adjKzt)} ₸ · <Chance p={r.chance} short /></div>
                <div className="mini muted">{r.f > 1.001 ? `Рядом ${why(r.buyer)}: +${Math.round((r.f - 1) * 100)}%` : "Окружение не меняет прогноз"}</div></div>
            </div>))}</div>
        </>}
      </aside>
    </div>
  );
}
