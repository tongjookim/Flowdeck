#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Flow Deck Manager (Windows)
--------------------------------
태블릿 Flow Deck 앱의 버튼을 PC에서 관리합니다.

· 하단 커스텀 도크 / 3x5 페이지 버튼 추가 · 삭제 · 편집
· 드래그 앤 드롭으로 위치(순서) 이동
· 변경 즉시 태블릿에 반영 (adb 로 설정 저장 + am broadcast 로 실시간 갱신)
· 블랙 / 화이트 테마 원격 전환

Python 3 표준 라이브러리만 사용합니다. (pip 불필요)
실행: run_deck_manager.bat
"""

import html
import json
import os
import re
import shutil
import subprocess
import threading
import tkinter as tk
import urllib.request
from tkinter import ttk, messagebox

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

PALETTE = [
    ("기본(어두움)", "1B1F2A"), ("남색", "23305A"), ("초록", "1F3B2E"),
    ("자주", "3A2433"), ("황토", "3A3020"), ("회색", "2A2A33"),
    ("파랑", "1E3A6B"), ("청록", "1B6B8C"), ("라임", "237A2A"),
    ("분홍", "4A2A1F"), ("보라", "3B2A5A"), ("남록", "1B3B2E"),
]

EMPTY = {"label": "", "icon": "", "type": "hotkey", "value": "", "color": -14999766}
CREATE_NO_WINDOW = 0x08000000 if os.name == "nt" else 0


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


# --------------------------------------------------------------------------
# 메인 GUI
# --------------------------------------------------------------------------
class DeckManager:

    def __init__(self, root):
        self.root = root
        self.root.title("Flow Deck 관리자")
        self.root.geometry("1060x700")
        self.root.minsize(880, 560)

        self.adb = find_adb()
        self.device = tk.StringVar(value="172.30.1.30:5555")
        self.config = None
        self.scope_index = 0          # 0 = 도크, 1.. = 페이지 번호
        self.drag_from = None
        self.sync_lock = threading.Lock()
        self.icon_keys, self.icon_labels = load_catalog()

        self._build_ui()
        self._load_local_or_default()
        self._refresh_tree()
        self._connect_async()

    # ---------------------------------------------------------------- UI
    def _build_ui(self):
        top = ttk.Frame(self.root, padding=(10, 8))
        top.pack(fill="x")

        ttk.Label(top, text="태블릿:").pack(side="left")
        ttk.Entry(top, textvariable=self.device, width=24).pack(side="left", padx=(4, 6))
        ttk.Button(top, text="연결", command=self._connect_async).pack(side="left")
        ttk.Button(top, text="태블릿에서 가져오기", command=self._import_async).pack(side="left", padx=(10, 0))

        self.lbl_conn = ttk.Label(top, text="연결 확인 중...", foreground="#666666")
        self.lbl_conn.pack(side="right")

        bar = ttk.Frame(self.root, padding=(10, 4))
        bar.pack(fill="x")

        ttk.Label(bar, text="영역:").pack(side="left")
        self.cmb_scope = ttk.Combobox(bar, state="readonly", width=22)
        self.cmb_scope.pack(side="left", padx=(4, 10))
        self.cmb_scope.bind("<<ComboboxSelected>>", lambda e: self._on_scope())

        ttk.Label(bar, text="테마:").pack(side="left")
        self.cmb_theme = ttk.Combobox(bar, state="readonly", width=10,
                                      values=["블랙", "화이트"])
        self.cmb_theme.pack(side="left", padx=(4, 10))
        self.cmb_theme.bind("<<ComboboxSelected>>", lambda e: self._on_theme())

        ttk.Button(bar, text="추가 (내 PC 앱)", command=self.add_item).pack(side="left", padx=2)
        ttk.Button(bar, text="직접 추가", command=self.add_manual).pack(side="left", padx=2)
        ttk.Button(bar, text="삭제", command=self.delete_item).pack(side="left", padx=2)
        ttk.Button(bar, text="편집", command=self.edit_selected).pack(side="left", padx=2)
        ttk.Button(bar, text="위로", command=lambda: self.nudge(-1)).pack(side="left", padx=2)
        ttk.Button(bar, text="아래로", command=lambda: self.nudge(1)).pack(side="left", padx=2)

        ttk.Label(bar, text="  ← 목록을 끌어서 순서 변경", foreground="#777777").pack(side="left")

        mid = ttk.Frame(self.root, padding=(10, 4))
        mid.pack(fill="both", expand=True)

        self.tree = ttk.Treeview(
            mid, columns=("name", "icon", "type", "value", "color"),
            show="tree headings", selectmode="browse")
        self.tree.heading("#0", text="#")
        self.tree.heading("name", text="이름")
        self.tree.heading("icon", text="아이콘")
        self.tree.heading("type", text="종류")
        self.tree.heading("value", text="값")
        self.tree.heading("color", text="색상")
        self.tree.column("#0", width=46, anchor="center", stretch=False)
        self.tree.column("name", width=150)
        self.tree.column("icon", width=110)
        self.tree.column("type", width=110)
        self.tree.column("value", width=360)
        self.tree.column("color", width=90, anchor="center")
        self.tree.pack(side="left", fill="both", expand=True)

        sb = ttk.Scrollbar(mid, orient="vertical", command=self.tree.yview)
        sb.pack(side="right", fill="y")
        self.tree.configure(yscrollcommand=sb.set)

        self.tree.bind("<ButtonPress-1>", self._drag_start)
        self.tree.bind("<B1-Motion>", self._drag_motion)
        self.tree.bind("<ButtonRelease-1>", self._drag_drop)
        self.tree.bind("<Double-1>", lambda e: self.edit_selected())

        bottom = ttk.Frame(self.root, padding=(10, 6))
        bottom.pack(fill="x")
        self.lbl_sync = ttk.Label(bottom, text="변경 사항은 즉시 태블릿에 반영됩니다.",
                                  foreground="#1B7F45")
        self.lbl_sync.pack(side="left")

        self.log = tk.Text(self.root, height=5, state="disabled",
                           background="#101318", foreground="#B9C2D0",
                           font=("Consolas", 9))
        self.log.pack(fill="x", padx=10, pady=(0, 8))

    def _log(self, msg):
        self.log.configure(state="normal")
        self.log.insert("end", msg.rstrip() + "\n")
        self.log.see("end")
        self.log.configure(state="disabled")

    def _set_status(self, text, ok=True):
        self.lbl_sync.configure(text=text,
                                foreground="#1B7F45" if ok else "#B03030")

    def _set_conn(self, text, ok=True):
        self.lbl_conn.configure(text=text,
                                foreground="#1B7F45" if ok else "#B03030")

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
            self._log("기본 구성으로 시작합니다. [태블릿에서 가져오기]를 눌러 동기화하세요.")
        self._after_config()

    def _after_config(self):
        opts = ["하단 커스텀 도크"]
        for i in range(len(self.config["pages"])):
            opts.append("페이지 %d (3×5)" % (i + 1))
        self.cmb_scope.configure(values=opts)
        if self.scope_index >= len(opts):
            self.scope_index = 0
        self.cmb_scope.current(self.scope_index)
        self.cmb_theme.current(self.config.get("theme", 0))

    def _current_list(self):
        if self.scope_index == 0:
            return self.config["dock"], False
        idx = min(self.scope_index - 1, len(self.config["pages"]) - 1)
        return self.config["pages"][idx], True

    def _on_scope(self):
        self.scope_index = self.cmb_scope.current()
        self._refresh_tree()

    def _on_theme(self):
        self.config["theme"] = self.cmb_theme.current()
        self._save_and_push()

    def _refresh_tree(self):
        self.tree.delete(*self.tree.get_children())
        items, is_page = self._current_list()
        label_of = dict(zip(self.icon_keys, self.icon_labels))
        for i, b in enumerate(items):
            name = b.get("label") or "(빈 칸)"
            icon = label_of.get(b.get("icon", ""), b.get("icon") or "-")
            typ = TYPE_LABEL.get(b.get("type", ""), b.get("type", ""))
            val = b.get("value", "")
            col = color_hex(b.get("color", -14999766))
            self.tree.insert("", "end", iid=str(i), text=str(i + 1),
                             values=(name, icon, typ, val, col))

    def _selected_index(self):
        sel = self.tree.selection()
        if not sel:
            return None
        try:
            return int(sel[0])
        except ValueError:
            return None

    # ---------------------------------------------------------------- 내 PC 앱 목록
    def _enumerate_apps(self):
        """list_apps.ps1 로 이 PC의 설치 프로그램 + 스토어 앱을 읽어온다."""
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
                                   "[직접 추가]를 사용해 주세요.")
            return None

        dlg = tk.Toplevel(self.root)
        dlg.title("내 컴퓨터에 설치된 프로그램")
        dlg.transient(self.root)
        dlg.grab_set()
        dlg.geometry("860x600")
        dlg.minsize(640, 420)

        top = ttk.Frame(dlg, padding=(10, 8))
        top.pack(fill="x")
        ttk.Label(top, text="검색:").pack(side="left")
        q = tk.StringVar()
        ent = ttk.Entry(top, textvariable=q, width=44)
        ent.pack(side="left", padx=(4, 8))
        ttk.Label(top, text="%d개 프로그램" % len(apps)).pack(side="right")

        mid = ttk.Frame(dlg, padding=(10, 4))
        mid.pack(fill="both", expand=True)
        tv = ttk.Treeview(mid, columns=("kind", "value"),
                          show="tree headings", selectmode="browse")
        tv.heading("#0", text="프로그램 이름")
        tv.heading("kind", text="종류")
        tv.heading("value", text="실행 값")
        tv.column("#0", width=280, stretch=False)
        tv.column("kind", width=90, stretch=False)
        tv.column("value", width=420)
        tv.pack(side="left", fill="both", expand=True)
        sb = ttk.Scrollbar(mid, orient="vertical", command=tv.yview)
        sb.pack(side="right", fill="y")
        tv.configure(yscrollcommand=sb.set)

        result = {"app": None}

        def fill(*_):
            tv.delete(*tv.get_children())
            term = q.get().strip().lower()
            for i, a in enumerate(apps):
                if term and term not in a["name"].lower():
                    continue
                kind = "스토어 앱" if a.get("kind") == "appx" else "설치 프로그램"
                tv.insert("", "end", iid=str(i), text=a["name"],
                          values=(kind, a["value"]))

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

        tv.bind("<Double-1>", choose)
        ent.bind("<Return>", choose)

        bot = ttk.Frame(dlg, padding=(10, 8))
        bot.pack(fill="x")
        ttk.Button(bot, text="선택하여 추가", command=choose).pack(side="left")
        ttk.Button(bot, text="직접 입력", command=manual).pack(side="left", padx=6)
        ttk.Button(bot, text="취소", command=dlg.destroy).pack(side="right")
        ent.focus_set()
        dlg.wait_window()
        return result["app"]

    # ---------------------------------------------------------------- 조작
    def _insert_button(self, nb, open_edit):
        items, is_page = self._current_list()
        if is_page:
            slot = next((i for i, b in enumerate(items)
                         if not (b.get("label") or b.get("icon") or b.get("value"))), None)
            if slot is None:
                messagebox.showinfo("알림", "이 페이지는 빈 칸이 없습니다. 기존 버튼을 편집하세요.")
                return
            items[slot] = nb
            idx = slot
        else:
            if len(items) >= MAX_DOCK:
                messagebox.showinfo("알림", "커스텀 버튼은 최대 %d개입니다." % MAX_DOCK)
                return
            items.append(nb)
            idx = len(items) - 1
        self._refresh_tree()
        self.tree.selection_set(str(idx))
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

    def delete_item(self):
        idx = self._selected_index()
        if idx is None:
            messagebox.showinfo("알림", "삭제할 항목을 선택하세요.")
            return
        items, is_page = self._current_list()
        if is_page:
            items[idx] = dict(EMPTY)       # 그리드는 15칸 유지
        else:
            items.pop(idx)
        self._refresh_tree()
        self._save_and_push()

    def edit_selected(self):
        idx = self._selected_index()
        if idx is None:
            return
        items, is_page = self._current_list()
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
        self._refresh_tree()
        self.tree.selection_set(str(dst))
        self._save_and_push()

    # ---------------------------------------------------------------- 편집창
    def _edit(self, idx, item, is_page):
        dlg = tk.Toplevel(self.root)
        dlg.title("버튼 편집  #%d" % (idx + 1))
        dlg.transient(self.root)
        dlg.grab_set()
        dlg.resizable(False, False)

        frm = ttk.Frame(dlg, padding=14)
        frm.pack(fill="both", expand=True)

        icon_choices = ["%s  (%s)" % (lab, key)
                        for key, lab in zip(self.icon_keys, self.icon_labels)]
        type_choices = ["%s  (%s)" % (TYPE_LABEL[t], t) for t in TYPES]
        color_choices = ["%s  (#%s)" % (n, h) for n, h in PALETTE]

        def add_row(label, widget):
            ttk.Label(frm, text=label, width=10).grid(
                column=0, row=add_row.r, sticky="w", pady=4)
            widget.grid(column=1, row=add_row.r, sticky="ew", pady=4)
            add_row.r += 1
            return widget

        add_row.r = 0
        e_name = add_row("이름", ttk.Entry(frm, width=42))
        c_icon = add_row("아이콘", ttk.Combobox(frm, values=icon_choices,
                                              state="readonly", width=40))
        c_type = add_row("종류", ttk.Combobox(frm, values=type_choices,
                                            state="readonly", width=40))
        e_value = add_row("값", ttk.Entry(frm, width=42))
        e_color = add_row("색상 HEX", ttk.Entry(frm, width=42))
        c_preset = add_row("색상 프리셋", ttk.Combobox(frm, values=color_choices,
                                                  state="readonly", width=40))

        e_name.insert(0, item.get("label", ""))
        e_value.insert(0, item.get("value", ""))
        e_color.insert(0, color_hex(item.get("color", -14999766)))

        cur_icon = item.get("icon", "")
        ci = self.icon_keys.index(cur_icon) if cur_icon in self.icon_keys else 0
        c_icon.current(ci)
        cur_type = item.get("type", "hotkey")
        c_type.current(TYPES.index(cur_type) if cur_type in TYPES else 0)

        def pick_preset(event=None):
            i = c_preset.current()
            if i >= 0:
                e_color.delete(0, "end")
                e_color.insert(0, "#" + PALETTE[i][1])
        c_preset.bind("<<ComboboxSelected>>", pick_preset)

        result = {"ok": False}

        def save():
            item["label"] = e_name.get().strip()
            item["icon"] = self.icon_keys[max(0, c_icon.current())]
            item["type"] = TYPES[max(0, c_type.current())]
            item["value"] = e_value.get().strip()
            item["color"] = parse_color(e_color.get(), item.get("color", -14999766))
            result["ok"] = True
            dlg.destroy()

        btns = ttk.Frame(frm)
        btns.grid(column=0, row=add_row.r, columnspan=2, pady=(12, 0))
        ttk.Button(btns, text="저장", command=save).pack(side="left", padx=4)
        ttk.Button(btns, text="취소", command=dlg.destroy).pack(side="left", padx=4)

        frm.columnconfigure(1, weight=1)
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
                    self.root.after(0, lambda: self._log(
                        "동기화 완료 · theme=%d" % self.config.get("theme", 0)))
                except Exception as e:
                    self.root.after(0, lambda: self._set_status(
                        "동기화 실패: %s" % e, ok=False))
                    self.root.after(0, lambda: self._log("오류: %s" % e))
        threading.Thread(target=worker, daemon=True).start()

    def _ui_log(self, msg):
        self.root.after(0, lambda: self._log(msg))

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
                    self.root.after(0, lambda: self.device.set(found))
                    self.root.after(0, lambda: self._set_conn("adb 연결됨: " + found))
                else:
                    self.root.after(0, lambda: self._set_conn(
                        "adb 기기 없음 · 태블릿 주소 확인", ok=False))

                # PC 에이전트 상태
                try:
                    urllib.request.urlopen("http://127.0.0.1:8765/ping", timeout=2).read()
                    agent = "에이전트 실행 중"
                except Exception:
                    agent = "에이전트 꺼짐"
                self.root.after(0, lambda: self._log(agent))
            except Exception as e:
                self.root.after(0, lambda: self._set_conn("adb 오류: %s" % e, ok=False))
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
                self.root.after(0, lambda: self._set_status(
                    "가져오기 실패: %s" % e, ok=False))
                self.root.after(0, lambda: self._log("가져오기 오류: %s" % e))
        threading.Thread(target=worker, daemon=True).start()

    # ---------------------------------------------------------------- DnD
    def _drag_start(self, event):
        row = self.tree.identify_row(event.y)
        self.drag_from = int(row) if row else None

    def _drag_motion(self, event):
        if self.drag_from is None:
            return
        row = self.tree.identify_row(event.y)
        if row:
            self.tree.selection_set(row)

    def _drag_drop(self, event):
        if self.drag_from is None:
            return
        row = self.tree.identify_row(event.y)
        src = self.drag_from
        self.drag_from = None
        if row and int(row) != src:
            self._move(src, int(row))


def main():
    root = tk.Tk()
    try:
        root.call("tk", "scaling", 1.0)
    except Exception:
        pass
    DeckManager(root)
    root.mainloop()


if __name__ == "__main__":
    main()
