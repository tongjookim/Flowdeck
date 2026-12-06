package kr.co.su_wan.streamdeck;

import org.json.JSONObject;

import java.io.ByteArrayOutputStream;
import java.io.IOException;
import java.io.InputStream;
import java.io.OutputStream;
import java.net.HttpURLConnection;
import java.net.URL;
import java.nio.charset.StandardCharsets;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;

/** PC 에이전트(pc_agent.py)와 HTTP 로 통신한다. */
public class PcClient {

    public interface Cb {
        void onResult(boolean ok, String message);
    }

    private static final ExecutorService POOL = Executors.newFixedThreadPool(2);

    public static void action(String host, int port, String token, JSONObject body, Cb cb) {
        request(host, port, token, "/action", "POST", body, cb);
    }

    public static void ping(String host, int port, String token, Cb cb) {
        request(host, port, token, "/ping", "GET", null, cb);
    }

    private static void request(final String host, final int port, final String token,
                                 final String path, final String method, final JSONObject body,
                                 final Cb cb) {
        POOL.execute(() -> {
            HttpURLConnection conn = null;
            try {
                URL url = new URL("http://" + host + ":" + port + path);
                conn = (HttpURLConnection) url.openConnection();
                conn.setConnectTimeout(2500);
                conn.setReadTimeout(4000);
                conn.setRequestMethod(method);
                if (token != null && !token.isEmpty()) {
                    conn.setRequestProperty("X-Token", token);
                }
                if (body != null) {
                    conn.setDoOutput(true);
                    conn.setRequestProperty("Content-Type", "application/json; charset=utf-8");
                    byte[] out = body.toString().getBytes(StandardCharsets.UTF_8);
                    try (OutputStream os = conn.getOutputStream()) {
                        os.write(out);
                    }
                }
                int code = conn.getResponseCode();
                InputStream is = (code >= 400) ? conn.getErrorStream() : conn.getInputStream();
                String text = readAll(is);
                if (cb != null) {
                    boolean ok = code >= 200 && code < 300 && !text.contains("\"ok\":false");
                    cb.onResult(ok, text);
                }
            } catch (Exception e) {
                if (cb != null) {
                    cb.onResult(false, e.getClass().getSimpleName() + ": " + e.getMessage());
                }
            } finally {
                if (conn != null) {
                    conn.disconnect();
                }
            }
        });
    }

    private static String readAll(InputStream is) throws IOException {
        if (is == null) {
            return "";
        }
        ByteArrayOutputStream bos = new ByteArrayOutputStream();
        byte[] buf = new byte[1024];
        int n;
        while ((n = is.read(buf)) > 0) {
            bos.write(buf, 0, n);
        }
        String s = new String(bos.toByteArray(), StandardCharsets.UTF_8);
        return s.length() > 200 ? s.substring(0, 200) : s;
    }
}
