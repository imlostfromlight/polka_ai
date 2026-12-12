# Кейс metrix: куда поставить товар и сколько он продаст

Решение прогнозирует продажи нового товара в точке, делит точки на категории и собирает план на месяц для каждого ТП. Как это работает и где ошибается, описано в [method.md](method.md).

## Запуск

Нужен **Python 3.12**. Версии библиотек закреплены в `requirements.txt`.

```bash
python3.12 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
python -m metrix
```

Перед запуском положите папку `data/` из архива кейса в корень репозитория. Другой путь задаётся в одном месте, `DATA` в `metrix/config.py`, или при запуске: `python -m metrix --data путь/к/data`.

Первый запуск после установки занимает до двух минут, следующие несколько секунд. В `submission/` появятся `categories.csv`, `forecast.csv`, `plan.csv` и `method.md`. Повторный запуск даёт тот же ответ.

## Архив для таблицы результатов

В архиве только три файла, в названии номер команды:

```bash
cd submission
zip ../team-НОМЕР.zip categories.csv forecast.csv plan.csv
```

## Презентация

Слайды лежат в [presentation/](presentation/). На втором слайде видео о проблеме. В заметках к каждому слайду написано, что говорить и что за этим стоит.

## Остальные команды

| Команда | Что делает |
|---|---|
| `python -m metrix compare` | сравнивает все методы прогноза |
| `python -m metrix hypotheses` | проверяет все гипотезы |
| `python -m metrix hypotheses combo_kids replay` | проверяет только выбранные |
| `python -m metrix report` | пишет в `report/` сравнение методов, гипотезы, портреты категорий и сводку по руководителям |

## Как устроен код

```
metrix/
  data, cleaning, season, pairs, history   данные: загрузка, чистка, сезон, продажи пары
  methods/                                 методы прогноза, у всех один вид
  correction                               поправка по парам с ответом
  categories, money, plan, reasons         категории и план ТП
  pipeline, submission                     сборка ответа и проверка правил кейса
  hypotheses/                              гипотезы, у всех один вид
tests/                                     тесты на маленьком придуманном мире
```

## Как проверить новую гипотезу

Гипотезы команды и что из них вышло собраны в [HYPOTHESES.md](HYPOTHESES.md). Какие методы прогноза мы пробовали и почему оставили этот, написано в [RESEARCH.md](RESEARCH.md).

Создайте файл в `metrix/hypotheses/`, затем импортируйте класс в `metrix/hypotheses/registry.py` и добавьте в список. В `lab` уже есть данные, история, готовое решение и честные прогнозы.

```python
from dataclasses import dataclass

from metrix.hypotheses.base import Finding, Lab, Verdict


@dataclass(frozen=True)
class VillageDrinksLess:
    key: str = "village_energy"
    claim: str = "В селе энергетики продаются хуже, чем в городе"

    def check(self, lab: Lab) -> Finding:
        pairs = lab.history.pairs.merge(lab.dataset.outlets[["outlet_id", "locality"]], on="outlet_id")
        sales = pairs[pairs["sku_id"] == "S19"].groupby("locality")["target_rate"].median()
        verdict = Verdict.YES if sales["село"] < sales["город"] else Verdict.NO
        return Finding(verdict, f"медиана в селе {sales['село']:.0f} шт., в городе {sales['город']:.0f}")
```

Готовые шаблоны, для которых хватит одной строки в `registry.py`:

- `Combo("ключ", "утверждение", "S24", "S15")` проверяет, лучше ли живёт второй товар там, где хорошо берут первый.
- `BetterMethod("ключ", "утверждение", "votes", "type")` проверяет, точнее ли один метод другого.

Новый метод прогноза добавляется так же: файл в `metrix/methods/` и строка в `metrix/methods/registry.py`. После этого он сам появится в `compare`.

## Тесты

```bash
pip install -r requirements-dev.txt
python -m pytest
```
