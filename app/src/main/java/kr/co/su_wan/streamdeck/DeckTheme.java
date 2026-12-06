package kr.co.su_wan.streamdeck;

/** 상용 스트림덱 느낌의 블랙 / 화이트 테마 팔레트. */
public final class DeckTheme {

    public static final int DARK = 0;
    public static final int LIGHT = 1;

    private DeckTheme() {
    }

    public static int normalize(int t) {
        return t == LIGHT ? LIGHT : DARK;
    }

    /** 기기 본체 상단 색 */
    public static int bodyStart(int t) {
        return t == LIGHT ? 0xFFFCFDFE : 0xFF181C24;
    }

    /** 기기 본체 하단 색 */
    public static int bodyEnd(int t) {
        return t == LIGHT ? 0xFFDDE2EA : 0xFF090B0F;
    }

    /** 본체 테두리 */
    public static int bodyStroke(int t) {
        return t == LIGHT ? 0xFFC4CAD6 : 0xFF303746;
    }

    public static int textPrimary(int t) {
        return t == LIGHT ? 0xFF171C27 : 0xFFF2F5FA;
    }

    public static int textSecondary(int t) {
        return t == LIGHT ? 0xFF697284 : 0xFF8D97A8;
    }

    public static int dotOff(int t) {
        return t == LIGHT ? 0xFFBAC2CF : 0xFF3A4152;
    }

    public static int dotOn(int t) {
        return 0xFF3DDC97;
    }

    public static int emptyIcon(int t) {
        return t == LIGHT ? 0xFF9AA4B4 : 0xFF5A6478;
    }

    /** 키 아이콘은 두 테마 모두 흰색 (광택 검정 키 위) */
    public static int keyIcon(int t) {
        return 0xFFF6F8FC;
    }

    public static int divider(int t) {
        return t == LIGHT ? 0xFFD6DBE4 : 0xFF262C38;
    }

    public static int frameRes(int t) {
        return t == LIGHT ? R.drawable.device_frame_light : R.drawable.device_frame_dark;
    }

    public static int wallpaperRes(int t) {
        return t == LIGHT ? R.drawable.bg_glass_light : R.drawable.bg_glass_dark;
    }

    public static int dockRes(int t) {
        return t == LIGHT ? R.drawable.dock_bg_light : R.drawable.dock_bg_dark;
    }
}
