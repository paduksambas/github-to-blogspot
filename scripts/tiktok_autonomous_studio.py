#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
BIRO 6 — DIVISI AGEN OTONOM TIKTOK MANDIRI (PADUKA SAMBAS)
==========================================================
Terpisah 100% dari Facebook Reels! Mengoperasikan 5 Agen Mandiri:
  - Agen TT-01: Radar Tren & Selektor Konten (FYP News vs Affiliate Produk Winning)
  - Agen TT-02: Penulis Naskah FYP & Soft-Selling Affiliate (Gemini AI 2-Suara Paduka & Lara)
  - Agen TT-03: Studio Render 9:16 Khusus TikTok (30 FPS Native + TikTok Safe-Zone UI)
  - Agen TT-04: Kurator Anti-Pelanggaran TikTok Shop (Anti-Overclaim & Product Relevance Guard)
  - Agen TT-05: Eksekutor & Monitor Mandiri (Direct Post / Inbox Draft + History + Telegram Ping)
"""

from __future__ import annotations

import argparse
import asyncio
import io
import json
import math
import os
import re
import shutil
import ssl
import subprocess
import sys
import tempfile
import textwrap
import urllib.request
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import requests
from PIL import Image, ImageDraw, ImageEnhance, ImageFilter, ImageOps

REPO_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO_ROOT / "scripts"))

from generate_facebook_post import get_system_font
from reels_podcast_engine import (
    create_dual_host_podcast_audio_and_cues,
    extract_scene_visual_queries,
    fetch_dialogue_synced_scene_images,
    fetch_pexels_broll_frames,
    fetch_pixabay_broll_frames,
)
from tiktok_publisher import TikTokPublisher

HISTORY_FILE = REPO_ROOT / "tiktok_published_history.json"
RESEARCH_DB_FILE = REPO_ROOT / "data" / "tiktok_affiliate_research_db.json"
ASSETS_DIR = REPO_ROOT / "assets"
DRAFTS_DIR = REPO_ROOT / "posts" / "tiktok_drafts"

SSL_CONTEXT = ssl.create_default_context()
SSL_CONTEXT.check_hostname = False
SSL_CONTEXT.verify_mode = ssl.CERT_NONE

CATEGORY_BG_IMAGES = {
    "Gadget & Elektronik": "https://images.unsplash.com/photo-1519389950473-47ba0277781c?w=1200&q=80",
    "Otomotif & Harian": "https://images.unsplash.com/photo-1503376780353-7e6692767b70?w=1200&q=80",
    "Rumah Tangga & Solutif": "https://images.unsplash.com/photo-1556911220-bff31c812dba?w=1200&q=80",
    "Buku & Finansial": "https://images.unsplash.com/photo-1544716278-ca5e3f4abd8c?w=1200&q=80",
    "Kesehatan & Oral/Hair Care": "https://images.unsplash.com/photo-1505751172876-fa1923c5c528?w=1200&q=80",
    "Skincare & Personal Care": "https://images.unsplash.com/photo-1596462502278-27bfdc403348?w=1200&q=80",
    "FYP": "https://images.unsplash.com/photo-1504711434969-e33886168f5c?w=1200&q=80",
}

# Daftar frasa berisiko overclaim/pelanggaran TikTok Shop
TIKTOK_OVERCLAIM_PATTERNS = [
    (r"\b100%\s*(ampuh|sembuh|putih|permanen|hilang|berhasil)\b", "terbukti membantu"),
    (r"\bpasti\s*(sembuh|putih|kurus|tumbuh|hilang)\b", "membantu merawat"),
    (r"\bdijamin\s*(sembuh|putih|permanen|murah sedunia)\b", "kualitas terpercaya"),
    (r"\blangsung\s+putih\s+dalam\s+\d+\s*(detik|menit|hari)\b", "membantu mencerahkan secara bertahap"),
    (r"\bobat\s+mujarab\b", "dukungan perawatan harian"),
    (r"\btermurah\s+se-?indonesia\b", "harga ramah kantong"),
]


def get_wib_now() -> datetime:
    return datetime.now(timezone(timedelta(hours=7)))


def find_ffmpeg_exe() -> str:
    exe = shutil.which("ffmpeg")
    if exe:
        return exe
    try:
        import imageio_ffmpeg  # type: ignore
        return imageio_ffmpeg.get_ffmpeg_exe()
    except Exception:
        return "ffmpeg"


def load_tiktok_history() -> List[Dict[str, Any]]:
    if not HISTORY_FILE.exists():
        return []
    try:
        data = json.loads(HISTORY_FILE.read_text(encoding="utf-8"))
        return data if isinstance(data, list) else []
    except Exception:
        return []


def save_tiktok_history(record: Dict[str, Any]) -> None:
    hist = load_tiktok_history()
    hist.append(record)
    HISTORY_FILE.write_text(json.dumps(hist[-200:], indent=2, ensure_ascii=False), encoding="utf-8")


# ==============================================================================
# AGEN TT-01: RADAR TREN & SELEKTOR KONTEN MANDIRI
# ==============================================================================
def agent_tt01_select_content(
    slot_mode: str = "auto",
    product_id: Optional[str] = None,
) -> Tuple[str, Dict[str, Any]]:
    now_wib = get_wib_now()
    if slot_mode == "auto":
        # 08:30 & 20:45 WIB -> FYP Traffic | 12:00 & 19:00 WIB -> Cuan Affiliate
        resolved_mode = "affiliate" if 11 <= now_wib.hour <= 19 else "fyp"
    else:
        resolved_mode = slot_mode

    history = load_tiktok_history()
    recent_product_ids = {h.get("product_id") for h in history[-14:] if h.get("product_id")}
    recent_urls = {h.get("url") for h in history[-50:] if h.get("url")}

    if resolved_mode == "affiliate":
        print("[Agen TT-01] Memilih produk winning terbaik dari Database Riset TikTok Shop...")
        if not RESEARCH_DB_FILE.exists():
            raise FileNotFoundError(f"Database riset tidak ditemukan: {RESEARCH_DB_FILE}")
        db = json.loads(RESEARCH_DB_FILE.read_text(encoding="utf-8"))
        products = db.get("products", [])
        chosen = None
        if product_id:
            for p in products:
                if p.get("id") == product_id:
                    chosen = p
                    break
        if not chosen:
            fresh = [p for p in products if p.get("id") not in recent_product_ids]
            pool = fresh if fresh else products
            pool.sort(key=lambda x: x.get("total_priority_score", 0), reverse=True)
            chosen = pool[0]

        print(
            f"[Agen TT-01] Produk terpilih: {chosen['product_name']} "
            f"(Kategori: {chosen['category']} | Skor: {chosen.get('total_priority_score', '-')})"
        )
        return "affiliate", chosen

    # Mode FYP: Berita / Fakta Viral khusus TikTok (terpisah dari riwayat Facebook!)
    print("[Agen TT-01] Memindai berita & tren FYP segar untuk Divisi TikTok...")
    from facebook_viral_publisher import (
        calculate_virality_score,
        fetch_and_parse_feed,
        is_meta_compliant,
        load_mdv14_feed_catalog,
    )

    articles: List[Dict[str, Any]] = []
    for feed_info in load_mdv14_feed_catalog():
        try:
            articles.extend(fetch_and_parse_feed(feed_info) or [])
        except Exception:
            continue
    all_titles = [a.get("title", "") for a in articles if a.get("title")]

    candidates = []
    for art in articles:
        if art.get("url") in recent_urls:
            continue
        if not is_meta_compliant(art):
            continue
        art["virality_score"] = calculate_virality_score(art, all_titles)
        # Beri bobot ekstra topik ramah FYP TikTok (Tekno, Olahraga, Ekonomi, Tren Warga)
        cat_low = str(art.get("category", "")).lower()
        if any(k in cat_low for k in ["tekno", "gadget", "olahraga", "tren", "ekonomi", "otomotif"]):
            art["virality_score"] += 15
        candidates.append(art)

    if not candidates:
        raise RuntimeError("Tidak ada kandidat berita FYP yang tersedia.")
    candidates.sort(key=lambda x: x["virality_score"], reverse=True)
    chosen_art = candidates[0]
    print(f"[Agen TT-01] Topik FYP terpilih: {chosen_art['title']} (Skor: {chosen_art['virality_score']})")
    return "fyp", chosen_art


# ==============================================================================
# AGEN TT-02: PENULIS NASKAH FYP & SOFT-SELLING AFFILIATE (GEMINI AI)
# ==============================================================================
def _fallback_affiliate_dialogue(prod: Dict[str, Any]) -> List[Dict[str, str]]:
    name = prod.get("product_name", "produk pilihan ini")
    pain = prod.get("pain_point", "masalah harian yang bikin repot")
    price = prod.get("sweet_spot_price_idr", "harga terjangkau")
    return [
        {"speaker": "LARA", "text": f"Jangan skip kalau kamu sering kesel gara-gara {pain.rstrip('.')}!"},
        {"speaker": "PADUKA", "text": f"Nah, ini alasan {name} lagi ramai banget dicari di TikTok Shop bulan ini."},
        {"speaker": "LARA", "text": "Emang bedanya apa sama barang biasa yang gampang rusak?"},
        {"speaker": "PADUKA", "text": f"Selain lebih praktis dan awet dipakai harian, kisarannya juga ramah kantong di {price}."},
        {"speaker": "LARA", "text": "Yang mau cek detail warna dan promo hari ini, langsung cek Showcase atau Link di Bio profil Paduka Sambas ya!"},
    ]


def _fallback_fyp_dialogue(art: Dict[str, Any]) -> List[Dict[str, str]]:
    title = re.sub(r"\s*[-|]\s*[^-|]+$", "", str(art.get("title", "Kabar viral hari ini"))).strip()
    summary = re.sub(r"<[^>]+>", "", str(art.get("summary", ""))).strip()
    detail = summary[:115].rsplit(" ", 1)[0] + "." if len(summary) > 35 else "Kabar ini langsung jadi sorotan besar warganet hari ini."
    return [
        {"speaker": "LARA", "text": f"Tunggu dulu, baru sadar ada kabar heboh ini? {title}!"},
        {"speaker": "PADUKA", "text": f"Serius, ini bikin ramai lini masa! {detail}"},
        {"speaker": "LARA", "text": "Waduh, efeknya ke banyak orang pasti kerasa banget dong?"},
        {"speaker": "PADUKA", "text": "Jelas, sekarang banyak pihak ikut menyoroti langkah selanjutnya bakal seperti apa."},
        {"speaker": "LARA", "text": "Kalau kamu tim setuju atau kurang sepakat nih? Tulis pendapatmu di kolom komentar!"},
    ]


def agent_tt02_write_tiktok_script(
    mode: str,
    item: Dict[str, Any],
    gemini_api_key: Optional[str] = None,
) -> Tuple[List[Dict[str, str]], str, str]:
    """
    Returns (dialogue_list, headline_short, caption_text).
    """
    if mode == "affiliate":
        fallback = _fallback_affiliate_dialogue(item)
        headline = item.get("product_name", "Rekomendasi Produk")
        cat_tag = re.sub(r"[^a-zA-Z0-9]", "", item.get("category", "Rekomendasi"))
        caption = (
            f"Solusi praktis buat kamu: {headline} ✨\n\n"
            f"Cek detail produk, varian & promo lengkapnya di Showcase / Link Bio profil Paduka Sambas ya! 👇\n\n"
            f"#PadukaSambas #RekomendasiTikTok #{cat_tag} #RacunTikTok #TipsHarian"
        )
    else:
        fallback = _fallback_fyp_dialogue(item)
        headline = re.sub(r"\s*[-|]\s*[^-|]+$", "", str(item.get("title", "Kabar Viral Hari Ini"))).strip()
        caption = (
            f"📌 {headline}\n\n"
            f"Menurut kalian gimana kabar ini? Tulis pendapatmu di komentar! 👇\n\n"
            f"#PadukaSambas #BeritaTerkini #FYPIndonesia #InfoViral #UpdateHariIni"
        )

    api_key = (gemini_api_key or os.environ.get("GEMINI_API_KEY") or "").strip().strip("\"'")
    if not api_key:
        print("[Agen TT-02] GEMINI_API_KEY tidak tersedia, memakai naskah cadangan terstruktur.")
        return fallback, headline, caption

    if mode == "affiliate":
        prompt = f"""Kamu adalah Produser Konten TikTok Affiliate Profesional untuk kanal Paduka Sambas (2 presenter AI: PADUKA pria tegas & LARA wanita ekspresif).
Buat naskah dialog 5 giliran cepat (TOTAL 65-80 kata, durasi ~26-32 detik) bergaya SOFT-SELLING EDUKATIF untuk produk berikut:
- Produk: {item.get('product_name')}
- Kategori: {item.get('category')}
- Masalah Penonton: {item.get('pain_point')}
- Kisaran Harga: {item.get('sweet_spot_price_idr')}
- Catatan Keamanan TikTok Shop: {item.get('compliance_note')}

ATURAN WAJIB:
1. Giliran 1 (LARA): Hook 2 detik pertama yang menyebut masalah nyata penonton agar tidak scroll.
2. Giliran 2-4 (PADUKA & LARA): Edukasi praktis & alasan kenapa produk ini solutif (natural, tidak kaku, tidak terdengar seperti robot iklan).
3. Giliran 5 (LARA): Soft CTA ramah mengarahkan penonton cek Showcase atau Link di Bio profil Paduka Sambas.
4. DILARANG KERAS overclaim medis ("100% sembuh", "langsung putih dalam 1 menit", "dijamin permanen").
5. Jawab HANYA JSON array murni format:
[{{"speaker": "LARA", "text": "..."}}, {{"speaker": "PADUKA", "text": "..."}}]"""
    else:
        prompt = f"""Kamu adalah Produser Konten TikTok FYP Viral untuk kanal Paduka Sambas (2 presenter AI: PADUKA pria tegas & LARA wanita ekspresif).
Buat naskah dialog 5 giliran cepat (TOTAL 65-80 kata, durasi ~25-30 detik) membahas berita berikut:
- Judul: {item.get('title')}
- Ringkasan: {str(item.get('summary', ''))[:350]}

ATURAN WAJIB:
1. Giliran 1 (LARA): Hook 2 detik pertama yang bikin penasaran agar tidak di-skip.
2. Giliran 2-4 (PADUKA & LARA): Fakta inti paling penting dengan bahasa sehari-hari yang lugas.
3. Giliran 5 (LARA): Pertanyaan pemicu komentar penonton TikTok.
4. DILARANG menyebut keranjang kuning atau jualan produk apa pun!
5. Jawab HANYA JSON array murni format:
[{{"speaker": "LARA", "text": "..."}}, {{"speaker": "PADUKA", "text": "..."}}]"""

    for model in ("gemini-2.5-flash", "gemini-2.0-flash"):
        try:
            url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent?key={api_key}"
            resp = requests.post(
                url,
                json={"contents": [{"parts": [{"text": prompt}]}], "generationConfig": {"temperature": 0.7}},
                timeout=25,
            )
            if resp.status_code != 200:
                continue
            txt = resp.json()["candidates"][0]["content"]["parts"][0]["text"]
            m = re.search(r"\[.*\]", txt, flags=re.DOTALL)
            if m:
                parsed = json.loads(m.group(0))
                if isinstance(parsed, list) and len(parsed) >= 4:
                    clean_turns = [
                        {
                            "speaker": "PADUKA" if str(x.get("speaker", "")).upper().startswith("P") else "LARA",
                            "text": str(x.get("text", "")).strip(),
                        }
                        for x in parsed
                        if str(x.get("text", "")).strip()
                    ]
                    if len(clean_turns) >= 4:
                        print(f"[Agen TT-02] Naskah TikTok 2-Suara ({len(clean_turns)} giliran) ditulis oleh {model}.")
                        return clean_turns, headline, caption
        except Exception as e:
            print(f"[Agen TT-02] Model {model} fallback ({e})")

    return fallback, headline, caption


# ==============================================================================
# AGEN TT-04: KURATOR ANTI-PELANGGARAN TIKTOK SHOP (COMPLIANCE GUARD)
# ==============================================================================
def agent_tt04_compliance_guard(
    mode: str,
    dialogue: List[Dict[str, str]],
    caption: str,
) -> Tuple[List[Dict[str, str]], str, List[str]]:
    notes: List[str] = []
    sanitized_dialogue: List[Dict[str, str]] = []

    for turn in dialogue:
        text = turn["text"]
        for pattern, replacement in TIKTOK_OVERCLAIM_PATTERNS:
            if re.search(pattern, text, flags=re.IGNORECASE):
                text = re.sub(pattern, replacement, text, flags=re.IGNORECASE)
                notes.append(f"Overclaim disaring: {pattern}")
        # Pastikan mode FYP tidak pernah menyebut keranjang kuning
        if mode == "fyp" and re.search(r"keranjang\s+kuning|checkout|beli\s+sekarang", text, flags=re.IGNORECASE):
            text = re.sub(r"keranjang\s+kuning|checkout|beli\s+sekarang", "kolom komentar", text, flags=re.IGNORECASE)
            notes.append("Hapus frasa jualan di mode FYP")
        sanitized_dialogue.append({"speaker": turn["speaker"], "text": text})

    clean_caption = caption
    for pattern, replacement in TIKTOK_OVERCLAIM_PATTERNS:
        clean_caption = re.sub(pattern, replacement, clean_caption, flags=re.IGNORECASE)

    print(f"[Agen TT-04] Audit Kepatuhan TikTok LOLOS (Penyesuaian: {len(notes)}).")
    return sanitized_dialogue, clean_caption, notes


# ==============================================================================
# AGEN TT-03: STUDIO RENDER 9:16 KHUSUS TIKTOK (30 FPS + TIKTOK SAFE-ZONE)
# ==============================================================================
def _load_bg_image(mode: str, item: Dict[str, Any]) -> Image.Image:
    urls_to_try = []
    if mode == "fyp" and str(item.get("image_url", "")).startswith("http"):
        urls_to_try.append(item["image_url"])
    cat = item.get("category", "FYP")
    if cat in CATEGORY_BG_IMAGES:
        urls_to_try.append(CATEGORY_BG_IMAGES[cat])
    urls_to_try.append(CATEGORY_BG_IMAGES["FYP"])

    for u in urls_to_try:
        try:
            req = urllib.request.Request(u, headers={"User-Agent": "Mozilla/5.0"})
            with urllib.request.urlopen(req, timeout=10, context=SSL_CONTEXT) as resp:
                img = Image.open(io.BytesIO(resp.read())).convert("RGB")
                return img
        except Exception:
            continue

    fallback_local = REPO_ROOT / "docs" / "test_banner_tech.jpg"
    if fallback_local.exists():
        return Image.open(fallback_local).convert("RGB")
    return Image.new("RGB", (1080, 1920), (14, 20, 36))


def _load_host_avatars() -> Dict[str, Image.Image]:
    files = {
        "paduka_closed": ASSETS_DIR / "lion_anchor_closed.jpg",
        "paduka_speaking": ASSETS_DIR / "lion_anchor_speaking.jpg",
        "lara_closed": ASSETS_DIR / "lioness_cohost_closed.jpg",
        "lara_speaking": ASSETS_DIR / "lioness_cohost_speaking.jpg",
    }
    avatars: Dict[str, Image.Image] = {}
    for k, p in files.items():
        if p.exists():
            avatars[k] = ImageOps.fit(Image.open(p).convert("RGB"), (380, 380), method=Image.Resampling.LANCZOS)
        else:
            avatars[k] = Image.new("RGB", (380, 380), (30, 41, 59))
    return avatars


def _make_rounded_image(img: Image.Image, radius: int = 34) -> Image.Image:
    rgba = img.convert("RGBA")
    mask = Image.new("L", rgba.size, 0)
    draw = ImageDraw.Draw(mask)
    draw.rounded_rectangle([0, 0, rgba.size[0], rgba.size[1]], radius=radius, fill=255)
    rgba.putalpha(mask)
    return rgba


def agent_tt03_render_tiktok_30fps(
    mode: str,
    item: Dict[str, Any],
    headline: str,
    dialogue: List[Dict[str, str]],
    output_mp4: Path,
    preview_jpg: Optional[Path] = None,
) -> Tuple[Path, float]:
    """
    Merender video vertikal 1080x1920 @ 30 FPS native dengan TikTok Safe-Zone UI:
      - Top Safe-Zone: y >= 130px (aman dari tab Mengikuti / Untuk Anda)
      - Right Safe-Zone: x <= 910px (aman dari tombol Like, Komentar, Simpan, Share)
      - Bottom Safe-Zone: y <= 1500px (aman dari caption & badge Keranjang Kuning)
    """
    ff = find_ffmpeg_exe()
    output_mp4.parent.mkdir(parents=True, exist_ok=True)
    wav_path = output_mp4.with_suffix(".wav")

    print("[Agen TT-03] Merakit audio 2-Suara Zero-Drift (PADUKA + LARA) & WordBoundary...")
    cues, exact_dur = asyncio.run(create_dual_host_podcast_audio_and_cues(dialogue, str(wav_path), ff))

    fps = 30
    total_frames = max(int(math.ceil(exact_dur * fps)), 90)
    W, H = 1080, 1920
    SAFE_RIGHT = 915  # 165px margin kanan aman dari tombol TikTok

    bg_raw = _load_bg_image(mode, item)
    bg_fitted = ImageOps.fit(bg_raw, (int(W * 1.12), int(H * 1.12)), method=Image.Resampling.LANCZOS)
    bg_fitted = bg_fitted.filter(ImageFilter.GaussianBlur(radius=2))
    bg_fitted = ImageEnhance.Brightness(bg_fitted).enhance(0.45)

    # Video Bergerak HD Pixabay/Pexels Sinkron Adegan Dialog + Fallback Multi-Scene
    tmp_broll_dir = tempfile.mkdtemp(prefix="tiktok_broll_")
    broll_frames: List[str] = []
    broll_source = "photo"
    theme_hint = str(item.get("category") or mode or "breaking").lower()
    scene_queries = extract_scene_visual_queries(
        headline, dialogue, theme_hint, gemini_api_key=os.environ.get("GEMINI_API_KEY", "")
    )
    broll_fps = 15

    if os.environ.get("PIXABAY_API_KEY", "").strip():
        px_frames, _ = fetch_pixabay_broll_frames(
            headline, theme_hint, tmp_broll_dir, ff,
            fps=broll_fps, target_duration=int(exact_dur) + 2, scene_queries=scene_queries
        )
        if px_frames:
            broll_frames = px_frames
            broll_source = "pixabay"

    if not broll_frames and os.environ.get("PEXELS_API_KEY", "").strip():
        pe_frames, _ = fetch_pexels_broll_frames(
            headline, theme_hint, tmp_broll_dir, ff,
            fps=broll_fps, target_duration=int(exact_dur) + 2, scene_queries=scene_queries
        )
        if pe_frames:
            broll_frames = pe_frames
            broll_source = "pexels"

    scene_images: List[Image.Image] = [bg_fitted]
    if not broll_frames:
        fetched_scenes = fetch_dialogue_synced_scene_images(
            article={"url": item.get("url", ""), "title": headline},
            scene_queries=scene_queries,
            target_size=(int(W * 1.12), int(H * 1.12)),
            primary_img=bg_fitted,
        )
        if fetched_scenes:
            scene_images = [
                ImageEnhance.Brightness(im.filter(ImageFilter.GaussianBlur(radius=1))).enhance(0.50)
                for im in fetched_scenes
            ]
            if len(scene_images) > 1:
                broll_source = "multi_scene_photo"

    if broll_frames:
        print(f"[Agen TT-03] 🎬 VIDEO BERGERAK AKTIF ({broll_source.upper()}): {len(broll_frames)} frame @ {broll_fps}fps (diputar mulus pada kanvas 30 FPS)!")
    else:
        print(f"[Agen TT-03] 🎥 MULTI-SCENE MOTION AKTIF: {len(scene_images)} adegan berbeda mengikuti percakapan!")

    avatars_raw = _load_host_avatars()
    av_size = 370
    avatars = {k: _make_rounded_image(v.resize((av_size, av_size), Image.Resampling.LANCZOS), 32) for k, v in avatars_raw.items()}
    avatars_dim = {
        k: _make_rounded_image(
            ImageEnhance.Brightness(v.resize((av_size, av_size), Image.Resampling.LANCZOS)).enhance(0.55), 32
        )
        for k, v in avatars_raw.items()
    }

    accent = (37, 244, 238) if mode == "affiliate" else (254, 44, 85)
    accent_gold = (250, 204, 21)

    font_badge = get_system_font("bold", 26)
    font_head = get_system_font("impact", 52)
    font_name = get_system_font("bold", 28)
    font_sub = get_system_font("impact", 56)
    font_info = get_system_font("bold", 28)
    font_small = get_system_font("bold", 23)

    badge_text = (
        f"REKOMENDASI PRODUK  •  {str(item.get('category', 'PILIHAN')).upper()}"
        if mode == "affiliate"
        else "PADUKA SAMBAS  •  FYP KILAT"
    )
    head_lines = textwrap.wrap(headline.upper(), width=26)[:2]

    # Bangun segmen teks per giliran agar subtitle aktif-word tampil bersih
    def get_active_cue(t_sec: float) -> Optional[Dict[str, Any]]:
        for c in cues:
            if c["start"] <= t_sec <= c["end"] + 0.12:
                return c
        return cues[-1] if cues else None

    print(f"[Agen TT-03] Merender {total_frames} frame @ {fps} FPS (Durasi: {exact_dur:.2f}s) ke {output_mp4.name}...")
    ffmpeg_cmd = [
        ff, "-y",
        "-f", "rawvideo",
        "-vcodec", "rawvideo",
        "-pix_fmt", "rgb24",
        "-s", f"{W}x{H}",
        "-r", str(fps),
        "-i", "-",
        "-i", str(wav_path),
        "-c:v", "libx264",
        "-pix_fmt", "yuv420p",
        "-preset", "veryfast",
        "-crf", "23",
        "-c:a", "aac",
        "-ar", "44100",
        "-b:a", "128k",
        "-shortest",
        "-movflags", "+faststart",
        str(output_mp4),
    ]

    proc = subprocess.Popen(ffmpeg_cmd, stdin=subprocess.PIPE, stderr=subprocess.DEVNULL)
    assert proc.stdin is not None
    preview_frame_idx = min(total_frames // 3, max(0, total_frames - 1))

    try:
        for f_idx in range(total_frames):
            t = f_idx / fps
            progress = f_idx / max(1, total_frames - 1)

            # Background Video Bergerak HD (Pixabay/Pexels) atau Multi-Scene Ken Burns sinkron dialog
            if broll_frames:
                bf_path = broll_frames[(f_idx // 2) % len(broll_frames)]
                try:
                    bf_img = Image.open(bf_path).convert("RGB")
                    if bf_img.size != (W, H):
                        bf_img = ImageOps.fit(bf_img, (W, H), method=Image.Resampling.BILINEAR)
                    frame = ImageEnhance.Brightness(bf_img).enhance(0.55)
                except Exception:
                    frame = bg_fitted.crop((0, 0, W, H)).copy()
            else:
                sc_idx = min(len(scene_images) - 1, int(progress * len(scene_images)))
                cur_bg = scene_images[sc_idx]
                max_dx = max(0, cur_bg.width - W)
                max_dy = max(0, cur_bg.height - H)
                cx = int(max_dx * (0.5 + 0.45 * math.sin(progress * math.pi)))
                cy = int(max_dy * progress)
                frame = cur_bg.crop((cx, cy, cx + W, cy + H)).copy()
            draw = ImageDraw.Draw(frame, "RGBA")

            # Overlay gradient gelap tipis di atas & bawah agar teks ultra-tajam
            draw.rectangle([0, 0, W, 390], fill=(8, 12, 24, 175))
            draw.rectangle([0, 960, W, H], fill=(8, 12, 24, 190))

            # Progress bar tipis di atas safe-zone (y=118)
            draw.rectangle([55, 118, SAFE_RIGHT, 126], fill=(255, 255, 255, 55))
            draw.rectangle([55, 118, 55 + int((SAFE_RIGHT - 55) * progress), 126], fill=accent + (255,))

            # 1. TOP SAFE-ZONE HEADER (y=142..360, x=55..SAFE_RIGHT)
            bw = font_badge.getbbox(badge_text)[2] - font_badge.getbbox(badge_text)[0] + 36
            draw.rounded_rectangle([55, 145, min(SAFE_RIGHT, 55 + bw), 193], radius=12, fill=accent + (235,))
            badge_fg = (10, 15, 28) if mode == "affiliate" else (255, 255, 255)
            draw.text((73, 155), badge_text[:44], font=font_badge, fill=badge_fg)

            hy = 212
            for hl in head_lines:
                draw.text((55, hy), hl, font=font_head, fill=(255, 255, 255), stroke_width=4, stroke_fill=(0, 0, 0))
                hy += 64

            # 2. DUAL-HOST STUDIO AVATARS (y=415..835, x=55..900 — 100% aman dari kanan!)
            cue = get_active_cue(t)
            active_spk = cue["speaker"] if cue else "LARA"
            mouth_open = bool(cue) and ((f_idx // 3) % 2 == 0)

            pad_key = "paduka_speaking" if (active_spk == "PADUKA" and mouth_open) else "paduka_closed"
            lar_key = "lara_speaking" if (active_spk == "LARA" and mouth_open) else "lara_closed"

            pad_img = avatars[pad_key] if active_spk == "PADUKA" else avatars_dim["paduka_closed"]
            lar_img = avatars[lar_key] if active_spk == "LARA" else avatars_dim["lara_closed"]

            pad_x, lar_x, av_y = 65, 505, 425
            # Highlight border pada pembicara aktif
            pad_border = accent_gold if active_spk == "PADUKA" else (71, 85, 105)
            lar_border = accent if active_spk == "LARA" else (71, 85, 105)

            draw.rounded_rectangle([pad_x - 6, av_y - 6, pad_x + av_size + 6, av_y + av_size + 6], radius=36, outline=pad_border + (255,), width=7)
            draw.rounded_rectangle([lar_x - 6, av_y - 6, lar_x + av_size + 6, av_y + av_size + 6], radius=36, outline=lar_border + (255,), width=7)

            frame.paste(pad_img, (pad_x, av_y), pad_img)
            frame.paste(lar_img, (lar_x, av_y), lar_img)

            # Label nama host
            draw.rounded_rectangle([pad_x + 70, av_y + av_size + 14, pad_x + av_size - 70, av_y + av_size + 60], radius=14, fill=(15, 23, 42, 230), outline=pad_border + (255,), width=2)
            draw.text((pad_x + 125, av_y + av_size + 21), "PADUKA", font=font_name, fill=accent_gold if active_spk == "PADUKA" else (180, 190, 205))

            draw.rounded_rectangle([lar_x + 85, av_y + av_size + 14, lar_x + av_size - 85, av_y + av_size + 60], radius=14, fill=(15, 23, 42, 230), outline=lar_border + (255,), width=2)
            draw.text((lar_x + 148, av_y + av_size + 21), "LARA", font=font_name, fill=accent if active_spk == "LARA" else (180, 190, 205))

            # Equalizer 9-bar aktif di tengah antara 2 host (y=885)
            eq_cx = 475
            for b in range(-4, 5):
                bh = int(12 + 26 * abs(math.sin(t * 11 + b * 0.85))) if cue else 8
                bx = eq_cx + b * 18
                draw.rounded_rectangle([bx, 918 - bh, bx + 10, 918 + bh // 2], radius=4, fill=(accent_gold if active_spk == "PADUKA" else accent) + (235,))

            # 3. CAPCUT-STYLE ACTIVE WORD SUBTITLE (y=985..1245, x=55..SAFE_RIGHT)
            draw.rounded_rectangle([55, 985, SAFE_RIGHT, 1255], radius=24, fill=(10, 15, 28, 225), outline=(255, 255, 255, 45), width=2)
            if cue:
                words_in_chunk = cue.get("words") or [{"text": w, "start": cue["start"], "end": cue["end"]} for w in cue.get("text", "").split()]
                # Ambil jendela 6 kata di sekitar kata aktif
                active_wi = 0
                for wi, wd in enumerate(words_in_chunk):
                    if wd["start"] <= t <= wd["end"] + 0.15:
                        active_wi = wi
                        break
                    if t > wd["end"]:
                        active_wi = wi
                win_start = (active_wi // 6) * 6
                visible_words = words_in_chunk[win_start : win_start + 6]

                # Render 2 baris (3 kata per baris) dengan kata aktif disorot kuning/cyan
                spk_pill = "<< PADUKA" if active_spk == "PADUKA" else "LARA >>"
                draw.text((85, 1005), spk_pill, font=font_small, fill=accent_gold if active_spk == "PADUKA" else accent)

                rows = [visible_words[:3], visible_words[3:6]]
                ry = 1052
                for row_words in rows:
                    if not row_words:
                        continue
                    tokens = [str(w.get("text") or w.get("word", "")).upper() for w in row_words]
                    widths = [font_sub.getbbox(tok)[2] - font_sub.getbbox(tok)[0] for tok in tokens]
                    gap = 18
                    total_rw = sum(widths) + gap * max(0, len(tokens) - 1)
                    rx = 55 + max(20, ((SAFE_RIGHT - 55) - total_rw) // 2)
                    for idx_r, wd in enumerate(row_words):
                        tok = tokens[idx_r]
                        is_now = (win_start + (0 if row_words is rows[0] else 3) + idx_r) == active_wi
                        col = accent_gold if is_now else (255, 255, 255)
                        draw.text((rx, ry), tok, font=font_sub, fill=col, stroke_width=4, stroke_fill=(0, 0, 0))
                        rx += widths[idx_r] + gap
                    ry += 78

            # 4. BOTTOM SAFE-ZONE CARD (y=1295..1470 — DI ATAS area caption & Keranjang Kuning!)
            if mode == "affiliate":
                draw.rounded_rectangle([55, 1295, SAFE_RIGHT, 1465], radius=20, fill=(13, 25, 42, 235), outline=accent + (210,), width=3)
                price_txt = f"Kisaran Harga: {item.get('sweet_spot_price_idr', 'Terjangkau')}"
                draw.text((85, 1320), price_txt, font=font_info, fill=accent_gold)
                draw.text((85, 1365), "Cek detail produk & promo di Showcase / Link Bio Paduka Sambas", font=font_small, fill=(226, 232, 240))
                draw.text((85, 1408), "PADUKA SAMBAS  •  EDUKASI & REKOMENDASI PILIHAN", font=font_small, fill=accent)
            else:
                draw.rounded_rectangle([55, 1315, SAFE_RIGHT, 1440], radius=20, fill=(20, 14, 28, 225), outline=accent + (190,), width=2)
                draw.text((85, 1340), "Bagaimana pendapatmu soal kabar ini? Tulis di komentar!", font=font_info, fill=(255, 255, 255))
                draw.text((85, 1385), "PADUKA SAMBAS  •  INFORMASI TERVERIFIKASI", font=font_small, fill=accent_gold)

            if preview_jpg and f_idx == preview_frame_idx:
                frame.save(preview_jpg, "JPEG", quality=90)

            proc.stdin.write(frame.tobytes())
    finally:
        proc.stdin.close()
        proc.wait()
        shutil.rmtree(tmp_broll_dir, ignore_errors=True)
        if wav_path.exists():
            wav_path.unlink(missing_ok=True)

    if proc.returncode != 0 or not output_mp4.exists():
        raise RuntimeError(f"FFmpeg gagal merender video TikTok (exit={proc.returncode})")

    print(f"[Agen TT-03] Video TikTok 30 FPS selesai: {output_mp4} ({output_mp4.stat().st_size // 1024} KB)")
    return output_mp4, exact_dur


# ==============================================================================
# AGEN TT-05: EKSEKUTOR & MONITOR MANDIRI + TELEGRAM PING
# ==============================================================================
def _send_telegram_ping(title: str, body: str) -> None:
    try:
        from telegram_notifier import send_telegram_alert
        send_telegram_alert(title, body)
    except Exception as e:
        print(f"[Agen TT-05] Info Telegram dilewati: {e}")


def agent_tt05_publish_and_record(
    mode: str,
    item: Dict[str, Any],
    headline: str,
    caption: str,
    video_path: Path,
    duration_sec: float,
    compliance_notes: List[str],
    dry_run: bool = False,
) -> Dict[str, Any]:
    client_key = os.environ.get("TIKTOK_CLIENT_KEY", "").strip()
    client_secret = os.environ.get("TIKTOK_CLIENT_SECRET", "").strip()
    refresh_token = os.environ.get("TIKTOK_REFRESH_TOKEN", "").strip()

    # Opsi A: 100% Otomatis Direct Post (Judul + Deskripsi + Hashtag langsung tayang ke Profil!)
    tiktok_mode = "direct"
    record: Dict[str, Any] = {
        "slot_mode": mode,
        "tiktok_api_mode": tiktok_mode,
        "title": headline,
        "product_id": item.get("id") if mode == "affiliate" else None,
        "product_name": item.get("product_name") if mode == "affiliate" else None,
        "category": item.get("category", "FYP"),
        "url": item.get("url") if mode == "fyp" else None,
        "duration_sec": round(duration_sec, 1),
        "compliance_passed": True,
        "compliance_adjustments": len(compliance_notes),
        "published_at": get_wib_now().strftime("%Y-%m-%d %H:%M:%S WIB"),
        "publish_id": None,
        "api_status": "DRY_RUN" if dry_run else "AWAITING_APPROVAL",
    }

    if dry_run:
        print("[Agen TT-05] Mode DRY-RUN aktif: Video selesai dirender tanpa dikirim ke TikTok API.")
        return record

    if not (client_key and client_secret and refresh_token):
        print(
            "[Agen TT-05] Menunggu TikTok Production Approved & 3 GitHub Secrets "
            "(TIKTOK_CLIENT_KEY, TIKTOK_CLIENT_SECRET, TIKTOK_REFRESH_TOKEN). Selesai dengan aman."
        )
        return record

    pub = TikTokPublisher(client_key=client_key, client_secret=client_secret)
    tok = pub.refresh_access_token(refresh_token)
    access_token = tok["access_token"]

    creator = pub.query_creator_info(access_token)
    allowed = creator.get("privacy_level_options", ["SELF_ONLY"])
    desired = os.environ.get("TIKTOK_PRIVACY_LEVEL", "PUBLIC_TO_EVERYONE").strip() or "PUBLIC_TO_EVERYONE"
    chosen_privacy = desired if desired in allowed else allowed[0]
    try:
        res = pub.upload_video_direct_post(
            access_token=access_token,
            video_path=video_path,
            title=caption,
            privacy_level=chosen_privacy,
            disable_comment=bool(creator.get("comment_disabled", False)),
            disable_duet=bool(creator.get("duet_disabled", False)),
            disable_stitch=bool(creator.get("stitch_disabled", False)),
            poll=True,
        )
    except Exception as exc:
        # App TikTok yang belum lulus Audit/Production ditolak Direct Post pada akun Publik -> fallback otomatis ke Inbox Draft!
        if "unaudited_client_can_only_post_to_private_accounts" in str(exc):
            print("[Agen TT-05] App TikTok belum lulus Audit/Production untuk Direct Post akun publik -> fallback aman ke Inbox Draft!")
            tiktok_mode = "inbox"
            record["tiktok_api_mode"] = "inbox"
            res = pub.upload_video_inbox_draft(access_token, video_path, poll=True)
        else:
            raise

    record["privacy_level"] = chosen_privacy if tiktok_mode == "direct" else "INBOX_DRAFT"
    record["publish_id"] = res.get("publish_id")
    record["api_status"] = res.get("status")
    save_tiktok_history(record)
    print(f"[Agen TT-05] TikTok Mandiri SUKSES! Mode={tiktok_mode} Privacy={record['privacy_level']} Status={record['api_status']} ID={record['publish_id']}")

    if record["api_status"] != "FAILED":
        safe_title = re.sub(r"[*_`\[\]<>]", "", str(headline or ""))
        safe_caption = re.sub(r"[*_`\[\]<>]", "", str(caption or ""))[:450]
        if tiktok_mode == "direct":
            _send_telegram_ping(
                "TikTok Biro 6 Direct Post Sukses",
                f"Mode: {mode.upper()} ({record['privacy_level']})\n"
                f"Judul: {safe_title}\n"
                f"Status API: {record['api_status']}\n"
                f"Publish ID: {record['publish_id']}",
            )
        else:
            _send_telegram_ping(
                "TikTok Biro 6 Masuk Inbox Draft",
                f"Mode: {mode.upper()} (Menunggu Audit Production untuk Direct Post)\n"
                f"Judul: {safe_title}\n"
                f"Status API: {record['api_status']}\n\n"
                f"Caption siap salin:\n{safe_caption}",
            )

    return record


def main() -> int:
    parser = argparse.ArgumentParser(description="Biro 6: Divisi Agen Otonom TikTok Mandiri (Paduka Sambas)")
    parser.add_argument("--mode", choices=["auto", "affiliate", "fyp"], default="auto", help="auto | affiliate | fyp")
    parser.add_argument("--product-id", default="", help="Opsional: pilih ID produk spesifik dari database riset")
    parser.add_argument("--dry-run", action="store_true", help="Render video 30fps lokal tanpa upload ke TikTok")
    parser.add_argument("--preview-jpg", default="", help="Opsional: simpan 1 frame preview JPG")
    args = parser.parse_args()

    print("=" * 68)
    print("  BIRO 6 — DIVISI AGEN OTONOM TIKTOK MANDIRI (PADUKA SAMBAS)")
    print("=" * 68)

    mode, item = agent_tt01_select_content(slot_mode=args.mode, product_id=args.product_id or None)
    dialogue, headline, caption = agent_tt02_write_tiktok_script(mode, item)
    dialogue, caption, notes = agent_tt04_compliance_guard(mode, dialogue, caption)

    DRAFTS_DIR.mkdir(parents=True, exist_ok=True)
    ts = int(datetime.now().timestamp())
    out_mp4 = DRAFTS_DIR / f"tiktok_{mode}_{ts}.mp4"
    prev_jpg = Path(args.preview_jpg) if args.preview_jpg else None

    video_path, dur = agent_tt03_render_tiktok_30fps(mode, item, headline, dialogue, out_mp4, preview_jpg=prev_jpg)
    rec = agent_tt05_publish_and_record(mode, item, headline, caption, video_path, dur, notes, dry_run=args.dry_run)

    print("\n--- RINGKASAN EKSEKUSI DIVISI TIKTOK ---")
    print(json.dumps(rec, indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
