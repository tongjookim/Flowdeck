#!/bin/bash
# Flow Deck Mac Agent — launchd 자동 실행 등록 (cron 대신 권장)
# 로그인 시 자동 시작 + 비정상 종료 시 자동 재시작(KeepAlive)
set -e

DIR="$(cd "$(dirname "$0")" && pwd)"
LABEL="kr.co.su_wan.streamdeck"
PLIST="$HOME/Library/LaunchAgents/$LABEL.plist"
LOGDIR="$HOME/Library/Logs"

PY="$(command -v python3 || true)"
if [ -z "$PY" ]; then PY="$(command -v python || true)"; fi
if [ -z "$PY" ]; then
  echo "Python 3 를 찾을 수 없습니다. (brew install python3)"
  exit 1
fi

mkdir -p "$HOME/Library/LaunchAgents" "$LOGDIR"

# 기존 등록 해제 (없으면 무시)
launchctl unload "$PLIST" 2>/dev/null || true

cat > "$PLIST" <<EOF
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0">
<dict>
    <key>Label</key>
    <string>$LABEL</string>
    <key>ProgramArguments</key>
    <array>
        <string>$PY</string>
        <string>$DIR/pc_agent_mac.py</string>
        <string>--port</string>
        <string>8765</string>
    </array>
    <key>WorkingDirectory</key>
    <string>$DIR</string>
    <key>RunAtLoad</key>
    <true/>
    <key>KeepAlive</key>
    <true/>
    <key>StandardOutPath</key>
    <string>$LOGDIR/streamdeck-agent.log</string>
    <key>StandardErrorPath</key>
    <string>$LOGDIR/streamdeck-agent.log</string>
</dict>
</plist>
EOF

launchctl load "$PLIST"

echo "=================================================="
echo " 등록 완료: $PLIST"
echo " Python  : $PY"
echo " 로그    : $LOGDIR/streamdeck-agent.log"
echo "=================================================="
echo " 상태 확인 : launchctl list | grep $LABEL"
echo " 로그 보기 : tail -f $LOGDIR/streamdeck-agent.log"
echo " 즉시 중지 : launchctl unload $PLIST"
echo " 삭제      : ./uninstall_mac_service.sh"
echo
echo " ⚠️  시스템 설정 > 개인 정보 보호 및 보안 > 손쉬운 사용 에서"
echo "    Terminal / iTerm / Python 을 허용해야 단축키가 동작합니다."
echo

# 상태 출력
launchctl list | grep "$LABEL" || true
