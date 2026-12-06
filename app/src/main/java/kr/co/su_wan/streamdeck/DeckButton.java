package kr.co.su_wan.streamdeck;

import org.json.JSONException;
import org.json.JSONObject;

/** 스트림덱 버튼 하나의 설정 값. */
public class DeckButton {

    public static final int DEFAULT_COLOR = 0xFF1B1F2A;

    public String label = "";
    public String icon = "";
    public String type = "hotkey";
    public String value = "";
    public int color = DEFAULT_COLOR;

    public boolean isEmpty() {
        return label.isEmpty() && icon.isEmpty() && value.isEmpty();
    }

    public void clear() {
        label = "";
        icon = "";
        type = "hotkey";
        value = "";
        color = DEFAULT_COLOR;
    }

    public JSONObject toJson() {
        JSONObject o = new JSONObject();
        try {
            o.put("label", label);
            o.put("icon", icon);
            o.put("type", type);
            o.put("value", value);
            o.put("color", color);
        } catch (JSONException ignored) {
        }
        return o;
    }

    public static DeckButton fromJson(JSONObject o) {
        DeckButton b = new DeckButton();
        b.label = o.optString("label", "");
        String rawIcon = o.optString("icon", "");
        b.icon = rawIcon.isEmpty() ? "" : IconCatalog.migrate(rawIcon);
        b.type = o.optString("type", "hotkey");
        b.value = o.optString("value", "");
        b.color = o.optInt("color", DEFAULT_COLOR);
        return b;
    }
}
