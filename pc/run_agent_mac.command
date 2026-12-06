#!/bin/bash
# Flow Deck PC Agent (macOS) 실행 스크립트
# Finder 에서 더블클릭하면 실행됩니다.
cd "$(dirname "$0")" || exit 1

PY=""
for c in python3 python /usr/bin/python3 /opt/homebrew/bin/python3; do
  if command -v "$c" >/dev/null 2>&1; then PY="$c"; break; fi
done

if [ -z "$PY" ]; then
  echo "Python 3 이 설치되어 있지 않습니다."
  echo "https://www.python.org/downloads/ 또는  brew install python3"
  echo
  read -r -p "아무 키나 눌러 닫기... " _
  exit 1
fi

echo "Python: $($PY --version)"
echo
"$PY" "$(dirname "$0")/pc_agent_mac.py" "$@"
echo
read -r -p "아무 키나 눌러 닫기... " _
