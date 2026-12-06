#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Flow Deck PC Agent for macOS
------------------------------
태블릿의 Flow Deck 앱에서 보내는 명령을 Mac 에서 실행합니다.
Python 3 표준 라이브러리만 사용합니다. (pip / PyObjC 불필요)

사용법:
    python3 pc_agent_mac.py
    python3 pc_agent_mac.py --port 8765 --token 1234
    python3 pc_agent_mac.py --no-cmd        # cmd 액션 비활성화
    python3 pc_agent_mac.py --dry-run       # 실제 실행 대신 AppleScript 출력

동작:
    GET  /ping    -> {"ok": true, ...}
    POST /action  -> {"type": "hotkey|media|app|text|cmd", "value": "..."}

권한 (최초 1회):
    시스템 설정 > 개인 정보 보호 및 보안 > 손쉬운 사용
    -> Terminal / iTerm / Python (실행한 앱)을 허용
    단축키·텍스트 입력은 macOS 의 'System Events' 를 쓰므로 이 권한이 필요합니다.
"""

import argparse
import json
import os
import platform
import socket
import subprocess
import sys
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

IS_MAC = sys.platform == "darwin"

# --------------------------------------------------------------------------
# 공통 유틸
# --------------------------------------------------------------------------
DRY_RUN = False


def _run(args, **kw):
    if DRY_RUN:
        print("  [dry-run] $", " ".join(str(a) for a in args))
        return ""
    return subprocess.run(args, **kw)


def _osascript(script):
    """AppleScript 를 실행하고 stderr 를 반환한다."""
    if DRY_RUN:
        print("  [dry-run] AppleScript >>>")
        print(script)
        print("  [dry-run] <<<")
        return ""
    p = subprocess.run(["osascript", "-e", script],
                       capture_output=True, text=True)
    if p.returncode != 0:
        raise RuntimeError((p.stderr or "osascript 실패").strip())
    return p.stdout.strip()


def _escape(s):
    """AppleScript 문자열 이스케이프."""
    return s.replace("\\", "\\\\").replace('"', '\\"').replace("\n", "\\n")


# --------------------------------------------------------------------------
# 키 입력
# --------------------------------------------------------------------------
# macOS 가상 키코드 (key code 에 사용)
KEYCODES = {
    "ENTER": 36, "RETURN": 36, "TAB": 48, "SPACE": 49,
    "ESC": 53, "ESCAPE": 53,
    "BACKSPACE": 51, "DELETE": 51, "DEL": 117, "FORWARD_DELETE": 117,
    "HOME": 115, "END": 119, "PAGEUP": 116, "PGUP": 116,
    "PAGEDOWN": 121, "PGDN": 121,
    "LEFT": 123, "RIGHT": 124, "DOWN": 125, "UP": 126,
    "CAPSLOCK": 57, "PRINTSCREEN": 105, "SCROLLLOCK": 107,
    "F1": 122, "F2": 120, "F3": 99, "F4": 118,
    "F5": 96, "F6": 97, "F7": 98, "F8": 100,
    "F9": 101, "F10": 109, "F11": 103, "F12": 111,
    "F13": 105, "F14": 107, "F15": 113, "F16": 106,
    "F17": 64, "F18": 79, "F19": 80, "F20": 90,
}

MODS = {
    "CTRL": "control down", "CONTROL": "control down",
    "SHIFT": "shift down",
    "ALT": "option down", "OPTION": "option down", "MENU": "option down",
    "WIN": "command down", "CMD": "command down", "COMMAND": "command down",
    "GUI": "command down", "META": "command down",
    "FN": "function down",
}


def send_hotkey(spec):
    parts = [p.strip().upper() for p in spec.replace(" ", "").split("+") if p.strip()]
    if not parts:
        raise ValueError("빈 단축키")

    using = []
    keys = []
    for p in parts:
        if p in MODS:
            if MODS[p] not in using:
                using.append(MODS[p])
        else:
            keys.append(p)
    if not keys:
        raise ValueError("누를 키가 없습니다: " + spec)

    suffix = (" using {%s}" % ", ".join(using)) if using else ""
    shifted = "shift down" in using

    lines = ['tell application "System Events"']
    for k in keys:
        if k in KEYCODES:
            lines.append("    key code %d%s" % (KEYCODES[k], suffix))
        elif len(k) == 1:
            ch = k.lower() if (shifted and k.isalpha()) else k
            lines.append('    keystroke "%s"%s' % (_escape(ch), suffix))
        else:
            raise ValueError("알 수 없는 키: " + k)
    lines.append("end tell")
    _osascript("\n".join(lines))


def type_text(text):
    """한글/유니코드도 안정적으로 입력하기 위해 클립보드 경유로 붙여넣는다."""
    if not text:
        return
    if DRY_RUN:
        print("  [dry-run] type_text:", text)
        return

    # 기존 클립보드 백업
    old = subprocess.run(["pbpaste"], capture_output=True).stdout
    try:
        subprocess.run(["pbcopy"], input=text.encode("utf-8"), check=True)
        _osascript(
            'tell application "System Events"\n'
            '    keystroke "v" using {command down}\n'
            'end tell'
        )
        time.sleep(0.15)
    finally:
        # 클립보드 복원
        subprocess.run(["pbcopy"], input=old)


# --------------------------------------------------------------------------
# 미디어 / 볼륨
# --------------------------------------------------------------------------
def _volume(delta):
    _osascript(
        "set v to output volume of (get volume settings)\n"
        "set volume output volume (v + %d)" % delta
    )


def _mute_toggle():
    _osascript(
        "if output muted of (get volume settings) is false then\n"
        "    set volume with output muted\n"
        "else\n"
        "    set volume without output muted\n"
        "end if"
    )


def _running(app):
    if DRY_RUN:
        return True
    p = subprocess.run(
        ["osascript", "-e",
         'tell application "System Events" to (name of processes) contains "%s"' % app],
        capture_output=True, text=True)
    return p.stdout.strip() == "true"


def _music_control(action, fallback_space=False):
    """실행 중인 Music / Spotify 를 제어. 없으면 스페이스바로 대체."""
    cmd = {
        "play_pause": "playpause",
        "play": "play",
        "pause": "pause",
        "stop": "stop",
        "next": "next track",
        "prev": "previous track",
        "previous": "previous track",
    }.get(action)
    if cmd is None:
        raise ValueError("알 수 없는 미디어 동작: " + action)

    for app in ("Music", "Spotify", "iTunes"):
        if _running(app):
            _osascript('tell application "%s" to %s' % (app, cmd))
            return
    if fallback_space:
        send_hotkey("SPACE")
    else:
        # 재생 앱이 없어도 실패로 처리하지 않고 알림만 남긴다
        print("  ! 실행 중인 Music/Spotify 가 없어 '%s' 를 건너뜀" % action)


def media(name):
    n = (name or "").strip().lower()
    if n == "volume_up":
        _volume(10)
    elif n == "volume_down":
        _volume(-10)
    elif n == "mute":
        _mute_toggle()
    elif n in ("play_pause", "play", "pause", "stop", "next", "prev", "previous"):
        _music_control(n, fallback_space=(n in ("play_pause", "play", "pause")))
    else:
        raise ValueError("알 수 없는 미디어 키: " + str(name))


# --------------------------------------------------------------------------
# 앱 / 명령 실행
# --------------------------------------------------------------------------
def run_app(value):
    v = (value or "").strip()
    if not v:
        raise ValueError("실행할 대상이 없습니다")
    low = v.lower()
    # Windows 스토어 앱 ID 는 Mac 에서 Claude 데스크톱 앱으로 대응
    if low in ("claude", "claude:", "claude.exe") or low.startswith("appx:") or low.startswith("shell:"):
        _run(["open", "-a", "Claude"], check=False)
        return
    # Windows Office 실행 파일명은 Mac 앱 이름으로 대응
    mac_apps = {
        "winword.exe": "Microsoft Word",
        "winword": "Microsoft Word",
        "excel.exe": "Microsoft Excel",
        "excel": "Microsoft Excel",
        "spotify.exe": "Spotify",
        "spotify": "Spotify",
        "putty.exe": "PuTTY",
    }
    if low in mac_apps:
        _run(["open", "-a", mac_apps[low]], check=False)
        return
    if v.lower().endswith("putty.exe"):
        _run(["open", "-a", "PuTTY"], check=False)
        return
    if v.startswith(("http://", "https://", "file://", "/", "~")):
        _run(["open", v], check=False)
    elif "://" in v:
        _run(["open", v], check=False)
    else:
        _run(["open", "-a", v], check=False)


def run_cmd(value):
    if not (value or "").strip():
        raise ValueError("명령이 비어 있습니다")
    if DRY_RUN:
        print("  [dry-run] cmd:", value)
        return
    subprocess.Popen(value, shell=True, executable="/bin/zsh")
    print("  -> 명령 실행:", value)


# --------------------------------------------------------------------------
# HTTP 서버 (Windows 에이전트와 동일한 API)
# --------------------------------------------------------------------------
class Handler(BaseHTTPRequestHandler):
    token = ""
    allow_cmd = True

    def log_message(self, fmt, *args):
        sys.stdout.write("[%s] %s\n" % (self.address_string(), fmt % args))
        sys.stdout.flush()

    def _json(self, code, obj):
        data = json.dumps(obj, ensure_ascii=False).encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def _authorized(self):
        if not self.token:
            return True
        return self.headers.get("X-Token", "") == self.token

    def do_GET(self):
        if self.path.split("?")[0] == "/ping":
            self._json(200, {
                "ok": True,
                "agent": "streamdeck-mac",
                "host": socket.gethostname(),
                "os": "macOS %s" % platform.mac_ver()[0],
                "time": time.strftime("%Y-%m-%d %H:%M:%S"),
            })
        else:
            self._json(404, {"ok": False, "error": "not found"})

    def do_POST(self):
        if self.path.split("?")[0] != "/action":
            self._json(404, {"ok": False, "error": "not found"})
            return
        if not self._authorized():
            self._json(401, {"ok": False, "error": "token mismatch"})
            return

        try:
            length = int(self.headers.get("Content-Length", "0"))
            raw = self.rfile.read(length) if length else b"{}"
            body = json.loads(raw.decode("utf-8") or "{}")
        except Exception as e:
            self._json(400, {"ok": False, "error": "bad json: %s" % e})
            return

        act = (body.get("type") or "").strip()
        val = body.get("value") or ""
        try:
            if act == "hotkey":
                send_hotkey(val)
            elif act == "media":
                media(val)
            elif act == "app":
                run_app(val)
            elif act == "text":
                type_text(val)
            elif act == "cmd":
                if not self.allow_cmd:
                    raise PermissionError("cmd 는 비활성화되어 있습니다")
                run_cmd(val)
            else:
                raise ValueError("알 수 없는 type: " + act)
        except Exception as e:
            print("  !! 실패:", act, "|", val, "->", e)
            self._json(500, {"ok": False, "error": str(e)})
            return

        print("  -> 실행:", act, "|", val)
        self._json(200, {"ok": True})


def lan_ips():
    """태블릿이 사용할 만한 사설 IP 후보를 모두 반환한다."""
    found = set()
    try:
        for info in socket.getaddrinfo(socket.gethostname(), None, socket.AF_INET):
            ip = info[4][0]
            if not ip.startswith("127."):
                found.add(ip)
    except Exception:
        pass
    # 기본 경로 기준 IP 도 추가
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        s.connect(("8.8.8.8", 80))
        found.add(s.getsockname()[0])
    except Exception:
        pass
    finally:
        s.close()

    def private(ip):
        return (ip.startswith("192.168.") or ip.startswith("10.")
                or (ip.startswith("172.") and 16 <= int(ip.split(".")[1]) <= 31))

    return sorted(found, key=lambda ip: (not private(ip), ip))


def main():
    global DRY_RUN
    ap = argparse.ArgumentParser(description="Flow Deck PC Agent for macOS")
    ap.add_argument("--port", type=int, default=8765)
    ap.add_argument("--token", default="")
    ap.add_argument("--no-cmd", action="store_true", help="cmd 액션 비활성화")
    ap.add_argument("--dry-run", action="store_true", help="실제 실행 없이 스크립트만 출력")
    args = ap.parse_args()

    DRY_RUN = args.dry_run
    Handler.token = args.token
    Handler.allow_cmd = not args.no_cmd

    if not IS_MAC:
        print("⚠️  이 프로그램은 macOS 용입니다. Windows 에서는 pc_agent.py 를 쓰세요.")

    print("=" * 60)
    print(" Flow Deck PC Agent  (macOS)")
    print("=" * 60)
    ips = lan_ips()
    if ips:
        for ip in ips:
            print(" 주소   : http://%s:%d" % (ip, args.port))
    else:
        print(" 주소   : http://<Mac의 IP>:%d" % args.port)
    print(" 토큰   : %s" % (args.token if args.token else "(없음)"))
    print(" cmd    : %s" % ("허용" if Handler.allow_cmd else "차단"))
    print(" dry-run: %s" % ("예" if DRY_RUN else "아니오"))
    print()
    print(" 태블릿 앱 [설정 ⚙] 에 위 IP 와 포트를 입력하세요.")
    print(" 태블릿과 Mac 이 같은 Wi-Fi 에 있어야 합니다.")
    print()
    print(" ⚠️  최초 1회 권한 필요:")
    print("    시스템 설정 > 개인 정보 보호 및 보안 > 손쉬운 사용")
    print("    -> 이 스크립트를 실행한 Terminal/iTerm/Python 을 허용")
    print("    (단축키/텍스트 입력이 동작하지 않으면 이 항목을 확인하세요)")
    print()
    print(" 방화벽: 시스템 설정 > 네트워크 > 방화벽 에서")
    print("         '모든 수신 연결 차단' 이 꺼져 있는지 확인")
    print("=" * 60)
    print(" 종료: Ctrl+C")
    print()

    srv = ThreadingHTTPServer(("0.0.0.0", args.port), Handler)
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        print("\n종료합니다.")
        srv.server_close()


if __name__ == "__main__":
    main()
