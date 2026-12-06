#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Flow Deck PC Agent
--------------------
태블릿의 Flow Deck 앱에서 보내는 명령을 PC 에서 실행합니다.
표준 라이브러리만 사용합니다. (pip install 필요 없음)

사용법:
    python pc_agent.py                # 기본 포트 8765
    python pc_agent.py --port 8765 --token 1234
    python pc_agent.py --no-cmd       # cmd(명령 실행) 비활성화

동작:
    GET  /ping    -> {"ok": true, ...}
    POST /action  -> {"type": "hotkey|media|app|text|cmd", "value": "..."}
"""

import argparse
import ctypes
import json
import os
import socket
import subprocess
import sys
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

IS_WINDOWS = os.name == "nt"

# --------------------------------------------------------------------------
# Windows 키 입력 (SendInput)
# --------------------------------------------------------------------------
if IS_WINDOWS:
    user32 = ctypes.windll.user32

    ULONG_PTR = ctypes.c_ulonglong if ctypes.sizeof(ctypes.c_void_p) == 8 else ctypes.c_ulong

    class KEYBDINPUT(ctypes.Structure):
        _fields_ = [("wVk", ctypes.c_ushort),
                    ("wScan", ctypes.c_ushort),
                    ("dwFlags", ctypes.c_ulong),
                    ("time", ctypes.c_ulong),
                    ("dwExtraInfo", ULONG_PTR)]

    class MOUSEINPUT(ctypes.Structure):
        _fields_ = [("dx", ctypes.c_long), ("dy", ctypes.c_long),
                    ("mouseData", ctypes.c_ulong), ("dwFlags", ctypes.c_ulong),
                    ("time", ctypes.c_ulong), ("dwExtraInfo", ULONG_PTR)]

    class HARDWAREINPUT(ctypes.Structure):
        _fields_ = [("uMsg", ctypes.c_ulong),
                    ("wParamL", ctypes.c_ushort),
                    ("wParamH", ctypes.c_ushort)]

    class INPUT_UNION(ctypes.Union):
        _fields_ = [("ki", KEYBDINPUT), ("mi", MOUSEINPUT), ("hi", HARDWAREINPUT)]

    class INPUT(ctypes.Structure):
        _fields_ = [("type", ctypes.c_ulong), ("u", INPUT_UNION)]

    KEYEVENTF_KEYUP = 0x0002
    KEYEVENTF_UNICODE = 0x0004

    def _send(inputs):
        n = len(inputs)
        arr = (INPUT * n)(*inputs)
        user32.SendInput(n, arr, ctypes.sizeof(INPUT))

    def key_down(vk):
        _send([INPUT(type=1, u=INPUT_UNION(ki=KEYBDINPUT(vk, 0, 0, 0, 0)))])

    def key_up(vk):
        _send([INPUT(type=1, u=INPUT_UNION(ki=KEYBDINPUT(vk, 0, KEYEVENTF_KEYUP, 0, 0)))])

    def tap(vk):
        key_down(vk)
        time.sleep(0.02)
        key_up(vk)
else:
    def key_down(vk):
        raise RuntimeError("Windows 전용입니다")

    def key_up(vk):
        raise RuntimeError("Windows 전용입니다")

    def tap(vk):
        raise RuntimeError("Windows 전용입니다")


VK = {
    "BACK": 0x08, "TAB": 0x09, "ENTER": 0x0D, "RETURN": 0x0D,
    "SHIFT": 0x10, "CTRL": 0x11, "CONTROL": 0x11, "ALT": 0x12, "MENU": 0x12,
    "PAUSE": 0x13, "CAPSLOCK": 0x14, "ESC": 0x1B, "ESCAPE": 0x1B, "SPACE": 0x20,
    "PAGEUP": 0x21, "PGUP": 0x21, "PAGEDOWN": 0x22, "PGDN": 0x22,
    "END": 0x23, "HOME": 0x24, "LEFT": 0x25, "UP": 0x26, "RIGHT": 0x27, "DOWN": 0x28,
    "PRINTSCREEN": 0x2C, "INSERT": 0x2D, "DELETE": 0x2E, "DEL": 0x2E,
    "WIN": 0x5B, "LWIN": 0x5B, "RWIN": 0x5C, "APPS": 0x5D,
    "NUMLOCK": 0x90, "SCROLLLOCK": 0x91,
    ";": 0xBA, "=": 0xBB, ",": 0xBC, "-": 0xBD, ".": 0xBE, "/": 0xBF,
    "`": 0xC0, "[": 0xDB, "\\": 0xDC, "]": 0xDD, "'": 0xDE,
    "VOLUME_MUTE": 0xAD, "VOLUME_DOWN": 0xAE, "VOLUME_UP": 0xAF,
    "MEDIA_NEXT": 0xB0, "MEDIA_PREV": 0xB1, "MEDIA_STOP": 0xB2,
    "MEDIA_PLAY_PAUSE": 0xB3,
}
for _i in range(1, 25):
    VK["F%d" % _i] = 0x6F + _i

MEDIA = {
    "volume_up": 0xAF,
    "volume_down": 0xAE,
    "mute": 0xAD,
    "play_pause": 0xB3,
    "next": 0xB0,
    "prev": 0xB1,
    "stop": 0xB2,
}


def vk_of(token):
    t = token.strip().upper()
    if t in VK:
        return VK[t]
    if len(t) == 1:
        return ord(t)
    raise ValueError("알 수 없는 키: " + token)


def send_hotkey(spec):
    parts = [p for p in spec.replace(" ", "").split("+") if p != ""]
    if not parts:
        raise ValueError("빈 단축키")
    vks = [vk_of(p) for p in parts]
    for vk in vks:
        key_down(vk)
        time.sleep(0.01)
    time.sleep(0.02)
    for vk in reversed(vks):
        key_up(vk)
        time.sleep(0.01)


def type_text(text):
    if not IS_WINDOWS:
        raise RuntimeError("Windows 전용입니다")
    for ch in text:
        units = ch.encode("utf-16-le")
        for i in range(0, len(units), 2):
            cu = int.from_bytes(units[i:i + 2], "little")
            _send([
                INPUT(type=1, u=INPUT_UNION(ki=KEYBDINPUT(0, cu, KEYEVENTF_UNICODE, 0, 0))),
                INPUT(type=1, u=INPUT_UNION(ki=KEYBDINPUT(0, cu, KEYEVENTF_UNICODE | KEYEVENTF_KEYUP, 0, 0))),
            ])
            time.sleep(0.005)


# --------------------------------------------------------------------------
# Claude 실행 파일 탐색 (C:\ 우선 → 스토어 앱 폴백)
# --------------------------------------------------------------------------
CLAUDE_AUMID_FALLBACK = "Claude_pzs8sxrjxfjjc!Claude"
_claude_cache = None


def _local():
    return os.environ.get("LOCALAPPDATA", r"C:\Users\Default\AppData\Local")


def find_claude_exe():
    r"""C:\ 에서 수동 설치된 Claude.exe 를 찾는다. 결과는 캐시."""
    global _claude_cache
    if _claude_cache is not None:
        return _claude_cache

    candidates = [
        r"C:\Program Files\Claude\Claude.exe",
        r"C:\Program Files (x86)\Claude\Claude.exe",
        r"C:\Claude\Claude.exe",
        os.path.join(_local(), "Programs", "Claude", "Claude.exe"),
        os.path.join(_local(), "Claude", "Claude.exe"),
        os.path.join(_local(), "Microsoft", "WindowsApps", "claude-desktop.exe"),
    ]
    for c in candidates:
        try:
            if os.path.isfile(c):
                _claude_cache = c
                return c
        except Exception:
            pass

    # 자주 쓰는 설치 루트를 얕게만 순회 (전체 C:\ 스캔은 너무 느림)
    roots = [
        r"C:\Program Files",
        r"C:\Program Files (x86)",
        os.path.join(_local(), "Programs"),
        r"C:\Tools",
        r"C:\Apps",
        r"C:\Work",
    ]
    for root in roots:
        if not os.path.isdir(root):
            continue
        try:
            for dirpath, dirs, files in os.walk(root):
                depth = dirpath.count(os.sep) - root.count(os.sep)
                if depth > 4:
                    dirs[:] = []
                    continue
                for f in files:
                    if f.lower() in ("claude.exe", "claude desktop.exe"):
                        found = os.path.join(dirpath, f)
                        _claude_cache = found
                        return found
        except Exception:
            continue

    _claude_cache = ""
    return ""


def find_claude_aumid():
    """WindowsApps 폴더 이름에서 스토어 앱 AUMID 를 동적으로 찾는다."""
    wa = os.path.join(_local(), "Microsoft", "WindowsApps")
    try:
        for name in os.listdir(wa):
            if name.startswith("Claude_") and "_x64__" in name:
                family = name.split("_x64__")[0]
                return family + "!Claude"
    except Exception:
        pass
    return CLAUDE_AUMID_FALLBACK


def launch_claude():
    path = find_claude_exe()
    # WindowsApps 별칭(0바이트 reparse)은 스토어 AUMID 경로가 더 확실함
    if path and "WindowsApps" not in path:
        print("  -> Claude 경로:", path)
        subprocess.Popen('start "" "%s"' % path, shell=True)
        return
    aumid = find_claude_aumid()
    print("  -> Claude 스토어 앱:", aumid)
    subprocess.Popen(["explorer.exe", "shell:AppsFolder\\" + aumid])


def run_app(value):
    v = value.strip()
    if not v:
        raise ValueError("실행할 대상이 없습니다")
    low = v.lower()
    # 논리 이름 / 스토어 앱 ID -> C:\ 에서 경로 탐색 후 실행
    if low in ("claude", "claude:", "claude.exe") or low.startswith("appx:"):
        launch_claude()
        return
    if low.startswith("shell:"):
        subprocess.Popen(["explorer.exe", v])
        return
    subprocess.Popen('start "" "%s"' % v, shell=True)


def run_cmd(value):
    subprocess.Popen(value, shell=True)


# --------------------------------------------------------------------------
# HTTP 서버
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
                "agent": "streamdeck-pc",
                "host": socket.gethostname(),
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
                name = val.strip().lower()
                if name not in MEDIA:
                    raise ValueError("알 수 없는 미디어 키: " + val)
                tap(MEDIA[name])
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
            print("  !! 실패:", act, val, "->", e)
            self._json(500, {"ok": False, "error": str(e)})
            return

        print("  -> 실행:", act, "|", val)
        self._json(200, {"ok": True})


def lan_ips():
    """태블릿이 쓸 만한 사설 IP 후보를 모두 반환한다.
    (PC 에 이더넷 + Wi-Fi 가 둘 다 있으면 기본 경로 IP 하나만 보여주면 헷갈린다)"""
    found = set()
    try:
        for info in socket.getaddrinfo(socket.gethostname(), None, socket.AF_INET):
            ip = info[4][0]
            if not ip.startswith("127."):
                found.add(ip)
    except Exception:
        pass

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
    ap = argparse.ArgumentParser(description="Flow Deck PC Agent")
    ap.add_argument("--port", type=int, default=8765)
    ap.add_argument("--token", default="")
    ap.add_argument("--no-cmd", action="store_true", help="cmd 액션 비활성화")
    args = ap.parse_args()

    Handler.token = args.token
    Handler.allow_cmd = not args.no_cmd

    ips = lan_ips()
    print("=" * 58)
    print(" Flow Deck PC Agent")
    print("=" * 58)
    if ips:
        for ip in ips:
            print(" 주소   : http://%s:%d" % (ip, args.port))
    else:
        print(" 주소   : http://<PC의 IP>:%d" % args.port)
    print(" 토큰   : %s" % (args.token if args.token else "(없음)"))
    print(" cmd    : %s" % ("허용" if Handler.allow_cmd else "차단"))
    try:
        cp = find_claude_exe()
        print(" Claude : %s" % (cp if cp else "스토어 앱 " + find_claude_aumid()))
    except Exception:
        pass
    print()
    print(" 태블릿과 같은 공유기에 물려 있는 IP 를 골라 입력하세요.")
    print(" 태블릿 앱 설정에 위 IP 와 포트를 입력하세요.")
    print(" 연결이 안 되면 관리자 PowerShell 에서 아래를 실행하세요:")
    print('   netsh advfirewall firewall add rule name="FlowDeck" '
          'dir=in action=allow protocol=TCP localport=%d' % args.port)
    print("=" * 58)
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
