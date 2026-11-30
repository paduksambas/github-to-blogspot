#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
STORAGE HOUSEKEEPER & GARBAGE COLLECTOR
Paduka Sambas — Continuous Cloud Storage & Git Hygiene Engine
============================================================
Tujuan: Menjaga repositori GitHub tetap ramping, cepat, dan terbebas dari
tumpukan media biner sementara (audio mp3, video mp4, frame jpeg, residual yt-dlp).

Aturan Pembersihan:
1. Audio Narasi (reel_voice_*.mp3): Dihapus setelah video Reels selesai dirender.
2. Video Reels (reel_video_*.mp4): Dihapus setelah sukses diunggah ke Facebook Reels.
3. Draft Kartu Berita & Story (*.png, *.jpg): Hanya simpan 5 draft terakhir untuk preview dashboard.
4. Residual Ekstraksi (*.part, *.ytdl, *.tmp): Dihapus seketika.
"""
from __future__ import annotations

import os
import glob
import time
from typing import Dict, Any, List

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DRAFTS_DIR = os.path.join(REPO_ROOT, "posts", "facebook_drafts")


def run_storage_cleanup(keep_latest_drafts: int = 5, verbose: bool = True) -> Dict[str, Any]:
    """
    Membersihkan berkas media sementara di direktori facebook_drafts.
    """
    if not os.path.exists(DRAFTS_DIR):
        return {"status": "NOOP", "deleted_count": 0, "freed_bytes": 0}

    deleted_files = []
    freed_bytes = 0

    # 1. Hapus semua file audio sisa narasi (.mp3)
    mp3_files = glob.glob(os.path.join(DRAFTS_DIR, "*.mp3"))
    for f in mp3_files:
        try:
            sz = os.path.getsize(f)
            os.remove(f)
            deleted_files.append(os.path.basename(f))
            freed_bytes += sz
        except Exception:
            pass

    # 2. Hapus file sementara yt-dlp (*.part, *.ytdl, *.tmp, *.m4a)
    for ext in ["*.part", "*.ytdl", "*.tmp", "*.m4a"]:
        for f in glob.glob(os.path.join(DRAFTS_DIR, ext)):
            try:
                sz = os.path.getsize(f)
                os.remove(f)
                deleted_files.append(os.path.basename(f))
                freed_bytes += sz
            except Exception:
                pass

    # 3. Hapus video Reels MP4 yang sudah berhasil terbit (sisakan maksimal 1 video terakhir jika baru saja dibuat)
    mp4_files = sorted(glob.glob(os.path.join(DRAFTS_DIR, "*.mp4")), key=os.path.getmtime)
    # Jika ada lebih dari 1 video, hapus video lama
    while len(mp4_files) > 1:
        old_v = mp4_files.pop(0)
        try:
            sz = os.path.getsize(old_v)
            os.remove(old_v)
            deleted_files.append(os.path.basename(old_v))
            freed_bytes += sz
        except Exception:
            pass

    # 4. Rotasi Master Card & Story (Simpan hanya N draft terbaru)
    for pattern in ["fb_viral_card_*.png", "fb_story_card_*.png", "fb_viral_caption_*.txt"]:
        matched = sorted(glob.glob(os.path.join(DRAFTS_DIR, pattern)), key=os.path.getmtime)
        while len(matched) > keep_latest_drafts:
            old_item = matched.pop(0)
            try:
                sz = os.path.getsize(old_item)
                os.remove(old_item)
                deleted_files.append(os.path.basename(old_item))
                freed_bytes += sz
            except Exception:
                pass

    # 5. Bersihkan subdirektori frame sementara jika tertinggal
    for sub in glob.glob(os.path.join(DRAFTS_DIR, "*frames*")):
        if os.path.isdir(sub):
            import shutil
            try:
                shutil.rmtree(sub, ignore_errors=True)
                deleted_files.append(os.path.basename(sub))
            except Exception:
                pass

    freed_mb = round(freed_bytes / (1024 * 1024), 2)
    if verbose:
        print(f"[🧹 STORAGE HOUSEKEEPER] Berhasil membersihkan {len(deleted_files)} berkas sementara (~{freed_mb} MB terbebas).")

    return {
        "status": "SUCCESS",
        "deleted_count": len(deleted_files),
        "freed_bytes": freed_bytes,
        "freed_mb": freed_mb,
        "deleted_samples": deleted_files[:5]
    }


if __name__ == "__main__":
    run_storage_cleanup(keep_latest_drafts=5, verbose=True)
