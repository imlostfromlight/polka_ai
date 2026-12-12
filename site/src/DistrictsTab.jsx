import { useEffect, useState } from "react";
import { api, fmt } from "./api.js";

export default function DistrictsTab({ meta }) {
  const [sku, setSku] = useState("S13");
  const [rows, setRows] = useState([]);
  useEffect(() => { api(`/api/districts?sku_id=${sku}`).then((r) => setRows(r.data)); }, [sku]);
  const hi = Math.max(...rows.map((r) => r.potential), 1), lo = Math.min(...rows.map((r) => r.potential), 0);
  const best = [...rows].sort((a, b) => b.potential - a.potential).slice(0, 3).map((r) => r.district);
  return (
    <div className="screen dist">
      <div className="head">
        <label>Товар<select value={sku} onChange={(e) => setSku(e.target.value)}>
          {meta.skus.map((s) => <option key={s.id} value={s.id}>{s.name}</option>)}</select></label>
        {rows.length > 0 && <p>Лучше всего продаётся в <b>{best.join(", ")}</b>. Темнее значит больше штук в месяц у обычной точки района.</p>}
      </div>
      <div className="tiles">{rows.map((r) => {
        const k = hi > lo ? (r.potential - lo) / (hi - lo) : 0.5;
        return (
          <div key={r.district} className={"tile" + (k > 0.55 ? " dark" : "")} style={{ "--k": 0.1 + 0.9 * k }}>
            <b>{r.district}</b><span>{fmt(r.potential)} шт.</span>
            {r.fail_rate != null && r.placements >= 10 && <small>провалов {Math.round(r.fail_rate * 100)}%</small>}
          </div>);
      })}</div>
      <p className="hint">Провал: товар завезли один раз, второго заказа не было. Районы показаны схемой, потому что в данных у них только коды.</p>
    </div>
  );
}
