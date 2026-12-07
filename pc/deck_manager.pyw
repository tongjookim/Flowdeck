#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Flow Deck Manager (Windows)
--------------------------------
태블릿 Flow Deck 앱의 버튼을 PC에서 관리합니다.

· 하단 커스텀 도크 / 3x5 페이지 버튼 추가 · 삭제 · 편집
· 카드를 끌어 놓아 순서 변경 (즉시 태블릿 반영)
· 변경 즉시 태블릿에 반영 (adb + am broadcast 실시간 갱신)
· 블랙 / 화이트 테마 원격 전환

Python 3 표준 라이브러리만 사용합니다. (pip 불필요)
실행: run_deck_manager.bat
"""

import ctypes
import html
import json
import os
import re
import shutil
import subprocess
import threading
import tkinter as tk
from tkinter import ttk, messagebox

# --------------------------------------------------------------------------
# 경로 / 앱 상수
# --------------------------------------------------------------------------
DIR = os.path.dirname(os.path.abspath(__file__))
CONFIG_FILE = os.path.join(DIR, "deck_config.json")
LIST_APPS_PS1 = os.path.join(DIR, "list_apps.ps1")
SYNC_XML = os.path.join(DIR, "_deck_sync.xml")
LIVE_JSON = os.path.join(DIR, "_deck_live.json")
CATALOG_JAVA = os.path.join(
    DIR, "..", "app", "src", "main", "java", "kr", "co", "su_wan",
    "streamdeck", "IconCatalog.java")

PKG = "kr.co.su_wan.streamdeck"
ACTION_RELOAD = "kr.co.su_wan.streamdeck.RELOAD"
PREF = "shared_prefs/streamdeck.xml"
REMOTE_TMP = "/data/local/tmp/sd_sync.xml"
REMOTE_JSON = "/data/local/tmp/sd_sync.json"

PER_PAGE = 15
MAX_DOCK = 12

TYPES = ["hotkey", "media", "app", "text", "cmd"]
TYPE_LABEL = {
    "hotkey": "단축키", "media": "미디어 키", "app": "앱 / URL 실행",
    "text": "텍스트 입력", "cmd": "명령 실행",
}
TYPE_SHORT = {
    "hotkey": "단축키", "media": "미디어", "app": "앱",
    "text": "텍스트", "cmd": "명령",
}
TYPE_HINT = {
    "hotkey": "예: ctrl+shift+s   ·   alt+f4",
    "media": "예: play, pause, next, prev, volup, voldown, mute",
    "app": "예: C:\\...\\앱.exe   ·   https://주소   ·   shell:AppsFolder\\...",
    "text": "예: 안녕하세요  (현재 선택된 창에 그대로 입력됩니다)",
    "cmd": "예: shutdown /s /t 0   ·   explorer C:\\",
}

PALETTE = [
    ("기본", "1B1F2A"), ("남색", "23305A"), ("초록", "1F3B2E"),
    ("자주", "3A2433"), ("황토", "3A3020"), ("회색", "2A2A33"),
    ("파랑", "1E3A6B"), ("청록", "1B6B8C"), ("라임", "237A2A"),
    ("분홍", "4A2A1F"), ("보라", "3B2A5A"), ("남록", "1B3B2E"),
]

EMPTY = {"label": "", "icon": "", "type": "hotkey", "value": "", "color": -14999766}
CREATE_NO_WINDOW = 0x08000000 if os.name == "nt" else 0

# --------------------------------------------------------------------------
# 디자인 토큰
# --------------------------------------------------------------------------
BG = "#0D1117"
SURFACE = "#151B24"
SURFACE2 = "#1C2430"
SURFACE3 = "#25303F"
BORDER = "#2A3442"
TEXT = "#E7ECF3"
MUTED = "#8B97A8"
ACCENT = "#4F8CFF"
ACCENT2 = "#7FB0FF"
DANGER = "#FF7B7B"
OK = "#45D09E"
WARN = "#F0B860"

UI = "Segoe UI"
F_TITLE = (UI, 13, "bold")
F_H2 = (UI, 15, "bold")
F_BODY = (UI, 10)
F_SMALL = (UI, 8)
F_CARD = (UI, 10, "bold")
F_CHIP = (UI, 11, "bold")

CARD_W = 200
CARD_H = 112
GAP = 14


def make_button(parent, text, command, kind="ghost", width=None, font=None):
    col = {
        "primary": (ACCENT, "#0B1220", ACCENT2, "#0B1220"),
        "ghost": (SURFACE2, TEXT, SURFACE3, TEXT),
        "danger": (SURFACE2, DANGER, "#3A2530", DANGER),
        "flat": (SURFACE, MUTED, SURFACE2, TEXT),
    }[kind]
    b = tk.Button(parent, text=text, command=command,
                  bg=col[0], fg=col[1],
                  activebackground=col[2], activeforeground=col[3],
                  relief="flat", bd=0, highlightthickness=0,
                  padx=12, pady=6, cursor="hand2",
                  font=font or F_BODY, disabledforeground=MUTED)
    if width:
        b.configure(width=width)
    return b


def enable_dpi_awareness():
    if os.name != "nt":
        return
    try:
        ctypes.windll.shcore.SetProcessDpiAwareness(1)
    except Exception:
        try:
            ctypes.windll.user32.SetProcessDPIAware()
        except Exception:
            pass


def enable_dark_titlebar(root):
    if os.name != "nt":
        return
    try:
        root.update_idletasks()
        hwnd = ctypes.windll.user32.GetParent(root.winfo_id())
        if not hwnd:
            hwnd = root.winfo_id()
        value = ctypes.c_int(1)
        for attr in (20, 19):
            if ctypes.windll.dwmapi.DwmSetWindowAttribute(
                    hwnd, attr, ctypes.byref(value), ctypes.sizeof(value)) == 0:
                break
    except Exception:
        pass


# --------------------------------------------------------------------------
# 유틸
# --------------------------------------------------------------------------
def signed(u):
    u &= 0xFFFFFFFF
    return u - (1 << 32) if u >= (1 << 31) else u


def unsigned(s):
    return s & 0xFFFFFFFF


def color_hex(c):
    return "#%06X" % (unsigned(c) & 0xFFFFFF)


def lighten(hex_color, amount=0.5):
    h = (hex_color or "#000000").lstrip("#")
    try:
        r, g, b = int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16)
    except ValueError:
        return hex_color
    r = int(r + (255 - r) * amount)
    g = int(g + (255 - g) * amount)
    b = int(b + (255 - b) * amount)
    return "#%02X%02X%02X" % (r, g, b)


def parse_color(text, fallback=-14999766):
    s = (text or "").strip().lstrip("#")
    if not s:
        return fallback
    try:
        if s.lower().startswith("0x"):
            s = s[2:]
        v = int(s, 16)
        if len(s) <= 6:
            v = 0xFF000000 | v
        return signed(v)
    except ValueError:
        return fallback


def truncate(s, n):
    s = (s or "").strip()
    return s if len(s) <= n else s[:max(1, n - 1)] + "…"


def is_blank(item):
    return not (item.get("label") or item.get("icon") or item.get("value"))


def load_catalog():
    """앱의 IconCatalog.java 에서 아이콘 목록을 그대로 읽어온다."""
    try:
        src = open(CATALOG_JAVA, "r", encoding="utf-8").read()
        k = re.search(r"KEYS\s*=\s*\{(.*?)\};", src, re.S)
        l = re.search(r"LABELS\s*=\s*\{(.*?)\};", src, re.S)
        keys = re.findall(r'"([^"]*)"', k.group(1))
        labels = re.findall(r'"([^"]*)"', l.group(1))
        if keys and len(keys) == len(labels):
            return keys, labels
    except Exception:
        pass
    return ["bolt"], ["실행"]


def find_adb():
    p = shutil.which("adb")
    if p:
        return p
    p = os.path.expandvars(r"%LOCALAPPDATA%\Android\Sdk\platform-tools\adb.exe")
    if os.path.isfile(p):
        return p
    return "adb"


def build_xml(cfg):
    s = json.dumps(cfg, ensure_ascii=False, separators=(",", ":"))
    esc = (s.replace("&", "&amp;").replace("<", "&lt;")
            .replace(">", "&gt;").replace('"', "&quot;")
            .replace("'", "&apos;"))
    return ("<?xml version='1.0' encoding='utf-8' standalone='yes' ?>\n"
            "<map>\n    <string name=\"deck_json\">" + esc + "</string>\n</map>\n")


def default_config():
    return {
        "host": "172.30.1.38", "port": 8765, "token": "",
        "btAddress": "", "btName": "", "theme": 0,
        "pages": [[dict(EMPTY) for _ in range(PER_PAGE)]],
        "dock": [],
    }


def normalize(cfg):
    base = default_config()
    base.update(cfg or {})
    pages = base.get("pages") or []
    fixed = []
    for p in pages:
        p = list(p or [])
        while len(p) < PER_PAGE:
            p.append(dict(EMPTY))
        fixed.append(p[:PER_PAGE])
    if not fixed:
        fixed = [[dict(EMPTY) for _ in range(PER_PAGE)]]
    base["pages"] = fixed
    base["dock"] = list(base.get("dock") or [])[:MAX_DOCK]
    base["theme"] = 1 if base.get("theme") == 1 else 0
    return base


class SlimScrollbar(tk.Canvas):
    """다크 테마용 슬림 스크롤바 (thumb 드래그 지원)."""

    def __init__(self, parent, command):
        super().__init__(parent, width=0, bg=BG, highlightthickness=0, bd=0)
        self._command = command
        self._first, self._last = 0.0, 1.0
        self._need = None
        self._drag = None
        self._thumb = self.create_rectangle(3, 4, 9, 40, fill="#39465A", outline="")
        self.bind("<Configure>", lambda e: self._redraw())
        self.bind("<Enter>", lambda e: self.itemconfigure(self._thumb, fill="#4A5B73"))
        self.bind("<Leave>", lambda e: self.itemconfigure(self._thumb, fill="#39465A"))
        self.bind("<ButtonPress-1>", self._press)
        self.bind("<B1-Motion>", self._drag_move)
        self.bind("<ButtonRelease-1>", lambda e: setattr(self, "_drag", None))

    def set(self, first, last):
        try:
            self._first, self._last = float(first), float(last)
        except ValueError:
            return
        need = (self._last - self._first) < 0.999
        if need != self._need:
            self._need = need
            self.configure(width=12 if need else 0)
        if need:
            self._redraw()

    def _redraw(self):
        h = max(1, self.winfo_height())
        y0 = int(self._first * h)
        y1 = int(self._last * h)
        if y1 - y0 < 26:
            y1 = min(h, y0 + 26)
        self.coords(self._thumb, 3, y0 + 2, 9, max(y0 + 6, y1 - 2))

    def _press(self, event):
        h = max(1, self.winfo_height())
        y0 = int(self._first * h)
        y1 = int(self._last * h)
        if y0 <= event.y <= y1:
            self._drag = event.y - y0
        else:
            self._drag = (y1 - y0) // 2
            self._jump(event.y)

    def _drag_move(self, event):
        if self._drag is None:
            return
        self._jump(event.y)

    def _jump(self, y):
        h = max(1, self.winfo_height())
        span = max(0.0, self._last - self._first)
        top = (y - self._drag) / h
        top = min(max(0.0, top), max(0.0, 1.0 - span))
        self._command("moveto", str(top))


# --------------------------------------------------------------------------
# 메인 GUI
# --------------------------------------------------------------------------
class DeckManager:

    def __init__(self, root):
        self.root = root
        root.title("Flow Deck 관리자")
        root.configure(bg=BG)
        root.minsize(1000, 660)

        self.adb = find_adb()
        self.device = tk.StringVar(value="172.30.1.30:5555")
        self.config = None
        self.scope_index = 0        # 0 = 도크, 1.. = 페이지 번호
        self.selected = None
        self.sync_lock = threading.Lock()
        self.cards = []
        self._frame_of = {}
        self._widget_index = {}
        self._kind_of = {}
        self._press = None
        self._dragging = False
        self._apps_cache = None
        self._cols = None
        self.icon_keys, self.icon_labels = load_catalog()
        self.icon_label_of = dict(zip(self.icon_keys, self.icon_labels))

        self._setup_style()
        self._build_ui()
        self._load_local_or_default()
        self._refresh_tree()
        self.root.update_idletasks()
        w, h = 1200, 790
        sw, sh = root.winfo_screenwidth(), root.winfo_screenheight()
        x = max(0, (sw - w) // 2)
        y = max(0, (sh - h) // 2 - 24)
        root.geometry("%dx%d+%d+%d" % (w, h, x, y))
        enable_dark_titlebar(root)
        self.root.bind_all("<MouseWheel>", self._on_wheel)
        self.root.bind("<Delete>", self._key_delete)
        self.root.bind("<Return>", self._key_edit)
        self._connect_async()

    # ---------------------------------------------------------------- 스타일
    def _setup_style(self):
        st = ttk.Style(self.root)
        try:
            st.theme_use("clam")
        except Exception:
            pass
        st.configure("Picker.Treeview",
                     background=SURFACE, fieldbackground=SURFACE,
                     foreground=TEXT, rowheight=28, borderwidth=0,
                     font=F_BODY)
        st.configure("Picker.Treeview.Heading",
                     background=SURFACE2, foreground=MUTED,
                     relief="flat", font=F_SMALL)
        st.map("Picker.Treeview",
               background=[("selected", ACCENT)],
               foreground=[("selected", "#0B1220")])

    # ---------------------------------------------------------------- UI
    def _build_ui(self):
        root = self.root
        root.grid_rowconfigure(1, weight=1)
        root.grid_columnconfigure(0, weight=1)

        self._build_header()
        body = tk.Frame(root, bg=BG)
        body.grid(row=1, column=0, sticky="nsew")
        body.grid_rowconfigure(0, weight=1)
        body.grid_columnconfigure(1, weight=1)
        self._build_sidebar(body)
        self._build_main(body)
        self._build_log(root)
        self._build_status(root)

    def _build_header(self):
        h = tk.Frame(self.root, bg=SURFACE, height=68)
        h.grid(row=0, column=0, sticky="ew")
        h.grid_propagate(False)

        inner = tk.Frame(h, bg=SURFACE)
        inner.pack(fill="both", expand=True, padx=16)

        logo = tk.Label(inner, text="FD", bg=ACCENT, fg="#0B1220",
                        font=(UI, 12, "bold"), padx=8, pady=3)
        logo.pack(side="left")
        tw = tk.Frame(inner, bg=SURFACE)
        tw.pack(side="left", padx=(10, 0))
        tk.Label(tw, text="FLOW DECK", bg=SURFACE, fg=TEXT,
                 font=(UI, 14, "bold")).pack(anchor="w")
        tk.Label(tw, text="태블릿 버튼 관리자", bg=SURFACE, fg=MUTED,
                 font=F_SMALL).pack(anchor="w")

        # 오른쪽: 연결 상태 / IP / 버튼
        self.pill = tk.Frame(inner, bg=SURFACE2)
        self.pill.pack(side="right")
        self.dot_conn = tk.Label(self.pill, text="●", bg=SURFACE2, fg=MUTED,
                                 font=(UI, 8))
        self.dot_conn.pack(side="left", padx=(10, 5), pady=5)
        self.lbl_conn = tk.Label(self.pill, text="연결 확인 중", bg=SURFACE2,
                                 fg=MUTED, font=F_SMALL)
        self.lbl_conn.pack(side="left", padx=(0, 12), pady=5)

        make_button(inner, "가져오기", self._import_async,
                    font=F_SMALL).pack(side="right", padx=(8, 0))
        make_button(inner, "연결", self._connect_async,
                    font=F_SMALL).pack(side="right", padx=(8, 0))

        self.e_dev = tk.Entry(inner, textvariable=self.device, width=17,
                              bg=SURFACE2, fg=TEXT, insertbackground=TEXT,
                              relief="flat", font=F_BODY,
                              highlightthickness=1,
                              highlightbackground=BORDER,
                              highlightcolor=ACCENT)
        self.e_dev.pack(side="right", ipady=4)
        tk.Label(inner, text="태블릿 IP", bg=SURFACE, fg=MUTED,
                 font=F_SMALL).pack(side="right", padx=(0, 6))

    def _build_sidebar(self, parent):
        side = tk.Frame(parent, bg=SURFACE, width=214)
        side.grid(row=0, column=0, sticky="ns")
        side.grid_propagate(False)

        pad = tk.Frame(side, bg=SURFACE)
        pad.pack(fill="both", expand=True, padx=14, pady=14)

        tk.Label(pad, text="보드", bg=SURFACE, fg=MUTED,
                 font=(UI, 8, "bold")).pack(anchor="w")
        self.lb_scope = tk.Listbox(
            pad, bg=SURFACE, fg=TEXT, selectbackground=ACCENT,
            selectforeground="#0B1220", activestyle="none",
            relief="flat", bd=0, highlightthickness=0,
            font=F_BODY, height=7, exportselection=False)
        self.lb_scope.pack(fill="x", pady=(6, 14))
        self.lb_scope.bind("<<ListboxSelect>>", lambda e: self._on_scope())

        tk.Label(pad, text="태블릿 테마", bg=SURFACE, fg=MUTED,
                 font=(UI, 8, "bold")).pack(anchor="w")
        seg = tk.Frame(pad, bg=SURFACE2)
        seg.pack(fill="x", pady=(6, 16))
        self.btn_dark = tk.Button(seg, text="블랙", command=lambda: self._on_theme(0),
                                  relief="flat", bd=0, highlightthickness=0,
                                  font=F_SMALL, cursor="hand2", padx=10, pady=6)
        self.btn_white = tk.Button(seg, text="화이트", command=lambda: self._on_theme(1),
                                   relief="flat", bd=0, highlightthickness=0,
                                   font=F_SMALL, cursor="hand2", padx=10, pady=6)
        self.btn_dark.pack(side="left", expand=True, fill="x")
        self.btn_white.pack(side="left", expand=True, fill="x")

        tip = tk.Label(pad, bg=SURFACE, fg=MUTED, font=F_SMALL,
                       justify="left", wraplength=186,
                       text="카드를 끌어다 놓으면 순서가 바뀝니다.\n"
                            "더블클릭 → 편집\n"
                            "빈 칸 더블클릭 → 앱 추가")
        tip.pack(anchor="w", pady=(0, 10))

        bottom = tk.Frame(pad, bg=SURFACE)
        bottom.pack(side="bottom", fill="x")
        row = tk.Frame(bottom, bg=SURFACE)
        row.pack(fill="x")
        self.dot_agent = tk.Label(row, text="●", bg=SURFACE, fg=MUTED,
                                  font=(UI, 8))
        self.dot_agent.pack(side="left", padx=(0, 5))
        self.lbl_agent = tk.Label(row, text="PC 에이전트 확인 중", bg=SURFACE,
                                  fg=MUTED, font=F_SMALL)
        self.lbl_agent.pack(side="left")

    def _build_main(self, parent):
        main = tk.Frame(parent, bg=BG)
        main.grid(row=0, column=1, sticky="nsew")
        main.grid_rowconfigure(1, weight=1)
        main.grid_columnconfigure(0, weight=1)

        tb = tk.Frame(main, bg=BG)
        tb.grid(row=0, column=0, sticky="ew", padx=18, pady=(14, 6))

        left = tk.Frame(tb, bg=BG)
        left.pack(side="left")
        self.lbl_scope = tk.Label(left, text="하단 도크", bg=BG, fg=TEXT,
                                  font=F_H2)
        self.lbl_scope.pack(anchor="w")
        self.lbl_scope_sub = tk.Label(left, text="", bg=BG, fg=MUTED,
                                      font=F_SMALL)
        self.lbl_scope_sub.pack(anchor="w")

        right = tk.Frame(tb, bg=BG)
        right.pack(side="right")

        g_add = tk.Frame(right, bg=BG)
        g_add.pack(side="right", padx=(12, 0))
        make_button(g_add, "＋ 내 PC 앱", self.add_item, "primary").pack(side="left")
        make_button(g_add, "＋ 직접 추가", self.add_manual).pack(side="left", padx=(6, 0))

        g_edit = tk.Frame(right, bg=BG)
        g_edit.pack(side="right", padx=(12, 0))
        make_button(g_edit, "편집", self.edit_selected).pack(side="left")
        make_button(g_edit, "삭제", self.delete_item, "danger").pack(side="left", padx=(6, 0))

        g_move = tk.Frame(right, bg=BG)
        g_move.pack(side="right")
        make_button(g_move, "↑", lambda: self.nudge(-1), width=2).pack(side="left")
        make_button(g_move, "↓", lambda: self.nudge(1), width=2).pack(side="left", padx=(4, 0))

        wrap = tk.Frame(main, bg=BG)
        wrap.grid(row=1, column=0, sticky="nsew", padx=12, pady=(0, 10))
        self.canvas = tk.Canvas(wrap, bg=BG, highlightthickness=0, bd=0)
        self.canvas.pack(side="left", fill="both", expand=True)
        self.vsb = SlimScrollbar(wrap, self.canvas.yview)
        self.vsb.pack(side="right", fill="y")
        self.canvas.configure(yscrollcommand=self.vsb.set)

        self.grid_frame = tk.Frame(self.canvas, bg=BG)
        self._win = self.canvas.create_window((0, 0), window=self.grid_frame,
                                              anchor="nw")
        self.grid_frame.bind(
            "<Configure>",
            lambda e: self.canvas.configure(scrollregion=self.canvas.bbox("all")))
        self.canvas.bind("<Configure>", self._on_canvas_resize)

    def _build_log(self, root):
        self.logwrap = tk.Frame(root, bg=BG)
        self.log = tk.Text(self.logwrap, height=7, bg="#090D13", fg="#9FB0C6",
                           font=("Consolas", 9), relief="flat", bd=0,
                           padx=10, pady=6, state="disabled",
                           highlightthickness=0)
        self.log.pack(fill="both", expand=True, padx=12, pady=(0, 8))
        self.log_shown = False

    def _build_status(self, root):
        sb = tk.Frame(root, bg=SURFACE, height=40)
        sb.grid(row=3, column=0, sticky="ew")
        sb.grid_propagate(False)
        inner = tk.Frame(sb, bg=SURFACE)
        inner.pack(fill="both", expand=True, padx=16)

        self.dot_sync = tk.Label(inner, text="●", bg=SURFACE, fg=OK,
                                 font=(UI, 8))
        self.dot_sync.pack(side="left", padx=(0, 6))
        self.lbl_sync = tk.Label(inner, text="변경 사항은 즉시 태블릿에 반영됩니다",
                                 bg=SURFACE, fg=TEXT, font=F_SMALL)
        self.lbl_sync.pack(side="left")

        self.btn_log = make_button(inner, "로그", self._toggle_log,
                                   "flat", font=F_SMALL)
        self.btn_log.pack(side="right")
        tk.Label(inner, text="끌어서 순서 변경  ·  더블클릭 편집  ·  Delete 삭제",
                 bg=SURFACE, fg=MUTED, font=F_SMALL).pack(side="right", padx=(0, 16))

    def _toggle_log(self):
        if self.log_shown:
            self.logwrap.grid_forget()
            self.btn_log.configure(fg=MUTED)
        else:
            self.logwrap.grid(row=2, column=0, sticky="nsew")
            self.btn_log.configure(fg=ACCENT2)
        self.log_shown = not self.log_shown

    def _log(self, msg):
        self.log.configure(state="normal")
        self.log.insert("end", msg.rstrip() + "\n")
        self.log.see("end")
        self.log.configure(state="disabled")

    def _ui_log(self, msg):
        self.root.after(0, lambda m=msg: self._log(m))

    def _set_status(self, text, ok=True):
        color = OK if ok else DANGER
        self.dot_sync.configure(fg=color)
        self.lbl_sync.configure(text=text, fg=TEXT if ok else DANGER)

    def _set_conn(self, text, ok=None):
        color = MUTED if ok is None else (OK if ok else DANGER)
        self.dot_conn.configure(fg=color)
        self.lbl_conn.configure(text=text,
                                fg=MUTED if ok is None else (TEXT if ok else DANGER))

    def _set_agent(self, text, ok=True):
        self.dot_agent.configure(fg=OK if ok else MUTED)
        self.lbl_agent.configure(text=text)

    # ---------------------------------------------------------------- 데이터
    def _load_local_or_default(self):
        if os.path.isfile(CONFIG_FILE):
            try:
                self.config = normalize(json.load(
                    open(CONFIG_FILE, "r", encoding="utf-8")))
                self._log("로컬 설정 불러옴: " + CONFIG_FILE)
            except Exception as e:
                self._log("로컬 설정 오류: %s" % e)
                self.config = default_config()
        else:
            self.config = default_config()
            self._log("기본 구성으로 시작합니다. [가져오기]를 눌러 태블릿과 맞추세요.")
        self._after_config()

    def _after_config(self):
        opts = ["하단 도크"]
        for i in range(len(self.config["pages"])):
            opts.append("페이지 %d" % (i + 1))
        self.lb_scope.delete(0, "end")
        for o in opts:
            self.lb_scope.insert("end", o)
        if self.scope_index >= len(opts):
            self.scope_index = 0
        self.lb_scope.selection_clear(0, "end")
        self.lb_scope.selection_set(self.scope_index)
        self.lb_scope.see(self.scope_index)
        self._set_theme_ui(self.config.get("theme", 0))

    def _set_theme_ui(self, theme):
        for i, b in enumerate((self.btn_dark, self.btn_white)):
            if i == theme:
                b.configure(bg=ACCENT, fg="#0B1220",
                            activebackground=ACCENT2, activeforeground="#0B1220")
            else:
                b.configure(bg=SURFACE2, fg=MUTED,
                            activebackground=SURFACE3, activeforeground=TEXT)

    def _current_list(self):
        if self.scope_index == 0:
            return self.config["dock"], False
        idx = min(self.scope_index - 1, len(self.config["pages"]) - 1)
        return self.config["pages"][idx], True

    def _on_scope(self):
        sel = self.lb_scope.curselection()
        if not sel:
            return
        if sel[0] == self.scope_index:
            return
        self.scope_index = sel[0]
        self.selected = None
        self._refresh_tree()

    def _on_theme(self, theme):
        if self.config.get("theme") == theme:
            return
        self.config["theme"] = theme
        self._set_theme_ui(theme)
        self._save_and_push()

    # ---------------------------------------------------------------- 카드 그리기
    def _on_canvas_resize(self, event):
        try:
            self.canvas.itemconfigure(self._win, width=event.width)
        except Exception:
            pass
        if self._cols != self._cols_for_width(event.width):
            self._layout_cards()

    def _cols_for_width(self, w):
        if w <= 1:
            w = 900
        return max(1, (w - 6) // (CARD_W + GAP))

    def _layout_cards(self):
        if not hasattr(self, "canvas"):
            return
        cols = self._cols_for_width(self.canvas.winfo_width())
        self._cols = cols
        for i, c in enumerate(self.cards):
            r, col = divmod(i, cols)
            c["frame"].grid(row=r, column=col, padx=GAP // 2, pady=GAP // 2,
                            sticky="nw")

    def _refresh_tree(self):
        for w in self.grid_frame.winfo_children():
            w.destroy()
        self.cards = []
        self._frame_of = {}
        self._widget_index = {}
        self._kind_of = {}
        items, is_page = self._current_list()
        used = sum(1 for b in items if not is_blank(b))
        if is_page:
            title = "페이지 %d" % self.scope_index
            sub = "3×5 그리드  ·  %d / %d칸 사용" % (used, len(items))
        else:
            title = "하단 커스텀 도크"
            sub = "최대 %d개  ·  %d개 사용  ·  끌어서 순서 변경" % (MAX_DOCK, used)
        self.lbl_scope.configure(text=title)
        self.lbl_scope_sub.configure(text=sub)
        for i, b in enumerate(items):
            if is_blank(b):
                self._build_empty_card(i)
            else:
                self._build_item_card(i, b)
        if not is_page and len(items) < MAX_DOCK:
            self._build_add_card(len(items))
        if self.selected is not None and self.selected >= len(items):
            self.selected = None
        self._apply_borders()
        self._layout_cards()

    def _register(self, frame, idx, kind, widgets):
        self.cards.append({"frame": frame, "index": idx, "kind": kind})
        self._widget_index[str(frame)] = idx
        self._frame_of[idx] = frame
        self._kind_of[idx] = kind
        for w in widgets:
            self._widget_index[str(w)] = idx
            w.bind("<Button-1>", self._on_press)
            w.bind("<B1-Motion>", self._on_motion)
            w.bind("<ButtonRelease-1>", self._on_release)
            w.bind("<Double-1>", self._on_double)
            w.bind("<Enter>", self._on_enter)
            w.bind("<Leave>", self._on_leave)

    def _build_item_card(self, idx, item):
        f = tk.Frame(self.grid_frame, bg=SURFACE2, width=CARD_W, height=CARD_H,
                     highlightthickness=2, highlightbackground=BORDER,
                     cursor="hand2")
        f.pack_propagate(False)
        ws = [f]

        pad = tk.Frame(f, bg=SURFACE2)
        pad.pack(fill="both", expand=True, padx=12, pady=10)
        ws.append(pad)

        row = tk.Frame(pad, bg=SURFACE2)
        row.pack(fill="x")
        ws.append(row)

        key = item.get("icon", "")
        label = self.icon_label_of.get(key, key or "?")
        glyph = (label[:1] or "◆")
        chip_bg = lighten(color_hex(item.get("color", -14999766)), 0.5)
        chip = tk.Label(row, text=glyph, bg=chip_bg, fg="#0B1220",
                        font=F_CHIP, padx=8, pady=1)
        chip.pack(side="left")
        ws.append(chip)

        typ = tk.Label(row, text=TYPE_SHORT.get(item.get("type", ""), ""),
                       bg=SURFACE2, fg=MUTED, font=F_SMALL)
        typ.pack(side="right")
        ws.append(typ)

        name = tk.Label(pad, text=truncate(item.get("label") or "이름 없음", 12),
                        bg=SURFACE2, fg=TEXT, font=F_CARD,
                        anchor="w", justify="left")
        name.pack(fill="x", pady=(8, 1))
        ws.append(name)

        val = tk.Label(pad, text=truncate(self._display_value(item), 18),
                       bg=SURFACE2, fg=MUTED, font=F_SMALL, anchor="w")
        val.pack(fill="x")
        ws.append(val)

        self._register(f, idx, "item", ws)

    def _build_empty_card(self, idx):
        f = tk.Frame(self.grid_frame, bg=BG, width=CARD_W, height=CARD_H,
                     highlightthickness=2, highlightbackground=BORDER,
                     cursor="hand2")
        f.pack_propagate(False)
        big = tk.Label(f, text="＋", bg=BG, fg="#3D4A5C",
                       font=(UI, 22, "bold"))
        big.place(relx=0.5, rely=0.36, anchor="center")
        hint = tk.Label(f, text="빈 칸 · 더블클릭", bg=BG, fg=MUTED, font=F_SMALL)
        hint.place(relx=0.5, rely=0.70, anchor="center")
        self._register(f, idx, "empty", [f, big, hint])

    def _build_add_card(self, idx):
        f = tk.Frame(self.grid_frame, bg=SURFACE, width=CARD_W, height=CARD_H,
                     highlightthickness=2, highlightbackground=BORDER,
                     cursor="hand2")
        f.pack_propagate(False)
        big = tk.Label(f, text="＋", bg=SURFACE, fg=ACCENT,
                       font=(UI, 20, "bold"))
        big.place(relx=0.5, rely=0.34, anchor="center")
        hint = tk.Label(f, text="버튼 추가", bg=SURFACE, fg=TEXT, font=F_CARD)
        hint.place(relx=0.5, rely=0.68, anchor="center")
        self._register(f, idx, "add", [f, big, hint])

    def _display_value(self, item):
        v = (item.get("value") or "").strip()
        if v.lower().startswith("shell:appsfolder"):
            v = v.split("\\")[-1]
        return v or "—"

    def _apply_borders(self, target=None):
        for idx, f in self._frame_of.items():
            if idx == target:
                col = ACCENT2
            elif idx == self.selected:
                col = ACCENT
            else:
                col = BORDER
            try:
                f.configure(highlightbackground=col)
            except tk.TclError:
                pass

    def _select(self, idx):
        self.selected = idx
        self._apply_borders()

    def _selected_index(self):
        if self.selected is None:
            return None
        items, _ = self._current_list()
        if 0 <= self.selected < len(items):
            return self.selected
        return None

    # ---------------------------------------------------------------- 카드 상호작용
    def _idx_of(self, event):
        return self._widget_index.get(str(event.widget))

    def _on_press(self, event):
        idx = self._idx_of(event)
        if idx is None:
            return
        self._press = (idx, event.x_root, event.y_root)
        self._dragging = False
        if self._kind_of.get(idx) in ("item", "empty"):
            self._select(idx)

    def _on_motion(self, event):
        if not self._press:
            return
        idx, x0, y0 = self._press
        if not self._dragging:
            if abs(event.x_root - x0) + abs(event.y_root - y0) > 8:
                self._dragging = True
        if self._dragging:
            self._apply_borders(target=self._target_at(event.x_root, event.y_root))

    def _target_at(self, x_root, y_root):
        for c in self.cards:
            if c["kind"] == "add":
                continue
            f = c["frame"]
            try:
                x, y = f.winfo_rootx(), f.winfo_rooty()
                w, h = f.winfo_width(), f.winfo_height()
            except tk.TclError:
                continue
            if x <= x_root < x + w and y <= y_root < y + h:
                return c["index"]
        return None

    def _on_release(self, event):
        if not self._press:
            return
        idx, x0, y0 = self._press
        self._press = None
        if self._dragging:
            self._dragging = False
            self._apply_borders()
            target = self._target_at(event.x_root, event.y_root)
            if target is not None and target != idx:
                self._move(idx, target)
            return
        if self._kind_of.get(idx) == "add":
            self.add_item()

    def _on_double(self, event):
        self._press = None
        idx = self._idx_of(event)
        if idx is None:
            return
        kind = self._kind_of.get(idx)
        if kind == "empty":
            self._select(idx)
            self._fill_slot(idx)
        elif kind == "item":
            self._select(idx)
            self.edit_selected()

    def _on_enter(self, event):
        idx = self._idx_of(event)
        if idx is None or idx == self.selected:
            return
        f = self._frame_of.get(idx)
        if f is not None:
            f.configure(highlightbackground="#3B4B63")

    def _on_leave(self, event):
        self._apply_borders()

    def _on_wheel(self, event):
        try:
            if not self.canvas.winfo_exists():
                return
            holder = self.canvas.master
            x, y = self.root.winfo_pointerxy()
            cx, cy = holder.winfo_rootx(), holder.winfo_rooty()
            if (cx <= x <= cx + holder.winfo_width()
                    and cy <= y <= cy + holder.winfo_height()):
                self.canvas.yview_scroll(int(-event.delta / 120), "units")
        except Exception:
            pass

    def _key_delete(self, event):
        if isinstance(self.root.focus_get(), (tk.Entry, ttk.Entry, ttk.Combobox)):
            return
        self.delete_item()

    def _key_edit(self, event):
        if isinstance(self.root.focus_get(), (tk.Entry, ttk.Entry, ttk.Combobox)):
            return
        self.edit_selected()

    # ---------------------------------------------------------------- 내 PC 앱 목록
    def _enumerate_apps(self, force=False):
        """list_apps.ps1 로 이 PC의 설치 프로그램 + 스토어 앱을 읽어온다."""
        if self._apps_cache and not force:
            return self._apps_cache
        try:
            p = subprocess.run(
                ["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass",
                 "-File", LIST_APPS_PS1],
                capture_output=True, timeout=120, creationflags=CREATE_NO_WINDOW)
            raw = (p.stdout or b"").decode("utf-8", "replace").strip()
            data = json.loads(raw)
            if isinstance(data, dict):
                data = [data]
            apps = [a for a in data
                    if isinstance(a, dict) and a.get("name") and a.get("value")]
            self._apps_cache = apps
            self._ui_log("내 PC 프로그램 %d개 불러옴" % len(apps))
            return apps
        except Exception as e:
            self._ui_log("앱 목록 오류: %s" % e)
            return []

    def _guess_icon(self, name):
        n = (name or "").lower()
        rules = [
            (("word", "winword", "한글", "문서", "note", "메모", "write", "editor"), "note"),
            (("excel", "calc", "계산", "스프레드", "sheet"), "calculator"),
            (("spotify", "music", "음악", "melon", "media", "player"), "music"),
            (("chrome", "edge", "browser", "웹", "opera", "firefox", "internet", "safari"), "globe"),
            (("putty", "ssh", "terminal", "cmd", "powershell", "console", "터미널"), "monitor"),
            (("claude", "gpt", "copilot", " ai", "lm studio"), "bolt"),
            (("folder", "explorer", "탐색", "파일", "file"), "folder"),
            (("camera", "카메라", "capture", "캡처", "screenshot", "snipping"), "camera"),
            (("settings", "설정", "control", "관리", "config"), "apps"),
            (("paint", "그림", "draw", "photo", "이미지", "gallery"), "star"),
            (("lock", "잠금", "security", "보안", "vault"), "lock"),
            (("code", "studio", "vscode", "개발", "ide", "android"), "keyboard"),
            (("game", "게임", "steam", "epic"), "bolt"),
        ]
        for kws, icon in rules:
            if any(k in n for k in kws) and icon in self.icon_keys:
                return icon
        return "apps" if "apps" in self.icon_keys else self.icon_keys[0]

    def _pick_app(self):
        """설치 프로그램 목록에서 하나를 선택한다. 'manual' 또는 None 반환."""
        self._set_status("내 PC 프로그램 목록 불러오는 중...")
        try:
            self.root.configure(cursor="watch")
            self.root.update_idletasks()
            apps = self._enumerate_apps()
        finally:
            self.root.configure(cursor="")
        if not apps:
            self._set_status("프로그램 목록을 불러오지 못했습니다", ok=False)
            messagebox.showwarning("알림",
                                   "설치된 프로그램 목록을 불러오지 못했습니다.\n"
                                   "[직접 추가]를 사용해 주세요.", parent=self.root)
            return None

        dlg = tk.Toplevel(self.root)
        dlg.title("내 컴퓨터에 설치된 프로그램")
        dlg.configure(bg=BG)
        dlg.transient(self.root)
        dlg.grab_set()
        dlg.geometry("900x640")
        dlg.minsize(700, 460)
        enable_dark_titlebar(dlg)

        head = tk.Frame(dlg, bg=BG)
        head.pack(fill="x", padx=18, pady=(16, 8))
        tk.Label(head, text="프로그램 선택", bg=BG, fg=TEXT,
                 font=F_H2).pack(side="left")
        self._pick_count = tk.Label(head, text="%d개" % len(apps), bg=BG,
                                    fg=MUTED, font=F_SMALL)
        self._pick_count.pack(side="right")

        search = tk.Frame(dlg, bg=BG)
        search.pack(fill="x", padx=18, pady=(0, 8))
        tk.Label(search, text="검색", bg=BG, fg=MUTED,
                 font=F_SMALL).pack(side="left", padx=(0, 8))
        q = tk.StringVar()
        ent = tk.Entry(search, textvariable=q, bg=SURFACE2, fg=TEXT,
                       insertbackground=TEXT, relief="flat", font=F_BODY,
                       highlightthickness=1, highlightbackground=BORDER,
                       highlightcolor=ACCENT)
        ent.pack(side="left", fill="x", expand=True, ipady=5)

        mid = tk.Frame(dlg, bg=BG)
        mid.pack(fill="both", expand=True, padx=18, pady=(0, 10))
        tv = ttk.Treeview(mid, columns=("kind", "value"),
                          show="tree headings", selectmode="browse",
                          style="Picker.Treeview")
        tv.heading("#0", text="프로그램 이름")
        tv.heading("kind", text="종류")
        tv.heading("value", text="실행 값")
        tv.column("#0", width=290, stretch=False)
        tv.column("kind", width=100, stretch=False)
        tv.column("value", width=440)
        tv.pack(side="left", fill="both", expand=True)
        sb = SlimScrollbar(mid, tv.yview)
        sb.pack(side="right", fill="y")
        tv.configure(yscrollcommand=sb.set)

        result = {"app": None}

        def fill(*_):
            tv.delete(*tv.get_children())
            term = q.get().strip().lower()
            n = 0
            for i, a in enumerate(apps):
                if term and term not in a["name"].lower():
                    continue
                kind = "스토어 앱" if a.get("kind") == "appx" else "설치 프로그램"
                tv.insert("", "end", iid=str(i), text=a["name"],
                          values=(kind, a["value"]))
                n += 1
            self._pick_count.configure(text="%d개 표시" % n)

        q.trace_add("write", fill)
        fill()

        def choose(*_):
            sel = tv.selection()
            if not sel:
                return
            result["app"] = apps[int(sel[0])]
            dlg.destroy()

        def manual():
            result["app"] = "manual"
            dlg.destroy()

        def rescan():
            self._pick_count.configure(text="다시 읽는 중...")
            dlg.configure(cursor="watch")
            dlg.update_idletasks()
            fresh = self._enumerate_apps(force=True)
            dlg.configure(cursor="")
            if fresh:
                apps.clear()
                apps.extend(fresh)
                fill()

        tv.bind("<Double-1>", choose)
        ent.bind("<Return>", choose)
        dlg.bind("<Escape>", lambda e: dlg.destroy())

        bot = tk.Frame(dlg, bg=BG)
        bot.pack(fill="x", padx=18, pady=(0, 14))
        make_button(bot, "선택하여 추가", choose, "primary").pack(side="left")
        make_button(bot, "직접 입력", manual).pack(side="left", padx=(6, 0))
        make_button(bot, "목록 새로고침", rescan).pack(side="left", padx=(6, 0))
        make_button(bot, "취소", dlg.destroy, "flat").pack(side="right")

        ent.focus_set()
        dlg.wait_window()
        return result["app"]

    # ---------------------------------------------------------------- 조작
    def _target_slot(self, items):
        if (self.selected is not None and 0 <= self.selected < len(items)
                and is_blank(items[self.selected])):
            return self.selected
        return next((i for i, b in enumerate(items) if is_blank(b)), None)

    def _insert_button(self, nb, open_edit):
        items, is_page = self._current_list()
        if is_page:
            slot = self._target_slot(items)
            if slot is None:
                messagebox.showinfo("알림", "이 페이지는 빈 칸이 없습니다.\n"
                                            "기존 버튼을 편집하거나 삭제하세요.",
                                    parent=self.root)
                return
            items[slot] = nb
            idx = slot
        else:
            if len(items) >= MAX_DOCK:
                messagebox.showinfo("알림", "커스텀 버튼은 최대 %d개입니다." % MAX_DOCK,
                                    parent=self.root)
                return
            items.append(nb)
            idx = len(items) - 1
        self.selected = idx
        self._refresh_tree()
        if open_edit:
            self._edit(idx, nb, is_page)
        self._save_and_push()

    def add_item(self):
        """[추가] → 내 PC 프로그램 목록에서 선택."""
        picked = self._pick_app()
        if picked is None:
            return
        if picked == "manual":
            self.add_manual()
            return
        nb = {
            "label": picked["name"][:26],
            "icon": self._guess_icon(picked["name"]),
            "type": "app",
            "value": picked["value"],
            "color": signed(0xFF23305A),
        }
        self._insert_button(nb, open_edit=False)
        self._set_status("%s 버튼을 추가했습니다" % picked["name"])

    def add_manual(self):
        nb = {"label": "새 버튼", "icon": "bolt", "type": "hotkey",
              "value": "", "color": signed(0xFF23305A)}
        self._insert_button(nb, open_edit=True)

    def _fill_slot(self, idx):
        items, is_page = self._current_list()
        if not is_page or idx >= len(items) or not is_blank(items[idx]):
            return
        picked = self._pick_app()
        if picked is None:
            return
        if picked == "manual":
            nb = {"label": "새 버튼", "icon": "bolt", "type": "hotkey",
                  "value": "", "color": signed(0xFF23305A)}
            items[idx] = nb
            self.selected = idx
            self._refresh_tree()
            self._edit(idx, nb, True)
            self._save_and_push()
            return
        items[idx] = {
            "label": picked["name"][:26],
            "icon": self._guess_icon(picked["name"]),
            "type": "app",
            "value": picked["value"],
            "color": signed(0xFF23305A),
        }
        self.selected = idx
        self._refresh_tree()
        self._save_and_push()
        self._set_status("%s 버튼을 %d번 칸에 넣었습니다" % (picked["name"], idx + 1))

    def delete_item(self):
        idx = self._selected_index()
        if idx is None:
            messagebox.showinfo("알림", "삭제할 항목을 선택하세요.", parent=self.root)
            return
        items, is_page = self._current_list()
        if is_page:
            items[idx] = dict(EMPTY)       # 그리드는 15칸 유지
        else:
            items.pop(idx)
            self.selected = min(idx, len(items) - 1) if items else None
        self._refresh_tree()
        self._save_and_push()

    def edit_selected(self):
        idx = self._selected_index()
        if idx is None:
            return
        items, is_page = self._current_list()
        if is_blank(items[idx]):
            if is_page:
                self._fill_slot(idx)
            return
        if self._edit(idx, items[idx], is_page):
            self._refresh_tree()
            self._save_and_push()

    def nudge(self, delta):
        idx = self._selected_index()
        if idx is None:
            return
        self._move(idx, idx + delta)

    def _move(self, src, dst):
        items, is_page = self._current_list()
        if src == dst or dst < 0 or dst >= len(items):
            return
        if is_page:
            items[src], items[dst] = items[dst], items[src]
        else:
            items.insert(dst, items.pop(src))
        self.selected = dst
        self._refresh_tree()
        self._save_and_push()

    # ---------------------------------------------------------------- 편집창
    def _edit(self, idx, item, is_page):
        dlg = tk.Toplevel(self.root)
        dlg.title("버튼 편집")
        dlg.configure(bg=BG)
        dlg.transient(self.root)
        dlg.grab_set()
        dlg.resizable(False, False)
        enable_dark_titlebar(dlg)

        state = {
            "icon": item.get("icon") or (self.icon_keys[0] if self.icon_keys else "bolt"),
            "type": item.get("type", "hotkey"),
            "color": item.get("color", -14999766),
        }
        if state["type"] not in TYPES:
            state["type"] = "hotkey"

        head = tk.Frame(dlg, bg=BG)
        head.pack(fill="x", padx=20, pady=(16, 6))
        tk.Label(head, text="버튼 편집", bg=BG, fg=TEXT, font=F_H2).pack(side="left")
        scope = "하단 도크" if not is_page else "페이지 %d" % self.scope_index
        tk.Label(head, text="%s  ·  %d번째" % (scope, idx + 1), bg=BG,
                 fg=MUTED, font=F_SMALL).pack(side="right")

        body = tk.Frame(dlg, bg=BG)
        body.pack(fill="both", expand=True, padx=20, pady=(0, 10))

        lcol = tk.Frame(body, bg=BG)
        lcol.pack(side="left", fill="y")
        rcol = tk.Frame(body, bg=BG)
        rcol.pack(side="left", fill="y", padx=(18, 0))

        def section(parent, title):
            box = tk.Frame(parent, bg=SURFACE)
            box.pack(fill="x", pady=(0, 10))
            tk.Label(box, text=title, bg=SURFACE, fg=MUTED,
                     font=(UI, 8, "bold")).pack(anchor="w", padx=12, pady=(10, 0))
            inner = tk.Frame(box, bg=SURFACE)
            inner.pack(fill="x", padx=12, pady=(6, 12))
            return inner

        def dark_entry(parent, text="", width=34):
            e = tk.Entry(parent, bg=SURFACE2, fg=TEXT, insertbackground=TEXT,
                         relief="flat", font=F_BODY, width=width,
                         highlightthickness=1, highlightbackground=BORDER,
                         highlightcolor=ACCENT)
            e.insert(0, text)
            e.pack(fill="x", ipady=5)
            return e

        e_name = dark_entry(section(lcol, "이름"), item.get("label", ""))

        type_box = section(lcol, "종류")
        type_btns = {}
        type_grid = tk.Frame(type_box, bg=SURFACE)
        type_grid.pack(fill="x")
        for i, t in enumerate(TYPES):
            b = tk.Button(type_grid, text=TYPE_SHORT[t], relief="flat", bd=0,
                          highlightthickness=0, font=F_SMALL, cursor="hand2",
                          padx=8, pady=6)
            b.grid(row=i // 3, column=i % 3, sticky="ew", padx=2, pady=2)
            type_btns[t] = b
        for c in range(3):
            type_grid.columnconfigure(c, weight=1)

        val_box = section(lcol, "값")
        e_value = dark_entry(val_box, item.get("value", ""))
        hint = tk.Label(val_box, text=TYPE_HINT[state["type"]], bg=SURFACE,
                        fg=MUTED, font=F_SMALL, justify="left", wraplength=330)
        hint.pack(anchor="w", pady=(6, 0))

        col_box = section(lcol, "색상")
        swatches = {}
        sw_grid = tk.Frame(col_box, bg=SURFACE)
        sw_grid.pack(fill="x")
        for i, (nm, hx) in enumerate(PALETTE):
            sw = tk.Label(sw_grid, bg="#" + hx, width=3, height=1,
                          relief="flat", bd=0, highlightthickness=2,
                          highlightbackground=BORDER, cursor="hand2")
            sw.grid(row=i // 6, column=i % 6, padx=3, pady=3, sticky="ew")
            sw.bind("<Button-1>", lambda e, h=hx: set_color(h))
            swatches[hx.upper()] = sw
        for c in range(6):
            sw_grid.columnconfigure(c, weight=1, uniform="sw")

        hexrow = tk.Frame(col_box, bg=SURFACE)
        hexrow.pack(fill="x", pady=(8, 0))
        tk.Label(hexrow, text="HEX", bg=SURFACE, fg=MUTED,
                 font=F_SMALL).pack(side="left", padx=(0, 8))
        e_hex = tk.Entry(hexrow, bg=SURFACE2, fg=TEXT, insertbackground=TEXT,
                         relief="flat", font=("Consolas", 10), width=10,
                         highlightthickness=1, highlightbackground=BORDER,
                         highlightcolor=ACCENT)
        e_hex.insert(0, color_hex(state["color"]))
        e_hex.pack(side="left", ipady=3, fill="x", expand=True)

        # -------- 오른쪽: 미리보기 + 아이콘
        pv_box = section(rcol, "미리보기")
        pv = tk.Frame(pv_box, bg=SURFACE2, width=250, height=104)
        pv.pack_propagate(False)
        pv.pack(fill="x")

        ic_box = section(rcol, "아이콘")
        ic_grid = tk.Frame(ic_box, bg=SURFACE)
        ic_grid.pack(fill="x")
        icon_btns = {}

        def refresh_preview(*_):
            for w in pv.winfo_children():
                w.destroy()
            name = e_name.get().strip() or "이름 없음"
            value = e_value.get().strip()
            if value.lower().startswith("shell:appsfolder"):
                value = value.split("\\")[-1]
            row = tk.Frame(pv, bg=SURFACE2)
            row.pack(fill="x", padx=12, pady=(10, 0))
            lab = self.icon_label_of.get(state["icon"], state["icon"] or "?")
            tk.Label(row, text=(lab[:1] or "◆"),
                     bg=lighten(color_hex(state["color"]), 0.5), fg="#0B1220",
                     font=F_CHIP, padx=8, pady=1).pack(side="left")
            tk.Label(row, text=TYPE_SHORT.get(state["type"], ""), bg=SURFACE2,
                     fg=MUTED, font=F_SMALL).pack(side="right")
            tk.Label(pv, text=truncate(name, 13), bg=SURFACE2, fg=TEXT,
                     font=(UI, 11, "bold"), anchor="w").pack(
                fill="x", padx=12, pady=(8, 0))
            tk.Label(pv, text=truncate(value, 22) or "—", bg=SURFACE2,
                     fg=MUTED, font=F_SMALL, anchor="w").pack(fill="x", padx=12)

        def set_icon(key):
            state["icon"] = key
            for k, b in icon_btns.items():
                if k == key:
                    b.configure(bg=ACCENT, fg="#0B1220", activebackground=ACCENT2)
                else:
                    b.configure(bg=SURFACE2, fg=TEXT, activebackground=SURFACE3)
            refresh_preview()

        def set_type(t):
            state["type"] = t
            for k, b in type_btns.items():
                if k == t:
                    b.configure(bg=ACCENT, fg="#0B1220", activebackground=ACCENT2,
                                activeforeground="#0B1220")
                else:
                    b.configure(bg=SURFACE2, fg=MUTED, activebackground=SURFACE3,
                                activeforeground=TEXT)
            hint.configure(text=TYPE_HINT[t])
            refresh_preview()

        def set_color(hexv):
            hexv = str(hexv).strip().lstrip("#")
            try:
                state["color"] = signed(0xFF000000 | int(hexv, 16))
            except ValueError:
                return
            cur = color_hex(state["color"]).upper().lstrip("#")
            e_hex.delete(0, "end")
            e_hex.insert(0, cur)
            for h, sw in swatches.items():
                sw.configure(highlightbackground=ACCENT if h == cur else BORDER)
            refresh_preview()

        def hex_typed(event=None):
            raw = e_hex.get().strip().lstrip("#")
            if len(raw) != 6:
                return
            try:
                v = int(raw, 16)
            except ValueError:
                return
            state["color"] = signed(0xFF000000 | v)
            cur = color_hex(state["color"]).upper().lstrip("#")
            for h, sw in swatches.items():
                sw.configure(highlightbackground=ACCENT if h == cur else BORDER)
            refresh_preview()

        for i, (key, lab) in enumerate(zip(self.icon_keys, self.icon_labels)):
            b = tk.Button(ic_grid, text=lab, relief="flat", bd=0,
                          highlightthickness=0, font=F_SMALL, cursor="hand2",
                          padx=4, pady=5)
            b.grid(row=i // 5, column=i % 5, sticky="ew", padx=2, pady=2)
            b.configure(command=lambda k=key: set_icon(k))
            icon_btns[key] = b
        for c in range(5):
            ic_grid.columnconfigure(c, weight=1, uniform="ic")

        for t in TYPES:
            type_btns[t].configure(command=lambda k=t: set_type(k))

        e_name.bind("<KeyRelease>", refresh_preview)
        e_value.bind("<KeyRelease>", refresh_preview)
        e_hex.bind("<KeyRelease>", hex_typed)

        set_type(state["type"])
        set_icon(state["icon"])
        set_color(color_hex(state["color"]).lstrip("#"))

        result = {"ok": False}

        def save():
            item["label"] = e_name.get().strip()
            item["icon"] = state["icon"]
            item["type"] = state["type"]
            item["value"] = e_value.get().strip()
            item["color"] = state["color"]
            result["ok"] = True
            dlg.destroy()

        foot = tk.Frame(dlg, bg=BG)
        foot.pack(fill="x", padx=20, pady=(0, 16))
        make_button(foot, "저장", save, "primary").pack(side="right")
        make_button(foot, "취소", dlg.destroy, "flat").pack(side="right", padx=(0, 8))

        dlg.bind("<Escape>", lambda e: dlg.destroy())
        e_name.focus_set()
        dlg.wait_window()
        return result["ok"]

    # ---------------------------------------------------------------- 동기화
    def _save_local(self):
        with open(CONFIG_FILE, "w", encoding="utf-8", newline="\n") as f:
            json.dump(self.config, f, ensure_ascii=False, indent=2)

    def _save_and_push(self):
        self._save_local()
        self._after_config()
        self._refresh_tree()
        self._set_status("태블릿에 반영 중...", ok=True)

        def worker():
            with self.sync_lock:
                try:
                    dev = self.device.get().strip()
                    # 1) 다음 콜드 부팅용: SharedPreferences XML 직접 저장
                    xml = build_xml(self.config)
                    with open(SYNC_XML, "w", encoding="utf-8", newline="\n") as f:
                        f.write(xml)
                    self._adb(["push", SYNC_XML, REMOTE_TMP])
                    # 중첩 인용 없이 run-as 에 직접 명령을 넘겨야 조용히 실패하지 않는다
                    self._adb(["shell", "run-as %s cp %s %s" %
                               (PKG, REMOTE_TMP, PREF)])

                    # 2) 실행 중인 앱용: 캐시를 우회하는 순수 JSON 파일
                    with open(LIVE_JSON, "w", encoding="utf-8", newline="\n") as f:
                        json.dump(self.config, f, ensure_ascii=False,
                                  separators=(",", ":"))
                    self._adb(["push", LIVE_JSON, REMOTE_JSON])
                    self._ui_log("push 완료 · 실시간 갱신 전송")

                    self._adb(["shell", "am broadcast -a %s --es config %s" %
                               (ACTION_RELOAD, REMOTE_JSON)])
                    self.root.after(0, lambda: self._set_status(
                        "반영 완료 · 태블릿 화면이 즉시 갱신되었습니다" +
                        ("" if dev else " (기기 미지정)")))
                    self.root.after(0, lambda t=self.config.get("theme", 0):
                                    self._log("동기화 완료 · theme=%d" % t))
                except Exception as e:
                    msg = str(e)
                    self.root.after(0, lambda m=msg: self._set_status(
                        "동기화 실패: %s" % m, ok=False))
                    self.root.after(0, lambda m=msg: self._log("오류: %s" % m))

        threading.Thread(target=worker, daemon=True).start()

    def _adb(self, args, timeout=25, raw=False):
        dev = self.device.get().strip()
        cmd = [self.adb]
        if dev:
            cmd += ["-s", dev]
        cmd += args
        p = subprocess.run(cmd, capture_output=True, timeout=timeout,
                           creationflags=CREATE_NO_WINDOW)
        out = (p.stdout or b"").decode("utf-8", "replace")
        err = (p.stderr or b"").decode("utf-8", "replace").strip()
        # adb shell 은 내부 명령이 실패해도 종료코드 0 을 주므로 stderr 를 직접 본다
        if err and re.search(r"denied|not found|no such|error|failed|permission",
                             err, re.I):
            raise RuntimeError(err.splitlines()[0][:160])
        if p.returncode != 0:
            raise RuntimeError((err or "adb 실패").splitlines()[0][:160])
        return out if raw else out.strip()

    # ---------------------------------------------------------------- 연결
    def _connect_async(self):
        self._set_conn("연결 확인 중...", ok=None)
        self._set_agent("PC 에이전트 확인 중", ok=True)
        self.lbl_agent.configure(fg=MUTED)

        def worker():
            try:
                dev = self.device.get().strip()
                if dev and ":" in dev:
                    subprocess.run([self.adb, "connect", dev], capture_output=True,
                                   timeout=15, creationflags=CREATE_NO_WINDOW)
                devices = subprocess.run([self.adb, "devices"], capture_output=True,
                                         timeout=15, creationflags=CREATE_NO_WINDOW)
                lines = [l for l in devices.stdout.decode("utf-8", "replace").splitlines()
                         if "\tdevice" in l]
                if lines:
                    found = lines[0].split("\t")[0]
                    self.root.after(0, lambda f=found: self.device.set(f))
                    self.root.after(0, lambda f=found: self._set_conn(
                        "adb 연결됨 · " + f, ok=True))
                else:
                    self.root.after(0, lambda: self._set_conn(
                        "adb 기기 없음 · IP 확인", ok=False))

                try:
                    urllib.request.urlopen("http://127.0.0.1:8765/ping",
                                           timeout=2).read()
                    ok, text = True, "PC 에이전트 실행 중"
                except Exception:
                    ok, text = False, "PC 에이전트 꺼짐"
                self.root.after(0, lambda o=ok, t=text: self._set_agent(t, o))
                self.root.after(0, lambda t=text: self._log(t))
            except Exception as e:
                msg = str(e)
                self.root.after(0, lambda m=msg: self._set_conn(
                    "adb 오류: %s" % m, ok=False))
        threading.Thread(target=worker, daemon=True).start()

    def _import_async(self):
        def worker():
            try:
                cmd = [self.adb]
                dev = self.device.get().strip()
                if dev:
                    cmd += ["-s", dev]
                cmd += ["exec-out", "run-as %s cat %s" % (PKG, PREF)]
                p = subprocess.run(cmd, capture_output=True, timeout=25,
                                   creationflags=CREATE_NO_WINDOW)
                xml = (p.stdout or b"").decode("utf-8", "replace")
                m = re.search(r'<string name="deck_json">(.*?)</string>', xml, re.S)
                if not m:
                    raise RuntimeError("태블릿 설정을 읽을 수 없습니다 (adb 연결 확인)")
                cfg = normalize(json.loads(html.unescape(m.group(1))))
                self.config = cfg
                self._save_local()
                self.root.after(0, self._after_config)
                self.root.after(0, self._refresh_tree)
                self.root.after(0, lambda: self._set_status("태블릿에서 가져왔습니다"))
                self.root.after(0, lambda: self._log(
                    "가져오기 완료 · pages=%d dock=%d" %
                    (len(cfg["pages"]), len(cfg["dock"]))))
            except Exception as e:
                msg = str(e)
                self.root.after(0, lambda m=msg: self._set_status(
                    "가져오기 실패: %s" % m, ok=False))
                self.root.after(0, lambda m=msg: self._log("가져오기 오류: %s" % m))
        threading.Thread(target=worker, daemon=True).start()


def main():
    enable_dpi_awareness()
    root = tk.Tk()
    DeckManager(root)
    root.mainloop()


if __name__ == "__main__":
    main()
