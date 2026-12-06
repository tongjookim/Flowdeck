package kr.co.su_wan.streamdeck;

import android.content.Context;
import android.view.LayoutInflater;
import android.view.View;
import android.view.ViewGroup;
import android.widget.ImageView;
import android.widget.LinearLayout;
import android.widget.TextView;

import androidx.annotation.NonNull;
import androidx.recyclerview.widget.RecyclerView;

import java.util.List;

/** ViewPager2 의 한 페이지 = 3행 x 5열 버튼 그리드. */
public class DeckPageAdapter extends RecyclerView.Adapter<DeckPageAdapter.PageHolder> {

    public interface Listener {
        void onTap(int page, int index);

        void onLongPress(int page, int index);
    }

    private static final int EMPTY_BG = 0xFF12151D;

    private final List<List<DeckButton>> pages;
    private final Listener listener;
    private int theme = DeckTheme.DARK;

    public DeckPageAdapter(List<List<DeckButton>> pages, Listener listener) {
        this.pages = pages;
        this.listener = listener;
    }

    public void setTheme(int theme) {
        this.theme = DeckTheme.normalize(theme);
        notifyDataSetChanged();
    }

    @NonNull
    @Override
    public PageHolder onCreateViewHolder(@NonNull ViewGroup parent, int viewType) {
        Context ctx = parent.getContext();
        float d = ctx.getResources().getDisplayMetrics().density;
        int margin = Math.round(d * 5);

        LinearLayout page = new LinearLayout(ctx);
        page.setOrientation(LinearLayout.VERTICAL);
        page.setLayoutParams(new ViewGroup.LayoutParams(
                ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.MATCH_PARENT));

        for (int r = 0; r < DeckStore.ROWS; r++) {
            LinearLayout row = new LinearLayout(ctx);
            row.setOrientation(LinearLayout.HORIZONTAL);
            row.setLayoutParams(new LinearLayout.LayoutParams(
                    LinearLayout.LayoutParams.MATCH_PARENT, 0, 1f));

            for (int c = 0; c < DeckStore.COLS; c++) {
                View cell = LayoutInflater.from(ctx).inflate(R.layout.item_key, row, false);
                LinearLayout.LayoutParams lp = new LinearLayout.LayoutParams(
                        0, LinearLayout.LayoutParams.MATCH_PARENT, 1f);
                lp.setMargins(margin, margin, margin, margin);
                cell.setLayoutParams(lp);
                row.addView(cell);
            }
            page.addView(row);
        }
        return new PageHolder(page);
    }

    @Override
    public void onBindViewHolder(@NonNull PageHolder holder, int position) {
        List<DeckButton> page = pages.get(position);
        for (int r = 0; r < DeckStore.ROWS; r++) {
            LinearLayout row = (LinearLayout) holder.page.getChildAt(r);
            for (int c = 0; c < DeckStore.COLS; c++) {
                int index = r * DeckStore.COLS + c;
                bindCell(row.getChildAt(c), page.get(index), position, index);
            }
        }
    }

    private void bindCell(View cell, DeckButton b, int pageIndex, int index) {
        ImageView icon = cell.findViewById(R.id.keyIcon);
        TextView label = cell.findViewById(R.id.keyLabel);

        float density = cell.getContext().getResources().getDisplayMetrics().density;
        cell.setElevation(b.isEmpty() ? 0 : 4 * density);

        if (b.isEmpty()) {
            icon.setImageResource(R.drawable.ic_deck_plus);
            icon.setColorFilter(DeckTheme.emptyIcon(theme));
            label.setText("");
            cell.setBackground(GlassBackground.make(cell.getContext(), EMPTY_BG, true, theme));
        } else {
            icon.setImageResource(IconCatalog.resId(b.icon));
            icon.setColorFilter(DeckTheme.keyIcon(theme));
            label.setText(b.label);
            label.setTextColor(DeckTheme.keyIcon(theme));
            cell.setBackground(GlassBackground.make(cell.getContext(), b.color, false, theme));
        }

        cell.setOnClickListener(v -> listener.onTap(pageIndex, index));
        cell.setOnLongClickListener(v -> {
            listener.onLongPress(pageIndex, index);
            return true;
        });
    }

    @Override
    public int getItemCount() {
        return pages.size();
    }

    public static class PageHolder extends RecyclerView.ViewHolder {
        final LinearLayout page;

        PageHolder(LinearLayout p) {
            super(p);
            page = p;
        }
    }
}
