#!/usr/bin/env python3
"""Builds the standalone Android APK for Moly - The Gioi Chuot Chui.

Outputs: web/download/Moly Thế Giới Chuột chũi.apk
Uses Android SDK build-tools 35.0.1 and JDK 21.
"""

from __future__ import annotations

import os
import shutil
import subprocess
import sys
import zipfile
from pathlib import Path
from PIL import Image

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")

PROJECT_ROOT = Path(__file__).resolve().parents[1]
ANDROID_DIR = PROJECT_ROOT / "android"
OUTPUT_DIR = PROJECT_ROOT / "web" / "download"
APK_OUTPUT = OUTPUT_DIR / "Moly Thế Giới Chuột chũi.apk"

SDK_ROOT = Path(r"C:\Users\Admin\AppData\Local\Android\Sdk")
BUILD_TOOLS = SDK_ROOT / "build-tools" / "35.0.1"
PLATFORM_JAR = SDK_ROOT / "platforms" / "android-35" / "android.jar"

AAPT2 = BUILD_TOOLS / "aapt2.exe"
D8 = BUILD_TOOLS / "d8.bat"
ZIPALIGN = BUILD_TOOLS / "zipalign.exe"
APKSIGNER = BUILD_TOOLS / "apksigner.bat"

KEYSTORE_PATH = ANDROID_DIR / "molyviet-release.jks"
KEY_ALIAS = "molyviet"
KEY_PASS = "molyviet2026"


def setup_project_structure() -> None:
    print("[*] Setting up Android project structure...")
    res_dir = ANDROID_DIR / "src" / "main" / "res"
    values_dir = res_dir / "values"
    values_dir.mkdir(parents=True, exist_ok=True)

    # 1. AndroidManifest.xml (API 24..34 explicit SDK bounds, strict network security, minimal permissions)
    manifest_path = ANDROID_DIR / "src" / "main" / "AndroidManifest.xml"
    manifest_path.parent.mkdir(parents=True, exist_ok=True)
    manifest_content = """<?xml version="1.0" encoding="utf-8"?>
<manifest xmlns:android="http://schemas.android.com/apk/res/android"
    package="com.molyviet.thegioichuotchui"
    android:versionCode="3"
    android:versionName="1.2.0">

    <uses-sdk
        android:minSdkVersion="24"
        android:targetSdkVersion="34" />

    <uses-permission android:name="android.permission.INTERNET" />
    <uses-permission android:name="android.permission.ACCESS_NETWORK_STATE" />

    <application
        android:label="@string/app_name"
        android:icon="@mipmap/ic_launcher"
        android:theme="@style/AppTheme"
        android:hardwareAccelerated="true"
        android:networkSecurityConfig="@xml/network_security_config"
        android:allowBackup="false"
        android:largeHeap="true">

        <activity
            android:name=".MainActivity"
            android:exported="true"
            android:screenOrientation="sensorLandscape"
            android:configChanges="orientation|screenSize|keyboardHidden|smallestScreenSize|screenLayout"
            android:windowSoftInputMode="adjustResize">
            <intent-filter>
                <action android:name="android.intent.action.MAIN" />
                <category android:name="android.intent.category.LAUNCHER" />
            </intent-filter>
        </activity>
    </application>
</manifest>
"""
    manifest_path.write_text(manifest_content, encoding="utf-8")

    # 1b. Strictly enforce HTTPS via network_security_config.xml
    xml_dir = res_dir / "xml"
    xml_dir.mkdir(parents=True, exist_ok=True)
    (xml_dir / "network_security_config.xml").write_text("""<?xml version="1.0" encoding="utf-8"?>
<network-security-config>
    <base-config cleartextTrafficPermitted="false">
        <trust-anchors>
            <certificates src="system" />
        </trust-anchors>
    </base-config>
</network-security-config>
""", encoding="utf-8")

    # 2. strings.xml & styles.xml
    (values_dir / "strings.xml").write_text("""<?xml version="1.0" encoding="utf-8"?>
<resources>
    <string name="app_name">Moly Thế Giới Chuột chũi</string>
</resources>
""", encoding="utf-8")

    (values_dir / "styles.xml").write_text("""<?xml version="1.0" encoding="utf-8"?>
<resources>
    <style name="AppTheme" parent="@android:style/Theme.NoTitleBar.Fullscreen">
        <item name="android:windowBackground">@android:color/black</item>
        <item name="android:windowFullscreen">true</item>
        <item name="android:windowContentOverlay">@null</item>
    </style>
</resources>
""", encoding="utf-8")

    # 3. Generate launcher icons from logo-square.png
    logo_path = PROJECT_ROOT / "web" / "assets" / "logo-square.png"
    if logo_path.is_file():
        img = Image.open(logo_path)
        icon_sizes = {
            "mipmap-mdpi": (48, 48),
            "mipmap-hdpi": (72, 72),
            "mipmap-xhdpi": (96, 96),
            "mipmap-xxhdpi": (144, 144),
            "mipmap-xxxhdpi": (192, 192),
        }
        for folder, size in icon_sizes.items():
            folder_path = res_dir / folder
            folder_path.mkdir(parents=True, exist_ok=True)
            resized = img.resize(size, Image.Resampling.LANCZOS)
            resized.save(folder_path / "ic_launcher.png", format="PNG")
        print("  -> Generated app icons in mipmap folders.")

    # 4. MainActivity.java
    java_dir = ANDROID_DIR / "src" / "main" / "java" / "com" / "molyviet" / "thegioichuotchui"
    java_dir.mkdir(parents=True, exist_ok=True)
    main_activity = """package com.molyviet.thegioichuotchui;

import android.app.Activity;
import android.net.http.SslError;
import android.os.Build;
import android.os.Bundle;
import android.view.View;
import android.view.Window;
import android.view.WindowManager;
import android.webkit.SslErrorHandler;
import android.webkit.WebChromeClient;
import android.webkit.WebResourceError;
import android.webkit.WebResourceRequest;
import android.webkit.WebSettings;
import android.webkit.WebView;
import android.webkit.WebViewClient;

public class MainActivity extends Activity {
    private WebView webView;
    private static final String ONLINE_URL = "https://molyvn.onrender.com/play.html";
    private static final String OFFLINE_URL = "file:///android_asset/offline.html";

    @Override
    protected void onCreate(Bundle savedInstanceState) {
        super.onCreate(savedInstanceState);
        requestWindowFeature(Window.FEATURE_NO_TITLE);
        getWindow().setFlags(WindowManager.LayoutParams.FLAG_FULLSCREEN,
                WindowManager.LayoutParams.FLAG_FULLSCREEN);

        setImmersiveMode();

        webView = new WebView(this);
        setContentView(webView);

        webView.setLayerType(View.LAYER_TYPE_HARDWARE, null);

        WebSettings settings = webView.getSettings();
        settings.setJavaScriptEnabled(true);
        settings.setDomStorageEnabled(true);
        settings.setDatabaseEnabled(true);
        settings.setLoadWithOverviewMode(true);
        settings.setUseWideViewPort(true);
        settings.setAllowFileAccess(true);
        settings.setAllowContentAccess(true);
        settings.setAllowFileAccessFromFileURLs(true);
        settings.setAllowUniversalAccessFromFileURLs(true);
        settings.setMediaPlaybackRequiresUserGesture(false);
        settings.setCacheMode(WebSettings.LOAD_DEFAULT);
        settings.setSupportZoom(false);
        settings.setBuiltInZoomControls(false);
        settings.setDisplayZoomControls(false);

        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.LOLLIPOP) {
            settings.setMixedContentMode(WebSettings.MIXED_CONTENT_NEVER_ALLOW);
        }

        webView.setWebViewClient(new WebViewClient() {
            @Override
            public boolean shouldOverrideUrlLoading(WebView view, WebResourceRequest request) {
                String url = request != null && request.getUrl() != null ? request.getUrl().toString() : "";
                if (url.startsWith("https://molyvn.onrender.com") || url.startsWith("file:///android_asset/") || url.startsWith("https://accounts.google.com/")) {
                    view.loadUrl(url);
                    return true;
                }
                return false;
            }

            @Override
            public void onReceivedError(WebView view, int errorCode, String description, String failingUrl) {
                if (failingUrl != null && (failingUrl.equals(ONLINE_URL) || failingUrl.startsWith("https://molyvn.onrender.com/play"))) {
                    view.loadUrl(OFFLINE_URL);
                }
            }

            @Override
            public void onReceivedError(WebView view, WebResourceRequest request, WebResourceError error) {
                if (request != null && request.isForMainFrame()) {
                    view.loadUrl(OFFLINE_URL);
                }
            }

            @Override
            public void onReceivedSslError(WebView view, SslErrorHandler handler, SslError error) {
                handler.cancel();
                super.onReceivedSslError(view, handler, error);
            }
        });
        webView.setWebChromeClient(new WebChromeClient());

        // Load live synchronized game world directly
        webView.loadUrl(ONLINE_URL);
    }

    private void setImmersiveMode() {
        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.KITKAT) {
            getWindow().getDecorView().setSystemUiVisibility(
                    View.SYSTEM_UI_FLAG_LAYOUT_STABLE
                    | View.SYSTEM_UI_FLAG_LAYOUT_HIDE_NAVIGATION
                    | View.SYSTEM_UI_FLAG_LAYOUT_FULLSCREEN
                    | View.SYSTEM_UI_FLAG_HIDE_NAVIGATION
                    | View.SYSTEM_UI_FLAG_FULLSCREEN
                    | View.SYSTEM_UI_FLAG_IMMERSIVE_STICKY);
        }
    }

    @Override
    public void onWindowFocusChanged(boolean hasFocus) {
        super.onWindowFocusChanged(hasFocus);
        if (hasFocus) {
            setImmersiveMode();
        }
    }

    @Override
    public void onBackPressed() {
        if (webView.canGoBack()) {
            webView.goBack();
        } else {
            super.onBackPressed();
        }
    }
}
"""
    (java_dir / "MainActivity.java").write_text(main_activity, encoding="utf-8")
    print("  -> Created MainActivity.java with Immersive Mode, Hardware Acceleration, and SSL Resilience.")


def setup_mobile_assets() -> None:
    print("[*] Preparing mobile assets in android/src/main/assets...")
    assets_dir = ANDROID_DIR / "src" / "main" / "assets"
    assets_dir.mkdir(parents=True, exist_ok=True)

    # Copy ruffle wasm bundle
    ruffle_src = PROJECT_ROOT / "web" / "static" / "ruffle"
    ruffle_dst = assets_dir / "static" / "ruffle"
    if ruffle_dst.exists():
        shutil.rmtree(ruffle_dst)
    shutil.copytree(ruffle_src, ruffle_dst)

    # Copy Vietnamese fonts for mobile fallback Ruffle
    fonts_src = PROJECT_ROOT / "web" / "static" / "fonts"
    fonts_dst = assets_dir / "static" / "fonts"
    if fonts_src.exists():
        if fonts_dst.exists():
            shutil.rmtree(fonts_dst)
        shutil.copytree(fonts_src, fonts_dst)

    # Copy assets (logos)
    logo_dst = assets_dir / "assets"
    logo_dst.mkdir(parents=True, exist_ok=True)
    shutil.copy(PROJECT_ROOT / "web" / "assets" / "logo-square.png", logo_dst / "logo-square.png")
    shutil.copy(PROJECT_ROOT / "web" / "assets" / "logo-horizontal.png", logo_dst / "logo-horizontal.png")

    # Smart auto-connecting offline page
    offline_html = """<!DOCTYPE html>
<html lang="vi">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1.0, maximum-scale=1.0, user-scalable=no, viewport-fit=cover">
  <title>Moly VN - Kết Nối Máy Chủ</title>
    <link rel="preconnect" href="https://fonts.googleapis.com">
    <link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
    <link href="https://fonts.googleapis.com/css2?family=Patrick+Hand&display=swap" rel="stylesheet">
  <style>
    * { margin: 0; padding: 0; box-sizing: border-box; }
    body {
      width: 100vw; height: 100vh;
      background: linear-gradient(180deg, #dff4ff 0%, #c4ebff 55%, #e8f8ff 100%);
      display: flex;
      flex-direction: column;
      align-items: center;
      justify-content: center;
      font-family: "Patrick Hand", -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif;
      color: #0e3a63;
      text-align: center;
      padding: 20px;
      overflow: hidden;
    }
    .logo {
      width: 72px; height: 72px;
      border-radius: 18px;
      box-shadow: 0 10px 24px rgba(14, 100, 165, 0.22);
      border: 2px solid #ffffff;
      margin-bottom: 12px;
      animation: pulse 2s infinite ease-in-out;
    }
    @keyframes pulse {
      0%, 100% { transform: scale(1); }
      50% { transform: scale(1.05); }
    }
    h2 { font-size: 22px; font-weight: 800; color: #c2410c; margin-bottom: 6px; }
    p { font-size: 16px; color: #36597a; max-width: 460px; line-height: 1.45; margin-bottom: 16px; }
    .status-box {
      background: rgba(255, 255, 255, 0.9);
      border: 1.5px solid rgba(56, 189, 248, 0.45);
      border-radius: 16px;
      padding: 10px 18px;
      margin-bottom: 18px;
      display: flex;
      align-items: center;
      gap: 10px;
      font-size: 15px;
      color: #0e3a63;
      box-shadow: 0 6px 18px rgba(14, 116, 184, 0.12);
    }
    .spinner {
      width: 18px; height: 18px;
      border: 2.5px solid rgba(56, 189, 248, 0.25);
      border-top-color: #ff7e1b;
      border-radius: 50%;
      animation: spin 0.8s linear infinite;
    }
    @keyframes spin { to { transform: rotate(360deg); } }
    .btn-group {
      display: flex;
      gap: 10px;
      flex-wrap: wrap;
      justify-content: center;
    }
    .btn {
      padding: 10px 24px;
      font-size: 16px;
      font-family: inherit;
      font-weight: 700;
      border-radius: 9999px;
      cursor: pointer;
      text-decoration: none;
      transition: all 0.2s;
      border: none;
    }
    .btn-primary {
      background: linear-gradient(135deg, #ff7e1b, #ea580c);
      color: #ffffff;
      box-shadow: 0 4px 14px rgba(234, 88, 12, 0.35);
    }
    .btn-secondary {
      background: #ffffff;
      color: #0e3a63;
      border: 1.5px solid rgba(56, 189, 248, 0.55);
    }
  </style>
</head>
<body>
  <img src="assets/logo-square.png" alt="Moly" class="logo">
  <h2>VƯƠNG QUỐC CHUỘT CHŨI (MOLY VN)</h2>
  <p id="msg-desc">Máy chủ trực tuyến đang trong quá trình thức giấc hoặc kết nối mạng cần tải lại. Hệ thống đang tự động kiểm tra kết nối...</p>
  
  <div class="status-box">
    <div class="spinner" id="spinner"></div>
    <span id="status-text">Đang tự động kiểm tra máy chủ...</span>
  </div>

  <div class="btn-group">
    <button class="btn btn-primary" onclick="checkServerAndConnect()">🔄 Thử Lại Ngay</button>
    <button class="btn btn-secondary" onclick="window.location.href='mobile.html'">🎮 Chơi Bản Tạm</button>
  </div>

  <script>
    const SERVER_URL = "https://molyvn.onrender.com/play.html";
    const HEALTH_URL = "https://molyvn.onrender.com/health";
    let attempts = 0;

    async function checkServerAndConnect() {
      const statusText = document.getElementById("status-text");
      statusText.innerText = "Đang kiểm tra tín hiệu máy chủ...";
      attempts++;
      try {
        const resp = await fetch(HEALTH_URL, { cache: "no-store", mode: "cors" });
        if (resp.ok) {
          statusText.innerText = "Kết nối thành công! Đang vào vương quốc...";
          setTimeout(() => { window.location.href = SERVER_URL; }, 500);
          return;
        }
      } catch (e) {
        // Still waking up
      }
      statusText.innerText = `Máy chủ đang thức dậy (${attempts}). Sẽ thử lại sau 3 giây...`;
    }

    setInterval(checkServerAndConnect, 3500);
    setTimeout(checkServerAndConnect, 1000);
  </script>
</body>
</html>
"""
    (assets_dir / "offline.html").write_text(offline_html, encoding="utf-8")

    # Mobile play HTML (standalone local fallback)
    mobile_html = """<!DOCTYPE html>
<html lang="vi">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1.0, maximum-scale=1.0, user-scalable=no">
  <title>Moly Mobile</title>
  <script src="static/ruffle/ruffle.js"></script>
  <style>
    * { margin: 0; padding: 0; box-sizing: border-box; }
    html, body {
      width: 100%; height: 100%;
      background: #000000;
      overflow: hidden;
      display: flex;
      align-items: center;
      justify-content: center;
    }
    #game-container {
      width: 100vw;
      height: 100vh;
      display: flex;
      align-items: center;
      justify-content: center;
    }
    #moly-player {
      width: 100% !important;
      height: 100% !important;
      touch-action: none;
    }
    #loading {
      position: absolute;
      top: 0; left: 0; right: 0; bottom: 0;
      background: linear-gradient(180deg, #dff4ff 0%, #c4ebff 100%);
      display: flex;
      flex-direction: column;
      align-items: center;
      justify-content: center;
      gap: 12px;
      color: #0e3a63;
      font-family: "Patrick Hand", sans-serif;
      font-size: 17px;
      z-index: 99;
    }
    #loading img {
      width: 80px; height: 80px;
      border-radius: 18px;
      border: 2px solid #ffffff;
      box-shadow: 0 8px 20px rgba(14, 100, 165, 0.2);
    }
    .spinner {
      width: 28px; height: 28px;
      border: 3px solid rgba(56, 189, 248, 0.25);
      border-top-color: #ff7e1b;
      border-radius: 50%;
      animation: spin 0.8s linear infinite;
    }
    @keyframes spin { to { transform: rotate(360deg); } }
  </style>
</head>
<body>
  <div id="loading">
    <img src="assets/logo-square.png" alt="Moly">
    <div class="spinner"></div>
    <div>Đang kết nối Vương Quốc Chuột Chũi Moly VN...</div>
  </div>
  <div id="game-container"></div>

  <script>
    window.RufflePlayer = window.RufflePlayer || {};
    const SERVER_HOST = "molyvn.onrender.com";
    window.RufflePlayer.config = {
      letterbox: "on",
      allowScriptAccess: true,
      scale: "showAll",
      quality: "medium",
      wmode: "direct",
      maxExecutionDuration: 15,
      fontSources: [
        "./static/fonts/arial.ttf",
        "./static/fonts/arialbd.ttf",
        "./static/fonts/tahoma.ttf",
        "./static/fonts/tahomabd.ttf"
      ],
      defaultFonts: {
        sans: ["Arial", "Tahoma", "Noto Sans"],
        serif: ["Arial", "Tahoma", "Noto Sans"],
        typewriter: ["Arial", "Tahoma", "Noto Sans"]
      },
      urlRewriteRules: [
        [/^https?:\/\/login\.mole\.61\.com\/(.*)/i, `https://${SERVER_HOST}/$1`],
        [/^https?:\/\/newmisc\.taomee\.com\/(.*)/i, `https://${SERVER_HOST}/misc.js`],
        [/^https?:\/\/mole\.61\.com\/(.*)/i, `https://${SERVER_HOST}/$1`]
      ],
      socketProxy: [
        { host: "127.0.0.1", port: 1863, proxyUrl: `wss://${SERVER_HOST}/ws/1863` },
        { host: "127.0.0.1", port: 3200, proxyUrl: `wss://${SERVER_HOST}/ws/3200` },
        { host: "123.206.131.236", port: 1863, proxyUrl: `wss://${SERVER_HOST}/ws/1863` },
        { host: "123.206.131.63", port: 3200, proxyUrl: `wss://${SERVER_HOST}/ws/3200` }
      ]
    };

    window.addEventListener("DOMContentLoaded", () => {
      const container = document.getElementById("game-container");
      const loading = document.getElementById("loading");
      try {
        const ruffle = window.RufflePlayer.newest();
        const player = ruffle.createPlayer();
        player.id = "moly-player";
        container.appendChild(player);

        player.load({
          url: `https://${SERVER_HOST}/Client.swf?v=20261017_apk`,
          parameters: {}
        }).then(() => {
          setTimeout(() => { loading.style.display = "none"; }, 800);
        }).catch(err => {
          loading.innerText = "Lỗi tải game: " + err;
        });
      } catch (err) {
        loading.innerText = "Lỗi Ruffle: " + err;
      }
    });
  </script>
</body>
</html>
"""
    (assets_dir / "mobile.html").write_text(mobile_html, encoding="utf-8")
    print("  -> Prepared mobile assets.")


def compile_and_build_apk() -> None:
    build_dir = ANDROID_DIR / "build"
    build_dir.mkdir(parents=True, exist_ok=True)
    res_compiled = build_dir / "compiled_res.zip"
    gen_dir = build_dir / "gen"
    gen_dir.mkdir(parents=True, exist_ok=True)
    bin_dir = build_dir / "bin"
    bin_dir.mkdir(parents=True, exist_ok=True)

    res_dir = ANDROID_DIR / "src" / "main" / "res"
    manifest_path = ANDROID_DIR / "src" / "main" / "AndroidManifest.xml"
    assets_dir = ANDROID_DIR / "src" / "main" / "assets"

    # Step 1: AAPT2 compile
    print("[Step 1] AAPT2 compile resources...")
    cmd_compile = [
        str(AAPT2),
        "compile",
        "--dir", str(res_dir),
        "-o", str(res_compiled),
    ]
    subprocess.check_call(cmd_compile)

    # Step 2: AAPT2 link
    print("[Step 2] AAPT2 link...")
    unaligned_apk = bin_dir / "unaligned.apk"
    cmd_link = [
        str(AAPT2),
        "link",
        "-I", str(PLATFORM_JAR),
        "-A", str(assets_dir),
        "--manifest", str(manifest_path),
        "--min-sdk-version", "24",
        "--target-sdk-version", "34",
        "--java", str(gen_dir),
        "-o", str(unaligned_apk),
        "--auto-add-overlay",
        str(res_compiled),
    ]
    subprocess.check_call(cmd_link)

    # Step 3: Compile Java with javac
    print("[Step 3] Compiling Java classes with javac...")
    classes_dir = build_dir / "classes"
    classes_dir.mkdir(parents=True, exist_ok=True)

    java_sources = list((ANDROID_DIR / "src" / "main" / "java").rglob("*.java")) + list(gen_dir.rglob("*.java"))
    cmd_javac = [
        "javac",
        "-encoding", "utf-8",
        "-source", "1.8",
        "-target", "1.8",
        "-cp", str(PLATFORM_JAR),
        "-d", str(classes_dir),
    ] + [str(p) for p in java_sources]
    subprocess.check_call(cmd_javac)

    # Step 4: D8 convert .class to classes.dex
    print("[Step 4] D8 dexing classes...")
    class_files = [str(p) for p in classes_dir.rglob("*.class")]
    dex_output = build_dir / "dex"
    dex_output.mkdir(parents=True, exist_ok=True)
    cmd_d8 = [
        str(D8),
        "--output", str(dex_output),
        "--lib", str(PLATFORM_JAR),
    ] + class_files
    subprocess.check_call(cmd_d8, shell=True)

    # Step 5: Add classes.dex into unaligned.apk
    print("[Step 5] Adding classes.dex to APK...")
    dex_file = dex_output / "classes.dex"
    with zipfile.ZipFile(unaligned_apk, "a") as zf:
        zf.write(dex_file, "classes.dex")

    # Step 6: Zipalign APK
    print("[Step 6] Running zipalign...")
    aligned_apk = bin_dir / "aligned.apk"
    if aligned_apk.exists():
        aligned_apk.unlink()
    cmd_align = [
        str(ZIPALIGN),
        "-f",
        "4",
        str(unaligned_apk),
        str(aligned_apk),
    ]
    subprocess.check_call(cmd_align)

    # Step 7: Create release keystore if needed
    if not KEYSTORE_PATH.exists():
        print("[Step 7] Generating release keystore...")
        cmd_key = [
            "keytool",
            "-genkeypair",
            "-v",
            "-keystore", str(KEYSTORE_PATH),
            "-alias", KEY_ALIAS,
            "-keyalg", "RSA",
            "-keysize", "2048",
            "-validity", "10000",
            "-storepass", KEY_PASS,
            "-keypass", KEY_PASS,
            "-dname", "CN=MolyViet, OU=Gaming, O=MolyViet, L=Hanoi, ST=Hanoi, C=VN",
        ]
        subprocess.check_call(cmd_key)

    # Step 8: Sign APK with apksigner
    print("[Step 8] Signing APK with apksigner...")
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    signed_apk = bin_dir / "signed.apk"
    if signed_apk.exists():
        signed_apk.unlink()

    cmd_sign = [
        str(APKSIGNER),
        "sign",
        "--ks", str(KEYSTORE_PATH),
        "--ks-key-alias", KEY_ALIAS,
        "--ks-pass", f"pass:{KEY_PASS}",
        "--key-pass", f"pass:{KEY_PASS}",
        "--out", str(signed_apk),
        str(aligned_apk),
    ]
    subprocess.check_call(cmd_sign, shell=True)

    # Copy signed apk to final Unicode and ASCII destinations
    shutil.copy2(signed_apk, APK_OUTPUT)
    shutil.copy2(signed_apk, OUTPUT_DIR / "Moly-The-Gioi-Chuot-Chui.apk")

    size_mb = APK_OUTPUT.stat().st_size / (1024 * 1024)
    print(f"\n[OK] Successfully built and signed: '{APK_OUTPUT.name}' ({size_mb:.2f} MB)")


if __name__ == "__main__":
    setup_project_structure()
    setup_mobile_assets()
    compile_and_build_apk()
