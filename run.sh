#!/usr/bin/env bash
# One command on Mac or Linux: ./run.sh  (or ./run.sh path/to/data)
set -e
cd "$(dirname "$0")"
DATA="${1:-data}"
if [ ! -f "$DATA/shipments.csv" ]; then
  echo "Нет файлов кейса в папке '$DATA'. Положите папку data/ из архива кейса рядом с этим скриптом."
  exit 1
fi
PY="$(command -v python3.12 || command -v python3 || true)"
if [ -z "$PY" ]; then
  echo "Не найден Python. Установите Python 3.12: https://www.python.org/downloads/"
  exit 1
fi
echo "Python: $("$PY" --version)"
[ -d .venv ] || "$PY" -m venv .venv
.venv/bin/python -m pip install -q --disable-pip-version-check -r requirements.txt
.venv/bin/python -m metrix --data "$DATA"
.venv/bin/python verify.py
