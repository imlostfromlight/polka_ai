import { useEffect, useState } from "react";
import { api, fmt } from "./api.js";
import DistrictGrid from "./DistrictGrid.jsx";

export default function DistrictsTab({ meta }) {
  const [sku, setSku] = useState("S13");
  const [measure, setMeasure] = useState("potential");
  const [rows, setRows] = useState([]);
  const [picked, setPicked] = useState(null);
  useEffect(() => { api(`/api/districts?sku_id=${sku}`).then((r) => setRows(r.data)); }, [sku]);
  const d = rows.find((r) => r.district === picked);
  return (
    <div className="card">
      <h2>Районы</h2>
      <div className="row">
        <label>Товар<select value={sku} onChange={(e) => setSku(e.target.value)}>
          {meta.skus.map((s) => <option key={s.id} value={s.id}>{s.name}</option>)}</select></label>
        <label>Показать<select value={measure} onChange={(e) => setMeasure(e.target.value)}>
          <option value="potential">потенциал, шт. в месяц</option>
          <option value="fail_rate">доля провалов постановок</option></select></label>
      </div>
      <p className="muted">В данных нет координат, только коды районов Р01–Р20. Поэтому здесь схема, а не карта. Когда появятся адреса точек, сюда можно добавить настоящую карту с радиусом.</p>
      <DistrictGrid rows={rows} measure={measure} selected={picked} onPick={setPicked} />
      {d && <p><b>{d.district}</b>: {d.shops} точек, медианный прогноз {fmt(d.potential)} шт. в месяц,
        постановок товара за год {d.placements}, без второго заказа {d.fail_rate == null ? "—" : Math.round(d.fail_rate * 100) + "%"}.</p>}
    </div>
  );
}
