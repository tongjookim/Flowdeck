package kr.co.su_wan.streamdeck;

import android.content.Context;
import android.graphics.drawable.Drawable;
import android.graphics.drawable.GradientDrawable;
import android.graphics.drawable.LayerDrawable;

/**
 * 상용 스트림덱 키: 둥근 광택 면 + 컬러 글로우 링 + 상단 하이라이트 + 하단 음영.
 * - 블랙 테마 : 컬러 그라데이션 키 (Elgato Flow Deck)
 * - 화이트 테마 : 검정 광택 키 + 컬러 글로우 테두리 (Flow Deck Neo/화이트 모델)
 */
public final class GlassBackground {

    private GlassBackground() {
    }

    private static int alpha(int color, int a) {
        return (color & 0x00FFFFFF) | (a << 24);
    }

    private static int mix(int color, int other, float f) {
        int r = (int) (((color >> 16) & 0xFF) * (1 - f) + ((other >> 16) & 0xFF) * f);
        int g = (int) (((color >> 8) & 0xFF) * (1 - f) + ((other >> 8) & 0xFF) * f);
        int b = (int) ((color & 0xFF) * (1 - f) + (other & 0xFF) * f);
        return 0xFF000000 | (r << 16) | (g << 8) | b;
    }

    /** 하위 호환용 (기본 블랙 테마) */
    public static Drawable make(Context ctx, int color, boolean empty) {
        return make(ctx, color, empty, DeckTheme.DARK);
    }

    public static Drawable make(Context ctx, int color, boolean empty, int theme) {
        float d = ctx.getResources().getDisplayMetrics().density;
        int radius = Math.round(15 * d);
        int stroke = Math.max(1, Math.round(1.2f * d));
        int inset = Math.max(2, Math.round(2.5f * d));

        int top;
        int bottom;
        int rim;
        int glow = 0;
        int sheenTop;

        if (empty) {
            // 빈 슬롯: 테마에 맞는 은은한 면
            top = theme == DeckTheme.LIGHT ? 0xFFF1F3F8 : 0xFF1A1F2A;
            bottom = theme == DeckTheme.LIGHT ? 0xFFD8DDE6 : 0xFF0C0F15;
            rim = theme == DeckTheme.LIGHT ? 0xFFBFC6D2 : 0x22FFFFFF;
            sheenTop = 0x18FFFFFF;
        } else if (theme == DeckTheme.LIGHT) {
            // 화이트 본체 + 검정 광택 키 + 컬러 글로우 링
            top = 0xFF272C36;
            bottom = 0xFF090B0F;
            rim = alpha(color, 0xDD);
            glow = alpha(color, 0x77);
            sheenTop = 0x34FFFFFF;
        } else {
            // 블랙 본체 + 컬러 그라데이션 키
            top = mix(color, 0xFFFFFFFF, 0.34f);
            bottom = mix(color, 0xFF000000, 0.30f);
            rim = 0x3CFFFFFF;
            glow = alpha(color, 0x55);
            sheenTop = 0x46FFFFFF;
        }

        GradientDrawable base = new GradientDrawable(
                GradientDrawable.Orientation.TL_BR,
                new int[]{alpha(top, 0xFF), alpha(bottom, 0xF5)});
        base.setCornerRadius(radius);
        base.setStroke(stroke, rim);

        GradientDrawable sheen = new GradientDrawable(
                GradientDrawable.Orientation.TOP_BOTTOM,
                new int[]{sheenTop, alpha(0xFFFFFFFF, 0x08), alpha(0xFFFFFFFF, 0x00)});
        sheen.setCornerRadius(radius);

        GradientDrawable shade = new GradientDrawable(
                GradientDrawable.Orientation.TOP_BOTTOM,
                new int[]{
                        alpha(0xFF000000, 0x00),
                        alpha(0xFF000000, 0x00),
                        alpha(0xFF000000, empty && theme == DeckTheme.LIGHT ? 0x10 : 0x36)});
        shade.setCornerRadius(radius);

        if (glow != 0) {
            // 키 안쪽에 얇은 컬러 글로우 링
            GradientDrawable ring = new GradientDrawable();
            ring.setShape(GradientDrawable.RECTANGLE);
            ring.setCornerRadius(radius - 2);
            ring.setColor(0x00000000);
            ring.setStroke(Math.max(2, Math.round(1.6f * d)), glow);

            LayerDrawable ld = new LayerDrawable(new Drawable[]{base, ring, sheen, shade});
            ld.setLayerInset(1, inset, inset, inset, inset);
            return ld;
        }
        return new LayerDrawable(new Drawable[]{base, sheen, shade});
    }
}
