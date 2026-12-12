import { useEffect, useMemo, useState } from "react";
import { api, fmt } from "./api.js";

const median = (a) => { const s = [...a].sort((x, y) => x - y); return s[Math.floor(s.length / 2)]; };

export default function TeamTab({ meta }) {
  const [reps, setReps] = useState(null);
  const [sv, setSv] = useState("");
  useEffect(() => { Promise.all(meta.reps.map((r) => api(`/api/rep/${r}`).then((x) => x.data))).then(setReps); }, [meta]);
  const rows = useMemo(() => {
    if (!reps) return [];
    const kzt = (r) => r.new.reduce((a, x) => a + x.amount_kzt, 0);
    const mKzt = median(reps.map(kzt)), mDead = median(reps.map((r) => r.dead ?? 0));
    return reps.map((r) => {
      const risks = [];
      if ((r.dead ?? 0) > mDead * 1.2) risks.push(`${r.dead} позиций без движения`);
      if (kzt(r) < mKzt * 0.6) risks.push("мало денег от новых постановок");
      if (r.new.length < 10) risks.push("мало новых постановок");
      return { ...r, kzt: kzt(r), risks };
    }).sort((a, b) => b.risks.length - a.risks.length || b.kzt - a.kzt);
  }, [reps]);
  const svs = [...new Set(rows.map((r) => r.supervisor_id))].sort();
  const shown = rows.filter((r) => !sv || r.supervisor_id === sv);
  const total = shown.reduce((a, r) => a + r.kzt, 0), cur = shown.reduce((a, r) => a + r.current.kzt, 0);
  if (!reps) return <div className="screen"><p className="hint">Считаю планы команды…</p></div>;
  return (
    <div className="screen team">
      <div className="head">
        <label>Руководитель<select value={sv} onChange={(e) => setSv(e.target.value)}>
          <option value="">Все команды ({rows.length} ТП)</option>
          {svs.map((s) => <option key={s} value={s}>{s}: {rows.filter((r) => r.supervisor_id === s).length} ТП</option>)}</select></label>
        <div className="kpis">
          <div><small>Уже берут в месяц</small><b>{fmt(cur / 1e6)} млн ₸</b><span>все точки команды</span></div>
          <div className="accent"><small>План новых постановок</small><b>+{(total / 1e6).toFixed(1).replace(".", ",")} млн ₸</b><span>{shown.reduce((a, r) => a + r.new.length, 0)} постановок в месяц</span></div>
          <div><small>В зоне риска</small><b>{shown.filter((r) => r.risks.length).length} ТП</b><span>из {shown.length}</span></div>
        </div>
      </div>
      <div className="tbl">
        <div className="tr th"><span>ТП</span><span>Команда</span><span>План, ₸ в месяц</span><span>Новых</span><span>Не возить</span><span>Риск</span></div>
        <div className="tbody">{shown.map((r) => (
          <div key={r.rep_id} className={"tr" + (r.risks.length ? " risk" : "")}>
            <span><b>{r.rep_name}</b> <small className="muted">{r.rep_id}</small></span><span>{r.supervisor_id}</span>
            <span>+{fmt(r.kzt)}</span><span>{r.new.length}</span><span>{r.do_not_sell_total}</span>
            <span>{r.risks.length ? <em className="flag">риск: {r.risks.join(", ")}</em> : <small className="muted">в норме</small>}</span>
          </div>))}</div>
      </div>
    </div>
  );
}
