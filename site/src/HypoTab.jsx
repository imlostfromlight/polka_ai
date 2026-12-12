import { rows, Bars } from "./findings.jsx";

// Г1–Г8 from HYPOTHESES.md: the verdict as the team states it, the evidence straight from the repo's check
const LIST = [
  ["Г1", "Меньше постановок, но точнее", "surer_plan", "да"],
  ["Г2", "Делить точки по покупателям", "buyer_labels", "частично"],
  ["Г3", "Ожидания по новинкам завышены", "overestimate", "да"],
  ["Г4", "Новинке нужен разгон", "slow_start", "нет"],
  ["Г5", "Начинать с крупных форматов", "big_formats", "частично"],
  ["Г6", "Свой ритм заказов у каждого товара", "own_rhythm", "нет"],
  ["Г7", "Новинка не отнимает продажи у соседних", "cannibalisation", "да"],
  ["Г8", "Район = достаток", "rich_districts", "частично"],
];

export default function HypoTab({ meta }) {
  const F = meta.findings;
  const groups = rows(F.even_accuracy).filter((r) => r["срез"] === "group").sort((a, b) => a["наше"] - b["наше"]);
  const count = (v) => LIST.filter((x) => x[3] === v).length;
  return (
    <div className="screen hypo">
      <section className="col">
        <h2>8 гипотез: {count("да")} да, {count("частично")} частично, {count("нет")} нет</h2>
        <div className="hgrid">{LIST.map(([id, claim, key, v]) => (
          <div key={id} className={"hcard " + { "да": "yes", "частично": "part", "нет": "no" }[v]}>
            <div className="htop"><b>{id}</b><em>{v}</em></div>
            <div className="nm">{claim}</div>
            <p className="mini muted">{F[key]?.evidence}</p>
          </div>))}</div>
      </section>
      <section className="card2">
        <h2>Где модель ошибается</h2>
        <p className="hint">Ошибка прогноза по группам товаров, во сколько раз. Меньше значит лучше.</p>
        <Bars items={groups.map((r) => [r["значение"], r["наше"]])} max={2} digits={2} unit="×" hi={(n) => n.startsWith("Корма")} />
        <p className="mini muted">У базового решения те же группы: {groups.map((r) => `${r["значение"].split(" ")[0].toLowerCase()} ${r["базовое"].toFixed(2).replace(".", ",")}`).join(", ")}.</p>
        <h3 className="sub">Слабые места</h3>
        <ul className="weak">
          <li>Корма хуже всего: по соку и шоколаду не видно, живут ли рядом хозяева животных. {F.biggest_misses?.evidence}.</li>
          <li>Сети проверены мало: в парах с ответом их всего {rows(F.even_accuracy).find((r) => r["значение"] === "сеть")?.["пар"]}.</li>
          <li>Новые точки: {F.new_shops?.evidence}.</li>
        </ul>
      </section>
    </div>
  );
}
