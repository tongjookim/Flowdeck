package kr.co.su_wan.streamdeck;

import android.content.Context;
import android.content.SharedPreferences;

import org.json.JSONArray;
import org.json.JSONException;
import org.json.JSONObject;

import java.util.ArrayList;
import java.util.List;

/** 덱 구성(페이지/하단 커스텀 도크/PC 주소)을 SharedPreferences 에 저장한다. */
public class DeckStore {

    public static final int COLS = 5;
    public static final int ROWS = 3;
    public static final int PER_PAGE = COLS * ROWS;
    public static final int MAX_DOCK = 12;

    private static final String PREFS = "streamdeck";
    private static final String KEY = "deck_json";

    private final SharedPreferences sp;

    public String host = "192.168.0.10";
    public int port = 8765;
    public String token = "";

    /** 블루투스 HID 로 PC 를 제어할 때 사용하는 마지막 기기. */
    public String btAddress = "";
    public String btName = "";

    /** 0 = 블랙(기본), 1 = 화이트 */
    public int theme = DeckTheme.DARK;

    public final List<List<DeckButton>> pages = new ArrayList<>();
    /** 화면 아래에 항상 보이는 사용자 정의(커스텀) 버튼들. */
    public final List<DeckButton> dock = new ArrayList<>();

    public DeckStore(Context c) {
        sp = c.getSharedPreferences(PREFS, Context.MODE_PRIVATE);
    }

    public void load() {
        applyJson(sp.getString(KEY, null));
    }

    /**
     * 외부(Windows 관리 프로그램)에서 전달한 JSON 문자열을 직접 적용한다.
     * SharedPreferences 는 프로세스가 파일을 메모리에 캐시하므로,
     * run-as cp 로 파일만 바꿔서는 실행 중인 앱이 못 읽는다.
     */
    public void applyJson(String s) {
        pages.clear();
        dock.clear();
        if (s == null) {
            defaults();
            defaultDock();
            save();
            return;
        }
        boolean hasPages = false;
        boolean hasDock = false;
        try {
            JSONObject root = new JSONObject(s);
            host = root.optString("host", host);
            port = root.optInt("port", port);
            token = root.optString("token", "");
            btAddress = root.optString("btAddress", "");
            btName = root.optString("btName", "");
            theme = DeckTheme.normalize(root.optInt("theme", DeckTheme.DARK));

            JSONArray ps = root.optJSONArray("pages");
            if (ps != null) {
                hasPages = true;
                for (int i = 0; i < ps.length(); i++) {
                    JSONArray arr = ps.getJSONArray(i);
                    List<DeckButton> page = new ArrayList<>();
                    for (int j = 0; j < PER_PAGE; j++) {
                        if (j < arr.length()) {
                            page.add(DeckButton.fromJson(arr.getJSONObject(j)));
                        } else {
                            page.add(new DeckButton());
                        }
                    }
                    pages.add(page);
                }
            }

            JSONArray dk = root.optJSONArray("dock");
            if (dk != null) {
                hasDock = true;
                for (int i = 0; i < dk.length() && dock.size() < MAX_DOCK; i++) {
                    dock.add(DeckButton.fromJson(dk.getJSONObject(i)));
                }
            }
        } catch (Exception e) {
            pages.clear();
            dock.clear();
            hasPages = false;
            hasDock = false;
        }
        // 관리 프로그램이 의도적으로 비워 둔 경우에는 기본값을 되살리지 않는다.
        if (!hasPages) {
            defaults();
        }
        if (!hasDock) {
            defaultDock();
            save();
        }
    }

    public void save() {
        JSONObject root = new JSONObject();
        try {
            root.put("host", host);
            root.put("port", port);
            root.put("token", token);
            root.put("btAddress", btAddress);
            root.put("btName", btName);
            root.put("theme", theme);

            JSONArray ps = new JSONArray();
            for (List<DeckButton> page : pages) {
                JSONArray arr = new JSONArray();
                for (DeckButton b : page) {
                    arr.put(b.toJson());
                }
                ps.put(arr);
            }
            root.put("pages", ps);

            JSONArray dk = new JSONArray();
            for (DeckButton b : dock) {
                dk.put(b.toJson());
            }
            root.put("dock", dk);
        } catch (JSONException ignored) {
        }
        sp.edit().putString(KEY, root.toString()).apply();
    }

    public List<DeckButton> newPage() {
        List<DeckButton> p = new ArrayList<>();
        for (int i = 0; i < PER_PAGE; i++) {
            p.add(new DeckButton());
        }
        return p;
    }

    public void addPage() {
        pages.add(newPage());
        save();
    }

    public boolean removePage(int index) {
        if (pages.size() <= 1 || index < 0 || index >= pages.size()) {
            return false;
        }
        pages.remove(index);
        save();
        return true;
    }

    public boolean addDock(DeckButton b) {
        if (dock.size() >= MAX_DOCK) {
            return false;
        }
        dock.add(b);
        save();
        return true;
    }

    public void removeDock(DeckButton b) {
        dock.remove(b);
        save();
    }

    private void defaults() {
        List<DeckButton> p = new ArrayList<>();
        p.add(make("복사", "copy", "hotkey", "CTRL+C", 0xFF23305A));
        p.add(make("잘라내기", "cut", "hotkey", "CTRL+X", 0xFF23305A));
        p.add(make("실행취소", "undo", "hotkey", "CTRL+Z", 0xFF23305A));
        p.add(make("저장", "save", "hotkey", "CTRL+S", 0xFF1F3B2E));
        p.add(make("검색", "search", "hotkey", "WIN+S", 0xFF1F3B2E));

        p.add(make("볼륨 -", "volume_down", "media", "volume_down", 0xFF3A2433));
        p.add(make("볼륨 +", "volume_up", "media", "volume_up", 0xFF3A2433));
        p.add(make("음소거", "mute", "media", "mute", 0xFF3A2433));
        p.add(make("재생/일시정지", "play_pause", "media", "play_pause", 0xFF3A3020));
        p.add(make("다음 곡", "next", "media", "next", 0xFF3A3020));

        p.add(make("구글", "globe", "app", "https://www.google.com", 0xFF2A2A33));
        p.add(make("메모장", "note", "app", "notepad", 0xFF2A2A33));
        p.add(make("계산기", "calculator", "app", "calc", 0xFF2A2A33));
        p.add(make("화면 잠금", "lock", "cmd", "rundll32.exe user32.dll,LockWorkStation", 0xFF3A2433));
        p.add(new DeckButton());

        pages.add(p);
        save();
    }

    private void defaultDock() {
        dock.add(make("캡처", "screenshot", "hotkey", "WIN+SHIFT+S", 0xFF23305A));
        dock.add(make("작업 관리자", "apps", "hotkey", "CTRL+SHIFT+ESC", 0xFF3A3020));
        dock.add(make("탐색기", "folder", "hotkey", "WIN+E", 0xFF1F3B2E));
        dock.add(make("PC 잠금", "lock", "cmd", "rundll32.exe user32.dll,LockWorkStation", 0xFF3A2433));

        // 자주 쓰는 앱 (Windows / Mac 에이전트 양쪽에서 동작)
        dock.add(make("Claude", "bolt", "app", "claude", 0xFF4A2A1F));
        dock.add(make("PuTTY", "monitor", "app",
                "C:\\Program Files\\PuTTY\\putty.exe", 0xFF1B3B2E));
        dock.add(make("MS Word", "note", "app", "winword.exe", 0xFF1E3A6B));
        dock.add(make("MS Excel", "calculator", "app", "excel.exe", 0xFF1F5236));
        dock.add(make("Spotify", "music", "app",
                "https://open.spotify.com", 0xFF1A4A2A));
    }

    private static DeckButton make(String label, String icon, String type, String value, int color) {
        DeckButton b = new DeckButton();
        b.label = label;
        b.icon = icon;
        b.type = type;
        b.value = value;
        b.color = color;
        return b;
    }
}
