import { useRef, useState } from "react";
import { fmt } from "./api.js";
import { parseCsv, analyze } from "./analyze.js";
import { Chance } from "./ShopTab.jsx";

// Which case file a CSV is, by its columns: the user can drop all files at once, in any order and with any names.
const KINDS = {
  outlets: { title: "Точки", file: "outlets.csv", need: ["outlet_id", "type", "district", "locality"], nice: ["area_m2", "is_key_account", "rep_id"] },
  shipments: { title: "Продажи", file: "shipments_monthly.csv", need: ["outlet_id", "sku_id", "units"], nice: ["month", "date"] },
  reps: { title: "ТП", file: "reps.csv", need: ["rep_id", "rep_name"], nice: ["supervisor_id"], optional: true },
};
const kindOf = (cols) => cols.includes("rep_name") ? "reps" : cols.includes("sku_id") && cols.includes("units") ? "shipments" : cols.includes("type") ? "outlets" : null;
const SAMPLE = ["outlets.csv", "shipments_monthly.csv", "reps.csv"];

function toCsv(rows) {
  const cols = ["rep_id", "outlet_id", "sku_id", "name", "units", "amount_kzt", "chance", "reason"];
  return "﻿" + [cols.join(","), ...rows.map((r) => cols.map((c) => `"${String(r[c]).replace(/"/g, '""')}"`).join(","))].join("\n");
}

export default function UploadTab() {
  const [files, setFiles] = useState({});
  const [res, setRes] = useState(null);
  const [busy, setBusy] = useState(0);
  const [err, setErr] = useState("");
  const [view, setView] = useState("plan");
  const [open, setOpen] = useState(null);
  const [over, setOver] = useState(false);
  const input = useRef();
  const add = async (list) => {
    setErr(""); const next = { ...files }; const unknown = [];
    for (const f of list) {
      const rows = parseCsv(await f.text()); const cols = Object.keys(rows[0] ?? {}); const k = kindOf(cols);
      if (k) next[k] = { name: f.name, rows, cols }; else unknown.push(f.name);
    }
    setFiles(next); setRes(null);
    if (unknown.length) setErr(`Не понял, что это за файл: ${unknown.join(", ")}. Нужны колонки как в кейсе.`);
  };
  const ready = files.outlets && files.shipments && KINDS.outlets.need.every((c) => files.outlets.cols.includes(c))
    && KINDS.shipments.need.every((c) => files.shipments.cols.includes(c)) && (files.shipments.cols.includes("month") || files.shipments.cols.includes("date"));
  const run = async (src = files) => {
    setErr(""); setRes(null); setOpen(null); setBusy(0.01);
    try { const r = await analyze({ outlets: src.outlets.rows, shipments: src.shipments.rows, reps: src.reps?.rows }, setBusy); setRes(r); setView("plan"); if (innerWidth < 700) setTimeout(() => document.querySelector(".upload2 .right")?.scrollIntoView({ behavior: "smooth" }), 50); }
    catch (e) { setErr(e.message); } finally { setBusy(0); }
  };
  const sample = async () => {
    const got = {};
    for (const f of SAMPLE) { const rows = parseCsv(await (await fetch(`sample/${f}`)).text()); got[kindOf(Object.keys(rows[0]))] = { name: f, rows, cols: Object.keys(rows[0]) }; }
    setFiles(got); run(got);
  };
  const download = () => { const a = document.createElement("a"); a.href = URL.createObjectURL(new Blob([toCsv(res.plan)], { type: "text/csv" })); a.download = "plan.csv"; a.click(); };
  const total = res?.plan.reduce((a, p) => a + p.amount_kzt, 0) ?? 0;
  const frozen = res?.dead.reduce((a, d) => a + d.frozen, 0) ?? 0;
  const plan = res ? res.plan.slice().sort((a, b) => b.amount_kzt - a.amount_kzt) : [];

  return (
    <div className="screen upload2">
      <section className="col left">
        <h2>Свои данные</h2>
        <p className="hint">Пересчитайте план на своих продажах. Файлы остаются у вас в браузере, на сервер ничего не уходит.</p>
        <div className={"drop" + (over ? " over" : "")} onClick={() => input.current.click()}
          onDragOver={(e) => { e.preventDefault(); setOver(true); }} onDragLeave={() => setOver(false)}
          onDrop={(e) => { e.preventDefault(); setOver(false); add([...e.dataTransfer.files]); }}>
          <svg viewBox="0 0 24 24" aria-hidden="true"><path d="M12 16V4M7 9l5-5 5 5M4 20h16" /></svg>
          <b>Перетащите CSV-файлы сюда</b><small>или нажмите, чтобы выбрать. Можно все сразу, сайт сам поймёт, где какой.</small>
          <input ref={input} type="file" multiple accept=".csv,text/csv" hidden onChange={(e) => add([...e.target.files])} />
        </div>
        <div className="slots">{Object.entries(KINDS).map(([k, v]) => {
          const f = files[k], miss = f ? v.need.filter((c) => !f.cols.includes(c)) : [];
          return (
            <div key={k} className={"slot " + (!f ? "empty" : miss.length ? "bad" : "ok")}>
              <i>{!f ? (v.optional ? "–" : "1") : miss.length ? "!" : "✓"}</i>
              <div><b>{v.title}</b> <small className="muted">{f ? f.name : v.file}{v.optional ? " · можно без него" : ""}</small>
                <small>{!f ? `колонки: ${v.need.join(", ")}` : miss.length ? `нет колонок: ${miss.join(", ")}` : `${fmt(f.rows.length)} строк, колонки на месте`}</small></div>
            </div>);
        })}</div>
        <button className="go" disabled={!ready || !!busy} onClick={() => run()}>{busy ? `Считаю… ${Math.round(busy * 100)}%` : "Посчитать план"}</button>
        {busy > 0 && <div className="meter wide"><i style={{ width: `${busy * 100}%` }} /></div>}
        {err && <p className="error">{err}</p>}
        <div className="testbox">
          <b>Нет своих файлов?</b>
          <p className="mini muted">Тестовый набор: 300 точек и 3 ТП из данных кейса, продажи за 12 месяцев.</p>
          <div className="row"><button onClick={sample} disabled={!!busy}>Запустить пример</button>
            {SAMPLE.map((f) => <a key={f} href={`sample/${f}`} download>{f}</a>)}</div>
        </div>
      </section>

      <section className="col right">
        {!res ? (
          <div className="empty">
            <h3>Как это работает</h3>
            <ol>
              <li><b>Загрузите точки и продажи</b> в формате кейса. Товары из справочника S01–S40.</li>
              <li><b>Модель смотрит</b>, что каждая точка уже берёт, и оценивает все пустые полки.</li>
              <li><b>Получаете план</b>: 15 постановок на ТП с шансом продажи и причиной, сводку команды и список «не возить».</li>
            </ol>
            <p className="mini muted">Модель обучена на 3 000 точках кейса и здесь не переобучается. Деньги по правилу кейса: месяц продаж или минус партия, если она не уходит за 2 месяца.</p>
          </div>
        ) : <>
          <div className="kpis five">
            <div><small>Точек</small><b>{fmt(res.shops)}</b><span>данные по {res.months}</span></div>
            <div><small>Уже продают</small><b>{fmt(res.currentKzt / 1e6)} млн ₸</b><span>в месяц</span></div>
            <div className="accent"><small>Новинки в месяц</small><b>+{(total / 1e6).toFixed(1).replace(".", ",")} млн ₸</b><span>{res.plan.length} в месяц</span></div>
            <div><small>Не возить</small><b>{fmt(res.dead.length)}</b><span>пар точка × товар</span></div>
            <div><small>Заморожено</small><b>{fmt(frozen / 1e6)} млн ₸</b><span>в этих партиях</span></div>
          </div>
          <div className="bar2">
            <div className="seg">{[["plan", `План · ${res.plan.length}`], ["team", `Команда · ${res.reps.length}`], ["dead", `Не возить · ${res.dead.length}`], ["check", `Данные${res.warn.length ? " · " + res.warn.length : " ✓"}`]].map(([k, l]) => (
              <button key={k} className={view === k ? "on" : ""} onClick={() => setView(k)}>{l}</button>))}</div>
            <button className="dl" onClick={download}>Скачать план CSV</button>
          </div>
          <div className="pane">
            {view === "plan" && <div className="tbl"><div className="tr th p"><span>Товар</span><span>Точка</span><span>ТП</span><span>Шт./мес</span><span>₸ в месяц</span><span>Шанс</span></div>
              <div className="tbody">{plan.map((p) => { const k = p.outlet_id + p.sku_id; return (
                <div key={k} className={"tr p pick" + (open === k ? " on" : "")} onClick={() => setOpen(open === k ? null : k)}>
                  <span className="c-name"><b>{p.name}</b></span><span className="c-shop">{p.outlet_id}</span><span className="c-rep">{p.rep_id}</span><span className="c-units">{Math.round(p.units)} шт.</span><span className="c-kzt">+{fmt(p.amount_kzt)} ₸</span><span className="c-ch"><Chance p={p.chance} short /></span>
                  {open === k && <p className="reason">{p.reason}</p>}
                </div>); })}</div></div>}
            {view === "team" && <div className="tbl"><div className="tr th t"><span>ТП</span><span>План, ₸ в месяц</span><span>Новых</span><span>Не возить</span></div>
              <div className="tbody">{res.reps.map((r) => <div key={r.rep_id} className="tr t"><span><b>{r.rep_name}</b> <small className="muted">{r.rep_id}</small></span><span>+{fmt(r.kzt)}</span><span>{r.count}</span><span>{r.dead}</span></div>)}</div></div>}
            {view === "dead" && <div className="rows scroll">{res.dead.slice(0, 60).map((d) => <div key={d.outlet_id + d.sku_id} className="line no"><div><div className="nm">{d.name} <span className="muted">в {d.outlet_id}, {d.rep_id}</span></div><div className="mini muted">{d.reason}</div></div></div>)}</div>}
            {view === "check" && <div className="checklist">
              <p>✓ Точек: {fmt(res.shops)}, продажи до {res.months}.</p>
              <p>✓ План: до 15 постановок на ТП, в обычную точку не больше 3 новинок, в сети без ограничения.</p>
              {res.warn.length ? res.warn.map((w) => <p key={w} className="warn">! {w}.</p>) : <p>✓ Все типы точек, районы и товары знакомы модели.</p>}
            </div>}
          </div>
        </>}
      </section>
    </div>
  );
}
