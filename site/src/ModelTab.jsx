import { rows, num } from "./findings.jsx";
// Numbers: honest check on val_pairs (5 folds by shop, 5 repeats), error = exp(mean |ln(1+forecast) - ln(1+fact)|).
// Computed with `python -m metrix compare` and the team's comparison page.
const STEPS = [
  ["Стартовое решение организаторов", 2.609, "медиана по типу точки, неудачные постановки выброшены"],
  ["Вернули неудачные постановки", 1.952, "товар с одной отгрузкой это результат, а не мусор"],
  ["Поправка на перекос выбора", 1.762, "Ridge на парах с ответом: в новых точках продают меньше"],
  ["Голоса товаров вместо медианы", 1.632, "каждый товар точки голосует за новый"],
  ["Голоса товаров + поправка", 1.575, "наша основная модель"],
  ["Готовый ИИ поверх нашей модели", 1.58, "TabPFN получил наш прогноз и не улучшил его (RESEARCH.md)"],
];
// methods of the repo (python -m metrix compare) plus two from RESEARCH.md that need extra libraries
const NAMES = { area: "Медиана по площади", starter: "Стартовое + поправка", type: "Медиана по типу точки", level_official: "Уровень по группе товаров",
  clusters: "Кластеры похожих точек", recommender: "Как в Netflix (разложение таблицы)", neighbours: "kNN: похожие точки", level_buyers: "Уровень по типу покупателя", votes: "Голоса товаров + поправка" };
const EXTRA = [["Готовый ИИ (TabPFN)", 1.69], ["Своя нейросеть (AutoRec)", 1.6]];
const MAX = 2.7;
const w = (v) => `${((v - 1) / (MAX - 1)) * 100}%`;
const f = (v) => v.toFixed(v * 1000 % 10 ? 3 : 2).replace(".", ",");

export default function ModelTab({ meta }) {
  const pv = rows(meta.findings.plan_value), base = pv[0], ours = pv[1];
  const fresh = meta.totals.fresh, current = meta.totals.current;
  const MODELS = [...meta.methods.map((m) => [NAMES[m["метод"]] ?? m["метод"], m["ошибка с поправкой"], m["метод"] === "votes" ? "ours" : ""]), ...EXTRA]
    .sort((a, b) => b[1] - a[1]);
  return (
    <div className="screen model">
      {ours && <section className="ba">
        <div><small>Неудачных постановок</small><b>{Math.round(base["неудачных, %"])}% → {Math.round(ours["неудачных, %"])}%</b><span>по {ours["постановок"] / 30} лучших мест на ТП: базовый выбор против нашего</span></div>
        <div className="good"><small>Деньги по правилу кейса</small><b>{num(base["млн ₸"])} → {num(ours["млн ₸"])} млн ₸</b><span>те же {ours["постановок"]} визитов, проверка на парах с ответом</span></div>
        <div><small>План на месяц</small><b>+{Math.round(fresh / 1e6)} млн ₸</b><span>ждём от {meta.totals.placements} новинок, это +{Math.round((fresh / current) * 100)}% к тому, что есть</span></div>
        <p className="foot">Числа из проверки plan_value в репозитории: каждую точку оценивала модель, которая не видела её ответов. Идеальный выбор дал бы {num(pv[2]["млн ₸"])} млн ₸. 51 млн это прогноз продаж, а не прибыль.</p>
      </section>}
      <section className="card2">
        <h2>Как падала ошибка после каждого шага</h2>
        <p className="hint">Во сколько раз в среднем прогноз отличается от факта на 2 000 проверочных пар. 1,0 значит идеально, <b>меньше значит лучше</b>.</p>
        <div className="steps2">{STEPS.map(([name, v, why], i) => {
          const drop = i ? Math.round((1 - v / STEPS[i - 1][1]) * 100) : null;
          return (
            <div key={name} className={"st" + (i === 4 ? " ours" : i === 0 ? " base" : "")} title={`${name}: ${f(v)}×. ${why}`}>
              <div className="lbl"><b>{i + 1}. {name}</b><small>{why}</small></div>
              <div className="track"><i style={{ width: w(v) }} /></div>
              <div className="val"><b>{f(v)}×</b>{drop != null && <small className={drop > 0.5 ? "down" : ""}>{drop > 0.5 ? `−${drop}%` : "≈ 0%"}</small>}</div>
            </div>);
        })}</div>
        <p className="foot">Итог: ошибка упала с 2,61 до 1,575 раза. Готовый ИИ поверх нашей модели ничего не добавил, поэтому оставили свою: она объясняет каждую рекомендацию.</p>
      </section>
      <section className="card2">
        <h2>Сравнение моделей</h2>
        <p className="hint">Все модели с одной поправкой и на одних и тех же 2 000 парах. <b>Меньше значит лучше</b>. Разница меньше 0,02 это шум.</p>
        <div className="bars2">{MODELS.map(([name, v, k]) => (
          <div key={name} className={"br" + (k ? " ours" : "")} title={`${name}: ${f(v)}×`}>
            <span>{name}</span><div className="track"><i style={{ width: w(v) }} /></div><b>{f(v)}×</b>
          </div>))}
          <div className="br base"><span>Стартовое решение без поправки</span><div className="track"><i style={{ width: w(2.609) }} /></div><b>2,61×</b></div>
        </div>
        <p className="foot">Голоса товаров лучше всех. TabPFN и AutoRec взяты из RESEARCH.md, остальные считает <code>python -m metrix compare</code>.</p>
      </section>
    </div>
  );
}
