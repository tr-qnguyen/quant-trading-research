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
echo  5  Check the L2 recorder
echo  0  Exit
echo =================================
choice /c 123450 /n /m "Press a key: "
if errorlevel 6 exit /b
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
:l2
.venv\Scripts\python.exe -m lab.data.l2_recorder --status
pause
goto menu
