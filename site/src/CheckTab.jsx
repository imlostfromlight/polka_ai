import { rows, problem, Bars, num } from "./findings.jsx";

export default function CheckTab({ meta }) {
  const F = meta.findings, p = problem(F);
  const over = rows(F.overestimate), replay = rows(F.replay), dead = rows(F.dead_stock), types = rows(F.big_formats);
  return (
    <div className="screen checks">
      <section className="ba four">
        <div><small>Проблема</small><b>{p.fail}%</b><span>новых постановок остались без второго заказа</span></div>
        <div><small>Заморожено в первых завозах</small><b>{num(p.frozen)} млн ₸</b><span>товар лежит там, где его не берут</span></div>
        <div><small>Ожидания завышены</small><b>в {num(F.overestimate.evidence.match(/в ([\d.]+) раза/)?.[1] ?? 0)} раза</b><span>новинка продаёт меньше, чем ждут по похожим точкам</span></div>
        <div className="good"><small>Заранее видно провал</small><b>{Math.round(replay[0]?.failed * 100)}% → {Math.round(replay[4]?.failed * 100)}%</b><span>неудач в худшей и лучшей пятой части</span></div>
      </section>
      <section className="card2">
        <h2>Ловушка: прошлый успех обманывает</h2>
        <p className="hint">Во сколько раз обычный расчёт по точкам, где товар уже стоит, завышает продажи новинки. Наш прогноз это уже учитывает.</p>
        <Bars items={over.map((r) => [r.group, r["завышено, раз"]])} digits={1} unit="×" hi={(n) => n.startsWith("Корма")} />
        <h3 className="sub">Без второго заказа по типу точки</h3>
        <Bars items={types.map((r) => [r.type, r["без второго заказа, %"]])} max={100} unit="%" hi={(n) => n === "кафе" || n === "киоск"} />
      </section>
      <section className="card2">
        <h2>Проверка на прошлом</h2>
        <p className="hint">Модель видела заказы только до 30 июня. Оценили {replay.reduce((a, r) => a + r.placements, 0).toLocaleString("ru-RU")} постановок, которые ТП сделали потом, и разложили их от худшей оценки к лучшей.</p>
        <Bars items={replay.map((r, i) => [["Худшая пятая", "Вторая", "Третья", "Четвёртая", "Лучшая пятая"][i], r.failed * 100])} max={100} unit="%" hi={(_, i) => i === 4} />
        <p className="mini muted">Доля постановок без второго заказа. {F.replay.evidence.split(";").slice(1).map((x) => x.trim().replace(/^./, (c) => c.toUpperCase())).join(". ")}.</p>
        <h3 className="sub">Стоп-правило «куда не возить»</h3>
        <Bars items={dead.slice(0, 2).map((r) => [r["правило"].replace(" (базовое)", "").replace(" (наше)", ""), r["ошибок, %"]])} max={100} digits={1} unit="%" hi={(_, i) => i === 1} />
        <p className="foot">Ошибка правила: магазин потом всё-таки заказал товар снова. Наше правило: один завоз и больше 8 недель тишины.</p>
      </section>
    </div>
  );
}
