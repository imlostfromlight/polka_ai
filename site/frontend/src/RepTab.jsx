import { useEffect, useState } from "react";
import { api, fmt } from "./api.js";

export default function RepTab({ meta }) {
  const [rep, setRep] = useState(meta.reps[0]);
  const [data, setData] = useState(null);
  useEffect(() => { api(`/api/rep/${rep}`).then((r) => setData(r.data)); }, [rep]);
  const newKzt = data?.new.reduce((a, r) => a + r.amount_kzt, 0) ?? 0;
  return (
    <div>
      <div className="row">
        <label>ТП<select value={rep} onChange={(e) => setRep(e.target.value)}>
          {meta.reps.map((r) => <option key={r}>{r}</option>)}</select></label>
      </div>
      {data && <>
        <h2>{data.rep_name} <span className="muted">· руководитель {data.supervisor_id}</span></h2>
        <div className="kpis">
          <div className="kpi"><small>Уже берут в месяц</small><b>{fmt(data.current.kzt)} ₸</b><span>{fmt(data.current.units)} шт · {fmt(data.current.kg)} кг</span></div>
          <div className="kpi"><small>Новые постановки</small><b>+{fmt(newKzt)} ₸</b><span>{data.new.length} постановок в месяц</span></div>
          <div className="kpi"><small>Сюда не продавать</small><b>{data.do_not_sell_total}</b><span>строк в списке</span></div>
        </div>
        <div className="card"><h2>Поставить в этом месяце</h2>
          <table><thead><tr><th>Точка</th><th>Товар</th><th>Шт./мес</th><th>₸/мес</th><th>Почему</th></tr></thead>
            <tbody>{data.new.map((r) => (<tr key={r.outlet_id + r.sku_id}><td>{r.outlet_id}</td><td>{r.name}</td>
              <td className="num">{r.units}</td><td className="num">{fmt(r.amount_kzt)}</td><td className="why">{r.reason}</td></tr>))}</tbody></table></div>
        <div className="card"><h2>Сюда не продавать</h2>
          <table><thead><tr><th>Точка</th><th>Товар</th><th>Почему</th></tr></thead>
            <tbody>{data.do_not_sell.map((r) => (<tr key={r.outlet_id + r.sku_id}><td>{r.outlet_id}</td><td>{r.name}</td><td className="why">{r.reason}</td></tr>))}</tbody></table>
          {data.do_not_sell_total > data.do_not_sell.length && <p className="muted">Показаны первые {data.do_not_sell.length} из {data.do_not_sell_total}.</p>}</div>
      </>}
    </div>
  );
}
