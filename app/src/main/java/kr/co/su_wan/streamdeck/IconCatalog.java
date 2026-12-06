package kr.co.su_wan.streamdeck;

import java.util.HashMap;
import java.util.Map;

/** 버튼 아이콘(VectorDrawable) 목록. 이모지 대신 벡터 아이콘을 쓴다. */
public final class IconCatalog {

    public static final String[] KEYS = {
            "copy",
            "cut",
            "undo",
            "save",
            "search",
            "volume_down",
            "volume_up",
            "mute",
            "play_pause",
            "next",
            "prev",
            "stop",
            "globe",
            "note",
            "calculator",
            "lock",
            "power",
            "keyboard",
            "monitor",
            "folder",
            "wifi",
            "bluetooth",
            "camera",
            "mic",
            "star",
            "plus",
            "bolt",
            "moon",
            "screenshot",
            "apps",
            "link",
            "close",
            "brightness",
            "music",
            "blank"
    };

    public static final String[] LABELS = {
            "복사",
            "자르기",
            "되돌리기",
            "저장",
            "검색",
            "볼륨 작게",
            "볼륨 크게",
            "음소거",
            "재생/정지",
            "다음 곡",
            "이전 곡",
            "정지",
            "웹/브라우저",
            "메모장",
            "계산기",
            "잠금",
            "전원",
            "키보드",
            "모니터",
            "폴더",
            "와이파이",
            "블루투스",
            "카메라",
            "마이크",
            "즐겨찾기",
            "추가",
            "실행",
            "야간",
            "화면 캡처",
            "앱 목록",
            "열기",
            "닫기",
            "밝기",
            "음악",
            "없음"
    };

    private static final int[] RES = {
            R.drawable.ic_deck_copy,
            R.drawable.ic_deck_cut,
            R.drawable.ic_deck_undo,
            R.drawable.ic_deck_save,
            R.drawable.ic_deck_search,
            R.drawable.ic_deck_volume_down,
            R.drawable.ic_deck_volume_up,
            R.drawable.ic_deck_mute,
            R.drawable.ic_deck_play_pause,
            R.drawable.ic_deck_next,
            R.drawable.ic_deck_prev,
            R.drawable.ic_deck_stop,
            R.drawable.ic_deck_globe,
            R.drawable.ic_deck_note,
            R.drawable.ic_deck_calculator,
            R.drawable.ic_deck_lock,
            R.drawable.ic_deck_power,
            R.drawable.ic_deck_keyboard,
            R.drawable.ic_deck_monitor,
            R.drawable.ic_deck_folder,
            R.drawable.ic_deck_wifi,
            R.drawable.ic_deck_bluetooth,
            R.drawable.ic_deck_camera,
            R.drawable.ic_deck_mic,
            R.drawable.ic_deck_star,
            R.drawable.ic_deck_plus,
            R.drawable.ic_deck_bolt,
            R.drawable.ic_deck_moon,
            R.drawable.ic_deck_screenshot,
            R.drawable.ic_deck_apps,
            R.drawable.ic_deck_link,
            R.drawable.ic_deck_close,
            R.drawable.ic_deck_brightness,
            R.drawable.ic_deck_music,
            R.drawable.ic_deck_blank
    };

    private static final Map<String, String> LEGACY = new HashMap<>();

    static {
        // 예전 버전에서 이모지로 저장된 버튼을 벡터 아이콘으로 변환
        LEGACY.put("\uD83D\uDCCB", "copy");
        LEGACY.put("\u2702\uFE0F", "cut");
        LEGACY.put("\u2702", "cut");
        LEGACY.put("\u21A9\uFE0F", "undo");
        LEGACY.put("\u21A9", "undo");
        LEGACY.put("\uD83D\uDCBE", "save");
        LEGACY.put("\uD83D\uDD0D", "search");
        LEGACY.put("\uD83D\uDD09", "volume_down");
        LEGACY.put("\uD83D\uDD0A", "volume_up");
        LEGACY.put("\uD83D\uDD07", "mute");
        LEGACY.put("\u23EF", "play_pause");
        LEGACY.put("\u23ED", "next");
        LEGACY.put("\uD83C\uDF10", "globe");
        LEGACY.put("\uD83D\uDCDD", "note");
        LEGACY.put("\uD83E\uDDEE", "calculator");
        LEGACY.put("\uD83D\uDD12", "lock");
    }

    private IconCatalog() {
    }

    public static boolean isKey(String key) {
        if (key == null) {
            return false;
        }
        for (String k : KEYS) {
            if (k.equals(key)) {
                return true;
            }
        }
        return false;
    }

    public static int indexOf(String key) {
        for (int i = 0; i < KEYS.length; i++) {
            if (KEYS[i].equals(key)) {
                return i;
            }
        }
        return -1;
    }

    public static int resId(String key) {
        int i = indexOf(migrate(key));
        if (i < 0) {
            i = indexOf("bolt");
        }
        return RES[i];
    }

    /** 과거 이모지 값을 아이콘 키로 변환한다. */
    public static String migrate(String icon) {
        if (icon == null || icon.isEmpty()) {
            return "bolt";
        }
        if (isKey(icon)) {
            return icon;
        }
        String mapped = LEGACY.get(icon);
        return mapped == null ? "bolt" : mapped;
    }
}
