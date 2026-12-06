@echo off
rem Flow Deck PC Agent (service) — 콘솔 없는 pythonw 사용으로 Ctrl+C 종료 방지
cd /d "%~dp0"

set "PYW=pythonw.exe"
where pythonw.exe >nul 2>nul || set "PYW=python.exe"

:loop
echo [%date% %time%] starting agent >> "%~dp0agent.log"
"%PYW%" -u "%~dp0pc_agent.py" --port 8765 >> "%~dp0agent.log" 2>&1
echo [%date% %time%] agent exited, restarting in 5s >> "%~dp0agent.log"
ping -n 6 127.0.0.1 >nul 2>&1
goto loop
