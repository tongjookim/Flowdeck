package kr.co.su_wan.streamdeck;

import android.bluetooth.BluetoothAdapter;
import android.bluetooth.BluetoothDevice;
import android.bluetooth.BluetoothHidDevice;
import android.bluetooth.BluetoothHidDeviceAppSdpSettings;
import android.bluetooth.BluetoothProfile;
import android.content.Context;
import android.os.Build;
import android.os.Handler;
import android.os.Looper;
import android.util.Log;

import java.util.HashMap;
import java.util.Map;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;

/**
 * 태블릿을 블루투스 HID 키보드로 만들어 PC 를 직접 제어한다.
 * (PC 에 프로그램을 설치할 필요 없음)
 */
public class BtHid implements BluetoothProfile.ServiceListener {

    private static final String TAG = "BtHid";

    public interface StateCb {
        void onState(boolean connected, String message);
    }

    // ---- HID 리포트 디스크립터 (report 1 = 키보드, report 2 = 미디어) ----
    private static final byte[] DESCRIPTOR = {
            // ---- Keyboard ----
            0x05, 0x01, 0x09, 0x06, (byte) 0xA1, 0x01,
            (byte) 0x85, 0x01,
            0x05, 0x07, 0x19, (byte) 0xE0, 0x29, (byte) 0xE7,
            0x15, 0x00, 0x25, 0x01, 0x75, 0x01, (byte) 0x95, 0x08,
            (byte) 0x81, 0x02,
            (byte) 0x95, 0x01, 0x75, 0x08, (byte) 0x81, 0x01,
            (byte) 0x95, 0x06, 0x75, 0x08, 0x15, 0x00, 0x25, 0x65,
            0x05, 0x07, 0x19, 0x00, 0x29, 0x65, (byte) 0x81, 0x00,
            (byte) 0xC0,
            // ---- Consumer (media keys) ----
            0x05, 0x0C, 0x09, 0x01, (byte) 0xA1, 0x01,
            (byte) 0x85, 0x02,
            0x15, 0x00, 0x26, 0x3C, 0x02,
            0x19, 0x00, 0x2A, 0x3C, 0x02,
            0x75, 0x10, (byte) 0x95, 0x01, (byte) 0x81, 0x00,
            (byte) 0xC0
    };

    private static final Map<String, Integer> MODS = new HashMap<>();
    private static final Map<String, Integer> USAGE = new HashMap<>();
    private static final Map<Character, int[]> CHARS = new HashMap<>();
    private static final Map<String, Integer> MEDIA = new HashMap<>();

    static {
        MODS.put("CTRL", 0x01);
        MODS.put("CONTROL", 0x01);
        MODS.put("SHIFT", 0x02);
        MODS.put("ALT", 0x04);
        MODS.put("WIN", 0x08);
        MODS.put("GUI", 0x08);
        MODS.put("META", 0x08);
        MODS.put("CMD", 0x08);
        MODS.put("RCTRL", 0x10);
        MODS.put("RSHIFT", 0x20);
        MODS.put("RALT", 0x40);
        MODS.put("RWIN", 0x80);

        USAGE.put("ENTER", 0x28);
        USAGE.put("RETURN", 0x28);
        USAGE.put("ESC", 0x29);
        USAGE.put("ESCAPE", 0x29);
        USAGE.put("BACKSPACE", 0x2A);
        USAGE.put("TAB", 0x2B);
        USAGE.put("SPACE", 0x2C);
        USAGE.put("CAPSLOCK", 0x39);
        USAGE.put("PRINTSCREEN", 0x46);
        USAGE.put("SCROLLLOCK", 0x47);
        USAGE.put("PAUSE", 0x48);
        USAGE.put("INSERT", 0x49);
        USAGE.put("HOME", 0x4A);
        USAGE.put("PAGEUP", 0x4B);
        USAGE.put("PGUP", 0x4B);
        USAGE.put("DELETE", 0x4C);
        USAGE.put("DEL", 0x4C);
        USAGE.put("END", 0x4D);
        USAGE.put("PAGEDOWN", 0x4E);
        USAGE.put("PGDN", 0x4E);
        USAGE.put("RIGHT", 0x4F);
        USAGE.put("LEFT", 0x50);
        USAGE.put("DOWN", 0x51);
        USAGE.put("UP", 0x52);
        for (int i = 1; i <= 12; i++) {
            USAGE.put("F" + i, 0x3A + (i - 1));
        }
        for (int i = 13; i <= 24; i++) {
            USAGE.put("F" + i, 0x68 + (i - 13));
        }

        for (int i = 0; i < 26; i++) {
            CHARS.put((char) ('a' + i), new int[]{0x04 + i, 0});
            CHARS.put((char) ('A' + i), new int[]{0x04 + i, 1});
        }
        for (int i = 0; i < 9; i++) {
            CHARS.put((char) ('1' + i), new int[]{0x1E + i, 0});
        }
        CHARS.put('0', new int[]{0x27, 0});

        char[] base = {'-', '=', '[', ']', '\\', ';', '\'', '`', ',', '.', '/'};
        char[] shift = {'_', '+', '{', '}', '|', ':', '"', '~', '<', '>', '?'};
        int[] usage = {0x2D, 0x2E, 0x2F, 0x30, 0x31, 0x33, 0x34, 0x35, 0x36, 0x37, 0x38};
        for (int i = 0; i < base.length; i++) {
            CHARS.put(base[i], new int[]{usage[i], 0});
            CHARS.put(shift[i], new int[]{usage[i], 1});
        }
        String digits = "1234567890";
        String shifted = "!@#$%^&*()";
        for (int i = 0; i < 10; i++) {
            CHARS.put(shifted.charAt(i), new int[]{0x1E + (i == 9 ? 9 : i), 1});
        }
        CHARS.put(' ', new int[]{0x2C, 0});
        CHARS.put('\t', new int[]{0x2B, 0});
        CHARS.put('\n', new int[]{0x28, 0});

        MEDIA.put("volume_up", 0x00E9);
        MEDIA.put("volume_down", 0x00EA);
        MEDIA.put("mute", 0x00E2);
        MEDIA.put("play_pause", 0x00CD);
        MEDIA.put("next", 0x00B5);
        MEDIA.put("prev", 0x00B6);
        MEDIA.put("stop", 0x00B7);
    }

    // ---------------------------------------------------------------------
    private static BtHid instance;

    public static synchronized BtHid get(Context c) {
        if (instance == null) {
            instance = new BtHid(c.getApplicationContext());
        }
        return instance;
    }

    private final Context ctx;
    private final Handler main = new Handler(Looper.getMainLooper());
    private final ExecutorService exec = Executors.newSingleThreadExecutor();

    private BluetoothAdapter adapter;
    private BluetoothHidDevice hid;
    private BluetoothDevice target;
    private StateCb stateCb;
    private boolean registered;
    private boolean connected;
    private boolean registering;
    private boolean wantConnect;
    private boolean reRegistering;
    private int retries;
    private static final int MAX_RETRIES = 3;
    private static final long RETRY_DELAY_MS = 4000;

    private BtHid(Context c) {
        ctx = c;
        try {
            adapter = BluetoothAdapter.getDefaultAdapter();
        } catch (Exception e) {
            adapter = null;
        }
    }

    public boolean available() {
        return adapter != null && Build.VERSION.SDK_INT >= Build.VERSION_CODES.P;
    }

    public BluetoothAdapter adapter() {
        return adapter;
    }

    public boolean isConnected() {
        return connected;
    }

    public String targetName() {
        if (target == null) {
            return "";
        }
        try {
            String n = target.getName();
            return n == null ? target.getAddress() : n;
        } catch (Exception e) {
            return target.getAddress();
        }
    }

    public void setStateCb(StateCb cb) {
        stateCb = cb;
        if (cb != null) {
            cb.onState(connected, connected ? "연결됨" : "연결 안 됨");
        }
    }

    private void emit(final boolean ok, final String msg) {
        main.post(() -> {
            if (stateCb != null) {
                stateCb.onState(ok, msg);
            }
        });
    }

    /** 지정한 기기로 HID 연결을 시작한다. */
    public void start(BluetoothDevice device) {
        if (!available() || device == null) {
            return;
        }
        target = device;
        wantConnect = true;
        retries = 0;
        if (adapter == null || !adapter.isEnabled()) {
            emit(false, "블루투스를 켜주세요");
            return;
        }
        if (hid != null) {
            registerAndConnect();
        } else if (!registering) {
            registering = true;
            try {
                adapter.getProfileProxy(ctx, this, BluetoothProfile.HID_DEVICE);
            } catch (Exception e) {
                registering = false;
                emit(false, "HID 프로필을 열 수 없습니다: " + e.getMessage());
            }
        }
    }

    public void stop() {
        wantConnect = false;
        retries = 0;
        reRegistering = false;
        try {
            if (hid != null) {
                if (target != null) {
                    hid.disconnect(target);
                }
                hid.unregisterApp();
            }
        } catch (Exception ignored) {
        }
        registered = false;
        connected = false;
    }

    /** 연결이 끊겼을 때 다시 시도한다. SDP 레코드도 새로 등록한다. */
    public void reconnect() {
        if (target == null || !available()) {
            return;
        }
        wantConnect = true;
        retries = 0;
        main.post(() -> {
            BluetoothHidDevice h = hid;
            if (h == null) {
                registerAndConnect();
                return;
            }
            reRegistering = true;
            try {
                h.unregisterApp();
            } catch (Exception ignored) {
            }
            registered = false;
            main.postDelayed(this::registerAndConnect, 800);
        });
    }

    @Override
    public void onServiceConnected(int profile, BluetoothProfile proxy) {
        registering = false;
        if (profile == BluetoothProfile.HID_DEVICE) {
            hid = (BluetoothHidDevice) proxy;
            registerAndConnect();
        }
    }

    @Override
    public void onServiceDisconnected(int profile) {
        if (profile == BluetoothProfile.HID_DEVICE) {
            hid = null;
            registered = false;
            connected = false;
            emit(false, "HID 서비스 종료");
        }
    }

    private void registerAndConnect() {
        if (hid == null || target == null) {
            return;
        }
        if (registered) {
            try {
                hid.connect(target);
            } catch (Exception e) {
                emit(false, "연결 실패: " + e.getMessage());
            }
            return;
        }
        BluetoothHidDeviceAppSdpSettings sdp = new BluetoothHidDeviceAppSdpSettings(
                "Flow Deck", "Tablet macro keyboard", "su_wan",
                BluetoothHidDevice.SUBCLASS1_COMBO, DESCRIPTOR);
        try {
            hid.registerApp(sdp, null, null, exec, callback);
        } catch (Exception e) {
            emit(false, "앱 등록 실패: " + e.getMessage());
        }
    }

    private final BluetoothHidDevice.Callback callback = new BluetoothHidDevice.Callback() {
        @Override
        public void onAppStatusChanged(BluetoothDevice device, boolean isRegistered) {
            registered = isRegistered;
            Log.i(TAG, "onAppStatusChanged registered=" + isRegistered);
            if (isRegistered) {
                reRegistering = false;
                if (target != null && wantConnect) {
                    try {
                        hid.connect(target);
                    } catch (Exception e) {
                        emit(false, "연결 실패: " + e.getMessage());
                    }
                }
            } else if (!reRegistering) {
                emit(false, "HID 등록 안 됨");
            }
        }

        @Override
        public void onConnectionStateChanged(BluetoothDevice device, int state) {
            connected = state == BluetoothProfile.STATE_CONNECTED;
            Log.i(TAG, "state=" + state + " device=" + device);
            if (connected) {
                retries = 0;
                emit(true, "연결됨: " + targetName());
                return;
            }
            if (wantConnect && state == BluetoothProfile.STATE_DISCONNECTED
                    && target != null && hid != null) {
                if (retries < MAX_RETRIES) {
                    retries++;
                    final int n = retries;
                    emit(false, "연결 재시도 " + n + "/" + MAX_RETRIES);
                    main.postDelayed(() -> {
                        if (!wantConnect || connected) {
                            return;
                        }
                        BluetoothHidDevice h = hid;
                        BluetoothDevice d = target;
                        if (h != null && d != null) {
                            try {
                                h.connect(d);
                            } catch (Exception e) {
                                Log.w(TAG, "retry connect", e);
                            }
                        }
                    }, RETRY_DELAY_MS);
                } else {
                    emit(false, "연결 시간 초과 · Windows에서 페어링을 삭제 후 다시 추가하세요");
                }
            } else {
                emit(false, "연결 끊김");
            }
        }
    };

    // ------------------------------------------------------------------
    // 전송
    // ------------------------------------------------------------------
    private void report(int id, byte[] data) {
        BluetoothHidDevice h = hid;
        BluetoothDevice d = target;
        if (h == null || d == null) {
            return;
        }
        try {
            h.sendReport(d, id, data);
        } catch (Exception e) {
            Log.w(TAG, "sendReport", e);
        }
    }

    private static void sleep(long ms) {
        try {
            Thread.sleep(ms);
        } catch (InterruptedException ignored) {
        }
    }

    /** "CTRL+SHIFT+S" 같은 조합 전송 */
    public boolean sendHotkey(String spec) {
        if (!connected) {
            return false;
        }
        int mods = 0;
        int key = 0;
        String[] parts = spec.replace(" ", "").split("\\+");
        for (String p : parts) {
            if (p.isEmpty()) {
                continue;
            }
            String up = p.toUpperCase();
            Integer m = MODS.get(up);
            if (m != null) {
                mods |= m;
                continue;
            }
            Integer u = USAGE.get(up);
            if (u == null && p.length() == 1) {
                int[] c = CHARS.get(p.charAt(0));
                if (c != null) {
                    u = c[0];
                    if (c[1] != 0) {
                        mods |= 0x02;
                    }
                }
            }
            if (u != null) {
                key = u;
            }
        }
        byte[] r = new byte[8];
        r[0] = (byte) mods;
        r[2] = (byte) key;
        report(1, r);
        sleep(40);
        report(1, new byte[8]);
        return true;
    }

    public boolean sendMedia(String name) {
        if (!connected) {
            return false;
        }
        Integer code = MEDIA.get(name == null ? "" : name.trim().toLowerCase());
        if (code == null) {
            return false;
        }
        byte[] r = new byte[]{(byte) (code & 0xFF), (byte) ((code >> 8) & 0xFF)};
        report(2, r);
        sleep(50);
        report(2, new byte[2]);
        return true;
    }

    public boolean typeText(String text) {
        if (!connected || text == null) {
            return false;
        }
        for (char ch : text.toCharArray()) {
            int[] c = CHARS.get(ch);
            if (c == null) {
                continue;
            }
            byte[] r = new byte[8];
            r[0] = (byte) c[1];
            r[2] = (byte) c[0];
            report(1, r);
            sleep(12);
            report(1, new byte[8]);
            sleep(12);
        }
        return true;
    }

    /** WIN+R 로 실행 대화상자를 열고 명령을 입력해 실행한다. */
    public boolean launch(String command) {
        if (!connected || command == null || command.isEmpty()) {
            return false;
        }
        final String cmd = command;
        new Thread(() -> {
            sendHotkey("WIN+R");
            sleep(500);
            typeText(cmd);
            sleep(150);
            sendHotkey("ENTER");
        }).start();
        return true;
    }
}
