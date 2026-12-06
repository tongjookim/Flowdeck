#!/bin/bash
# Flow Deck Mac Agent — launchd 등록 해제
LABEL="kr.co.su_wan.streamdeck"
PLIST="$HOME/Library/LaunchAgents/$LABEL.plist"

if [ -f "$PLIST" ]; then
  launchctl unload "$PLIST" 2>/dev/null || true
  rm -f "$PLIST"
  echo "해제 완료: $PLIST"
else
  echo "등록된 서비스가 없습니다."
fi

launchctl list | grep "$LABEL" || true
