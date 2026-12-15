@echo off
rem One entry point for the live tools. Desktop\Trading.cmd calls this file.
cd /d "%~dp0..\.."
set PYTHONIOENCODING=utf-8
:menu
cls
echo ============ TRADING ============
echo  1  Pre-session report (browser)
echo  2  Open trade journal (Excel)
echo  3  Score the journal
echo  4  Guide + checklist
echo  5  Collector health (L2, liquidations, OI, funding, disk)
echo  6  Market State Board (BTC, browser)
echo  7  Paper: paste the copied plan into the journal
echo  8  Paper: close a trade now
echo  9  Paper: settle trades + score
echo  W  Weekly data check (L2 coverage report, ~4 min per new day)
echo  0  Exit
echo =================================
choice /c 1234567890W /n /m "Press a key: "
if errorlevel 11 goto weekly
if errorlevel 10 exit /b
if errorlevel 9 goto psettle
if errorlevel 8 goto pclose
if errorlevel 7 goto padd
if errorlevel 6 goto board
if errorlevel 5 goto l2
if errorlevel 4 goto guide
if errorlevel 3 goto score
if errorlevel 2 goto journal
.venv\Scripts\python.exe -m research.phase3.dashboard
.venv\Scripts\python.exe -m lab.live.presession
pause
goto menu
:journal
.venv\Scripts\python.exe -c "from lab.live.journal import ensure_template; ensure_template()"
start "" "research\journal\trade_journal.csv"
goto menu
:score
.venv\Scripts\python.exe -m lab.live.journal
pause
goto menu
:guide
start "" notepad "research\journal\HUONG_DAN.md"
goto menu
:padd
.venv\Scripts\python.exe -m lab.live.paper add
pause
goto menu
:pclose
set /p PID="Paper trade id (e.g. P0003): "
.venv\Scripts\python.exe -m lab.live.paper close %PID%
pause
goto menu
:psettle
.venv\Scripts\python.exe -m lab.live.paper settle
pause
goto menu
:board
.venv\Scripts\python.exe -m lab.live.board
pause
goto menu
:l2
.venv\Scripts\python.exe -m lab.data.l2_recorder --status
.venv\Scripts\python.exe -m lab.data.collector_health
start "" notepad "research\data_quality\collector_health.md"
pause
goto menu
:weekly
.venv\Scripts\python.exe -m research.data_quality.l2_coverage
start "" notepad "research\data_quality\l2_coverage.md"
pause
goto menu
