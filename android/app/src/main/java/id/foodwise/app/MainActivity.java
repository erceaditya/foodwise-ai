package id.foodwise.app;

import android.annotation.SuppressLint;
import android.app.Activity;
import android.content.ActivityNotFoundException;
import android.content.Intent;
import android.graphics.Bitmap;
import android.graphics.ImageDecoder;
import android.graphics.Rect;
import android.net.Uri;
import android.os.Bundle;
import android.provider.MediaStore;
import android.webkit.JavascriptInterface;
import android.webkit.WebResourceRequest;
import android.webkit.WebView;
import android.webkit.WebViewClient;

import androidx.core.content.FileProvider;

import com.google.mlkit.vision.common.InputImage;
import com.google.mlkit.vision.text.Text;
import com.google.mlkit.vision.text.TextRecognition;
import com.google.mlkit.vision.text.TextRecognizer;
import com.google.mlkit.vision.text.latin.TextRecognizerOptions;

import org.json.JSONArray;
import org.json.JSONException;
import org.json.JSONObject;

import java.io.File;
import java.io.FileOutputStream;
import java.io.IOException;
import java.nio.charset.StandardCharsets;

/** Menampilkan antarmuka lokal dan menyediakan kamera, galeri, OCR, serta berbagi berkas. */
public class MainActivity extends Activity {
    private static final int KAMERA = 1, GALERI = 2, SISI_MAKS = 2400;
    private WebView web;
    private TextRecognizer pembaca;
    private boolean siap;
    private String tertunda;

    @SuppressLint("SetJavaScriptEnabled")
    @Override
    protected void onCreate(Bundle b) {
        super.onCreate(b);
        pembaca = TextRecognition.getClient(TextRecognizerOptions.DEFAULT_OPTIONS);
        web = new WebView(this);
        web.getSettings().setJavaScriptEnabled(true);
        web.getSettings().setDomStorageEnabled(true);
        web.setWebViewClient(new WebViewClient() {
            @Override
            public boolean shouldOverrideUrlLoading(WebView v, WebResourceRequest r) {
                return true; // hanya halaman bawaan yang boleh dimuat
            }
        });
        web.addJavascriptInterface(new Jembatan(), "FW");
        setContentView(web);
        web.loadUrl("file:///android_asset/index.html");
    }

    private File berkasFoto() {
        File d = new File(getCacheDir(), "berbagi");
        d.mkdirs();
        return new File(d, "struk.jpg");
    }

    private Uri uri(File f) {
        return FileProvider.getUriForFile(this, getPackageName() + ".berkas", f);
    }

    private void jalankan(String js) {
        runOnUiThread(() -> {
            if (siap) web.evaluateJavascript(js, null);
            else tertunda = js;
        });
    }

    private void pesan(String t) {
        jalankan("pesan(" + JSONObject.quote(t) + ")");
    }

    /** Metode yang dapat dipanggil dari halaman. */
    private class Jembatan {
        @JavascriptInterface
        public void siap() {
            runOnUiThread(() -> {
                siap = true;
                if (tertunda != null) {
                    web.evaluateJavascript(tertunda, null);
                    tertunda = null;
                }
            });
        }

        @JavascriptInterface
        public void ambilStruk(boolean kamera) {
            runOnUiThread(() -> {
                Intent i;
                if (kamera) {
                    i = new Intent(MediaStore.ACTION_IMAGE_CAPTURE);
                    i.putExtra(MediaStore.EXTRA_OUTPUT, uri(berkasFoto()));
                    i.addFlags(Intent.FLAG_GRANT_WRITE_URI_PERMISSION | Intent.FLAG_GRANT_READ_URI_PERMISSION);
                } else {
                    i = new Intent(Intent.ACTION_GET_CONTENT);
                    i.addCategory(Intent.CATEGORY_OPENABLE);
                    i.setType("image/*");
                }
                try {
                    startActivityForResult(i, kamera ? KAMERA : GALERI);
                } catch (ActivityNotFoundException e) {
                    pesan(kamera ? "Aplikasi kamera tidak ditemukan. Pilih gambar dari galeri." : "Aplikasi galeri tidak ditemukan.");
                }
            });
        }

        @JavascriptInterface
        public void bagikan(String isi) {
            try {
                File f = new File(berkasFoto().getParentFile(), "data-foodwise.json");
                try (FileOutputStream o = new FileOutputStream(f)) {
                    o.write(isi.getBytes(StandardCharsets.UTF_8));
                }
                Intent i = new Intent(Intent.ACTION_SEND);
                i.setType("application/json");
                i.putExtra(Intent.EXTRA_STREAM, uri(f));
                i.addFlags(Intent.FLAG_GRANT_READ_URI_PERMISSION);
                runOnUiThread(() -> startActivity(Intent.createChooser(i, "Bagikan data")));
            } catch (IOException e) {
                pesan("Salinan data gagal dibuat.");
            }
        }

        @JavascriptInterface
        public void tutup() {
            runOnUiThread(MainActivity.this::finish);
        }
    }

    @Override
    protected void onActivityResult(int kode, int hasil, Intent data) {
        super.onActivityResult(kode, hasil, data);
        if (hasil != RESULT_OK) return;
        Uri u = kode == KAMERA ? uri(berkasFoto()) : data == null ? null : data.getData();
        if (u == null) return;
        pesan("Membaca struk…");
        new Thread(() -> baca(u)).start();
    }

    private void baca(Uri u) {
        long mulai = System.currentTimeMillis();
        try {
            Bitmap bmp = ImageDecoder.decodeBitmap(ImageDecoder.createSource(getContentResolver(), u), (d, info, s) -> {
                int w = info.getSize().getWidth(), h = info.getSize().getHeight();
                double k = Math.min(1.0, SISI_MAKS / (double) Math.max(w, h));
                d.setTargetSize(Math.max(1, (int) (w * k)), Math.max(1, (int) (h * k)));
                d.setAllocator(ImageDecoder.ALLOCATOR_SOFTWARE);
            });
            pembaca.process(InputImage.fromBitmap(bmp, 0))
                    .addOnSuccessListener(t -> kirim(t, mulai))
                    .addOnFailureListener(e -> gagal())
                    .addOnCompleteListener(x -> berkasFoto().delete());
        } catch (IOException | RuntimeException e) {
            berkasFoto().delete();
            gagal();
        }
    }

    private void gagal() {
        pesan("Gambar tidak dapat dibaca. Foto ulang dengan cahaya cukup, atau ketik manual.");
    }

    private void kirim(Text teks, long mulai) {
        try {
            JSONArray a = new JSONArray();
            for (Text.TextBlock b : teks.getTextBlocks())
                for (Text.Line l : b.getLines()) {
                    Rect r = l.getBoundingBox();
                    if (r == null) continue;
                    a.put(new JSONObject().put("t", l.getText()).put("x", r.exactCenterX()).put("y", r.exactCenterY())
                            .put("w", r.width()).put("h", r.height()).put("a", l.getAngle()));
                }
            JSONObject o = new JSONObject().put("ms", System.currentTimeMillis() - mulai).put("kotak", a);
            jalankan("hasilOcr(" + o + ")");
        } catch (JSONException e) {
            gagal();
        }
    }

    @Override
    @SuppressWarnings("deprecation")
    public void onBackPressed() {
        if (siap) web.evaluateJavascript("kembali()", null);
        else super.onBackPressed();
    }

    @Override
    protected void onDestroy() {
        pembaca.close();
        web.destroy();
        super.onDestroy();
    }
}
