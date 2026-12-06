@echo off
chcp 65001 >nul
title Flow Deck - 방화벽 허용
net session >nul 2>nul
if errorlevel 1 (
  echo 관리자 권한으로 실행해 주세요.  ^(마우스 우클릭 - 관리자 권한으로 실행^)
  pause
  exit /b 1
)
netsh advfirewall firewall delete rule name="FlowDeck 8765" >nul 2>nul
netsh advfirewall firewall add rule name="FlowDeck 8765" dir=in action=allow protocol=TCP localport=8765
echo.
echo 8765 포트 인바운드 허용 완료.
pause
