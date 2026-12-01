#!/usr/bin/env python3
"""
Local TikTok Studio Bridge (127.0.0.1:8765)
Menghubungkan halaman resmi https://paduksambas.github.io/github-to-blogspot/#tiktok
ke official TikTok API (open.tiktokapis.com) secara aman tanpa pernah menaruh
TIKTOK_CLIENT_SECRET di frontend atau GitHub repository.

Jalankan saat melakukan uji coba Sandbox & perekaman video App Review:
  python scripts/tiktok_local_bridge.py
"""

import json
import os
import sys
import tempfile
import time
import urllib.parse
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any, Dict, Optional

ROOT_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT_DIR / "scripts"))

from tiktok_publisher import (
    DEFAULT_REDIRECT_URI,
    DEFAULT_SANDBOX_CLIENT_KEY,
    TikTokPublisher,
    load_local_env_tiktok,
)

ENV_FILE = ROOT_DIR / ".env.tiktok"
TOKEN_FILE = ROOT_DIR / "tiktok_tokens.json"
DOCS_DIR = ROOT_DIR / "docs"
HOST = "127.0.0.1"
PORT = 8765


def save_env_tiktok(client_key: str, client_secret: str) -> None:
    ENV_FILE.write_text(
        f"TIKTOK_CLIENT_KEY={client_key}\nTIKTOK_CLIENT_SECRET={client_secret}\n",
        encoding="utf-8",
    )


def load_tokens() -> Dict[str, Any]:
    if not TOKEN_FILE.exists():
        return {}
    try:
        return json.loads(TOKEN_FILE.read_text(encoding="utf-8"))
    except Exception:
        return {}


def save_tokens(data: Dict[str, Any]) -> None:
    TOKEN_FILE.write_text(json.dumps(data, indent=2, ensure_ascii=False), encoding="utf-8")


def get_publisher() -> TikTokPublisher:
    env = load_local_env_tiktok(ENV_FILE)
    client_key = env.get("TIKTOK_CLIENT_KEY") or os.environ.get("TIKTOK_CLIENT_KEY") or DEFAULT_SANDBOX_CLIENT_KEY
    client_secret = env.get("TIKTOK_CLIENT_SECRET") or os.environ.get("TIKTOK_CLIENT_SECRET") or ""
    return TikTokPublisher(client_key=client_key, client_secret=client_secret, redirect_uri=DEFAULT_REDIRECT_URI)


def ensure_valid_access_token(pub: TikTokPublisher) -> str:
    tokens = load_tokens()
    access_token = tokens.get("access_token", "")
    expires_at = float(tokens.get("expires_at", 0))
    refresh_token = tokens.get("refresh_token", "")

    if access_token and time.time() < expires_at - 120:
        return access_token

    if refresh_token:
        refreshed = pub.refresh_access_token(refresh_token)
        tokens["access_token"] = refreshed["access_token"]
        if refreshed.get("refresh_token"):
            tokens["refresh_token"] = refreshed["refresh_token"]
        tokens["expires_at"] = time.time() + int(refreshed.get("expires_in", 86400))
        save_tokens(tokens)
        return tokens["access_token"]

    raise RuntimeError("Belum terhubung ke TikTok. Klik 'Connect with TikTok' terlebih dahulu.")


class TikTokBridgeHandler(BaseHTTPRequestHandler):
    def log_message(self, format: str, *args: Any) -> None:
        print(f"[Bridge] {self.address_string()} - {format % args}")

    def _send_cors_headers(self) -> None:
        origin = self.headers.get("Origin", "*")
        self.send_header("Access-Control-Allow-Origin", origin if origin else "*")
        self.send_header("Access-Control-Allow-Methods", "GET, POST, OPTIONS")
        self.send_header("Access-Control-Allow-Headers", "Content-Type, X-Requested-With")
        self.send_header("Access-Control-Allow-Private-Network", "true")
        self.send_header("Vary", "Origin")

    def _send_json(self, status: int, payload: Dict[str, Any]) -> None:
        body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self._send_cors_headers()
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_OPTIONS(self) -> None:
        self.send_response(204)
        self._send_cors_headers()
        self.end_headers()

    def do_GET(self) -> None:
        parsed = urllib.parse.urlparse(self.path)
        if parsed.path == "/api/tiktok/health":
            pub = get_publisher()
            tokens = load_tokens()
            connected = bool(tokens.get("access_token"))
            self._send_json(
                200,
                {
                    "ok": True,
                    "bridge": "online",
                    "client_key": pub.client_key,
                    "has_secret": bool(pub.client_secret),
                    "connected": connected,
                    "user_info": tokens.get("user_info", {}),
                    "creator_info": tokens.get("creator_info", {}),
                    "scope": tokens.get("scope", ""),
                },
            )
            return

        self._send_json(404, {"ok": False, "error": "Endpoint tidak ditemukan"})

    def do_POST(self) -> None:
        parsed = urllib.parse.urlparse(self.path)
        qs = urllib.parse.parse_qs(parsed.query)
        content_length = int(self.headers.get("Content-Length", "0"))
        raw_body = self.rfile.read(content_length) if content_length > 0 else b""
        pub = get_publisher()

        try:
            if parsed.path == "/api/tiktok/exchange":
                body = json.loads(raw_body.decode("utf-8") or "{}")
                code = (body.get("code") or "").strip()
                redirect_uri = (body.get("redirect_uri") or DEFAULT_REDIRECT_URI).strip()
                if not code:
                    self._send_json(400, {"ok": False, "error": "Parameter 'code' kosong."})
                    return

                print("[*] Menukar OAuth authorization code ke TikTok Access Token...")
                tok = pub.exchange_code(code=code, redirect_uri=redirect_uri)
                access_token = tok["access_token"]
                user_info = pub.get_user_info(access_token)
                creator_info = pub.query_creator_info(access_token)

                saved = {
                    "access_token": access_token,
                    "refresh_token": tok.get("refresh_token", ""),
                    "open_id": tok.get("open_id", ""),
                    "scope": tok.get("scope", ""),
                    "expires_at": time.time() + int(tok.get("expires_in", 86400)),
                    "user_info": user_info,
                    "creator_info": creator_info,
                    "connected_at": time.strftime("%Y-%m-%d %H:%M:%S"),
                }
                save_tokens(saved)
                print(f"[+] Terhubung ke akun TikTok: {user_info.get('display_name') or creator_info.get('creator_nickname')}")
                self._send_json(
                    200,
                    {
                        "ok": True,
                        "connected": True,
                        "user_info": user_info,
                        "creator_info": creator_info,
                        "scope": saved["scope"],
                    },
                )
                return

            if parsed.path == "/api/tiktok/creator-info":
                access_token = ensure_valid_access_token(pub)
                creator_info = pub.query_creator_info(access_token)
                user_info = pub.get_user_info(access_token)
                tokens = load_tokens()
                tokens["creator_info"] = creator_info
                tokens["user_info"] = user_info
                save_tokens(tokens)
                self._send_json(200, {"ok": True, "user_info": user_info, "creator_info": creator_info})
                return

            if parsed.path == "/api/tiktok/disconnect":
                if TOKEN_FILE.exists():
                    TOKEN_FILE.unlink()
                print("[*] Sesi TikTok diputuskan.")
                self._send_json(200, {"ok": True, "connected": False})
                return

            if parsed.path == "/api/tiktok/publish":
                access_token = ensure_valid_access_token(pub)
                ctype = (self.headers.get("Content-Type") or "").lower()
                temp_video_path: Optional[Path] = None

                if "application/json" in ctype:
                    meta = json.loads(raw_body.decode("utf-8") or "{}")
                    sample_name = os.path.basename(meta.get("sample_file", ""))
                    video_path = DOCS_DIR / sample_name
                    if not sample_name or not video_path.exists():
                        self._send_json(400, {"ok": False, "error": f"Video contoh tidak ditemukan: {sample_name}"})
                        return
                else:
                    meta = {
                        "mode": (qs.get("mode", ["direct"])[0] or "direct").strip(),
                        "title": (qs.get("title", [""])[0] or "").strip(),
                        "privacy_level": (qs.get("privacy_level", [""])[0] or "").strip(),
                        "disable_comment": qs.get("disable_comment", ["true"])[0].lower() == "true",
                        "disable_duet": qs.get("disable_duet", ["true"])[0].lower() == "true",
                        "disable_stitch": qs.get("disable_stitch", ["true"])[0].lower() == "true",
                        "brand_content_toggle": qs.get("brand_content_toggle", ["false"])[0].lower() == "true",
                        "brand_organic_toggle": qs.get("brand_organic_toggle", ["false"])[0].lower() == "true",
                    }
                    if not raw_body:
                        self._send_json(400, {"ok": False, "error": "Data file video kosong."})
                        return
                    fd, tmp_name = tempfile.mkstemp(prefix="tiktok_upload_", suffix=".mp4")
                    os.close(fd)
                    temp_video_path = Path(tmp_name)
                    temp_video_path.write_bytes(raw_body)
                    video_path = temp_video_path

                try:
                    mode = meta.get("mode", "direct")
                    print(f"[*] Mengunggah video ({video_path.name}, {video_path.stat().st_size:,} bytes) via mode={mode}...")
                    if mode == "inbox":
                        result = pub.upload_video_inbox_draft(access_token, video_path, poll=True)
                    else:
                        privacy_level = meta.get("privacy_level", "")
                        if not privacy_level:
                            self._send_json(400, {"ok": False, "error": "Privacy level wajib dipilih terlebih dahulu."})
                            return
                        result = pub.upload_video_direct_post(
                            access_token=access_token,
                            video_path=video_path,
                            title=meta.get("title", ""),
                            privacy_level=privacy_level,
                            disable_comment=bool(meta.get("disable_comment", True)),
                            disable_duet=bool(meta.get("disable_duet", True)),
                            disable_stitch=bool(meta.get("disable_stitch", True)),
                            brand_content_toggle=bool(meta.get("brand_content_toggle", False)),
                            brand_organic_toggle=bool(meta.get("brand_organic_toggle", False)),
                            poll=True,
                        )
                    print(f"[+] TikTok API Sukses! Status={result.get('status')} PublishID={result.get('publish_id')}")
                    self._send_json(200, {"ok": True, **result})
                finally:
                    if temp_video_path and temp_video_path.exists():
                        temp_video_path.unlink(missing_ok=True)
                return

            self._send_json(404, {"ok": False, "error": "Endpoint POST tidak ditemukan"})
        except Exception as exc:
            print(f"[!] Error: {exc}")
            self._send_json(500, {"ok": False, "error": str(exc)})


def main() -> None:
    env = load_local_env_tiktok(ENV_FILE)
    client_key = env.get("TIKTOK_CLIENT_KEY") or os.environ.get("TIKTOK_CLIENT_KEY") or DEFAULT_SANDBOX_CLIENT_KEY
    client_secret = env.get("TIKTOK_CLIENT_SECRET") or os.environ.get("TIKTOK_CLIENT_SECRET") or ""

    print("=" * 68)
    print("  PADUKA SAMBAS — TIKTOK STUDIO LOCAL BRIDGE (SANDBOX / REVIEW)")
    print("=" * 68)
    print(f"  Client Key : {client_key}")

    if not client_secret:
        print("\n[!] TIKTOK_CLIENT_SECRET belum tersimpan di file lokal .env.tiktok")
        print("    (File .env.tiktok sudah masuk .gitignore & TIDAK akan naik ke GitHub)")
        entered = input("👉 Tempel Sandbox Client Secret dari TikTok Developer Portal lalu Enter: ").strip()
        if not entered:
            print("❌ Client Secret kosong. Dibatalkan.")
            sys.exit(1)
        save_env_tiktok(client_key, entered)
        print("[+] Tersimpan aman secara lokal di .env.tiktok!")

    print(f"\n🚀 Bridge aktif di http://{HOST}:{PORT}")
    print("🌐 Buka dashboard Anda: https://paduksambas.github.io/github-to-blogspot/#tiktok")
    print("   (Biarkan jendela ini tetap terbuka selama pengujian & perekaman video demo)\n")

    server = ThreadingHTTPServer((HOST, PORT), TikTokBridgeHandler)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\n[*] Bridge dihentikan.")
        server.server_close()


if __name__ == "__main__":
    main()
