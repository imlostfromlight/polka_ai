@echo off
rem One command on Windows: run.bat  (or run.bat path\to\data)
chcp 65001 >nul
set PYTHONUTF8=1
cd /d "%~dp0"
set "DATA=%~1"
if "%DATA%"=="" set "DATA=data"
if not exist "%DATA%\shipments.csv" (
  echo Нет файлов кейса в папке "%DATA%". Положите папку data из архива кейса рядом с этим файлом.
  exit /b 1
)
set "PY="
py -3.12 --version >nul 2>&1 && set "PY=py -3.12"
if not defined PY python --version >nul 2>&1 && set "PY=python"
if not defined PY (
  echo Не найден Python. Установите Python 3.12 с https://www.python.org/downloads/ и отметьте "Add python.exe to PATH".
  exit /b 1
)
%PY% --version
if not exist .venv %PY% -m venv .venv || exit /b 1
.venv\Scripts\python -m pip install -q --disable-pip-version-check -r requirements.txt || exit /b 1
.venv\Scripts\python -m metrix --data "%DATA%" || exit /b 1
.venv\Scripts\python verify.py
pause
