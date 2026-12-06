@echo off
rem Flow Deck Manager (Windows) 실행
cd /d "%~dp0"
set "PYW=pythonw.exe"
where pythonw.exe >nul 2>nul || set "PYW=python.exe"
start "" "%PYW%" "%~dp0deck_manager.pyw"
