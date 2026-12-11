#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Telegram Instant Failure & Health Alerter - Paduka Sambas
=========================================================
Mengirimkan notifikasi peringatan instan ke Telegram Admin apabila
terjadi kegagalan eksekusi workflow atau token Meta bermasalah.
"""

import argparse
import html
import os
import re
import ssl
import sys
import urllib.parse
import urllib.request
from datetime import datetime, timedelta, timezone

SSL_CONTEXT = ssl.create_default_context()
SSL_CONTEXT.check_hostname = False
SSL_CONTEXT.verify_mode = ssl.CERT_NONE


def get_wib_now():
    wib_tz = timezone(timedelta(hours=7))
    return datetime.now(wib_tz).strftime("%Y-%m-%d %H:%M:%S WIB")


def _md_to_safe_html(text: str) -> str:
    """Escape HTML while converting simple *bold* and `code` spans cleanly without breaking underscores."""
    escaped = html.escape(str(text or ""), quote=False)
    escaped = re.sub(r"`([^`\n]+)`", r"<code>\1</code>", escaped)
    escaped = re.sub(r"\*([^\*\n]+)\*", r"<b>\1</b>", escaped)
    return escaped


def send_telegram_alert(title, details, run_url=None):
    """Mengirim pesan peringatan instan ke Telegram menggunakan secrets repository."""
    token = os.environ.get("TELEGRAM_BOT_TOKEN", "").strip()
    chat_id = os.environ.get("TELEGRAM_CHAT_ID", "").strip()

    if not token or not chat_id:
        print("[!] TELEGRAM_BOT_TOKEN atau TELEGRAM_CHAT_ID belum disetel. Skip notifikasi Telegram.")
        return False

    safe_title = _md_to_safe_html(title)
    safe_details = _md_to_safe_html(details)
    lines = [
        f"🚨 <b>{safe_title}</b>",
        f"🕒 Waktu: <code>{html.escape(get_wib_now())}</code>",
        "",
        safe_details,
    ]
    if run_url:
        lines.append("")
        lines.append(f'🔗 <a href="{html.escape(str(run_url), quote=True)}">Buka Log Error di GitHub Actions</a>')

    lines.append('🌐 <a href="https://paduksambas.github.io/github-to-blogspot/">Buka Dashboard Monitoring</a>')
    msg_html = "\n".join(lines)[:4090]

    for payload in (
        {"chat_id": chat_id, "text": msg_html, "parse_mode": "HTML", "disable_web_page_preview": "true"},
        {"chat_id": chat_id, "text": f"{title}\nWaktu: {get_wib_now()}\n\n{details}", "disable_web_page_preview": "true"},
    ):
        try:
            req = urllib.request.Request(
                f"https://api.telegram.org/bot{token}/sendMessage",
                data=urllib.parse.urlencode(payload).encode("utf-8"),
            )
            with urllib.request.urlopen(req, timeout=15, context=SSL_CONTEXT) as resp:
                print(f"[+] Notifikasi Telegram terkirim (HTTP {resp.status}).")
                return True
        except Exception as e:
            print(f"[!] Percobaan Telegram ({payload.get('parse_mode', 'plain')}) gagal: {e}")
    return False


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Telegram Instant Failure Alerter")
    parser.add_argument("--workflow", required=True, help="Nama workflow yang gagal/melapor")
    parser.add_argument("--status", default="FAILURE", help="Status eksekusi (FAILURE/WARNING)")
    parser.add_argument("--message", default="Terjadi kegagalan saat menjalankan tugas otomatis atau upload ke Facebook.", help="Pesan detail")
    parser.add_argument("--run-url", default="", help="Link ke halaman log GitHub Actions")
    args = parser.parse_args()

    title = f"ALARM {args.status}: {args.workflow}"
    details = f"⚠️ *Detail:* {args.message}\n📌 Silakan cek status token Meta atau jaringan pada log di bawah ini."
    send_telegram_alert(title, details, run_url=args.run_url)
