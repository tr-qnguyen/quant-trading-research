@echo off
rem One entry point for the live tools. Desktop\Trading.cmd and the taskbar icon call this file.
rem Main screen: what is used while trading. M opens the tools used weekly or rarely.
cd /d "%~dp0..\.."
set PYTHONIOENCODING=utf-8
:menu
cls
echo ============ TRADING ============
echo  1  Market State Board (rebuild + open)
echo  2  Paper: paste the plan copied from the Board
echo  3  Paper: close or cancel a trade now
echo  4  Paper: settle trades + score
echo ---------------------------------
echo  H  Guide + checklist
echo  K  Study guide
echo  M  More tools
echo  0  Exit
echo =================================
choice /c 1234HKM0 /n /m "Press a key: "
if errorlevel 8 exit /b
if errorlevel 7 goto more
if errorlevel 6 goto study
if errorlevel 5 goto guide
if errorlevel 4 goto psettle
if errorlevel 3 goto pclose
if errorlevel 2 goto padd
.venv\Scripts\python.exe -m lab.live.board
pause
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
:guide
start "" notepad "research\journal\HUONG_DAN.md"
goto menu
:study
.venv\Scripts\python.exe -m lab.live.study_page
goto menu
:more
cls
echo ========== MORE TOOLS ===========
echo  1  Pre-session report (browser)
echo  2  Real-trade journal (Excel)
echo  3  Score the real-trade journal
echo  4  Collector health (L2, liquidations, OI, funding, disk)
echo  5  Weekly data check (L2 coverage, ~4 min per new day)
echo  0  Back
echo =================================
choice /c 123450 /n /m "Press a key: "
if errorlevel 6 goto menu
if errorlevel 5 goto weekly
if errorlevel 4 goto l2
if errorlevel 3 goto score
if errorlevel 2 goto journal
.venv\Scripts\python.exe -m research.phase3.dashboard
.venv\Scripts\python.exe -m lab.live.presession
pause
goto more
:journal
.venv\Scripts\python.exe -c "from lab.live.journal import ensure_template; ensure_template()"
start "" "research\journal\trade_journal.csv"
goto more
:score
.venv\Scripts\python.exe -m lab.live.journal
pause
goto more
:l2
.venv\Scripts\python.exe -m lab.data.l2_recorder --status
.venv\Scripts\python.exe -m lab.data.collector_health
start "" notepad "research\data_quality\collector_health.md"
pause
goto more
:weekly
.venv\Scripts\python.exe -m research.data_quality.l2_coverage
start "" notepad "research\data_quality\l2_coverage.md"
pause
goto more
