import urllib.request
import json
import os
import ssl
import sys
from pathlib import Path

try:
    import certifi
    SSL_CTX = ssl.create_default_context(cafile=certifi.where())
except ImportError:
    SSL_CTX = ssl.create_default_context()

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from tools.push_to_github import get_token
DOWNLOAD_DIR = PROJECT_ROOT / "web" / "download"
APK_PATH = DOWNLOAD_DIR / "Moly Thế Giới Chuột chũi.apk"
ZIP_PATH = DOWNLOAD_DIR / "Moly Thế Giới Chuột chũi.zip"


def _delete_existing_asset(rel: dict, asset_name: str, headers: dict) -> None:
    for asset in rel.get("assets", []):
        if asset.get("name") == asset_name:
            dreq = urllib.request.Request(asset["url"], headers=headers, method="DELETE")
            with urllib.request.urlopen(dreq, context=SSL_CTX, timeout=30):
                print(f"[INFO] Deleted previous asset '{asset_name}'")


def main():
    token = get_token()
    if not token:
        print("[ERROR] Token not found.")
        sys.exit(1)

    headers = {
        "Authorization": f"Bearer {token}",
        "Accept": "application/vnd.github+json",
        "User-Agent": "Moly-Agent"
    }

    apk_mb = f"{APK_PATH.stat().st_size / (1024 * 1024):.1f}" if APK_PATH.is_file() else "15.0"
    zip_mb = f"{ZIP_PATH.stat().st_size / (1024 * 1024):.0f}" if ZIP_PATH.is_file() else "243"

    # 1. Create or update Release v1.0.0
    rel_url = "https://api.github.com/repos/molytrolai/Moly-The-Gioi-Chuot-Chui/releases"
    payload = {
        "tag_name": "v1.0.0",
        "target_commitish": "main",
        "name": "Moly - Thế Giới Chuột Chũi VN v1.0.0 (Bản Chính Thức)",
        "body": f"""## 🌟 Moly - Thế Giới Chuột Chũi VN — Bản Phát Hành Chính Thức v1.0.0

Chào mừng toàn thể Cư dân trở về với Vương quốc Chuột chũi Moly tuổi thơ!

### 🎮 Các phiên bản tải về:
- **📱 Android APK ({apk_mb} MB):** Tải file `Moly-The-Gioi-Chuot-Chui.apk` cài đặt trực tiếp trên điện thoại Android.
- **💻 Windows Desktop ({zip_mb} MB):** Tải file `Moly-The-Gioi-Chuot-Chui-Windows.zip`, giải nén và bấm `Choi-Game.bat` (hoặc `Moly Thế Giới Chuột Chũi.exe`) để trải nghiệm mượt mà với Ruffle Native siêu tốc.
- **🌐 Chơi trực tiếp trên Web:** Truy cập ngay cổng game: https://molyvn.onrender.com

### ✨ Điểm nổi bật:
- Bản gốc hoàn chỉnh: bản đồ, cửa hàng, UI thanh công cụ, hội thoại NPC, tài khoản, Siêu LaMu, Nông trại và Lâu đài Moly.
- Cơ sở dữ liệu đám mây Neon PostgreSQL đồng bộ dữ liệu thời gian thực.
""",
        "draft": False,
        "prerelease": False
    }

    print("[1/3] Creating or updating Release v1.0.0 on GitHub...")
    req = urllib.request.Request(rel_url, data=json.dumps(payload).encode("utf-8"), headers=headers, method="POST")
    try:
        with urllib.request.urlopen(req, context=SSL_CTX, timeout=30) as resp:
            rel = json.loads(resp.read().decode("utf-8"))
            print(f"[OK] Release created: {rel.get('html_url')}")
            upload_url_tmpl = rel.get("upload_url", "")
    except urllib.error.HTTPError as e:
        if e.code == 422:  # Already exists
            print("[INFO] Release v1.0.0 already exists, updating body and assets...")
            req_get = urllib.request.Request("https://api.github.com/repos/molytrolai/Moly-The-Gioi-Chuot-Chui/releases/tags/v1.0.0", headers=headers)
            with urllib.request.urlopen(req_get, context=SSL_CTX, timeout=30) as resp_get:
                rel = json.loads(resp_get.read().decode("utf-8"))
            patch_req = urllib.request.Request(rel["url"], data=json.dumps(payload).encode("utf-8"), headers=headers, method="PATCH")
            with urllib.request.urlopen(patch_req, context=SSL_CTX, timeout=30) as presp:
                rel = json.loads(presp.read().decode("utf-8"))
            upload_url_tmpl = rel.get("upload_url", "")
        else:
            print(f"[ERROR] Failed to create release: {e.code} {e.read().decode('utf-8')}")
            sys.exit(1)

    # Base upload URL: remove "{?name,label}"
    base_upload_url = upload_url_tmpl.split("{")[0]

    # 2. Upload APK
    if APK_PATH.is_file():
        _delete_existing_asset(rel, "Moly-The-Gioi-Chuot-Chui.apk", headers)
        print(f"[2/3] Uploading Android APK ({APK_PATH.stat().st_size / (1024*1024):.1f} MB)...")
        apk_data = APK_PATH.read_bytes()
        upload_apk_url = f"{base_upload_url}?name=Moly-The-Gioi-Chuot-Chui.apk"
        apk_headers = {
            "Authorization": f"Bearer {token}",
            "Content-Type": "application/vnd.android.package-archive",
            "User-Agent": "Moly-Agent"
        }
        try:
            req_apk = urllib.request.Request(upload_apk_url, data=apk_data, headers=apk_headers, method="POST")
            with urllib.request.urlopen(req_apk, context=SSL_CTX, timeout=180):
                print("[OK] APK uploaded successfully!")
        except Exception as err:
            print(f"[WARNING] APK upload error: {err}")

    # 3. Upload ZIP
    if ZIP_PATH.is_file():
        _delete_existing_asset(rel, "Moly-The-Gioi-Chuot-Chui-Windows.zip", headers)
        print(f"[3/3] Uploading Windows Desktop ZIP ({ZIP_PATH.stat().st_size / (1024*1024):.1f} MB)...")
        zip_data = ZIP_PATH.read_bytes()
        upload_zip_url = f"{base_upload_url}?name=Moly-The-Gioi-Chuot-Chui-Windows.zip"
        zip_headers = {
            "Authorization": f"Bearer {token}",
            "Content-Type": "application/zip",
            "User-Agent": "Moly-Agent"
        }
        try:
            req_zip = urllib.request.Request(upload_zip_url, data=zip_data, headers=zip_headers, method="POST")
            with urllib.request.urlopen(req_zip, context=SSL_CTX, timeout=300):
                print("[OK] Desktop ZIP uploaded successfully!")
        except Exception as err:
            print(f"[WARNING] Desktop ZIP upload error: {err}")

    print("\n=== GITHUB RELEASE COMPLETED SUCCESSFULLY ===")

if __name__ == "__main__":
    main()
