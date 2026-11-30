#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Generator Banner Landscape 16:9 (1200 x 675 px) untuk Blogger Paduka Sambas
===========================================================================
Standar Format: OpenGraph & Web Cover Landscape (16:9 HD)
Resolusi      : 1200 x 675 piksel
Tipografi     : Modern Clean Serif / Sans-Serif dengan Drop Shadow
Palet Tema    :
- daerah   : Emerald Deep Green (#0B251C) & Melayu Gold (#F4C430)
- breaking : Crimson Burgundy (#4A0E17) & Amber Gold (#FFBF00)
- finance  : Deep Midnight Navy (#0B192C) & Electric Teal (#00ADB5)
- justice  : Dark Charcoal Slate (#1E2022) & Coral Red (#F05454)
- tech     : Obsidian Cyan (#0F172A) & Cyber Sky (#38BDF8)
"""
from __future__ import annotations

import os
import io
import re
import sys
import json
import urllib.request
from datetime import datetime
from PIL import Image, ImageDraw, ImageFont, ImageFilter, ImageOps

# Pastikan direktori fonts & assets dikenali
REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
FONTS_DIR = os.path.join(REPO_ROOT, "assets", "fonts")

THEME_CONFIGS = {
    "daerah": {
        "name": "The Sambas Emerald",
        "badge_bg": (11, 37, 28, 235),       # #0B251C
        "badge_text": (244, 196, 48),         # #F4C430 Melayu Gold
        "badge_label": "SOROTAN DAERAH SAMBAS",
        "border_color": (244, 196, 48),
        "accent_color": (244, 196, 48),
        "headline_color": (255, 255, 255),
        "sub_color": (220, 225, 230),
        "bg_pool": [
            "https://images.unsplash.com/photo-1541872703-74c5e44368f9?w=1200&q=80",  # Sawah Lanskap
            "https://images.unsplash.com/photo-1500382017468-9049fed747ef?w=1200&q=80",  # Alam Pertanian
            "https://images.unsplash.com/photo-1615811361523-6bd03d7748e7?w=1200&q=80",  # Jeruk & Perkebunan
            "https://images.unsplash.com/photo-1544717305-2782549b5136?w=1200&q=80",  # Suasana Pesisir Sungai
            "https://images.unsplash.com/photo-1596178065887-1198b6148b2b?w=1200&q=80"   # Komoditas Pasar Tradisional
        ]
    },
    "breaking": {
        "name": "The Crimson Striker",
        "badge_bg": (180, 20, 35, 240),      # Merah Terang
        "badge_text": (255, 255, 255),
        "badge_label": "BERITA UTAMA & AKTUAL",
        "border_color": (230, 40, 40),
        "accent_color": (255, 75, 75),
        "headline_color": (255, 255, 255),
        "sub_color": (230, 235, 240),
        "bg_pool": [
            "https://images.unsplash.com/photo-1504711434969-e33886168f5c?w=1200&q=80",  # Koran & Pers
            "https://images.unsplash.com/photo-1585829365295-ab7cd400c167?w=1200&q=80",  # Berita Global
            "https://images.unsplash.com/photo-1495020689067-958852a7765e?w=1200&q=80",  # Ruang Redaksi
            "https://images.unsplash.com/photo-1572949645841-094f3a9c4c94?w=1200&q=80",  # Konferensi Pers
            "https://images.unsplash.com/photo-1526470608268-f674ce90ebd4?w=1200&q=80"   # Liputan Breaking
        ]
    },
    "finance": {
        "name": "The Royal Finance",
        "badge_bg": (11, 25, 44, 240),       # Midnight Navy
        "badge_text": (0, 210, 180),          # Teal Accent
        "badge_label": "EKONOMI, BISNIS & DATA BPS",
        "border_color": (0, 173, 181),
        "accent_color": (0, 210, 180),
        "headline_color": (255, 255, 255),
        "sub_color": (200, 220, 230),
        "bg_pool": [
            "https://images.unsplash.com/photo-1611974789855-9c2a0a7236a3?w=1200&q=80",  # Bursa Saham
            "https://images.unsplash.com/photo-1590283603385-17ffb3a7f29f?w=1200&q=80",  # Grafik Tren Data
            "https://images.unsplash.com/photo-1559526324-4b87b5e36e44?w=1200&q=80",  # Bisnis Modern
            "https://images.unsplash.com/photo-1460925895917-afdab827c52f?w=1200&q=80",  # Dashboard Analytics
            "https://images.unsplash.com/photo-1526304640581-d334cdbbf45e?w=1200&q=80"   # Pasar Keuangan
        ]
    },
    "justice": {
        "name": "The Obsidian Justice",
        "badge_bg": (25, 25, 30, 240),       # Charcoal
        "badge_text": (240, 84, 84),          # Coral Red
        "badge_label": "HUKUM, KEBIJAKAN & KEADILAN",
        "border_color": (240, 84, 84),
        "accent_color": (240, 84, 84),
        "headline_color": (255, 255, 255),
        "sub_color": (220, 220, 225),
        "bg_pool": [
            "https://images.unsplash.com/photo-1589829545856-d10d557cf95f?w=1200&q=80",  # Palu Sidang
            "https://images.unsplash.com/photo-1505664194779-8beaceb93744?w=1200&q=80",  # Buku Hukum & Statuta
            "https://images.unsplash.com/photo-1589994965851-a8f479c573a9?w=1200&q=80",  # Berkas Persidangan
            "https://images.unsplash.com/photo-1453728013993-6d66e9c9123a?w=1200&q=80",  # Timbangan Keadilan
            "https://images.unsplash.com/photo-1521791136064-7986c2920216?w=1200&q=80"   # Kebijakan Regulasi
        ]
    },
    "tech": {
        "name": "The Cyber Horizon",
        "badge_bg": (15, 23, 42, 240),       # Dark Slate
        "badge_text": (56, 189, 248),         # Sky Cyan
        "badge_label": "INOVASI, DIGITAL & MASA DEPAN",
        "border_color": (56, 189, 248),
        "accent_color": (56, 189, 248),
        "headline_color": (255, 255, 255),
        "sub_color": (210, 230, 245),
        "bg_pool": [
            "https://images.unsplash.com/photo-1526304640581-d334cdbbf45e?w=1200&q=80",  # Cyber Network
            "https://images.unsplash.com/photo-1518770660439-4636190af475?w=1200&q=80",  # Hardware Mikroprosesor
            "https://images.unsplash.com/photo-1550751827-4bd374c3f58b?w=1200&q=80",  # Keamanan Siber
            "https://images.unsplash.com/photo-1531482615713-2afd69097998?w=1200&q=80",  # Inovasi Digital
            "https://images.unsplash.com/photo-1451187580459-43490279c0fa?w=1200&q=80"   # Satelit & Data Global
        ]
    }
}


def get_banner_font(font_type="bold", size=24):
    """Mencari font sistem atau font assets repositori."""
    candidate_paths = []
    if font_type == "headline":
        candidate_paths = [
            os.path.join(FONTS_DIR, "Anton-Regular.ttf"),
            os.path.join(FONTS_DIR, "Poppins-Bold.ttf"),
            "C:/Windows/Fonts/arialbd.ttf",
            "C:/Windows/Fonts/segoeuib.ttf",
            "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
            "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf"
        ]
    elif font_type == "bold":
        candidate_paths = [
            os.path.join(FONTS_DIR, "Poppins-Bold.ttf"),
            "C:/Windows/Fonts/arialbd.ttf",
            "C:/Windows/Fonts/segoeuib.ttf",
            "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
            "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf"
        ]
    else:
        candidate_paths = [
            os.path.join(FONTS_DIR, "Poppins-Regular.ttf"),
            "C:/Windows/Fonts/arial.ttf",
            "C:/Windows/Fonts/segoeui.ttf",
            "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
            "/usr/share/fonts/truetype/liberation/LiberationSans-Regular.ttf"
        ]

    for p in candidate_paths:
        if os.path.exists(p):
            try:
                return ImageFont.truetype(p, size)
            except Exception:
                pass

    try:
        return ImageFont.load_default()
    except Exception:
        return None


def draw_vector_blogger_icon(draw: ImageDraw.ImageDraw, cx: int, cy: int, r: int = 14):
    """Menggambar ikon Blogger resmi (lingkaran oranye + B putih)."""
    draw.ellipse([(cx - r, cy - r), (cx + r, cy + r)], fill=(255, 87, 34))
    font = get_banner_font("bold", int(r * 1.3))
    draw.text((cx, cy), "B", fill=(255, 255, 255), anchor="mm", font=font)


def draw_vector_facebook_icon(draw: ImageDraw.ImageDraw, cx: int, cy: int, r: int = 14):
    """Menggambar ikon Facebook resmi (lingkaran biru + f putih)."""
    draw.ellipse([(cx - r, cy - r), (cx + r, cy + r)], fill=(24, 119, 242))
    font = get_banner_font("bold", int(r * 1.35))
    draw.text((cx, cy - 1), "f", fill=(255, 255, 255), anchor="mm", font=font)


def draw_vector_instagram_icon(draw: ImageDraw.ImageDraw, cx: int, cy: int, r: int = 14):
    """Menggambar ikon Instagram resmi (lingkaran magenta + outline kamera putih)."""
    draw.ellipse([(cx - r, cy - r), (cx + r, cy + r)], fill=(225, 48, 108))
    box_r = int(r * 0.52)
    draw.rounded_rectangle([(cx - box_r, cy - box_r), (cx + box_r, cy + box_r)], radius=3, outline=(255, 255, 255), width=2)
    lens_r = int(r * 0.22)
    draw.ellipse([(cx - lens_r, cy - lens_r), (cx + lens_r, cy + lens_r)], outline=(255, 255, 255), width=2)
    dot_r = 1
    dot_x = cx + box_r - 3
    dot_y = cy - box_r + 3
    draw.ellipse([(dot_x - dot_r, dot_y - dot_r), (dot_x + dot_r, dot_y + dot_r)], fill=(255, 255, 255))


def draw_vector_telegram_icon(draw: ImageDraw.ImageDraw, cx: int, cy: int, r: int = 14):
    """Menggambar ikon Telegram (lingkaran biru muda + simbol pesawat)."""
    draw.ellipse([(cx - r, cy - r), (cx + r, cy + r)], fill=(34, 158, 217))
    p1 = (cx - 5, cy)
    p2 = (cx + 5, cy - 4)
    p3 = (cx + 1, cy + 4)
    draw.polygon([p1, p2, p3], fill=(255, 255, 255))
    draw.line([(cx - 1, cy + 1), (cx + 1, cy + 4)], fill=(200, 230, 255), width=1)


def draw_vector_verified_badge(draw: ImageDraw.ImageDraw, cx: int, cy: int, r: int = 11):
    """Menggambar badge verifikasi resmi (lingkaran hijau emerald + centang putih anti-missing glyph)."""
    draw.ellipse([(cx - r, cy - r), (cx + r, cy + r)], fill=(16, 185, 129))
    p1 = (cx - 4, cy)
    p2 = (cx - 1, cy + 3)
    p3 = (cx + 5, cy - 3)
    draw.line([p1, p2, p3], fill=(255, 255, 255), width=2, joint="curve")


def detect_banner_theme(title: str, category: str = "", tags: list[str] | None = None) -> str:
    """Mendeteksi tema otomatis untuk banner Blogger 16:9."""
    tags_str = " ".join(tags) if tags else ""
    full_text = f"{title} {category} {tags_str}".lower()

    if any(k in full_text for k in ["sambas", "kalbar", "pontianak", "singkawang", "desa", "bupati", "pemkab", "dinas", "pesisir", "petani"]):
        return "daerah"
    if any(k in full_text for k in ["rupiah", "ihsg", "saham", "bank", "ekonomi", "bbm", "pajak", "tarif", "inflasi", "bisnis", "keuangan", "bps", "pasar", "harga"]):
        return "finance"
    if any(k in full_text for k in ["kpk", "korupsi", "ditangkap", "tersangka", "sidang", "vonis", "kejaksaan", "polisi", "skandal", "hukum", "etik", "pengadilan"]):
        return "justice"
    if any(k in full_text for k in ["ai", "teknologi", "satelit", "internet", "sains", "gadget", "otomotif", "digital", "robot", "inovasi"]):
        return "tech"
    return "breaking"


def download_or_load_image(source: str | None) -> Image.Image:
    """Mengunduh gambar dari URL atau membaca dari path lokal."""
    if source and os.path.exists(source):
        try:
            return Image.open(source).convert("RGB")
        except Exception:
            pass

    if source and source.startswith("http"):
        try:
            req = urllib.request.Request(
                source,
                headers={"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) PadukaSambas/2.0"}
            )
            with urllib.request.urlopen(req, timeout=10) as resp:
                data = resp.read()
                return Image.open(io.BytesIO(data)).convert("RGB")
        except Exception as e:
            print(f"[!] Gagal unduh gambar dari {source[:60]}...: {e}")

    # Fallback kanvas gradien polos jika tidak ada gambar
    canvas = Image.new("RGB", (1200, 675), color=(15, 23, 42))
    return canvas


def wrap_text_to_width(draw: ImageDraw.ImageDraw, text: str, font: ImageFont.ImageFont, max_width: int) -> list[str]:
    """Membungkus teks judul agar pas di dalam batas lebar maksimum."""
    words = text.split()
    lines = []
    current_line = []

    for word in words:
        test_line = " ".join(current_line + [word])
        bbox = draw.textbbox((0, 0), test_line, font=font)
        w = bbox[2] - bbox[0]
        if w <= max_width:
            current_line.append(word)
        else:
            if current_line:
                lines.append(" ".join(current_line))
            current_line = [word]

    if current_line:
        lines.append(" ".join(current_line))

    return lines


def generate_blogger_banner_16_9(
    data: dict,
    output_path: str = "posts/images/sample_blogger_banner.jpg",
    theme: str = "auto"
) -> str:
    """
    Menghasilkan banner landscape 16:9 (1200 x 675 px) untuk artikel Blogger / Blogspot.
    
    Data input yang diterima:
    - title (str): Judul artikel lengkap
    - category (str): Kategori berita / label utama
    - image_url (str): URL atau path lokal foto berita
    - author (str): Nama jurnalis / redaksi
    - date_str (str): Format tanggal "29 November 2026"
    """
    canvas_w = 1200
    canvas_h = 675

    title = data.get("title") or "Peluang Hilirisasi Pertanian dan Ketahanan Pangan Sambas"
    category = data.get("category") or "Nasional & Daerah"
    image_url = data.get("image_url") or data.get("thumbnail")
    date_str = data.get("date_str") or datetime.now().strftime("%d %B %Y")
    author = data.get("author") or "Redaksi Intelijen Paduka Sambas"

    # Bersihkan judul dari embel-embel analisis yang terlalu panjang untuk banner visual
    display_title = title
    if ":" in display_title:
        parts = display_title.split(":", 1)
        if len(parts[0].strip()) >= 20:
            display_title = parts[0].strip()

    # 1. Pilih Tema
    selected_theme = theme if theme != "auto" else detect_banner_theme(title, category)
    cfg = THEME_CONFIGS.get(selected_theme, THEME_CONFIGS["daerah"])

    # 2. Muat Background Image
    if not image_url:
        pool = cfg.get("bg_pool", [])
        if pool:
            # Pilih foto cadangan secara dinamis dari pool berdasarkan hash judul artikel
            idx = abs(hash(title)) % len(pool)
            bg_source = pool[idx]
        else:
            bg_source = "https://images.unsplash.com/photo-1504711434969-e33886168f5c?w=1200&q=80"
    else:
        bg_source = image_url

    base_img = download_or_load_image(bg_source)

    # 3. Resize & Crop ke 16:9 (1200 x 675)
    base_img = ImageOps.fit(base_img, (canvas_w, canvas_h), Image.Resampling.LANCZOS)

    # Tambahkan sedikit blur halus pada foto untuk meningkatkan keterbacaan teks headline
    # base_img = base_img.filter(ImageFilter.GaussianBlur(radius=0.5))

    # 4. Buat Layer Gradient Sinematik (Darkening Overlay)
    # Gradien vertikal dari transparan di atas ke hitam pekat di bawah (agar teks headline terbaca sempurna)
    overlay = Image.new("RGBA", (canvas_w, canvas_h), (0, 0, 0, 0))
    overlay_draw = ImageDraw.Draw(overlay)

    # Efek vignette keseluruhan
    overlay_draw.rectangle([(0, 0), (canvas_w, canvas_h)], fill=(0, 0, 0, 75))

    # Gradien bagian bawah untuk naskah
    for y in range(canvas_h // 3, canvas_h):
        progress = (y - canvas_h // 3) / (canvas_h - canvas_h // 3)
        alpha = int(progress * 225)  # Sampai kepekatan 225
        overlay_draw.line([(0, y), (canvas_w, y)], fill=(5, 10, 18, alpha))

    # Gabungkan gambar dasar dengan overlay gradient
    final_img = Image.alpha_composite(base_img.convert("RGBA"), overlay)
    draw = ImageDraw.Draw(final_img)

    # 5. HEADER BAR: Brand Logo & Watermark Otoritas (Kanan Atas)
    header_font_bold = get_banner_font("bold", 18)
    header_font_reg = get_banner_font("regular", 14)

    brand_badge_text = "PADUKA SAMBAS"
    draw.text((canvas_w - 50, 42), brand_badge_text, font=header_font_bold, fill=cfg["badge_text"], anchor="ra")
    draw.text((canvas_w - 50, 66), "PORTAL MEDIA & DATA DAERAH", font=header_font_reg, fill=(200, 210, 220), anchor="ra")

    # Garis aksen vertikal di samping kanan logo
    draw.line([(canvas_w - 40, 38), (canvas_w - 40, 84)], fill=cfg["accent_color"], width=3)

    # 6. CATEGORY BADGE (Kiri Atas)
    badge_label = cfg["badge_label"]
    badge_font = get_banner_font("bold", 15)
    badge_bbox = draw.textbbox((0, 0), badge_label, font=badge_font)
    badge_w = (badge_bbox[2] - badge_bbox[0]) + 28
    badge_h = 36
    badge_x = 50
    badge_y = 42

    # Gambar pill rounded rectangle untuk badge
    draw.rounded_rectangle(
        [(badge_x, badge_y), (badge_x + badge_w, badge_y + badge_h)],
        radius=6,
        fill=cfg["badge_bg"],
        outline=cfg["border_color"],
        width=1
    )
    draw.text((badge_x + 14, badge_y + 8), badge_label, font=badge_font, fill=cfg["badge_text"])

    # 7. HEADLINE TEKS UTAMA (Bawah - Kiri)
    # Ukuran font adaptif berdasarkan panjang judul
    max_text_width = canvas_w - 120  # Margin 60px kiri dan kanan
    font_size = 46 if len(display_title) <= 60 else (40 if len(display_title) <= 90 else 34)
    headline_font = get_banner_font("bold", font_size)

    lines = wrap_text_to_width(draw, display_title, headline_font, max_text_width)
    if len(lines) > 3:
        lines = lines[:3]
        lines[-1] = lines[-1].rstrip("., ") + "..."

    # Hitung tinggi blok teks
    line_spacing = 10
    line_height = draw.textbbox((0, 0), "Aygj", font=headline_font)[3] - draw.textbbox((0, 0), "Aygj", font=headline_font)[1]
    total_text_h = (len(lines) * line_height) + ((len(lines) - 1) * line_spacing)

    # Posisi teks: 120px di atas tepi bawah
    start_y = canvas_h - total_text_h - 110

    # Gambar aksen vertikal di sebelah kiri judul
    accent_bar_x = 50
    draw.rectangle(
        [(accent_bar_x, start_y - 2), (accent_bar_x + 6, start_y + total_text_h + 2)],
        fill=cfg["accent_color"]
    )

    text_x = 68
    cur_y = start_y
    for line in lines:
        # Drop shadow teks (meningkatkan kontras)
        draw.text((text_x + 2, cur_y + 2), line, font=headline_font, fill=(0, 0, 0, 240))
        # Naskah utama
        draw.text((text_x, cur_y), line, font=headline_font, fill=cfg["headline_color"])
        cur_y += line_height + line_spacing

    # 8. FOOTER METADATA: Ikon Media Sosial Resmi (Blogger, Facebook, Instagram)
    footer_font_bold = get_banner_font("bold", 14)
    footer_y = canvas_h - 48

    # Garis pemisah tipis horizontal di atas footer
    draw.line([(50, canvas_h - 68), (canvas_w - 50, canvas_h - 68)], fill=(255, 255, 255, 45), width=1)

    # Kiri: Logo Media Sosial Saja (Blogger, Facebook, Instagram)
    icon_radius = 14
    start_cx = 64
    gap_x = 42

    # 1. Logo Blogger
    draw_vector_blogger_icon(draw, start_cx, footer_y, r=icon_radius)

    # 2. Logo Facebook
    draw_vector_facebook_icon(draw, start_cx + gap_x, footer_y, r=icon_radius)

    # 3. Logo Instagram
    draw_vector_instagram_icon(draw, start_cx + (gap_x * 2), footer_y, r=icon_radius)

    # Kanan: Badge Centang Hijau Vektor + Verifikasi Otoritas (Bebas Missing Glyph)
    ver_label = "DOKUMENTASI TERVERIFIKASI"
    ver_bbox = draw.textbbox((0, 0), ver_label, font=footer_font_bold)
    ver_w = ver_bbox[2] - ver_bbox[0]
    ver_text_x = canvas_w - 50
    badge_cx = ver_text_x - ver_w - 18
    draw_vector_verified_badge(draw, badge_cx, footer_y, r=12)
    draw.text((ver_text_x, footer_y), ver_label, font=footer_font_bold, fill=(240, 245, 250), anchor="rm")
    draw.text((ver_text_x, footer_y), ver_label, font=footer_font_bold, fill=(240, 245, 250), anchor="rm")

    # 9. Simpan Hasil Banner
    os.makedirs(os.path.dirname(os.path.abspath(output_path)), exist_ok=True)
    final_rgb = final_img.convert("RGB")
    final_rgb.save(output_path, "JPEG", quality=92, optimize=True)
    print(f"[+] Banner 16:9 berhasil dibuat: {output_path} ({canvas_w}x{canvas_h} px)")

    return output_path


if __name__ == "__main__":
    test_data = {
        "title": "Peluang Hilirisasi Pertanian dan Ketahanan Pangan Sambas: Analisis Kebijakan, Realitas Lapangan, dan Dampaknya Bagi Masyarakat",
        "category": "Daerah & Pertanian",
        "author": "Redaksi Intelijen Paduka Sambas",
        "date_str": "29 November 2026"
    }
    sample_out = os.path.join(REPO_ROOT, "posts", "images", "sample_banner_16_9_test.jpg")
    res = generate_blogger_banner_16_9(test_data, sample_out, theme="daerah")
    print(f"Hasil Uji: {res}")
