import { useEffect, useState } from "react";
import { api, load, fmt } from "./api.js";
import ShopTab from "./ShopTab.jsx";
import DistrictsTab from "./DistrictsTab.jsx";
import RepTab from "./RepTab.jsx";
import MapTab from "./MapTab.jsx";
import ModelTab from "./ModelTab.jsx";
import TeamTab from "./TeamTab.jsx";
import UploadTab from "./UploadTab.jsx";
import CheckTab from "./CheckTab.jsx";
import HypoTab from "./HypoTab.jsx";

const ICONS = {
  shop: "M4 7h16l-1.5 11h-13zM8 7V5a4 4 0 0 1 8 0v2",
  map: "M9 4 3 6v14l6-2 6 2 6-2V4l-6 2zM9 4v14M15 6v14",
  districts: "M4 4h7v7H4zM13 4h7v7h-7zM4 13h7v7H4zM13 13h7v7h-7z",
  model: "M4 20V10M10 20V4M16 20v-7M22 20H2",
  team: "M8 11a3 3 0 1 0 0-6 3 3 0 0 0 0 6zM16 11a3 3 0 1 0 0-6 3 3 0 0 0 0 6zM2 20a6 6 0 0 1 12 0M12 20a6 6 0 0 1 10 0",
  check: "M4 12l5 5L20 6",
  hypo: "M9 18h6M10 21h4M12 3a6 6 0 0 0-4 10.5c.8.8 1 1.5 1 2.5h6c0-1 .2-1.7 1-2.5A6 6 0 0 0 12 3z",
  upload: "M12 16V4M7 9l5-5 5 5M4 20h16",
  rep: "M12 12a4 4 0 1 0 0-8 4 4 0 0 0 0 8zM4 21a8 8 0 0 1 16 0",
};
ICONS.more = "M4 7h16M4 12h16M4 17h16";
// key, label, short label for the phone tab bar, one line for the section list
const TABS = [
  ["shop", "Подбор товаров", "Подбор", "что поставить в точку"], ["map", "Карта Алматы", "Карта", "точки и что рядом"],
  ["districts", "Районы", "Районы", "где товар идёт лучше"], ["rep", "План ТП", "План", "15 постановок на месяц"],
  ["team", "Команда", "Команда", "сводка руководителя"], ["check", "Проверки", "Проверки", "провалы видно заранее"],
  ["hypo", "Гипотезы", "Гипотезы", "Г1–Г8 и слабые места"], ["model", "Точность модели", "Точность", "37% → 7% неудач"],
  ["upload", "Свои данные", "Данные", "загрузить свои CSV"],
];
const GROUPS = [["Работа ТП", ["shop", "map", "districts", "rep", "team"]], ["Почему мы уверены", ["check", "hypo", "model"]], ["Попробовать", ["upload"]]];
const BAR = ["shop", "map", "rep", "team"];
const byKey = Object.fromEntries(TABS.map((t) => [t[0], t]));
const Icon = ({ k }) => <svg viewBox="0 0 24 24" aria-hidden="true"><path d={ICONS[k]} /></svg>;

export default function App() {
  const [tab, setTab] = useState("shop");
  const [meta, setMeta] = useState(null);
  const [bytes, setBytes] = useState(0);
  const [error, setError] = useState("");
  const [sheet, setSheet] = useState(false);
  const go = (k) => { setTab(k); setSheet(false); window.scrollTo({ top: 0 }); };
  useEffect(() => { load(setBytes).then(() => api("/api/meta")).then((r) => setMeta(r.data)).catch((e) => setError(e.message)); }, []);
  return (
    <div className="shell">
      <aside className="menu">
        <div className="logo">Полка<span>.ai</span></div>
        <nav>{GROUPS.map(([g, keys]) => (
          <div key={g} className="group"><small>{g}</small>
            {keys.map((k) => <button key={k} className={tab === k ? "on" : ""} aria-current={tab === k ? "page" : undefined} onClick={() => go(k)}><Icon k={k} />{byKey[k][1]}</button>)}
          </div>))}</nav>
        <div className="note">Прототип команды для кейса metrix на хакатоне XCELERATE. Данные кейса синтетические.</div>
      </aside>
      <header className="topbar">
        <div className="logo">Полка<span>.ai</span></div>
        <button className="here" onClick={() => setSheet(true)} aria-label="Все разделы"><Icon k={tab} />{byKey[tab][1]}<span className="chev">▾</span></button>
      </header>
      <nav className="tabbar" aria-label="Разделы">
        {BAR.map((k) => <button key={k} className={tab === k ? "on" : ""} onClick={() => go(k)}><Icon k={k} /><span>{byKey[k][2]}</span></button>)}
        <button className={!BAR.includes(tab) || sheet ? "on" : ""} onClick={() => setSheet(true)}><Icon k="more" /><span>{BAR.includes(tab) ? "Ещё" : byKey[tab][2]}</span></button>
      </nav>
      {sheet && <div className="sheet" onClick={() => setSheet(false)}>
        <div className="panel" onClick={(e) => e.stopPropagation()} role="dialog" aria-label="Все разделы">
          <div className="grab" /><div className="phead"><b>Разделы</b><button onClick={() => setSheet(false)} aria-label="Закрыть">✕</button></div>
          {GROUPS.map(([g, keys]) => <div key={g} className="pgroup"><small>{g}</small>
            {keys.map((k) => <button key={k} className={tab === k ? "on" : ""} onClick={() => go(k)}><Icon k={k} /><span><b>{byKey[k][1]}</b><em>{byKey[k][3]}</em></span></button>)}
          </div>)}
        </div>
      </div>}
      <div className="content">
        {error && <p className="error">Не удалось загрузить модель: {error}</p>}
        {!meta ? (
          <div className="loading"><p>Загружаю модель: {(bytes / 1e6).toFixed(1)} из 4 МБ</p>
            <div className="meter"><i style={{ width: `${Math.min(100, bytes / 4e4)}%` }} /></div></div>
        ) : (
          <main>
            {tab === "shop" && <ShopTab meta={meta} />}
            {tab === "map" && <MapTab meta={meta} />}
            {tab === "districts" && <DistrictsTab meta={meta} />}
            {tab === "rep" && <RepTab meta={meta} />}
            {tab === "team" && <TeamTab meta={meta} />}
            {tab === "check" && <CheckTab meta={meta} />}
            {tab === "hypo" && <HypoTab meta={meta} />}
            {tab === "model" && <ModelTab meta={meta} />}
            {tab === "upload" && <UploadTab meta={meta} />}
          </main>)}
      </div>
    </div>
  );
}
