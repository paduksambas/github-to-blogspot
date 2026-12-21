#!/usr/bin/env python3
"""
PADUKA SAMBAS — Official Instagram Reels Cross-Poster (Meta Graph API v19.0)
Otomatis mempublikasikan video Facebook Reels yang sama ke Instagram Professional
yang terhubung dengan Facebook Page Paduka Sambas.

Syarat aktif penuh:
  1. Akun Instagram Professional terhubung ke Facebook Page.
  2. Token FB_PAGE_ACCESS_TOKEN memiliki izin instagram_basic & instagram_content_publish.
  3. CLOUDINARY_URL diset (untuk hosting URL MP4 publik sementara yang dibutuhkan Instagram Graph API).
Jika salah satu syarat belum aktif, modul melewati dengan aman (zero crash).
"""

from __future__ import annotations

import hashlib
import os
import time
import urllib.parse
from pathlib import Path
from typing import Any, Dict, Optional

import requests

GRAPH_BASE = "https://graph.facebook.com/v19.0"
IG_GRAPH_BASE = "https://graph.instagram.com/v21.0"


def discover_instagram_account(page_id: str, page_token: str) -> Optional[Dict[str, Any]]:
    """Auto-detect Instagram Business Account linked to the Facebook Page."""
    ig_env = os.environ.get("IG_USER_ID", "").strip().strip('"\'')
    if ig_env:
        return {"id": ig_env, "username": ""}
    if not page_id or not page_token:
        return None
    try:
        r = requests.get(
            f"{GRAPH_BASE}/{page_id}",
            params={
                "fields": "instagram_business_account{id,username}",
                "access_token": page_token,
            },
            timeout=15,
        )
        if r.status_code != 200:
            return None
        ig = (r.json() or {}).get("instagram_business_account") or {}
        return ig if ig.get("id") else None
    except Exception:
        return None


def upload_video_to_cloudinary(video_path: str) -> Optional[str]:
    """Upload MP4 video to Cloudinary (resource_type=video) so Instagram Graph API can pull it."""
    raw_url = os.environ.get("CLOUDINARY_URL", "").strip().strip('"\'')
    if raw_url.upper().startswith("CLOUDINARY_URL="):
        raw_url = raw_url.split("=", 1)[1].strip().strip('"\'')
    if not raw_url.startswith("cloudinary://"):
        print("[IG-CROSSPOST] Format CLOUDINARY_URL tidak diawali 'cloudinary://' (pastikan format: cloudinary://API_KEY:API_SECRET@CLOUD_NAME).")
        return None
    if not video_path or not Path(video_path).exists():
        print(f"[IG-CROSSPOST] File video MP4 tidak ditemukan: {video_path}")
        return None

    parsed = urllib.parse.urlparse(raw_url)
    api_key = parsed.username or ""
    api_secret = parsed.password or ""
    cloud_name = parsed.hostname or ""
    if not (api_key and api_secret and cloud_name):
        print("[IG-CROSSPOST] Format CLOUDINARY_URL tidak lengkap (harus memuat API_KEY, API_SECRET, dan CLOUD_NAME tanpa spasi atau tanda <>).")
        return None

    ts = str(int(time.time()))
    folder = "paduka_reels_ig"
    to_sign = f"folder={folder}&timestamp={ts}{api_secret}"
    sig = hashlib.sha1(to_sign.encode("utf-8")).hexdigest()

    endpoint = f"https://api.cloudinary.com/v1_1/{cloud_name}/video/upload"
    with open(video_path, "rb") as f:
        resp = requests.post(
            endpoint,
            data={
                "api_key": api_key,
                "timestamp": ts,
                "folder": folder,
                "signature": sig,
            },
            files={"file": (Path(video_path).name, f, "video/mp4")},
            timeout=120,
        )
    if resp.status_code == 200:
        return (resp.json() or {}).get("secure_url")
    print(f"[IG-CROSSPOST] Gagal unggah MP4 sementara ke Cloudinary ({resp.status_code}): {resp.text[:160]}")
    return None


def crosspost_reel_to_instagram(
    video_path: str,
    caption: str,
    page_id: Optional[str] = None,
    page_token: Optional[str] = None,
) -> Optional[str]:
    """
    Publish a 9:16 MP4 Reel to Instagram Professional:
    - Mode 1 (Meta 2025/2026 Instagram Login API): jika IG_ACCESS_TOKEN diset,
      langsung pakai https://graph.instagram.com/v21.0/me/media & /me/media_publish.
    - Mode 2 (Legacy Facebook Page Linked IG): pakai FB_PAGE_ACCESS_TOKEN + IG_USER_ID.
    """
    if os.environ.get("ENABLE_IG_CROSSPOST", "").strip().lower() != "true":
        print("[IG-CROSSPOST] Dinonaktifkan (set ENABLE_IG_CROSSPOST=true untuk mengaktifkan lagi).")
        return None
    ig_token = os.environ.get("IG_ACCESS_TOKEN", "").strip().strip('"\'')
    pid = (page_id or os.environ.get("FB_PAGE_ID", "")).strip().strip('"\'')
    tok = (page_token or os.environ.get("FB_PAGE_ACCESS_TOKEN", "")).strip().strip('"\'')

    if ig_token:
        if ig_token.startswith("IG"):
            api_base = IG_GRAPH_BASE
            ig_target = "me"
            ig_label = "@paduka_sambas (Instagram Login API)"
        else:
            # Unified Login / System User Access Token (awalan EAA...) -> gunakan graph.facebook.com + IG_USER_ID
            api_base = GRAPH_BASE
            ig_target = os.environ.get("IG_USER_ID", "").strip().strip('"\'') or "me"
            ig_label = f"@paduka_sambas (Unified Login ID {ig_target})"
        auth_tok = ig_token
    else:
        if not (pid and tok):
            return None
        ig = discover_instagram_account(pid, tok)
        if not ig or not ig.get("id"):
            print("[IG-CROSSPOST] Lewati: Belum ada IG_ACCESS_TOKEN atau akun Instagram Professional tertaut.")
            return None
        api_base = GRAPH_BASE
        auth_tok = tok
        ig_target = ig["id"]
        ig_label = f"@{ig.get('username') or ig_target}"

    video_url = upload_video_to_cloudinary(video_path)
    if not video_url:
        print("[IG-CROSSPOST] Lewati: Set secret CLOUDINARY_URL agar Instagram Graph API dapat menarik MP4 Reels.")
        return None

    print(f"[IG-CROSSPOST] Membuat container Instagram Reels ({ig_label})...")
    c_resp = requests.post(
        f"{api_base}/{ig_target}/media",
        data={
            "media_type": "REELS",
            "video_url": video_url,
            "caption": caption[:2100],
            "share_to_feed": "true",
            "access_token": auth_tok,
        },
        timeout=30,
    )
    c_data = c_resp.json() if c_resp.headers.get("content-type", "").startswith("application/json") else {}
    creation_id = c_data.get("id")
    if c_resp.status_code != 200 or not creation_id:
        print(f"[IG-CROSSPOST] Gagal membuat container IG: {c_resp.text[:220]}")
        return None

    # Poll container status until FINISHED (max 90s)
    for _ in range(18):
        time.sleep(5)
        st_resp = requests.get(
            f"{api_base}/{creation_id}",
            params={"fields": "status_code,status", "access_token": auth_tok},
            timeout=15,
        )
        st = (st_resp.json() or {}).get("status_code", "")
        if st == "FINISHED":
            break
        if st in ("ERROR", "EXPIRED"):
            print(f"[IG-CROSSPOST] Container IG gagal diproses: {st_resp.text[:160]}")
            return None

    p_resp = requests.post(
        f"{api_base}/{ig_target}/media_publish",
        data={"creation_id": creation_id, "access_token": auth_tok},
        timeout=30,
    )
    p_data = p_resp.json() if p_resp.headers.get("content-type", "").startswith("application/json") else {}
    ig_media_id = p_data.get("id")
    if p_resp.status_code == 200 and ig_media_id:
        print(f"[+] SUKSES CROSS-POST INSTAGRAM REELS! IG Media ID: {ig_media_id}")
        return str(ig_media_id)

    print(f"[IG-CROSSPOST] Gagal publish Instagram Reels: {p_resp.text[:200]}")
    return None


if __name__ == "__main__":
    import argparse
    import sys

    parser = argparse.ArgumentParser(description="Test publish 1 Reel directly to Instagram (@paduka_sambas)")
    parser.add_argument("--video", default="docs/preview_reels_tech.mp4", help="Path ke file MP4 9:16")
    parser.add_argument(
        "--caption",
        default="🚀 Update Teknologi & Berita Pilihan Paduka Sambas! #PadukaSambas #ReelsIndonesia #InfoTekno",
        help="Caption Instagram Reels",
    )
    args = parser.parse_args()
    if os.environ.get("ENABLE_IG_CROSSPOST", "").strip().lower() != "true":
        print("[IG-CROSSPOST] Dinonaktifkan (set ENABLE_IG_CROSSPOST=true untuk mengaktifkan lagi).")
        sys.exit(0)
    mid = crosspost_reel_to_instagram(args.video, args.caption)
    sys.exit(0 if mid else 1)
