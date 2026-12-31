package com.manuelvertel.mmaxboxing;

import android.Manifest;
import android.app.Activity;
import android.content.ActivityNotFoundException;
import android.content.Intent;
import android.content.pm.PackageManager;
import android.net.Uri;
import android.os.Build;
import android.os.Bundle;
import android.speech.tts.TextToSpeech;
import android.util.Base64;
import android.view.View;
import android.view.WindowInsets;
import android.view.WindowInsetsController;
import android.view.WindowManager;
import android.webkit.JavascriptInterface;
import android.webkit.PermissionRequest;
import android.webkit.WebChromeClient;
import android.webkit.WebResourceRequest;
import android.webkit.WebResourceResponse;
import android.webkit.WebSettings;
import android.webkit.WebView;
import android.webkit.WebViewClient;
import android.widget.FrameLayout;
import android.widget.Toast;

import java.io.ByteArrayInputStream;
import java.io.ByteArrayOutputStream;
import java.io.IOException;
import java.io.InputStream;
import java.io.OutputStream;
import java.nio.charset.StandardCharsets;
import java.util.HashMap;
import java.util.Locale;
import java.util.Map;

/** Muestra el juego, incluido en la app, dentro de un WebView. */
public class MainActivity extends Activity {
    // Dominio reservado para contenido local: no sale nada a internet.
    private static final String HOST = "appassets.androidplatform.net";
    private static final int PEDIR_CAMARA = 1, GUARDAR_FOTO = 2;

    // El WebView no trae síntesis de voz: se usa la del sistema para el presentador.
    private static final String VOZ = "<script>if(!window.speechSynthesis){"
            + "window.SpeechSynthesisUtterance=function(t){this.text=t};"
            + "window.speechSynthesis={getVoices:function(){return[]},cancel:function(){JaulaVoz.callar()},"
            + "speak:function(u){JaulaVoz.decir(u.text,u.rate||1,u.pitch||1,u.volume==null?1:u.volume,u.lang||'es')}}}</script>";

    private WebView web;
    private PermissionRequest camaraPendiente;
    private byte[] fotoPendiente;
    private TextToSpeech tts;
    private boolean ttsListo;

    @Override
    protected void onCreate(Bundle estado) {
        super.onCreate(estado);
        getWindow().addFlags(WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON);
        tts = new TextToSpeech(this, s -> {
            if (s == TextToSpeech.SUCCESS) {
                tts.setLanguage(new Locale("es", "US"));
                ttsListo = true;
            }
        });

        web = new WebView(this);
        FrameLayout raiz = new FrameLayout(this);
        raiz.setBackgroundColor(getColor(R.color.fondo));
        raiz.addView(web);
        // Deja libre la zona de la cámara frontal (muesca).
        if (Build.VERSION.SDK_INT >= 30) {
            raiz.setOnApplyWindowInsetsListener((v, in) -> {
                android.graphics.Insets m = in.getInsets(WindowInsets.Type.displayCutout());
                v.setPadding(m.left, m.top, m.right, m.bottom);
                return in;
            });
        }
        setContentView(raiz);

        WebSettings a = web.getSettings();
        a.setJavaScriptEnabled(true);
        a.setDomStorageEnabled(true);          // aquí se guarda el progreso
        a.setMediaPlaybackRequiresUserGesture(false);
        a.setAllowFileAccess(false);
        a.setAllowContentAccess(false);
        a.setTextZoom(100);
        web.addJavascriptInterface(new Voz(), "JaulaVoz");
        web.setWebViewClient(new Cliente());
        web.setWebChromeClient(new Permisos());
        web.setDownloadListener((url, agente, disposicion, tipo, largo) -> guardarFoto(url));
        web.loadUrl("https://" + HOST + "/index.html");
    }

    private class Cliente extends WebViewClient {
        @Override
        public WebResourceResponse shouldInterceptRequest(WebView v, WebResourceRequest r) {
            Uri u = r.getUrl();
            if (!HOST.equals(u.getHost())) return null;
            String ruta = u.getPath().substring(1);
            try {
                InputStream in = getAssets().open("www/" + ruta);
                if (ruta.equals("index.html")) in = conVoz(in);
                String tipo = tipo(ruta);
                String codigo = tipo.startsWith("text/") ? "utf-8" : null;
                Map<String, String> h = new HashMap<>();
                h.put("Cache-Control", "no-cache");
                return new WebResourceResponse(tipo, codigo, 200, "OK", h, in);
            } catch (IOException e) {
                return new WebResourceResponse("text/plain", "utf-8", 404, "No encontrado",
                        new HashMap<>(), new ByteArrayInputStream(new byte[0]));
            }
        }

        // Los enlaces externos se abren fuera del juego.
        @Override
        public boolean shouldOverrideUrlLoading(WebView v, WebResourceRequest r) {
            if (HOST.equals(r.getUrl().getHost())) return false;
            String esquema = r.getUrl().getScheme();
            if ("https".equals(esquema) || "mailto".equals(esquema)) {
                try {
                    startActivity(new Intent(Intent.ACTION_VIEW, r.getUrl()));
                } catch (ActivityNotFoundException ignorada) {
                    Toast.makeText(MainActivity.this, "No hay una app para abrirlo", Toast.LENGTH_SHORT).show();
                }
            }
            return true;
        }
    }

    private static InputStream conVoz(InputStream in) throws IOException {
        ByteArrayOutputStream b = new ByteArrayOutputStream();
        byte[] t = new byte[65536];
        for (int n; (n = in.read(t)) > 0; ) b.write(t, 0, n);
        in.close();
        String html = b.toString("UTF-8").replaceFirst("<head>", "<head>" + VOZ);
        return new ByteArrayInputStream(html.getBytes(StandardCharsets.UTF_8));
    }

    private static String tipo(String ruta) {
        String e = ruta.substring(ruta.lastIndexOf('.') + 1);
        switch (e) {
            case "html": return "text/html";
            case "js":
            case "mjs": return "text/javascript";
            case "css": return "text/css";
            case "md":
            case "txt": return "text/plain";
            case "wasm": return "application/wasm";
            case "mp3": return "audio/mpeg";
            case "woff2": return "font/woff2";
            default: return ruta.endsWith("LICENSE") ? "text/plain" : "application/octet-stream";
        }
    }

    private class Permisos extends WebChromeClient {
        @Override
        public void onPermissionRequest(PermissionRequest p) {
            runOnUiThread(() -> {
                boolean soloVideo = p.getResources().length == 1
                        && PermissionRequest.RESOURCE_VIDEO_CAPTURE.equals(p.getResources()[0]);
                if (!soloVideo || !HOST.equals(p.getOrigin().getHost())) {
                    p.deny();
                } else if (checkSelfPermission(Manifest.permission.CAMERA) == PackageManager.PERMISSION_GRANTED) {
                    p.grant(p.getResources());
                } else {
                    camaraPendiente = p;
                    requestPermissions(new String[]{Manifest.permission.CAMERA}, PEDIR_CAMARA);
                }
            });
        }
    }

    @Override
    public void onRequestPermissionsResult(int codigo, String[] permisos, int[] r) {
        if (codigo != PEDIR_CAMARA || camaraPendiente == null) return;
        if (r.length > 0 && r[0] == PackageManager.PERMISSION_GRANTED) {
            camaraPendiente.grant(camaraPendiente.getResources());
        } else {
            camaraPendiente.deny();
        }
        camaraPendiente = null;
    }

    // «Guardar» en las fotos del juego: el usuario elige dónde, sin pedir permisos.
    private void guardarFoto(String url) {
        if (!url.startsWith("data:image/")) return;
        fotoPendiente = Base64.decode(url.substring(url.indexOf(',') + 1), Base64.DEFAULT);
        Intent i = new Intent(Intent.ACTION_CREATE_DOCUMENT)
                .addCategory(Intent.CATEGORY_OPENABLE)
                .setType("image/jpeg")
                .putExtra(Intent.EXTRA_TITLE, "mmaxboxing-foto-" + System.currentTimeMillis() + ".jpg");
        startActivityForResult(i, GUARDAR_FOTO);
    }

    @Override
    protected void onActivityResult(int codigo, int resultado, Intent datos) {
        if (codigo != GUARDAR_FOTO || resultado != RESULT_OK || datos == null || fotoPendiente == null) return;
        try (OutputStream o = getContentResolver().openOutputStream(datos.getData())) {
            o.write(fotoPendiente);
            Toast.makeText(this, "Foto guardada", Toast.LENGTH_SHORT).show();
        } catch (IOException e) {
            Toast.makeText(this, "No se pudo guardar", Toast.LENGTH_SHORT).show();
        }
        fotoPendiente = null;
    }

    private class Voz {
        @JavascriptInterface
        public void decir(String texto, float ritmo, float tono, float volumen, String idioma) {
            if (!ttsListo) return;
            tts.setLanguage(new Locale(idioma.startsWith("en") ? "en" : "es", "US"));
            tts.setSpeechRate(ritmo);
            tts.setPitch(tono);
            Bundle p = new Bundle();
            p.putFloat(TextToSpeech.Engine.KEY_PARAM_VOLUME, volumen);
            tts.speak(texto, TextToSpeech.QUEUE_ADD, p, "jaula");
        }

        @JavascriptInterface
        public void callar() {
            if (ttsListo) tts.stop();
        }
    }

    // Botón Atrás: cierra la ventana abierta o vuelve en el juego; en el menú principal sale de la app.
    @Override
    @SuppressWarnings("deprecation")
    public void onBackPressed() {
        web.evaluateJavascript("(function(){"
                + "var d=document.querySelectorAll('dialog[open]');"
                + "if(d.length){var u=d[d.length-1];if(u.id=='legW')return 'salir';u.close();return ''}"
                + "var m=document.getElementById('menu');if(m&&!m.hidden)return 'salir';"
                + "var t=document.activeElement||document.body;"
                + "t.dispatchEvent(new KeyboardEvent('keydown',{key:'Escape',bubbles:true}));return ''})()",
                r -> {
                    if ("\"salir\"".equals(r)) moveTaskToBack(true);
                });
    }

    @Override
    public void onWindowFocusChanged(boolean foco) {
        super.onWindowFocusChanged(foco);
        if (!foco) return;
        if (Build.VERSION.SDK_INT >= 30) {
            WindowInsetsController c = getWindow().getInsetsController();
            if (c != null) {
                c.setSystemBarsBehavior(WindowInsetsController.BEHAVIOR_SHOW_TRANSIENT_BARS_BY_SWIPE);
                c.hide(WindowInsets.Type.systemBars());
            }
        } else {
            getWindow().getDecorView().setSystemUiVisibility(View.SYSTEM_UI_FLAG_IMMERSIVE_STICKY
                    | View.SYSTEM_UI_FLAG_FULLSCREEN | View.SYSTEM_UI_FLAG_HIDE_NAVIGATION
                    | View.SYSTEM_UI_FLAG_LAYOUT_STABLE);
        }
    }

    @Override
    protected void onPause() {
        super.onPause();
        web.onPause();
        if (ttsListo) tts.stop();
    }

    @Override
    protected void onResume() {
        super.onResume();
        web.onResume();
    }

    @Override
    protected void onDestroy() {
        tts.shutdown();
        web.destroy();
        super.onDestroy();
    }
}
