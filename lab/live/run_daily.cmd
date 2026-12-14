@echo off
cd /d "%~dp0..\.."
set PYTHONIOENCODING=utf-8
.venv\Scripts\python.exe -m lab.live.daily >> research\live\run.log 2>&1
