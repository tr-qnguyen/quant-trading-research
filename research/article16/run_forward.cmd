@echo off
cd /d "%~dp0..\.."
set PYTHONIOENCODING=utf-8
if not exist research\article16\output mkdir research\article16\output
.venv\Scripts\python.exe -m research.article16.forward >> research\article16\output\forward_run.log 2>&1
