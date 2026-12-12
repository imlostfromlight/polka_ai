import { useEffect, useState } from "react";
import { api, fmt } from "./api.js";
import { Chance } from "./ShopTab.jsx";

export function Ring({ p, size = 120 }) {
  const v = Math.min(99, Math.round(p * 100)), r = 46, c = 2 * Math.PI * r;
  const color = p >= 0.8 ? "#2e7d32" : p >= 0.6 ? "#b7791f" : "#c62828";
  return (
    <svg className="ring" width={size} height={size} viewBox="0 0 120 120" role="img" aria-label={`Вероятность продажи ${v}%`}>
      <circle cx="60" cy="60" r={r} fill="none" stroke="#e8ebf2" strokeWidth="12" />
      <circle cx="60" cy="60" r={r} fill="none" stroke={color} strokeWidth="12" strokeLinecap="round"
        strokeDasharray={`${(c * v) / 100} ${c}`} transform="rotate(-90 60 60)" />
      <text x="60" y="68" textAnchor="middle" fontSize="26" fontWeight="800" fill="#1b2433">{v}%</text>
    </svg>
  );
}

export default function RepTab({ meta }) {
  const [rep, setRep] = useState(meta.reps[0]);
  const [data, setData] = useState(null);
  const [open, setOpen] = useState(null);
  useEffect(() => { setOpen(null); api(`/api/rep/${rep}`).then((r) => { setData(r.data); setOpen(r.data.new[0] ?? null); }); }, [rep]);
  const newKzt = data?.new.reduce((a, r) => a + r.amount_kzt, 0) ?? 0;
  return (
    <div className="screen rep">
      <div className="head">
        <label>Торговый представитель<select value={rep} onChange={(e) => setRep(e.target.value)}>
          {meta.reps.map((r) => <option key={r} value={r}>{meta.repNames[r]} ({r})</option>)}</select>
          {data && <small className="counts">{data.outlets} точек · {fmt(data.pairs)} вариантов «точка × товар» · пустых полок {fmt(data.empty)}</small>}</label>
        {data && <div className="kpis">
          <div><small>Уже берут в месяц</small><b>{fmt(data.current.kzt)} ₸</b><span>{fmt(data.current.units)} шт., {fmt(data.current.kg)} кг</span></div>
          <div className="accent"><small>Новые постановки</small><b>+{fmt(newKzt)} ₸</b><span>{data.new.length} в месяц</span></div>
          <div><small>Не возить</small><b>{data.do_not_sell_total}</b><span>пар «точка и товар»</span></div>
        </div>}
      </div>
      {data && <div className="three">
        <section className="col"><h3 className="sub">Поставить в этом месяце · {data.new.length}</h3>
          <div className="rows plan">{data.new.map((r, i) => (
            <button key={r.outlet_id + r.sku_id} className={"line pick" + (open === r ? " on" : "")} onClick={() => setOpen(r)}>
              <b className="n">{i + 1}</b>
              <div className="nm">{r.name} <span className="muted">→ {r.outlet_id}</span></div>
              <div className="mini right">{Math.round(r.units)} шт. · +{fmt(r.amount_kzt)} ₸ · <Chance p={r.chance} short /></div>
              {open === r && <div className="inline-why"><b>Вероятность продажи {Math.min(99, Math.round(r.chance * 100))}%.</b> {r.reason}
                {r.facts && <ul className="facts-list">{r.facts.map((f) => <li key={f}>{f}</li>)}</ul>}</div>}
            </button>))}</div>
        </section>
        <section className="col card3">
          {open ? <>
            <h3 className="sub">{open.name}</h3>
            <p className="hint">Точка {open.outlet_id}{open.type ? `, ${open.type}` : ""}</p>
            <div className="ringbox"><Ring p={open.chance} /><div><b>Вероятность продажи</b>
              <p className="mini muted">Шанс, что за 2 месяца уйдёт хотя бы одна партия. На проверке такие постановки продавались примерно так же часто.</p></div></div>
            <div className="why"><small>Почему</small><p>{open.reason}</p></div>
            {open.facts && <ul className="facts-list">{open.facts.map((f) => <li key={f}>{f}</li>)}</ul>}
            <div className="facts"><span>Ждём <b>{Math.round(open.units)} шт.</b> в месяц</span><span><b>+{fmt(open.amount_kzt)} ₸</b> в месяц</span></div>
          </> : <p className="hint">Нажмите на строку плана.</p>}
        </section>
        <section className="col"><h3 className="sub">Сюда не возить</h3>
          <div className="rows">{data.do_not_sell.slice(0, 7).map((r) => (
            <div key={r.outlet_id + r.sku_id} className="line no"><div>
              <div className="nm">{r.name} <span className="muted">в {r.outlet_id}</span></div>
              <div className="mini muted">{r.reason}</div></div></div>))}</div>
        </section>
      </div>}
    </div>
  );
}
