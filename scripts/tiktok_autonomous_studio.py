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

# Daftar frasa berisiko overclaim / ketidaksesuaian produk TikTok Shop E-Commerce
TIKTOK_OVERCLAIM_PATTERNS = [
    (r"\b100%\s*(ampuh|sembuh|putih|permanen|hilang|berhasil)\b", "membantu merawat"),
    (r"\bpasti\s*(sembuh|putih|kurus|tumbuh|hilang)\b", "membantu merawat"),
    (r"\bdijamin\s*(sembuh|putih|permanen|murah sedunia|tahan lama)\b", "kualitas terjaga"),
    (r"\blangsung\s+putih\s+dalam\s+\d+\s*(detik|menit|hari)\b", "membantu merawat secara bertahap"),
    (r"\bobat\s+mujarab\b", "dukungan perawatan harian"),
    (r"\btermurah\s+se-?indonesia\b", "harga kompetitif"),
    (r"\bwangi\s+seharian\b", "aroma segar untuk aktivitas"),
    (r"\btahan\s+lama\s+seharian\b", "nyaman dipakai beraktivitas"),
    (r"\b(terjual\s+ribuan|paling\s+laris\s+se-?indonesia)\b", "banyak diminati"),
    (r"\b(link\s+(di\s+)?bio|di\s+showcase\s*/\s*link\s+bio)\b", "keranjang kuning di kiri bawah"),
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
        active_products = [p for p in products if p.get("enabled", True)]
        chosen = None
        if product_id:
            for p in products:
                if p.get("id") == product_id:
                    chosen = p
                    if not p.get("enabled", True):
                        print(f"[Agen TT-01] Catatan: Produk {product_id} sedang diparkir, dijalankan via override manual.")
                    break
        if not chosen:
            candidate_pool = active_products if active_products else products
            fresh = [p for p in candidate_pool if p.get("id") not in recent_product_ids]
            pool = fresh if fresh else candidate_pool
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
    return [
        {"speaker": "LARA", "text": f"Jangan skip kalau kamu sering mengalami {pain.rstrip('.')}!"},
        {"speaker": "PADUKA", "text": f"Nah, ini salah satu perlengkapan harian yang sedang banyak dicari seperti {name}."},
        {"speaker": "LARA", "text": "Apa saja poin penting yang perlu dicek sebelum pilih produk ini?"},
        {"speaker": "PADUKA", "text": "Pastikan cek varian, deskripsi bahan, dan ulasan pembeli asli supaya pas dengan kebutuhanmu."},
        {"speaker": "LARA", "text": "Untuk detail varian, stok, dan harga resmi terbarunya, silakan cek keranjang kuning di kiri bawah ya!"},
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


def _sanitize_headline(raw_title: str, max_chars: int = 64) -> str:
    """Membersihkan judul RSS/produk dari baris baru, hashtag, URL, dan ekor media agar muat 2 baris tajam."""
    first_line = re.split(r"[\r\n]+", str(raw_title or "").strip())[0]
    cleaned = re.sub(r"https?://\S+", "", first_line)
    cleaned = re.sub(r"#[A-Za-z0-9_]+", "", cleaned)
    cleaned = re.sub(r"(?:Selengkapnya|Baca juga|Simak)\s+di\s+\S+.*$", "", cleaned, flags=re.IGNORECASE)
    cleaned = re.sub(r"\s*[-|]\s*[^-|]{2,35}$", "", cleaned).strip(" .,:;-|")
    if len(cleaned) <= max_chars:
        return cleaned or "Update Pilihan Paduka Sambas"
    cut = cleaned[:max_chars].rsplit(" ", 1)[0]
    cut = re.sub(r"\b(dan|yang|di|ke|dari|untuk|dengan|pada|sebagai|atau)\s*$", "", cut, flags=re.IGNORECASE).strip(" ,;:-")
    return cut or cleaned[:max_chars]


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
        headline = _sanitize_headline(item.get("product_name", "Rekomendasi Produk"), max_chars=58)
        cat_tag = re.sub(r"[^a-zA-Z0-9]", "", item.get("category", "Rekomendasi"))
        caption = (
            f"Referensi praktis: {headline} ✨\n\n"
            f"Cek detail varian, stok, dan harga resmi langsung di keranjang kuning kiri bawah ya! 👇\n\n"
            f"#PadukaSambas #RekomendasiProduk #{cat_tag} #TipsHarian"
        )
    else:
        clean_title = _sanitize_headline(item.get("title", "Kabar Viral Hari Ini"), max_chars=64)
        item_clean = {**item, "title": clean_title}
        fallback = _fallback_fyp_dialogue(item_clean)
        headline = clean_title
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

ATURAN WAJIB ANTI-PELANGGARAN TIKTOK SHOP E-COMMERCE:
1. Giliran 1 (LARA): Hook 2 detik pertama menyebut masalah umum sehari-hari yang relevan.
2. Giliran 2-4 (PADUKA & LARA): Jelaskan kegunaan umum secara wajar dan ingatkan penonton mengecek spesifikasi/varian resmi di etalase (JANGAN mengarang angka ukuran/harga/rating spesifik atau klaim mutlak!).
3. Giliran 5 (LARA): CTA ramah mengarahkan penonton melihat detail harga & stok di keranjang kuning kiri bawah (DILARANG menyebut 'link bio' atau 'promo besar'!).
4. DILARANG KERAS overclaim atau ketidaksesuaian produk ("100% ampuh", "wangi seharian", "tahan lama 24 jam", "dijamin termurah", "terjual ribuan").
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


def _load_brand_crest(size: int = 56) -> Optional[Image.Image]:
    """Memuat emblem Paduka Sambas berbentuk lingkaran rapi dengan ring emas."""
    for fname in ("logo_paduka_sambas_512x512.png", "logo_paduka_sambas_1024x1024.png"):
        p = ASSETS_DIR / fname
        if p.exists():
            im = ImageOps.fit(Image.open(p).convert("RGBA"), (size, size), method=Image.Resampling.LANCZOS)
            mask = Image.new("L", (size, size), 0)
            ImageDraw.Draw(mask).ellipse([0, 0, size - 1, size - 1], fill=255)
            im.putalpha(mask)
            return im
    return None


def _build_vignette_overlay(W: int, H: int) -> Image.Image:
    """Membuat gradasi sinematik mulus atas & bawah (panggung tengah 340..885 dibiarkan bening total!)."""
    overlay = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    draw = ImageDraw.Draw(overlay)
    # Top gradient fade: y=0..355 (235 -> 0 alpha)
    for y in range(0, 355):
        if y < 220:
            a = 232 - int((y / 220.0) * 38)
        else:
            t = (y - 220) / 135.0
            a = int(194 * (1.0 - t) ** 1.4)
        draw.line([(0, y), (W, y)], fill=(7, 11, 22, a))
    # Bottom gradient fade: y=840..1920 (0 -> 240 alpha)
    for y in range(840, H):
        if y < 1040:
            t = (y - 840) / 200.0
            a = int(220 * (t ** 1.25))
        else:
            a = 220 + min(26, int(((y - 1040) / 500.0) * 26))
        draw.line([(0, y), (W, y)], fill=(7, 11, 22, a))
    return overlay


def _draw_centered_text(
    draw: ImageDraw.ImageDraw,
    box_x1: int,
    box_x2: int,
    box_y1: int,
    box_y2: int,
    text: str,
    font: Any,
    fill: Tuple[int, ...],
) -> None:
    tb = font.getbbox(text)
    tw = tb[2] - tb[0]
    th = tb[3] - tb[1]
    tx = box_x1 + ((box_x2 - box_x1) - tw) // 2 - tb[0]
    ty = box_y1 + ((box_y2 - box_y1) - th) // 2 - tb[1]
    draw.text((tx, ty), text, font=font, fill=fill)


def _fetch_affiliate_product_image(item: Dict[str, Any], dest_path: Path) -> Path:
    """
    Mengambil foto produk resolusi tinggi untuk Remotion Showcase:
      1. Foto asli manual di assets/products/<product_id>.{jpg,png,webp} (prioritas utama!)
      2. URL khusus item['product_image_url']
      3. Pencarian foto produk otomatis Pixabay / Pexels berdasar kategori & kata kunci produk
      4. Fallback foto kategori resolusi tinggi
    """
    import urllib.parse

    dest_path.parent.mkdir(parents=True, exist_ok=True)
    pid = str(item.get("id") or "").strip()
    products_dir = ASSETS_DIR / "products"
    if pid and products_dir.exists():
        for ext in ("jpg", "jpeg", "png", "webp"):
            cand = products_dir / f"{pid}.{ext}"
            if cand.exists():
                im = ImageOps.fit(Image.open(cand).convert("RGB"), (960, 720), method=Image.Resampling.LANCZOS)
                im.save(dest_path, "JPEG", quality=92)
                print(f"[Agen TT-03 Remotion] Memakai foto produk asli lokal: {cand.name}")
                return dest_path

    candidate_urls: List[str] = []
    if str(item.get("product_image_url") or "").startswith("http"):
        candidate_urls.append(str(item["product_image_url"]))

    # Map kata kunci Bahasa Indonesia -> query foto studio Inggris yang bersih
    pname = str(item.get("product_name") or "").lower()
    pcat = str(item.get("category") or "").lower()
    kw_map = [
        (("parfum", "edp", "wangi"), "luxury perfume bottle studio product"),
        (("sunscreen", "serum", "skincare", "moisturizer", "wajah", "toner"), "skincare bottle cosmetic studio product"),
        (("jas hujan", "hujan", "motor"), "raincoat waterproof motorcycle jacket"),
        (("charger", "kabel", "gan", "powerbank", "tws", "earbuds", "fan", "pendingin", "holder"), "modern electronics gadget desk product"),
        (("kopi", "matcha", "minuman", "botol", "tumbler"), "stainless tumbler bottle studio"),
        (("buku", "money", "habits", "finansial"), "minimalist hardcover book desk flatlay"),
        (("noda", "pembersih", "sabun", "deterjen", "sepatu"), "clean white sneakers laundry cleaning"),
        (("tripod", "ring light", "mic", "konten"), "creator studio tripod microphone"),
        (("kesehatan", "pasta gigi", "hair", "rambut", "vitamin"), "bathroom hair care shampoo bottle studio"),
    ]
    img_query = "modern lifestyle product studio photography"
    for keys, q_en in kw_map:
        if any(k in pname or k in pcat for k in keys):
            img_query = q_en
            break

    px_key = os.environ.get("PIXABAY_API_KEY", "").strip()
    if px_key:
        try:
            q_url = f"https://pixabay.com/api/?key={urllib.parse.quote(px_key)}&q={urllib.parse.quote(img_query)}&image_type=photo&safesearch=true&per_page=8"
            req = urllib.request.Request(q_url, headers={"User-Agent": "PadukaSambas-Remotion/2.0"})
            with urllib.request.urlopen(req, timeout=12, context=SSL_CONTEXT) as resp:
                hits = json.loads(resp.read().decode("utf-8")).get("hits") or []
                for h in hits:
                    u = h.get("largeImageURL") or h.get("webformatURL")
                    if u:
                        candidate_urls.append(u)
                        break
        except Exception as e:
            print(f"[Agen TT-03 Remotion] Info foto Pixabay dilewati: {e}")

    pe_key = os.environ.get("PEXELS_API_KEY", "").strip()
    if pe_key and len(candidate_urls) < 2:
        try:
            p_url = f"https://api.pexels.com/v1/search?query={urllib.parse.quote(img_query)}&per_page=5&orientation=landscape"
            req = urllib.request.Request(p_url, headers={"Authorization": pe_key, "User-Agent": "PadukaSambas-Remotion/2.0"})
            with urllib.request.urlopen(req, timeout=12, context=SSL_CONTEXT) as resp:
                photos = json.loads(resp.read().decode("utf-8")).get("photos") or []
                for ph in photos:
                    u = (ph.get("src") or {}).get("large")
                    if u:
                        candidate_urls.append(u)
                        break
        except Exception as e:
            print(f"[Agen TT-03 Remotion] Info foto Pexels dilewati: {e}")

    if item.get("category") in CATEGORY_BG_IMAGES:
        candidate_urls.append(CATEGORY_BG_IMAGES[item["category"]])
    # Curated topic-exact fallback photos (bebas merek/logo) agar selalu sesuai topik produk
    topic_fallbacks = [
        (("parfum", "edp", "wangi"), "https://images.unsplash.com/photo-1592945403244-b3fbafd7f539?w=1080&q=85"),
        (("sunscreen", "serum", "skincare"), "https://images.unsplash.com/photo-1620916566398-39f1143ab7be?w=1080&q=85"),
        (("charger", "kabel", "gan", "powerbank", "tws"), "https://images.unsplash.com/photo-1583863788434-e58a36330cf0?w=1080&q=85"),
        (("jas hujan", "hujan", "motor"), "https://images.unsplash.com/photo-1558981403-c5f9899a28bc?w=1080&q=85"),
        (("buku", "money", "habits"), "https://images.unsplash.com/photo-1544716278-ca5e3f4abd8c?w=1080&q=85"),
        (("noda", "pembersih", "sepatu"), "https://images.unsplash.com/photo-1542291026-7eec264c27ff?w=1080&q=85"),
    ]
    for keys, u_exact in topic_fallbacks:
        if any(k in pname for k in keys):
            # Prioritize exact topic photo ahead of generic category fallback
            candidate_urls.insert(0 if not px_key else 1, u_exact)
            break
    candidate_urls.append(CATEGORY_BG_IMAGES["FYP"])

    for u in candidate_urls:
        try:
            req = urllib.request.Request(u, headers={"User-Agent": "Mozilla/5.0"})
            with urllib.request.urlopen(req, timeout=12, context=SSL_CONTEXT) as resp:
                im = ImageOps.fit(Image.open(io.BytesIO(resp.read())).convert("RGB"), (960, 720), method=Image.Resampling.LANCZOS)
                im.save(dest_path, "JPEG", quality=92)
                print(f"[Agen TT-03 Remotion] Foto produk siap ({im.size}): {dest_path.name}")
                return dest_path
        except Exception:
            continue

    fallback = _load_bg_image("affiliate", item)
    im = ImageOps.fit(fallback.convert("RGB"), (960, 720), method=Image.Resampling.LANCZOS)
    im.save(dest_path, "JPEG", quality=90)
    return dest_path


def _has_verified_product_photo(item: Dict[str, Any]) -> bool:
    pid = str(item.get("id") or "").strip()
    products_dir = ASSETS_DIR / "products"
    if pid and products_dir.exists():
        for ext in ("jpg", "jpeg", "png", "webp"):
            if (products_dir / f"{pid}.{ext}").exists():
                return True
    return str(item.get("product_image_url") or "").startswith("http") and bool(item.get("verified_shop_match"))


def _build_affiliate_bullets(item: Dict[str, Any], dialogue: List[Dict[str, str]]) -> List[str]:
    """Menyusun 3 poin edukasi aman bagi konsumen (tanpa klaim harga/rating/durasi mengikat yang memicu mismatch)."""
    explicit = item.get("bullets") or item.get("highlights")
    if isinstance(explicit, list) and len(explicit) >= 3:
        return [_sanitize_headline(str(x), max_chars=56).rstrip(" &-") for x in explicit[:3]]

    pname = str(item.get("product_name") or "").lower()
    pcat = str(item.get("category") or "").lower()

    benefit_presets = [
        (("parfum", "edp", "wangi"), ("Referensi aroma untuk aktivitas kerja maupun santai", "Cek deskripsi aroma & isi kemasan pada detail toko")),
        (("sunscreen", "spf", "skincare"), ("Pertimbangkan tekstur ringan untuk kenyamanan harian", "Periksa izin edar & kecocokan jenis kulit di etalase")),
        (("charger", "kabel", "gan", "powerbank", "tws"), ("Pastikan dukungan daya sesuai tipe perangkat Anda", "Periksa kelengkapan port & garansi resmi di deskripsi")),
        (("jas hujan", "hujan", "motor"), ("Perhatikan ketebalan bahan & tabel ukuran sebelum pesan", "Cek varian warna dan model setelan di keranjang kuning")),
        (("buku", "money", "habits"), ("Bacaan pengembangan diri untuk wawasan pengelolaan harian", "Pastikan memilih edisi & penjual terpercaya di etalase")),
        (("noda", "pembersih", "oksigen"), ("Ikuti takaran pakai yang tertera pada kemasan produk", "Sesuaikan penggunaan dengan jenis bahan kain Anda")),
    ]
    b1, b2 = ("Solusi praktis untuk menunjang kebutuhan aktivitas harian", "Periksa spesifikasi & deskripsi resmi di halaman produk")
    for keys, (p1, p2) in benefit_presets:
        if any(k in pname or k in pcat for k in keys):
            b1, b2 = p1, p2
            break

    return [
        b1,
        b2,
        "Cek harga resmi, stok & ulasan langsung di keranjang kuning",
    ]


def agent_tt03_render_affiliate_remotion(
    item: Dict[str, Any],
    headline: str,
    dialogue: List[Dict[str, str]],
    output_mp4: Path,
    preview_jpg: Optional[Path] = None,
) -> Tuple[Path, float]:
    """
    Merender video TikTok Affiliate bergaya Motion Graphics Remotion (mirip DDWFLY Tools Studio)
    lengkap dengan Intro Paduka Sambas, Showcase Foto Produk, 3 Poin Keunggulan sinkron suara 2-host,
    Trust Verdict Paduka & Lara, serta CTA Keranjang Kuning Safe-Zone 2026.
    Fallback otomatis ke Studio V2 Pillow bila Remotion/Node belum terpasang.
    """
    remotion_dir = REPO_ROOT / "remotion-tiktok"
    if not (remotion_dir / "node_modules" / ".bin").exists():
        print("[Agen TT-03 Remotion] node_modules Remotion belum terpasang -> fallback aman ke Studio V2.")
        return agent_tt03_render_tiktok_30fps("affiliate", item, headline, dialogue, output_mp4, preview_jpg=preview_jpg)

    ff = find_ffmpeg_exe()
    output_mp4.parent.mkdir(parents=True, exist_ok=True)
    fps = 30
    vo_delay = 6
    ts = int(datetime.now().timestamp())
    vo_name = f"vo_aff_{ts}.wav"
    vo_path = remotion_dir / "public" / "audio" / vo_name
    prod_img_path = remotion_dir / "public" / "product" / f"current-prod-{ts}.jpg"
    props_path = remotion_dir / "out" / f"props-{ts}.json"
    (remotion_dir / "out").mkdir(parents=True, exist_ok=True)

    print("[Agen TT-03 Remotion] Merakit audio 2-Suara bersih (mix_bgm=False) & WordBoundary...")
    cues, exact_dur = asyncio.run(
        create_dual_host_podcast_audio_and_cues(dialogue, str(vo_path), ff, mix_bgm=False)
    )
    _fetch_affiliate_product_image(item, prod_img_path)

    # Hitung batas scene eksak dari pergantian giliran bicara Paduka & Lara
    turn_starts: Dict[int, float] = {}
    for c in cues:
        ti = int(c.get("turn_idx", 0))
        if ti not in turn_starts:
            turn_starts[ti] = float(c.get("start", 0.0))

    to_f = lambda s: vo_delay + int(round(s * fps))
    total_main_frames = max(270, vo_delay + int(round((exact_dur + 1.2) * fps)))
    s2 = max(48, to_f(turn_starts.get(1, exact_dur * 0.20)) - 4)
    b1 = max(s2 + 4, to_f(turn_starts.get(1, exact_dur * 0.22)))
    b2 = max(b1 + 24, to_f(turn_starts.get(2, exact_dur * 0.42)))
    b3 = max(b2 + 24, to_f(turn_starts.get(3, exact_dur * 0.58)))
    last_turn_s = turn_starts.get(max(turn_starts.keys(), default=4), exact_dur * 0.76)
    s3 = max(b3 + 28, to_f(last_turn_s) - 18)
    s4 = max(s3 + 34, min(total_main_frames - 42, to_f(last_turn_s) + 18))

    captions = [
        {
            "startFrame": vo_delay + int(round(float(c["start"]) * fps)),
            "endFrame": vo_delay + int(round((float(c["end"]) + 0.14) * fps)),
            "text": str(c.get("text") or "").strip(),
            "speaker": "PADUKA" if str(c.get("speaker", "")).upper().startswith("P") else "LARA",
        }
        for c in cues
        if str(c.get("text") or "").strip()
    ]

    palettes = {
        "Gadget & Elektronik": ("#22d3ee", "#facc15"),
        "Otomotif & Harian": ("#38bdf8", "#f97316"),
        "Rumah Tangga & Solutif": ("#10b981", "#facc15"),
        "Buku & Finansial": ("#facc15", "#38bdf8"),
        "Kesehatan & Oral/Hair Care": ("#34d399", "#22d3ee"),
        "Skincare & Personal Care": ("#f472b6", "#facc15"),
    }
    acc_a, acc_b = palettes.get(str(item.get("category") or ""), ("#22d3ee", "#facc15"))
    hook_txt = _sanitize_headline((dialogue[0]["text"] if dialogue else headline), max_chars=56)

    exact_price = str(item.get("exact_price_idr") or "").strip()
    verified_match = _has_verified_product_photo(item)
    props = {
        "category": str(item.get("category") or "Pilihan"),
        "hook": hook_txt,
        "productName": _sanitize_headline(item.get("product_name") or headline, max_chars=52),
        "priceRange": exact_price if (exact_price and verified_match) else "CEK KERANJANG KUNING",
        "ratingLabel": "PILIHAN TERKURASI",
        "bullets": _build_affiliate_bullets(item, dialogue),
        "productImage": f"product/{prod_img_path.name}",
        "accentA": acc_a,
        "accentB": acc_b,
        "voiceoverFile": vo_name,
        "introVariant": ["CREST", "PADUKA", "AFFILIATE"][ts % 3],
        "timing": {
            "durationInFrames": total_main_frames,
            "s2Start": s2,
            "b1Start": b1,
            "b2Start": b2,
            "b3Start": b3,
            "s3Start": s3,
            "s4Start": s4,
            "captions": captions,
        },
    }
    props_path.write_text(json.dumps(props, indent=2, ensure_ascii=False), encoding="utf-8")

    try:
        out_abs = output_mp4.resolve()
        render_cmd = [
            "npx", "remotion", "render", "src/index.ts", "AffiliateReel",
            str(out_abs), f"--props={props_path.resolve()}",
            "--codec=h264", "--pixel-format=yuv420p", "--audio-codec=aac",
        ]
        if os.name == "nt":
            render_cmd = ["cmd", "/c"] + render_cmd

        print(f"[Agen TT-03 Remotion] Rendering Remotion AffiliateReel ({exact_dur:.1f}s + intro) ke {out_abs.name}...")
        subprocess.run(render_cmd, cwd=str(remotion_dir), check=True)

        if preview_jpg and out_abs.exists():
            # Ambil frame di Scene 2 setelah Bullet 2 mulai masuk agar showcase terlihat penuh & hidup
            still_frame = 44 + min(total_main_frames - 25, max(s2 + 35, b2 + 12))
            still_cmd = [
                "npx", "remotion", "still", "src/index.ts", "AffiliateReel",
                str(preview_jpg.resolve()), f"--props={props_path.resolve()}", f"--frame={still_frame}",
            ]
            if os.name == "nt":
                still_cmd = ["cmd", "/c"] + still_cmd
            subprocess.run(still_cmd, cwd=str(remotion_dir), check=False)

        if not out_abs.exists() or out_abs.stat().st_size == 0:
            raise RuntimeError("Remotion output MP4 kosong.")
        print(f"[Agen TT-03 Remotion] ✅ SUKSES: {out_abs.name} ({out_abs.stat().st_size // 1024} KB)")
        return out_abs, exact_dur + 1.47
    finally:
        vo_path.unlink(missing_ok=True)
        prod_img_path.unlink(missing_ok=True)
        props_path.unlink(missing_ok=True)


def agent_tt03_render_tiktok_30fps(
    mode: str,
    item: Dict[str, Any],
    headline: str,
    dialogue: List[Dict[str, str]],
    output_mp4: Path,
    preview_jpg: Optional[Path] = None,
) -> Tuple[Path, float]:
    """
    Merender video vertikal 1080x1920 @ 30 FPS Studio V2 (Cinema B-Roll + Kinetic CapCut Words + Dual Pods)
    dengan kepatuhan penuh TikTok Safe-Zone UI 2026:
      - Top Safe-Zone   : y >= 118px (aman dari notch & tab Mengikuti/Untuk Anda)
      - Right Safe-Zone : x <= 900px (180px margin aman dari tombol Like, Komentar, Simpan, Share)
      - Bottom Safe-Zone: y <= 1465px (aman dari caption & badge Keranjang Kuning)
    """
    ff = find_ffmpeg_exe()
    output_mp4.parent.mkdir(parents=True, exist_ok=True)
    wav_path = output_mp4.with_suffix(".wav")
    clean_headline = _sanitize_headline(headline, max_chars=64)

    print("[Agen TT-03] Merakit audio 2-Suara Zero-Drift (PADUKA + LARA) & WordBoundary...")
    cues, exact_dur = asyncio.run(create_dual_host_podcast_audio_and_cues(dialogue, str(wav_path), ff))

    fps = 30
    total_frames = max(int(math.ceil(exact_dur * fps)), 90)
    W, H = 1080, 1920
    SAFE_LEFT = 54
    SAFE_RIGHT = 898  # 182px margin kanan aman penuh dari tombol TikTok

    bg_raw = _load_bg_image(mode, item)
    bg_fitted = ImageOps.fit(bg_raw, (int(W * 1.12), int(H * 1.12)), method=Image.Resampling.LANCZOS)
    bg_fitted = ImageEnhance.Brightness(bg_fitted).enhance(0.84)

    # Video Bergerak HD Pixabay/Pexels Sinkron Adegan Dialog + Fallback Multi-Scene
    tmp_broll_dir = tempfile.mkdtemp(prefix="tiktok_broll_")
    broll_frames: List[str] = []
    broll_source = "photo"
    theme_hint = str(item.get("category") or mode or "breaking").lower()
    scene_queries = extract_scene_visual_queries(
        clean_headline, dialogue, theme_hint, gemini_api_key=os.environ.get("GEMINI_API_KEY", "")
    )
    broll_fps = 15

    if os.environ.get("PIXABAY_API_KEY", "").strip():
        px_frames, _ = fetch_pixabay_broll_frames(
            clean_headline, theme_hint, tmp_broll_dir, ff,
            fps=broll_fps, target_duration=int(exact_dur) + 2, scene_queries=scene_queries
        )
        if px_frames:
            broll_frames = px_frames
            broll_source = "pixabay"

    if not broll_frames and os.environ.get("PEXELS_API_KEY", "").strip():
        pe_frames, _ = fetch_pexels_broll_frames(
            clean_headline, theme_hint, tmp_broll_dir, ff,
            fps=broll_fps, target_duration=int(exact_dur) + 2, scene_queries=scene_queries
        )
        if pe_frames:
            broll_frames = pe_frames
            broll_source = "pexels"

    scene_images: List[Image.Image] = [bg_fitted]
    if not broll_frames:
        fetched_scenes = fetch_dialogue_synced_scene_images(
            article={"url": item.get("url", ""), "title": clean_headline},
            scene_queries=scene_queries,
            target_size=(int(W * 1.12), int(H * 1.12)),
            primary_img=bg_fitted,
        )
        if fetched_scenes:
            scene_images = [ImageEnhance.Brightness(im).enhance(0.88) for im in fetched_scenes]
            if len(scene_images) > 1:
                broll_source = "multi_scene_photo"

    if broll_frames:
        print(f"[Agen TT-03] 🎬 VIDEO BERGERAK HD AKTIF ({broll_source.upper()}): {len(broll_frames)} frame @ {broll_fps}fps (panggung terang Cinema V2)!")
    else:
        print(f"[Agen TT-03] 🎥 MULTI-SCENE MOTION AKTIF: {len(scene_images)} adegan cerah mengikuti percakapan!")

    avatars_raw = _load_host_avatars()
    pod_base = 186
    pod_active = 198
    avatars_pod = {
        k: _make_rounded_image(v.resize((pod_active, pod_active), Image.Resampling.LANCZOS), 32)
        for k, v in avatars_raw.items()
    }
    avatars_dim = {
        k: _make_rounded_image(
            ImageEnhance.Brightness(v.resize((pod_base, pod_base), Image.Resampling.LANCZOS)).enhance(0.62), 30
        )
        for k, v in avatars_raw.items()
    }
    crest_img = _load_brand_crest(54)

    # Palet Khas TikTok Studio V2: Electric Teal/Gold (Affiliate) vs Crimson/Gold (FYP)
    accent = (34, 211, 238) if mode == "affiliate" else (244, 63, 94)
    accent_gold = (250, 204, 21)

    font_badge = get_system_font("bold", 23)
    font_head = get_system_font("impact", 48)
    font_stage_tag = get_system_font("bold", 23)
    font_name = get_system_font("bold", 23)
    font_spk = get_system_font("bold", 22)
    font_sub = get_system_font("impact", 58)
    font_info = get_system_font("bold", 25)
    font_small = get_system_font("bold", 20)

    badge_text = (
        f"REKOMENDASI  •  {str(item.get('category', 'PILIHAN')).upper()}"
        if mode == "affiliate"
        else f"PADUKA SAMBAS  •  {str(item.get('category', 'FYP KILAT')).upper()}"
    )
    head_lines = textwrap.wrap(clean_headline.upper(), width=29)[:2]

    # Pre-render overlay statis sekali sebelum loop agar render 30 FPS super cepat & bersih
    static_hud = _build_vignette_overlay(W, H)
    sdraw = ImageDraw.Draw(static_hud, "RGBA")

    # 1. Track Progress Bar tipis di y=118
    sdraw.rounded_rectangle([SAFE_LEFT, 118, SAFE_RIGHT, 125], radius=4, fill=(255, 255, 255, 52))

    # 2. Brand Lockup + Badge (y=142..196)
    badge_x = SAFE_LEFT
    if crest_img is not None:
        sdraw.ellipse([SAFE_LEFT - 2, 140, SAFE_LEFT + 56, 198], outline=accent_gold + (235,), width=3)
        static_hud.alpha_composite(crest_img, (SAFE_LEFT, 142))
        badge_x = SAFE_LEFT + 70

    badge_disp = badge_text[:36]
    bb = font_badge.getbbox(badge_disp)
    bw = (bb[2] - bb[0]) + 36
    b_x2 = min(SAFE_RIGHT, badge_x + bw)
    sdraw.rounded_rectangle([badge_x, 147, b_x2, 191], radius=22, fill=accent + (242,))
    badge_fg = (7, 13, 25) if mode == "affiliate" else (255, 255, 255)
    _draw_centered_text(sdraw, badge_x, b_x2, 147, 191, badge_disp, font_badge, badge_fg)

    # 3. Hook Headline dengan Garis Aksen Emas (y=212..326)
    line_count = max(1, len(head_lines))
    bar_h = line_count * 56 - 2
    sdraw.rounded_rectangle([SAFE_LEFT, 214, SAFE_LEFT + 8, 214 + bar_h], radius=4, fill=accent_gold + (255,))
    hy = 208
    for hl in head_lines:
        sdraw.text((SAFE_LEFT + 22, hy), hl, font=font_head, fill=(255, 255, 255), stroke_width=4, stroke_fill=(6, 10, 20))
        hy += 56

    # 4. Corner Glass Pill di Panggung Cinema Tengah (y=356, tidak menutup adegan utama!)
    if mode == "affiliate":
        stage_pill = f"HARGA: {item.get('sweet_spot_price_idr', 'TERJANGKAU')}"
        sb = font_stage_tag.getbbox(stage_pill)
        sw = min(SAFE_RIGHT - SAFE_LEFT, (sb[2] - sb[0]) + 34)
        sdraw.rounded_rectangle([SAFE_LEFT, 356, SAFE_LEFT + sw, 398], radius=14, fill=(10, 17, 32, 208), outline=accent_gold + (225,), width=2)
        _draw_centered_text(sdraw, SAFE_LEFT, SAFE_LEFT + sw, 356, 398, stage_pill, font_stage_tag, accent_gold)
    else:
        stage_pill = "BREAKING & SOROTAN WARGANET"
        sb = font_stage_tag.getbbox(stage_pill)
        sw = min(SAFE_RIGHT - SAFE_LEFT, (sb[2] - sb[0]) + 34)
        sdraw.rounded_rectangle([SAFE_LEFT, 356, SAFE_LEFT + sw, 398], radius=14, fill=(10, 17, 32, 198), outline=(255, 255, 255, 115), width=2)
        _draw_centered_text(sdraw, SAFE_LEFT, SAFE_LEFT + sw, 356, 398, stage_pill, font_stage_tag, (226, 232, 240))

    # 5. Bottom Safe-Zone Glass CTA Bar (y=1392..1464 — aman di atas caption & Keranjang Kuning!)
    sdraw.rounded_rectangle([SAFE_LEFT, 1392, SAFE_RIGHT, 1464], radius=18, fill=(12, 20, 38, 228), outline=accent + (195,), width=2)
    sdraw.rounded_rectangle([SAFE_LEFT + 12, 1406, SAFE_LEFT + 18, 1450], radius=3, fill=accent_gold + (255,))
    if mode == "affiliate":
        cta_main = "Cek detail & promo di Showcase / Keranjang Kuning"
        cta_sub = "PADUKA SAMBAS  •  REKOMENDASI PILIHAN HARIAN"
    else:
        cta_main = "Setuju atau punya pendapat lain? Tulis di komentar!"
        cta_sub = "PADUKA SAMBAS  •  INFORMASI TERVERIFIKASI"
    sdraw.text((SAFE_LEFT + 32, 1402), cta_main, font=font_info, fill=(255, 255, 255))
    sdraw.text((SAFE_LEFT + 32, 1434), cta_sub, font=font_small, fill=accent_gold)

    def get_active_cue(t_sec: float) -> Optional[Dict[str, Any]]:
        for c in cues:
            if c["start"] <= t_sec <= c["end"] + 0.12:
                return c
        return cues[-1] if cues else None

    stage_cx = (SAFE_LEFT + SAFE_RIGHT) // 2  # 476
    pad_cx, lar_cx, pod_cy = 180, 772, 1234

    print(f"[Agen TT-03] Merender {total_frames} frame Cinema V2 @ {fps} FPS (Durasi: {exact_dur:.2f}s) ke {output_mp4.name}...")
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

            # Background Video Bergerak HD (Pixabay/Pexels) atau Multi-Scene Ken Burns cerah (0.86-0.88!)
            if broll_frames:
                bf_path = broll_frames[(f_idx // 2) % len(broll_frames)]
                try:
                    bf_img = Image.open(bf_path).convert("RGB")
                    if bf_img.size != (W, H):
                        bf_img = ImageOps.fit(bf_img, (W, H), method=Image.Resampling.BILINEAR)
                    frame = ImageEnhance.Brightness(bf_img).enhance(0.86)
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

            # Tempel gradasi sinematik & elemen HUD statis dalam 1 operasi cepat
            frame_rgba = frame.convert("RGBA")
            frame_rgba.alpha_composite(static_hud)
            draw = ImageDraw.Draw(frame_rgba, "RGBA")

            # Progress bar fill animasi
            fill_x = SAFE_LEFT + max(12, int((SAFE_RIGHT - SAFE_LEFT) * progress))
            draw.rounded_rectangle([SAFE_LEFT, 118, fill_x, 125], radius=4, fill=accent + (255,))

            # 1. KINETIC CAPCUT-STYLE FLOATING SUBTITLE (y=885..1110, TANPA kotak besar!)
            cue = get_active_cue(t)
            active_spk = cue["speaker"] if cue else "LARA"
            mouth_open = bool(cue) and ((f_idx // 3) % 2 == 0)

            if cue:
                # Floating speaker pill centered above subtitles
                spk_label = "PADUKA BERBICARA" if active_spk == "PADUKA" else "LARA BERBICARA"
                spk_col = accent_gold if active_spk == "PADUKA" else accent
                sp_tb = font_spk.getbbox(spk_label)
                sp_w = (sp_tb[2] - sp_tb[0]) + 34
                sp_x1 = stage_cx - sp_w // 2
                draw.rounded_rectangle([sp_x1, 886, sp_x1 + sp_w, 922], radius=18, fill=(10, 16, 30, 225), outline=spk_col + (235,), width=2)
                _draw_centered_text(draw, sp_x1, sp_x1 + sp_w, 886, 922, spk_label, font_spk, spk_col)

                words_in_chunk = cue.get("words") or [{"text": w, "start": cue["start"], "end": cue["end"]} for w in cue.get("text", "").split()]
                active_wi = 0
                for wi, wd in enumerate(words_in_chunk):
                    if wd["start"] <= t <= wd["end"] + 0.15:
                        active_wi = wi
                        break
                    if t > wd["end"]:
                        active_wi = wi
                win_start = (active_wi // 5) * 5
                visible_words = words_in_chunk[win_start : win_start + 5]

                rows = [visible_words[:3], visible_words[3:5]]
                ry = 942
                for row_idx, row_words in enumerate(rows):
                    if not row_words:
                        continue
                    tokens = [str(w.get("text") or w.get("word", "")).upper() for w in row_words]
                    bboxes = [font_sub.getbbox(tok) for tok in tokens]
                    widths = [bb[2] - bb[0] for bb in bboxes]
                    gap = 24
                    total_rw = sum(widths) + gap * max(0, len(tokens) - 1)
                    rx = stage_cx - total_rw // 2
                    row_offset = 0 if row_idx == 0 else 3
                    for idx_r, tok in enumerate(tokens):
                        bb = bboxes[idx_r]
                        is_now = (win_start + row_offset + idx_r) == active_wi
                        if is_now:
                            pill_col = accent_gold if active_spk == "PADUKA" else accent
                            pill_fg = (255, 255, 255) if (active_spk == "LARA" and mode == "fyp") else (8, 13, 25)
                            draw.rounded_rectangle(
                                [rx - 14, ry + bb[1] - 9, rx + widths[idx_r] + 14, ry + bb[3] + 10],
                                radius=15,
                                fill=pill_col + (248,),
                            )
                            draw.text((rx - bb[0], ry), tok, font=font_sub, fill=pill_fg)
                        else:
                            draw.text((rx - bb[0], ry), tok, font=font_sub, fill=(255, 255, 255), stroke_width=5, stroke_fill=(5, 8, 16))
                        rx += widths[idx_r] + gap
                    ry += 82

            # 2. DUAL STUDIO PODS (186..198px) + WAVE EQUALIZER DI TENGAH (y=1135..1376)
            pad_key = "paduka_speaking" if (active_spk == "PADUKA" and mouth_open) else "paduka_closed"
            lar_key = "lara_speaking" if (active_spk == "LARA" and mouth_open) else "lara_closed"

            pad_img = avatars_pod[pad_key] if active_spk == "PADUKA" else avatars_dim["paduka_closed"]
            lar_img = avatars_pod[lar_key] if active_spk == "LARA" else avatars_dim["lara_closed"]

            pad_border = accent_gold if active_spk == "PADUKA" else (71, 85, 105)
            lar_border = accent if active_spk == "LARA" else (71, 85, 105)

            for cx_pod, im_pod, b_col, spk_name, is_act in (
                (pad_cx, pad_img, pad_border, "PADUKA", active_spk == "PADUKA"),
                (lar_cx, lar_img, lar_border, "LARA", active_spk == "LARA"),
            ):
                pw = im_pod.width
                px1 = cx_pod - pw // 2
                py1 = pod_cy - pw // 2
                draw.rounded_rectangle(
                    [px1 - 5, py1 - 5, px1 + pw + 5, py1 + pw + 5],
                    radius=35,
                    outline=b_col + (255 if is_act else 165,),
                    width=6 if is_act else 3,
                )
                frame_rgba.alpha_composite(im_pod, (px1, py1))
                # Centered speaker badge below pod
                pill_y1, pill_y2 = pod_cy + 106, pod_cy + 140
                draw.rounded_rectangle(
                    [cx_pod - 74, pill_y1, cx_pod + 74, pill_y2],
                    radius=17,
                    fill=(12, 20, 38, 240),
                    outline=b_col + (245 if is_act else 150,),
                    width=2,
                )
                _draw_centered_text(
                    draw, cx_pod - 74, cx_pod + 74, pill_y1, pill_y2, spk_name, font_name,
                    b_col if is_act else (180, 192, 208),
                )

            # Live 11-bar Wave Equalizer elegan di tengah antara Paduka & Lara (cx=476, cy=1234)
            eq_col = (accent_gold if active_spk == "PADUKA" else accent) + (240,)
            for b in range(-5, 6):
                bh = int(10 + 44 * abs(math.sin(t * 12 + b * 0.78))) if cue else 8
                bx = stage_cx + b * 20 - 4
                draw.rounded_rectangle([bx, pod_cy - bh, bx + 9, pod_cy + bh], radius=4, fill=eq_col)

            frame_rgb = frame_rgba.convert("RGB")
            if preview_jpg and f_idx == preview_frame_idx:
                frame_rgb.save(preview_jpg, "JPEG", quality=92)

            proc.stdin.write(frame_rgb.tobytes())
    finally:
        proc.stdin.close()
        proc.wait()
        shutil.rmtree(tmp_broll_dir, ignore_errors=True)
        if wav_path.exists():
            wav_path.unlink(missing_ok=True)

    if proc.returncode != 0 or not output_mp4.exists():
        raise RuntimeError(f"FFmpeg gagal merender video TikTok (exit={proc.returncode})")

    print(f"[Agen TT-03] Video TikTok Studio V2 30 FPS selesai: {output_mp4} ({output_mp4.stat().st_size // 1024} KB)")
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
        "search_keywords": item.get("search_keywords_tiktok") if mode == "affiliate" else None,
        "price_range": item.get("sweet_spot_price_idr") if mode == "affiliate" else None,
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

    # Produk Affiliate wajib masuk Inbox Draft agar Admin bisa menempel Keranjang Kuning di aplikasi TikTok
    # sebelum video tayang ke publik (API TikTok tidak menyediakan auto-attach Keranjang Kuning).
    force_aff_inbox = (mode == "affiliate" and os.environ.get("TIKTOK_AFFILIATE_INBOX_ONLY", "true").lower() != "false")
    if force_aff_inbox:
        print("[Agen TT-05] Mode Affiliate: mengirim ke Inbox Draft agar siap ditautkan Keranjang Kuning di HP!")
        tiktok_mode = "inbox"
        record["tiktok_api_mode"] = "inbox"
        res = pub.upload_video_inbox_draft(access_token, video_path, poll=True)
    else:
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
        elif mode == "affiliate":
            kw_shop = str(item.get("search_keywords_tiktok") or safe_title)
            has_real = _has_verified_product_photo(item)
            match_warn = (
                "✅ Foto produk asli terpasang."
                if has_real
                else f"⚠️ PENTING ANTI-VIOLATION: Video memakai foto ilustrasi umum. Jangan asal tempel barang bermerek berbeda! Taruh foto asli toko ke assets/products/{item.get('id', 'produk')}.jpg atau pilih produk yg bentuk & jenisnya benar-benar sesuai."
            )
            _send_telegram_ping(
                "TikTok Affiliate Siap Pasang Keranjang Kuning",
                f"Produk: *{safe_title}*\n"
                f"🔎 Kata Kunci TikTok Shop: `{kw_shop}`\n"
                f"{match_warn}\n\n"
                f"*Cara Pasang Aman di HP:*\n"
                f"1. Pastikan produk yang ditautkan 100% sesuai nama & jenis pada video.\n"
                f"2. Buka TikTok -> Kotak Masuk -> Notifikasi Sistem -> buka Draft ini.\n"
                f"3. Klik Berikutnya -> + Tambah tautan -> Produk -> pilih produk yg cocok -> tempel caption -> Posting!\n\n"
                f"*Caption Siap Salin:*\n{safe_caption}",
            )
        else:
            _send_telegram_ping(
                "TikTok Biro 6 Masuk Inbox Draft",
                f"Mode: {mode.upper()} (Menunggu Audit Production untuk Direct Post)\n"
                f"Judul: {safe_title}\n"
                f"Status API: {record['api_status']}\n\n"
                f"*Caption siap salin:*\n{safe_caption}",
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

    if mode == "affiliate":
        video_path, dur = agent_tt03_render_affiliate_remotion(item, headline, dialogue, out_mp4, preview_jpg=prev_jpg)
    else:
        video_path, dur = agent_tt03_render_tiktok_30fps(mode, item, headline, dialogue, out_mp4, preview_jpg=prev_jpg)
    rec = agent_tt05_publish_and_record(mode, item, headline, caption, video_path, dur, notes, dry_run=args.dry_run)

    print("\n--- RINGKASAN EKSEKUSI DIVISI TIKTOK ---")
    print(json.dumps(rec, indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
