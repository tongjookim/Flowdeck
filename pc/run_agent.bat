@echo off
chcp 65001 >nul
title Flow Deck PC Agent
cd /d "%~dp0"
where python >nul 2>nul
if errorlevel 1 (
  echo Python 이 설치되어 있지 않습니다.
  echo https://www.python.org/downloads/ 에서 설치하세요.
  pause
  exit /b 1
)
python "%~dp0pc_agent.py" %*
pause
