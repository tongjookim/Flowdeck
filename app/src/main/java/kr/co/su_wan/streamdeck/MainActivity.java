package kr.co.su_wan.streamdeck;

import android.Manifest;
import android.content.BroadcastReceiver;
import android.content.Context;
import android.content.Intent;
import android.content.IntentFilter;
import android.bluetooth.BluetoothAdapter;
import android.bluetooth.BluetoothDevice;
import android.content.Intent;
import android.content.pm.PackageManager;
import android.content.res.ColorStateList;
import android.graphics.drawable.GradientDrawable;
import android.os.Build;
import android.os.Bundle;
import android.view.LayoutInflater;
import android.view.View;
import android.widget.AdapterView;
import android.widget.ArrayAdapter;
import android.widget.Button;
import android.widget.EditText;
import android.widget.ImageView;
import android.widget.LinearLayout;
import android.widget.RadioButton;
import android.widget.Spinner;
import android.widget.TextView;
import android.widget.Toast;

import androidx.annotation.NonNull;
import androidx.appcompat.app.AlertDialog;
import androidx.appcompat.app.AppCompatActivity;
import androidx.viewpager2.widget.ViewPager2;

import org.json.JSONObject;

import java.util.ArrayList;
import java.util.List;
import java.util.Set;

public class MainActivity extends AppCompatActivity implements DeckPageAdapter.Listener {

    private static final String[] TYPES = {"hotkey", "media", "app", "text", "cmd"};
    private static final String[] TYPE_NAMES = {"단축키", "미디어 키", "앱 / URL 실행", "텍스트 입력", "명령 실행"};

    private static final int[] PALETTE = {
            0xFF1B1F2A, 0xFF23305A, 0xFF1F3B2E, 0xFF3A2433, 0xFF3A3020, 0xFF4A2A1F
    };

    private static final int REQ_BT_PERM = 1001;
    private static final int REQ_BT_ENABLE = 1002;

    private DeckStore store;
    private DeckPageAdapter adapter;
    private ViewPager2 pager;
    private LinearLayout dots;
    private LinearLayout dockRow;
    private TextView tvStatus;
    private TextView tvPageName;
    private View statusDot;
    private View rootBg;
    private View deviceBody;
    private View headerDivider;
    private View dockStrip;
    private View bottomBar;
    private android.widget.ImageView ivBrand;
    private android.widget.ImageButton btnSettings;
    private TextView tvTitle;
    private TextView btnAddPage;
    private TextView btnRemovePage;
    private TextView btnAddDock;

    private BtHid bt;
    private boolean btConnected = false;
    private boolean httpOk = false;

    /** Windows 관리 프로그램이 am broadcast 로 레이아웃 변경을 알린다. */
    private static final String ACTION_RELOAD = "kr.co.su_wan.streamdeck.RELOAD";
    private static final String LIVE_JSON = "/data/local/tmp/sd_sync.json";

    private final BroadcastReceiver reloadReceiver = new BroadcastReceiver() {
        @Override
        public void onReceive(Context context, Intent intent) {
            if (ACTION_RELOAD.equals(intent.getAction())) {
                String path = intent.getStringExtra("config");
                reloadFromFile(path == null || path.isEmpty() ? LIVE_JSON : path);
            }
        }
    };

    @Override
    protected void onCreate(Bundle savedInstanceState) {
        super.onCreate(savedInstanceState);
        setContentView(R.layout.activity_main);

        store = new DeckStore(this);
        store.load();

        bt = BtHid.get(this);
        bt.setStateCb((connected, message) -> runOnUiThread(() -> {
            btConnected = connected;
            refreshStatus();
        }));

        pager = findViewById(R.id.pager);
        dots = findViewById(R.id.dots);
        dockRow = findViewById(R.id.dockRow);
        tvStatus = findViewById(R.id.tvStatus);
        tvPageName = findViewById(R.id.tvPageName);
        statusDot = findViewById(R.id.statusDot);
        rootBg = findViewById(R.id.rootBg);
        deviceBody = findViewById(R.id.deviceBody);
        headerDivider = findViewById(R.id.headerDivider);
        dockStrip = findViewById(R.id.dockStrip);
        bottomBar = findViewById(R.id.bottomBar);
        ivBrand = findViewById(R.id.ivBrand);
        btnSettings = findViewById(R.id.btnSettings);
        tvTitle = findViewById(R.id.tvTitle);
        btnAddPage = findViewById(R.id.btnAddPage);
        btnRemovePage = findViewById(R.id.btnRemovePage);
        btnAddDock = findViewById(R.id.btnAddDock);

        adapter = new DeckPageAdapter(store.pages, this);
        pager.setOffscreenPageLimit(1);
        pager.setAdapter(adapter);
        adapter.setTheme(store.theme);
        pager.registerOnPageChangeCallback(new ViewPager2.OnPageChangeCallback() {
            @Override
            public void onPageSelected(int position) {
                updateChrome();
            }
        });

        findViewById(R.id.btnSettings).setOnClickListener(v -> showSettings());

        findViewById(R.id.btnAddDock).setOnClickListener(v -> {
            if (store.dock.size() >= DeckStore.MAX_DOCK) {
                toast("커스텀 버튼은 최대 " + DeckStore.MAX_DOCK + "개입니다");
                return;
            }
            final DeckButton nb = new DeckButton();
            nb.label = "새 버튼";
            nb.icon = "bolt";
            nb.type = "hotkey";
            nb.color = 0xFF23305A;
            editButton(nb, true, () -> {
                store.addDock(nb);
                buildDock();
            });
        });

        findViewById(R.id.btnAddPage).setOnClickListener(v -> {
            store.addPage();
            adapter.notifyItemInserted(store.pages.size() - 1);
            pager.setCurrentItem(store.pages.size() - 1, true);
            updateChrome();
        });

        findViewById(R.id.btnRemovePage).setOnClickListener(v -> {
            final int cur = pager.getCurrentItem();
            if (store.pages.size() <= 1) {
                toast("페이지는 최소 1개가 필요합니다");
                return;
            }
            dialogBuilder()
                    .setMessage((cur + 1) + "번 페이지를 삭제할까요?")
                    .setPositiveButton("삭제", (d, w) -> {
                        if (store.removePage(cur)) {
                            adapter.notifyItemRemoved(cur);
                            adapter.notifyItemRangeChanged(0, store.pages.size());
                            pager.setCurrentItem(Math.min(cur, store.pages.size() - 1), false);
                            updateChrome();
                        }
                    })
                    .setNegativeButton("취소", null)
                    .show();
        });

        IntentFilter filter = new IntentFilter(ACTION_RELOAD);
        if (Build.VERSION.SDK_INT >= 33) {
            registerReceiver(reloadReceiver, filter, Context.RECEIVER_EXPORTED);
        } else {
            registerReceiver(reloadReceiver, filter);
        }

        applyTheme();
        updateChrome();
        buildDock();
        refreshStatus();
    }

    @Override
    protected void onDestroy() {
        try {
            unregisterReceiver(reloadReceiver);
        } catch (Exception ignored) {
        }
        super.onDestroy();
    }

    /** 관리 프로그램이 푸시한 JSON 을 직접 읽어 화면에 즉시 반영한다. */
    private void reloadFromFile(final String path) {
        String text = null;
        try {
            java.io.File f = new java.io.File(path);
            byte[] buf = new byte[(int) f.length()];
            int off = 0;
            try (java.io.FileInputStream in = new java.io.FileInputStream(f)) {
                while (off < buf.length) {
                    int n = in.read(buf, off, buf.length - off);
                    if (n <= 0) {
                        break;
                    }
                    off += n;
                }
            }
            text = new String(buf, 0, off, java.nio.charset.StandardCharsets.UTF_8);
        } catch (Exception e) {
            android.util.Log.w("FlowDeck", "live config read failed", e);
        }
        final String cfg = text;
        runOnUiThread(() -> {
            if (cfg != null && cfg.trim().startsWith("{")) {
                store.applyJson(cfg);
                store.save();
            } else {
                store.load();
            }
            applyTheme();
            toast("레이아웃이 갱신되었습니다");
        });
    }

    /** 블랙 / 화이트 테마를 즉시 적용한다. */
    private void applyTheme() {
        int t = DeckTheme.normalize(store.theme);
        rootBg.setBackgroundResource(DeckTheme.wallpaperRes(t));
        deviceBody.setBackgroundResource(DeckTheme.frameRes(t));
        dockStrip.setBackgroundResource(DeckTheme.dockRes(t));
        headerDivider.setBackgroundColor(DeckTheme.divider(t));

        tvTitle.setTextColor(DeckTheme.textPrimary(t));
        tvPageName.setTextColor(DeckTheme.textSecondary(t));
        tvStatus.setTextColor(DeckTheme.textSecondary(t));
        btnAddPage.setTextColor(DeckTheme.textSecondary(t));
        btnRemovePage.setTextColor(DeckTheme.textSecondary(t));
        btnAddDock.setTextColor(DeckTheme.textSecondary(t));
        ivBrand.setColorFilter(DeckTheme.textPrimary(t));
        btnSettings.setColorFilter(DeckTheme.textSecondary(t));

        adapter.setTheme(t);
        buildDock();
        updateChrome();
        refreshStatus();

        getWindow().setStatusBarColor(DeckTheme.bodyStart(t));
        getWindow().setNavigationBarColor(DeckTheme.bodyEnd(t));
    }

    @Override
    protected void onResume() {
        super.onResume();
        ping();
        autoConnectBt();
    }

    private AlertDialog.Builder dialogBuilder() {
        int style = DeckTheme.normalize(store.theme) == DeckTheme.LIGHT
                ? R.style.Theme_FlowDeck_Dialog_Light
                : R.style.Theme_FlowDeck_Dialog;
        return new AlertDialog.Builder(this, style);
    }

    private void switchTheme(int theme) {
        int t = DeckTheme.normalize(theme);
        if (store.theme == t) {
            return;
        }
        store.theme = t;
        store.save();
        applyTheme();
        toast(t == DeckTheme.LIGHT ? "화이트 테마" : "블랙 테마");
    }

    // ------------------------------------------------------------------
    // 상태 표시
    // ------------------------------------------------------------------
    private void ping() {
        refreshStatus();
        PcClient.ping(store.host, store.port, store.token, (ok, msg) ->
                runOnUiThread(() -> {
                    httpOk = ok;
                    refreshStatus();
                }));
    }

    private void refreshStatus() {
        if (tvStatus == null) {
            return;
        }
        boolean online = btConnected || httpOk;
        statusDot.setBackgroundTintList(ColorStateList.valueOf(
                online ? DeckTheme.dotOn(store.theme) : DeckTheme.dotOff(store.theme)));
        if (btConnected) {
            tvStatus.setText("BT 연결");
        } else if (httpOk) {
            tvStatus.setText("PC 연결");
        } else {
            tvStatus.setText("오프라인");
        }
    }

    private void updateChrome() {
        int cur = pager.getCurrentItem();
        tvPageName.setText((cur + 1) + " / " + store.pages.size());

        dots.removeAllViews();
        for (int i = 0; i < store.pages.size(); i++) {
            View d = new View(this);
            int size = dp(i == cur ? 9 : 6);
            LinearLayout.LayoutParams lp = new LinearLayout.LayoutParams(size, size);
            lp.setMargins(dp(4), 0, dp(4), 0);
            d.setLayoutParams(lp);
            GradientDrawable g = new GradientDrawable();
            g.setShape(GradientDrawable.OVAL);
            g.setColor(i == cur ? 0xFF4C8DFF : DeckTheme.dotOff(store.theme));
            d.setBackground(g);
            dots.addView(d);
        }
    }

    // ------------------------------------------------------------------
    // 버튼 동작
    // ------------------------------------------------------------------
    @Override
    public void onTap(int page, int index) {
        DeckButton b = store.pages.get(page).get(index);
        if (b.isEmpty()) {
            editButton(b, false, () -> adapter.notifyItemChanged(page));
            return;
        }
        sendAction(b);
    }

    @Override
    public void onLongPress(int page, int index) {
        editButton(store.pages.get(page).get(index), false,
                () -> adapter.notifyItemChanged(page));
    }

    // ------------------------------------------------------------------
    // 하단 커스텀 버튼 도크
    // ------------------------------------------------------------------
    private void buildDock() {
        if (dockRow == null) {
            return;
        }
        dockRow.removeAllViews();
        for (DeckButton b : store.dock) {
            View v = LayoutInflater.from(this).inflate(R.layout.item_dock_key, dockRow, false);
            int t = DeckTheme.normalize(store.theme);
            v.setBackground(GlassBackground.make(this, b.color, false, t));
            v.setElevation(3 * getResources().getDisplayMetrics().density);

            ImageView icon = v.findViewById(R.id.dockIcon);
            TextView label = v.findViewById(R.id.dockLabel);
            icon.setImageResource(IconCatalog.resId(b.icon));
            icon.setColorFilter(DeckTheme.keyIcon(t));
            label.setText(b.label.isEmpty() ? "사용자" : b.label);
            label.setTextColor(DeckTheme.keyIcon(t));

            v.setOnClickListener(x -> {
                if (!b.isEmpty()) {
                    sendAction(b);
                } else {
                    editButton(b, true, this::buildDock);
                }
            });
            v.setOnLongClickListener(x -> {
                editButton(b, true, this::buildDock);
                return true;
            });
            dockRow.addView(v);
        }
    }

    private void sendAction(DeckButton b) {
        if (btConnected) {
            boolean dealt = true;
            switch (b.type) {
                case "hotkey":
                    dealt = bt.sendHotkey(b.value);
                    break;
                case "media":
                    dealt = bt.sendMedia(b.value);
                    break;
                case "text":
                    dealt = bt.typeText(b.value);
                    break;
                case "app":
                    dealt = bt.launch(b.value);
                    break;
                default:
                    dealt = false;
            }
            if (dealt) {
                refreshStatus();
                return;
            }
        }
        sendHttp(b);
    }

    private void sendHttp(DeckButton b) {
        JSONObject o = new JSONObject();
        try {
            o.put("type", b.type);
            o.put("value", b.value);
            o.put("label", b.label);
        } catch (Exception ignored) {
        }
        PcClient.action(store.host, store.port, store.token, o, (ok, msg) ->
                runOnUiThread(() -> {
                    httpOk = ok;
                    refreshStatus();
                    if (!ok) {
                        toast("전송 실패: " + msg);
                    }
                }));
    }

    // ------------------------------------------------------------------
    // 블루투스
    // ------------------------------------------------------------------
    private boolean btPermissionOk() {
        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.S) {
            return checkSelfPermission(Manifest.permission.BLUETOOTH_CONNECT)
                    == PackageManager.PERMISSION_GRANTED;
        }
        return true;
    }

    private void ensureBtPermission() {
        if (!btPermissionOk() && Build.VERSION.SDK_INT >= Build.VERSION_CODES.S) {
            requestPermissions(new String[]{Manifest.permission.BLUETOOTH_CONNECT}, REQ_BT_PERM);
        }
    }

    private void autoConnectBt() {
        if (!bt.available()) {
            return;
        }
        BluetoothAdapter a = bt.adapter();
        if (a == null || store.btAddress.isEmpty() || bt.isConnected()) {
            return;
        }
        if (!a.isEnabled()) {
            return;
        }
        if (!btPermissionOk()) {
            ensureBtPermission();
            return;
        }
        try {
            bt.start(a.getRemoteDevice(store.btAddress));
        } catch (Exception ignored) {
        }
    }

    private void pickBtDevice() {
        if (!bt.available()) {
            toast("이 기기는 블루투스 HID(키보드)를 지원하지 않습니다.\nWi-Fi 방식을 사용해 주세요.");
            return;
        }
        if (!btPermissionOk()) {
            ensureBtPermission();
            toast("블루투스 권한을 허용한 뒤 다시 눌러주세요");
            return;
        }
        BluetoothAdapter a = bt.adapter();
        if (a == null) {
            toast("블루투스를 사용할 수 없습니다");
            return;
        }
        if (!a.isEnabled()) {
            toast("블루투스를 켜 주세요");
            try {
                startActivityForResult(new Intent(BluetoothAdapter.ACTION_REQUEST_ENABLE), REQ_BT_ENABLE);
            } catch (Exception ignored) {
            }
            return;
        }

        Set<BluetoothDevice> bonded = a.getBondedDevices();
        final List<BluetoothDevice> list = new ArrayList<>();
        final List<String> names = new ArrayList<>();
        if (bonded != null) {
            for (BluetoothDevice d : bonded) {
                String n;
                try {
                    n = d.getName();
                } catch (Exception e) {
                    n = null;
                }
                list.add(d);
                names.add((n == null ? "이름 없음" : n) + "\n" + d.getAddress());
            }
        }
        if (list.isEmpty()) {
            dialogBuilder()
                    .setTitle("페어링된 기기가 없습니다")
                    .setMessage("태블릿의 설정 → 블루투스 에서 PC(또는 노트북)와 먼저 페어링해 주세요.\n\n"
                            + "· PC: 설정 → Bluetooth 및 장치 → Bluetooth 또는 기타 장치 추가\n"
                            + "· 태블릿: 설정 → 연결됨 장치 → 새 기기 페어링\n\n"
                            + "페어링 후 이 화면으로 돌아와 다시 [블루투스 기기 선택]을 누르면 목록에 나타납니다.")
                    .setPositiveButton("확인", null)
                    .show();
            return;
        }

        dialogBuilder()
                .setTitle("PC 선택")
                .setItems(names.toArray(new String[0]), (d, which) -> connectBt(list.get(which)))
                .setNegativeButton("취소", null)
                .show();
    }

    private void connectBt(BluetoothDevice device) {
        String name;
        try {
            name = device.getName();
        } catch (Exception e) {
            name = null;
        }
        store.btName = name == null ? device.getAddress() : name;
        store.btAddress = device.getAddress();
        store.save();
        toast("연결 시도: " + store.btName);
        bt.start(device);
    }

    private void disconnectBt() {
        bt.stop();
        store.btAddress = "";
        store.btName = "";
        store.save();
        btConnected = false;
        refreshStatus();
        toast("블루투스 연결을 해제했습니다");
    }

    @Override
    public void onRequestPermissionsResult(int requestCode, @NonNull String[] permissions,
                                           @NonNull int[] grantResults) {
        super.onRequestPermissionsResult(requestCode, permissions, grantResults);
        if (requestCode == REQ_BT_PERM) {
            if (grantResults.length > 0 && grantResults[0] == PackageManager.PERMISSION_GRANTED) {
                toast("블루투스 권한 허용됨");
            } else {
                toast("블루투스 권한이 거부되었습니다");
            }
        }
    }

    @Override
    protected void onActivityResult(int requestCode, int resultCode, Intent data) {
        super.onActivityResult(requestCode, resultCode, data);
        if (requestCode == REQ_BT_ENABLE) {
            if (resultCode == RESULT_OK) {
                pickBtDevice();
            }
        }
    }

    // ------------------------------------------------------------------
    // 버튼 편집
    // ------------------------------------------------------------------
    private void editButton(final DeckButton b, final boolean dockItem, final Runnable onSaved) {
        View v = LayoutInflater.from(this).inflate(R.layout.dialog_edit_key, null, false);
        final EditText etLabel = v.findViewById(R.id.etLabel);
        final ImageView iconPreview = v.findViewById(R.id.iconPreview);
        final Spinner spIcon = v.findViewById(R.id.spIcon);
        final Spinner spType = v.findViewById(R.id.spType);
        final EditText etValue = v.findViewById(R.id.etValue);
        final TextView tvHint = v.findViewById(R.id.tvHint);
        LinearLayout swatches = v.findViewById(R.id.swatches);

        etLabel.setText(b.label);
        etValue.setText(b.value);

        ArrayAdapter<String> ia = new ArrayAdapter<>(this,
                android.R.layout.simple_spinner_dropdown_item, IconCatalog.LABELS);
        spIcon.setAdapter(ia);
        int iconPos = IconCatalog.indexOf(IconCatalog.migrate(b.icon));
        if (iconPos < 0) {
            iconPos = IconCatalog.indexOf("bolt");
        }
        spIcon.setSelection(iconPos);
        iconPreview.setImageResource(IconCatalog.resId(IconCatalog.KEYS[iconPos]));
        spIcon.setOnItemSelectedListener(new AdapterView.OnItemSelectedListener() {
            @Override
            public void onItemSelected(AdapterView<?> parent, View view, int position, long id) {
                iconPreview.setImageResource(IconCatalog.resId(IconCatalog.KEYS[position]));
            }

            @Override
            public void onNothingSelected(AdapterView<?> parent) {
            }
        });

        ArrayAdapter<String> sa = new ArrayAdapter<>(this,
                android.R.layout.simple_spinner_dropdown_item, TYPE_NAMES);
        spType.setAdapter(sa);

        int sel = 0;
        for (int i = 0; i < TYPES.length; i++) {
            if (TYPES[i].equals(b.type)) {
                sel = i;
            }
        }
        spType.setSelection(sel);
        tvHint.setText(hintFor(TYPES[sel]));

        spType.setOnItemSelectedListener(new AdapterView.OnItemSelectedListener() {
            @Override
            public void onItemSelected(AdapterView<?> parent, View view, int position, long id) {
                tvHint.setText(hintFor(TYPES[position]));
            }

            @Override
            public void onNothingSelected(AdapterView<?> parent) {
            }
        });

        final int[] chosen = {b.color};
        for (int color : PALETTE) {
            View sw = new View(this);
            int size = dp(32);
            LinearLayout.LayoutParams lp = new LinearLayout.LayoutParams(size, size);
            lp.setMargins(0, 0, dp(10), 0);
            sw.setLayoutParams(lp);
            GradientDrawable g = new GradientDrawable();
            g.setShape(GradientDrawable.OVAL);
            g.setColor(color);
            g.setStroke(dp(2), 0xFF39404F);
            sw.setBackground(g);
            sw.setOnClickListener(x -> {
                chosen[0] = color;
                sw.setBackground(g);
            });
            swatches.addView(sw);
        }

        final AlertDialog dlg = dialogBuilder()
                .setTitle(dockItem ? "커스텀 버튼 편집" : (b.isEmpty() ? "버튼 추가" : "버튼 편집"))
                .setView(v)
                .setPositiveButton("저장", null)
                .setNegativeButton("취소", null)
                .setNeutralButton(dockItem ? "삭제" : "지우기", null)
                .create();

        dlg.setOnShowListener(d -> {
            dlg.getButton(AlertDialog.BUTTON_POSITIVE).setOnClickListener(x -> {
                b.label = etLabel.getText().toString().trim();
                b.icon = IconCatalog.KEYS[spIcon.getSelectedItemPosition()];
                b.type = TYPES[spType.getSelectedItemPosition()];
                b.value = etValue.getText().toString().trim();
                b.color = chosen[0];
                store.save();
                if (onSaved != null) {
                    onSaved.run();
                }
                dlg.dismiss();
            });
            dlg.getButton(AlertDialog.BUTTON_NEUTRAL).setOnClickListener(x -> {
                if (dockItem) {
                    store.removeDock(b);
                } else {
                    b.clear();
                }
                store.save();
                if (onSaved != null) {
                    onSaved.run();
                }
                dlg.dismiss();
            });
        });
        dlg.show();
    }

    private String hintFor(String type) {
        switch (type) {
            case "hotkey":
                return "예: CTRL+SHIFT+S, CTRL+C, F13, WIN+E  (키를 + 로 연결)";
            case "media":
                return "volume_up / volume_down / mute / play_pause / next / prev";
            case "app":
                return "예: notepad, calc, https://www.youtube.com";
            case "text":
                return "PC에 그대로 입력됩니다. 한글도 가능합니다.";
            default:
                return "예: shutdown /s /t 0   (cmd 명령)";
        }
    }

    // ------------------------------------------------------------------
    // 설정
    // ------------------------------------------------------------------
    private void showSettings() {
        View v = LayoutInflater.from(this).inflate(R.layout.dialog_settings, null, false);
        final EditText etHost = v.findViewById(R.id.etHost);
        final EditText etPort = v.findViewById(R.id.etPort);
        final EditText etToken = v.findViewById(R.id.etToken);
        final TextView tvTest = v.findViewById(R.id.tvTest);
        final TextView tvBt = v.findViewById(R.id.tvBt);
        final Button btnPick = v.findViewById(R.id.btnBtPick);
        final Button btnRetry = v.findViewById(R.id.btnBtRetry);
        final Button btnOff = v.findViewById(R.id.btnBtOff);
        final RadioButton rbDark = v.findViewById(R.id.rbDark);
        final RadioButton rbLight = v.findViewById(R.id.rbLight);

        rbDark.setChecked(store.theme == DeckTheme.DARK);
        rbLight.setChecked(store.theme == DeckTheme.LIGHT);
        rbDark.setOnCheckedChangeListener((button, checked) -> {
            if (checked) {
                switchTheme(DeckTheme.DARK);
            }
        });
        rbLight.setOnCheckedChangeListener((button, checked) -> {
            if (checked) {
                switchTheme(DeckTheme.LIGHT);
            }
        });

        etHost.setText(store.host);
        etPort.setText(String.valueOf(store.port));
        etToken.setText(store.token);
        tvTest.setText("PC에서 pc_agent.py 를 실행한 뒤 [연결 테스트]를 누르세요.\n"
                + "Windows 방화벽에서 8765 포트를 허용해야 합니다.");
        tvBt.setText(btStatusText());
        tvBt.setOnClickListener(x -> showBtGuide());

        btnPick.setOnClickListener(x -> pickBtDevice());
        btnRetry.setOnClickListener(x -> {
            if (store.btAddress.isEmpty()) {
                toast("먼저 [기기 선택]으로 PC를 선택해 주세요");
                return;
            }
            tvBt.setText("재연결 시도 중... (최대 3회)");
            bt.reconnect();
            toast("HID 재등록 + 재연결을 시작했습니다");
        });
        btnOff.setOnClickListener(x -> {
            disconnectBt();
            tvBt.setText(btStatusText());
        });

        final AlertDialog dlg = dialogBuilder()
                .setTitle("연결 설정")
                .setView(v)
                .setPositiveButton("저장", (d, w) -> {
                    store.host = etHost.getText().toString().trim();
                    try {
                        store.port = Integer.parseInt(etPort.getText().toString().trim());
                    } catch (Exception e) {
                        store.port = 8765;
                    }
                    store.token = etToken.getText().toString().trim();
                    store.save();
                    ping();
                })
                .setNeutralButton("연결 테스트", null)
                .setNegativeButton("취소", null)
                .create();

        dlg.setOnShowListener(d -> dlg.getButton(AlertDialog.BUTTON_NEUTRAL).setOnClickListener(x -> {
            String h = etHost.getText().toString().trim();
            int p;
            try {
                p = Integer.parseInt(etPort.getText().toString().trim());
            } catch (Exception e) {
                p = 8765;
            }
            tvTest.setText("테스트 중...");
            PcClient.ping(h, p, etToken.getText().toString().trim(), (ok, msg) ->
                    runOnUiThread(() -> {
                        if (dlg.isShowing()) {
                            tvTest.setText(ok ? ("✅ 연결 성공\n" + msg) : ("❌ 연결 실패\n" + msg));
                        }
                    }));
        }));
        dlg.show();
    }

    private String btStatusText() {
        if (!bt.available()) {
            return "이 기기는 블루투스 HID 모드를 지원하지 않습니다. Wi-Fi 방식을 사용하세요.";
        }
        if (btConnected) {
            return "✅ 연결됨: " + bt.targetName();
        }
        if (!store.btAddress.isEmpty()) {
            return "연결 안 됨: " + store.btName + "\n"
                    + "Windows가 이 태블릿을 키보드(HID)로 인식하지 못했습니다.\n"
                    + "아래 상태를 누르면 해결 방법이 나옵니다.";
        }
        return "아직 연결된 기기가 없습니다. (상태를 누르면 안내)";
    }

    private void showBtGuide() {
        dialogBuilder()
                .setTitle("블루투스 HID 연결 문제 해결")
                .setMessage(
                        "원인: Windows가 이 태블릿을 오디오(AVRCP) 장치로만 페어링해 두었고, "
                                + "HID 키보드 서비스를 모르고 있습니다. HID 앱 등록은 정상이지만 "
                                + "연결이 15초 뒤 시간 초과로 끊깁니다.\n\n"
                                + "【Windows】\n"
                                + "1. 설정 → Bluetooth 및 장치 → 'Samsung Galaxy Note Pro 12.2' → 장치 제거\n"
                                + "2. 'Bluetooth 또는 기타 장치 추가' → Bluetooth → 태블릿 선택\n"
                                + "   (이 앱이 켜져 있어야 HID 키보드로 인식됩니다)\n"
                                + "3. 화면에 '키보드 연결' 알림이 뜨면 허용/연결 클릭\n\n"
                                + "【태블릿】\n"
                                + "4. 설정 → 연결된 장치 → DESKTOP-4MAAPNB 도 잊기( unpair ) 후 "
                                + "Windows 쪽에서 다시 페어링\n\n"
                                + "5. 이 앱으로 돌아와 [기기 선택] → PC 선택 또는 [재연결]\n\n"
                                + "※ 그래도 안 되면 Wi-Fi 방식(PC 에이전트)을 쓰세요. "
                                + "이미 정상 동작합니다.")
                .setPositiveButton("확인", null)
                .setNeutralButton("지금 재연결", (d, w) -> {
                    if (!store.btAddress.isEmpty()) {
                        bt.reconnect();
                        toast("재연결을 시작했습니다");
                    } else {
                        toast("먼저 [기기 선택]으로 PC를 선택해 주세요");
                    }
                })
                .show();
    }

    private int dp(int value) {
        return Math.round(getResources().getDisplayMetrics().density * value);
    }

    private void toast(String msg) {
        Toast.makeText(this, msg, Toast.LENGTH_SHORT).show();
    }
}
