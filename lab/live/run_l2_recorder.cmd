@echo off
rem Records Binance BTCUSDT order book diffs into data\raw\binance_l2 (article 14). Keep this running.
cd /d "%~dp0..\.."
.venv\Scripts\python.exe -m lab.data.l2_recorder --symbol BTCUSDT >> data\raw\binance_l2\recorder.log 2>&1
