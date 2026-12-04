#!/usr/bin/env python3
"""
1-Click OAuth Helper untuk mengambil & memperbarui BLOGGER_REFRESH_TOKEN
KHUSUS akun Google pemilik https://padukasambas.blogspot.com/ (repo github-to-blogspot).
"""

import http.server
import json
import os
import re
import shutil
import subprocess
import urllib.error
import urllib.parse
import urllib.request
import webbrowser

REPO = "paduksambas/github-to-blogspot"
DEFAULT_PORT = 8898
SCOPE = "https://www.googleapis.com/auth/blogger"


def clean_input(val: str) -> str:
    return re.sub(r"[\s\"'<>]", "", val or "")


def update_github_secret(secret_name: str, secret_value: str) -> bool:
    if not shutil.which("gh"):
        return False
    try:
        proc = subprocess.run(
            ["gh", "secret", "set", secret_name, "--repo", REPO, "--body", secret_value],
            capture_output=True,
            text=True,
            timeout=20,
        )
        return proc.returncode == 0
    except Exception:
        return False


def main() -> None:
    print("=" * 72)
    print("  PADUKA SAMBAS — 1-KLIK AMBIL & UPDATE BLOGGER_REFRESH_TOKEN")
    print("=" * 72)
    print("  Tips Anti-Expired 7 Hari:")
    print("  Di Google Cloud Console -> APIs & Services -> OAuth consent screen,")
    print("  pastikan status sudah 'In Production' (klik PUBLISH APP) agar token")
    print("  tidak mati otomatis tiap 7 hari!")
    print("-" * 72)
    print("  Format Client ID     : xxxxx-xxxxx.apps.googleusercontent.com")
    print("  Format Client Secret : GOCSPX-xxxxxxxxxxxx")
    print("-" * 72)

    client_id = clean_input(input("1. Tempel Google OAuth Client ID     : "))
    client_secret = clean_input(input("2. Tempel Google OAuth Client Secret : "))

    if not client_id or not client_secret:
        print("❌ Client ID / Secret tidak boleh kosong.")
        return

    # Tukar otomatis bila tertukar antara Client ID dan Client Secret
    if client_secret.endswith(".apps.googleusercontent.com") and not client_id.endswith(".apps.googleusercontent.com"):
        print("[!] Terdeteksi Client ID & Client Secret tertukar — otomatis saya tukar balik!")
        client_id, client_secret = client_secret, client_id

    if ".apps.googleusercontent.com" not in client_id:
        print(f"❌ Format Client ID tidak valid: {client_id[:40]}")
        print("   Pastikan berakhiran '.apps.googleusercontent.com'.")
        return

    port_raw = input(f"3. Port lokal callback (Enter untuk default {DEFAULT_PORT}): ").strip()
    port = int(port_raw) if port_raw.isdigit() else DEFAULT_PORT
    redirect_uri = f"http://127.0.0.1:{port}/callback"

    auth_holder = {"code": "", "error": ""}

    class CallbackHandler(http.server.BaseHTTPRequestHandler):
        def log_message(self, format, *args):
            pass

        def do_GET(self):
            parsed = urllib.parse.urlparse(self.path)
            qs = urllib.parse.parse_qs(parsed.query)
            auth_holder["code"] = qs.get("code", [""])[0]
            auth_holder["error"] = qs.get("error", [""])[0]
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.end_headers()
            if auth_holder["code"]:
                body = (
                    "<h2>Otorisasi Blogger Paduka Sambas Berhasil!</h2>"
                    "<p>Anda boleh menutup tab ini dan kembali ke jendela terminal.</p>"
                )
            else:
                body = f"<h2>Otorisasi Gagal: {auth_holder['error'] or 'Dibatalkan'}</h2>"
            self.wfile.write(body.encode("utf-8"))

    params = urllib.parse.urlencode({
        "client_id": client_id,
        "redirect_uri": redirect_uri,
        "response_type": "code",
        "scope": SCOPE,
        "access_type": "offline",
        "prompt": "consent",
    })
    auth_url = f"https://accounts.google.com/o/oauth2/v2/auth?{params}"

    print("\n[*] Membuka browser — PASTIKAN LOGIN DENGAN AKUN GMAIL PEMILIK padukasambas.blogspot.com!")
    print(f"[*] Callback URI: {redirect_uri}")
    print(f"[*] Jika browser tidak terbuka otomatis, buka link ini:\n    {auth_url}\n")
    webbrowser.open(auth_url)

    server = http.server.HTTPServer(("127.0.0.1", port), CallbackHandler)
    server.handle_request()
    server.server_close()

    if auth_holder["error"]:
        print(f"❌ Google mengembalikan error: {auth_holder['error']}")
        return

    code = auth_holder["code"]
    if not code:
        print("❌ Tidak menerima kode otorisasi dari Google.")
        return

    token_data = urllib.parse.urlencode({
        "client_id": client_id,
        "client_secret": client_secret,
        "code": code,
        "redirect_uri": redirect_uri,
        "grant_type": "authorization_code",
    }).encode("utf-8")
    req = urllib.request.Request("https://oauth2.googleapis.com/token", data=token_data, method="POST")
    req.add_header("Content-Type", "application/x-www-form-urlencoded")

    try:
        with urllib.request.urlopen(req, timeout=20) as resp:
            tok = json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        err_text = exc.read().decode("utf-8", errors="ignore")
        print(f"❌ Gagal menukar kode otorisasi (HTTP {exc.code}): {err_text}")
        return

    refresh_token = tok.get("refresh_token", "")
    if not refresh_token:
        print("❌ Gagal mendapat refresh_token:", tok)
        return

    print("\n" + "=" * 72)
    print("✅ BERHASIL MENDAPAT BLOGGER_REFRESH_TOKEN BARU!")
    print("-" * 72)
    print(refresh_token)
    print("=" * 72)

    if shutil.which("gh"):
        ans = input(f"\nUpdate secret di GitHub ({REPO}) otomatis sekarang? [Y/n]: ").strip().lower()
        if ans in ("", "y", "ya", "yes"):
            ok_rt = update_github_secret("BLOGGER_REFRESH_TOKEN", refresh_token)
            ok_id = update_github_secret("BLOGGER_CLIENT_ID", client_id)
            ok_sec = update_github_secret("BLOGGER_CLIENT_SECRET", client_secret)
            if ok_rt and ok_id and ok_sec:
                print(f"✅ Mantap! Secret BLOGGER_REFRESH_TOKEN, CLIENT_ID & CLIENT_SECRET di {REPO} sudah terupdate otomatis!")
            else:
                print("⚠️ Sebagian secret gagal diupdate lewat gh CLI. Salin manual token di atas ke GitHub Settings -> Secrets.")
    else:
        print(f"\nSalin token di atas ke GitHub Repo {REPO} -> Settings -> Secrets -> BLOGGER_REFRESH_TOKEN.")


if __name__ == "__main__":
    main()
