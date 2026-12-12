import { useEffect, useState } from "react";
import { api } from "./api.js";
import ShopTab from "./ShopTab.jsx";
import DistrictsTab from "./DistrictsTab.jsx";
import RepTab from "./RepTab.jsx";

const TABS = [["shop", "Подбор для точки"], ["districts", "Районы"], ["rep", "План ТП"]];

export default function App() {
  const [tab, setTab] = useState("shop");
  const [meta, setMeta] = useState(null);
  const [error, setError] = useState("");
  useEffect(() => { api("/api/meta").then((r) => setMeta(r.data)).catch((e) => setError(e.message)); }, []);
  return (
    <div className="app">
      <header>
        <div className="brand">metrix <span>куда поставить товар</span></div>
        <nav>{TABS.map(([k, label]) => (
          <button key={k} className={tab === k ? "on" : ""} onClick={() => setTab(k)}>{label}</button>))}
        </nav>
      </header>
      {error && <div className="error">Сервер не отвечает: {error}</div>}
      {!meta ? <div className="loading">Загружаю модель…</div> : (
        <main>
          {tab === "shop" && <ShopTab meta={meta} />}
          {tab === "districts" && <DistrictsTab meta={meta} />}
          {tab === "rep" && <RepTab meta={meta} />}
        </main>)}
    </div>
  );
}
