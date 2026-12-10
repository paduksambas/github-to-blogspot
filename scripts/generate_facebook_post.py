#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Generator Postingan Halaman Facebook (Page) Paduka Sambas
========================================================
Standar Resmi: Zero-Link Posting (Jurnalisme Native)
Format Visual: Master News Card 4:5 (1080 x 1350 px) PNG
Palet Warna  : Hijau Zamrud Sangat Gelap (#0B251C) & Kuning Emas Melayu (#F4C430)
"""

import os
import io
import re
import sys
import json
import urllib.request
from datetime import datetime
from PIL import Image, ImageDraw, ImageFont, ImageOps


def get_system_font(font_type="bold", size=24):
    """Mencari font sistem dengan prioritas utama font bawaan repositori (konsisten di Windows & Linux)."""
    repo_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    fonts_dir = os.path.join(repo_root, "assets", "fonts")

    if font_type == "impact":
        candidate_paths = [
            os.path.join(fonts_dir, "Anton-Regular.ttf"),
            "C:/Windows/Fonts/impact.ttf",
            "/usr/share/fonts/truetype/msttcorefonts/Impact.ttf",
            os.path.join(fonts_dir, "Poppins-Bold.ttf"),
            "C:/Windows/Fonts/arialbd.ttf",
            "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"
        ]
    elif font_type == "bold":
        candidate_paths = [
            os.path.join(fonts_dir, "Poppins-Bold.ttf"),
            "C:/Windows/Fonts/arialbd.ttf",
            "C:/Windows/Fonts/segoeuib.ttf",
            "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
            "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf"
        ]
    else:
        candidate_paths = [
            os.path.join(fonts_dir, "Poppins-Regular.ttf"),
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


def detect_card_theme(title, category=""):
    """Mendeteksi template tema visual kartu secara otomatis berdasarkan hierarki topik & kata kunci."""
    text = f"{title} {category}".lower()
    
    # 1. Prioritas Utama: Breaking News, Serangan, Perang & Bencana (The Crimson Striker)
    if any(k in text for k in ["perang", "rudal", "nuklir", "serangan", "tewas", "meledak", "bencana", "gempa", "tsunami", "gaza", "militer"]):
        return "breaking"
        
    # 2. Berita Daerah Sambas & Kalimantan Barat (The Sambas Emerald)
    if any(k in text for k in ["sambas", "kalbar", "pontianak", "singkawang", "desa", "bupati", "pemkab", "dinas"]):
        return "daerah"
        
    # 3. Isu Hukum, Korupsi, KPK, Sidang & Vonis (The Obsidian Justice)
    if any(k in text for k in ["kpk", "korupsi", "ditangkap", "tersangka", "sidang", "vonis", "kejaksaan", "polisi", "skandal", "hukum", "etik", "penjara", "kasus"]):
        return "justice"
        
    # 4. Finansial, Ekonomi, Pasar Modal & Kebijakan Rakyat (The Royal Finance)
    if any(k in text for k in ["rupiah", "ihsg", "saham", "bank", "ekonomi", "bbm", "pajak", "tarif", "inflasi", "bisnis", "keuangan", "gaji", "perdagangan", "harga"]):
        return "finance"
        
    # 5. Teknologi, Gadget, Review, AI & Inovasi Digital (The Cyber Horizon)
    if any(k in text for k in ["ai", "teknologi", "satelit", "internet", "sains", "gadget", "otomotif", "digital", "robot", "inovasi", "review", "smartphone", "laptop", "chip", "android", "iphone", "ios", "nvidia", "processor"]):
        return "tech"

    # 6. Olahraga, Sepak Bola, Timnas, Balap & Turnamen (The Stadium Arena)
    if any(k in text for k in ["timnas", "garuda", "shin tae-yong", "bola", "sepak bola", "badminton", "bulutangkis", "motogp", "marquez", "f1", "juara", "medali", "skor", "laga", "tanding", "klasemen", "liga"]):
        return "sports"
        
    return "breaking"


def generate_facebook_news_card(data, output_path="posts/facebook_drafts/news_card.png", theme="auto"):
    """
    Menghasilkan Master News Card 4:5 (1080 x 1350 px) Berstandar Viral Media Sosial Paduka Sambas:
    Mendukung 5 Varian Tema Otomatis Berdasarkan Topik:
    - breaking : Merah & Emas (Geopolitik, Breaking, Perang, Bencana)
    - finance  : Royal Navy & Emerald Cyan (Ekonomi, Pasar, Finansial)
    - justice  : Obsidian Charcoal & Blood Red (Hukum, KPK, Sidang)
    - daerah   : Hijau Zamrud Tua & Kuning Melayu (Sambas, Kalbar, Budaya)
    - tech     : Cyber Slate & Neon Cyan (Teknologi, AI, Sains)
    """
    import textwrap
    os.makedirs(os.path.dirname(output_path), exist_ok=True)
    w, h = 1080, 1350

    card = Image.new("RGB", (w, h), (14, 14, 14))
    draw = ImageDraw.Draw(card)

    # Resolusi Tema
    if theme == "auto" or not theme:
        theme = detect_card_theme(data.get("title", ""), data.get("badge_gold", ""))

    if theme == "finance":
        top_bg = (12, 28, 58)
        accent_color = (0, 220, 255)
        badge_bg = (0, 220, 255)
        badge_fg = (5, 15, 30)
        bottom_bg = (245, 245, 245)
        bottom_fg = (10, 20, 40)
        accent_stripes = (12, 28, 58)
        sub_bar_bg = (7, 18, 38)
        footer_bg = (5, 12, 25)
    elif theme == "justice":
        top_bg = (22, 24, 28)
        accent_color = (220, 38, 38)
        badge_bg = (220, 38, 38)
        badge_fg = (255, 255, 255)
        bottom_bg = (235, 235, 238)
        bottom_fg = (15, 15, 20)
        accent_stripes = (220, 38, 38)
        sub_bar_bg = (15, 16, 20)
        footer_bg = (8, 9, 12)
    elif theme == "daerah":
        top_bg = (11, 55, 35)
        accent_color = (250, 195, 30)
        badge_bg = (250, 195, 30)
        badge_fg = (10, 40, 25)
        bottom_bg = (250, 195, 30)
        bottom_fg = (10, 35, 20)
        accent_stripes = (11, 55, 35)
        sub_bar_bg = (8, 38, 24)
        footer_bg = (5, 25, 15)
    elif theme == "sports":
        top_bg = (10, 42, 32)
        accent_color = (250, 204, 21)
        badge_bg = (250, 204, 21)
        badge_fg = (10, 30, 20)
        bottom_bg = (248, 250, 252)
        bottom_fg = (15, 23, 42)
        accent_stripes = (250, 204, 21)
        sub_bar_bg = (8, 32, 24)
        footer_bg = (5, 20, 15)
    elif theme == "tech":
        top_bg = (15, 23, 42)
        accent_color = (6, 182, 212)
        badge_bg = (6, 182, 212)
        badge_fg = (15, 23, 42)
        bottom_bg = (226, 232, 240)
        bottom_fg = (15, 23, 42)
        accent_stripes = (6, 182, 212)
        sub_bar_bg = (10, 15, 30)
        footer_bg = (5, 8, 18)
    else:  # Default: 'breaking'
        top_bg = (215, 25, 25)
        accent_color = (255, 215, 0)
        badge_bg = (255, 215, 0)
        badge_fg = (0, 0, 0)
        bottom_bg = (255, 215, 0)
        bottom_fg = (10, 10, 10)
        accent_stripes = (215, 25, 25)
        sub_bar_bg = (20, 20, 22)
        footer_bg = (8, 8, 8)

    # -------------------------------------------------------------
    # 1. ZONA ATAS (HEADER BANNER & BRANDING: 0 - 250 px)
    # -------------------------------------------------------------
    draw.rectangle([0, 0, w, 250], fill=top_bg)

    # Aksen Garis Diagonal di Kanan Atas
    for i in range(4):
        x = w - 160 + (i * 32)
        draw.polygon([(x, 0), (x + 18, 0), (x - 30, 250), (x - 48, 250)], fill=accent_color)

    # Aksen Dot Matrix Kanan Atas
    for r in range(4):
        for c in range(6):
            cx = w - 190 - (c * 16)
            cy = 35 + (r * 16)
            draw.ellipse([cx, cy, cx + 6, cy + 6], fill=accent_color)

    # Badge Logo Kiri Atas (Auto-Fit)
    badge_w, badge_h = 240, 95
    draw.rounded_rectangle([25, 20, 25 + badge_w, 20 + badge_h], radius=18, fill=badge_bg, outline=(0, 0, 0), width=3)

    b1_size = 28
    while b1_size > 14:
        f_badge1 = get_system_font("impact", b1_size)
        if f_badge1.getbbox("PADUKA SAMBAS")[2] - f_badge1.getbbox("PADUKA SAMBAS")[0] <= badge_w - 24:
            break
        b1_size -= 2

    badge_sub = data.get("badge_red", "BERITA UTAMA").upper()
    if len(badge_sub) > 16:
        badge_sub = "BERITA UTAMA"
    b2_size = 22
    while b2_size > 12:
        f_badge2 = get_system_font("impact", b2_size)
        if f_badge2.getbbox(badge_sub)[2] - f_badge2.getbbox(badge_sub)[0] <= badge_w - 24:
            break
        b2_size -= 2

    w_b1 = f_badge1.getbbox("PADUKA SAMBAS")[2] - f_badge1.getbbox("PADUKA SAMBAS")[0]
    w_b2 = f_badge2.getbbox(badge_sub)[2] - f_badge2.getbbox(badge_sub)[0]
    draw.text((25 + (badge_w - w_b1) // 2, 26), "PADUKA SAMBAS", font=f_badge1, fill=badge_fg)
    draw.text((25 + (badge_w - w_b2) // 2, 64), badge_sub, font=f_badge2, fill=badge_fg)

    # Headline Utama Atas (Auto-Fit)
    hl1 = data.get("headline_line1", "").strip().upper()
    hl2_p = data.get("headline_line2_prefix", "").strip().upper()
    hl2_k = data.get("keyword_highlight", "").strip().upper()
    hl2 = f"{hl2_p} {hl2_k}".strip()

    if not hl1:
        full_title = data.get("title", "").strip().upper()
        wrapped_top = textwrap.wrap(full_title, width=22)
        if len(wrapped_top) >= 2:
            hl1 = wrapped_top[0]
            hl2 = wrapped_top[1]
        elif wrapped_top:
            hl1 = wrapped_top[0]
            hl2 = "KABAR TERKINI"
        else:
            hl1 = "KABAR UTAMA"
            hl2 = "HARI INI"

    avail_x = 280
    avail_w = w - avail_x - 35

    top_size = 66
    while top_size > 28:
        font_top = get_system_font("impact", top_size)
        w_hl1 = font_top.getbbox(hl1)[2] - font_top.getbbox(hl1)[0]
        w_hl2 = font_top.getbbox(hl2)[2] - font_top.getbbox(hl2)[0]
        if w_hl1 <= avail_w and w_hl2 <= avail_w:
            break
        top_size -= 3

    x_hl1 = avail_x + max(0, (avail_w - w_hl1) // 2)
    x_hl2 = avail_x + max(0, (avail_w - w_hl2) // 2)

    draw.text((x_hl1, 30), hl1, font=font_top, fill=(255, 255, 255), stroke_width=6, stroke_fill=(0, 0, 0))
    draw.text((x_hl2, 118), hl2, font=font_top, fill=accent_color, stroke_width=6, stroke_fill=(0, 0, 0))

    # Garis Pembatas Header Hitam
    draw.line([(0, 250), (w, 250)], fill=(0, 0, 0), width=6)

    # -------------------------------------------------------------
    # 2. ZONA TENGAH (FRAME FOTO KHUSUS PROPORSIONAL 16:9: 250 - 890 px)
    # -------------------------------------------------------------
    photo_box_h = 640
    photo_url = data.get("photo_url", "")
    p_img = None

    # Prioritaskan foto mentah bersih tanpa watermark teks jika tersedia
    if photo_url:
        bn = os.path.basename(photo_url)
        raw_cand = os.path.join("posts/images", "raw_" + bn)
        if os.path.exists(raw_cand):
            try:
                p_img = Image.open(raw_cand).convert("RGB")
                print(f"[+] Menggunakan foto mentah bersih: {raw_cand}")
            except Exception:
                pass

    if not p_img and photo_url and os.path.exists(photo_url):
        try:
            p_img = Image.open(photo_url).convert("RGB")
        except Exception as e:
            print(f"[!] Gagal buka foto lokal {photo_url}: {e}")
    elif not p_img and photo_url and photo_url.startswith("http"):
        local_cand = os.path.join("posts/images", os.path.basename(photo_url))
        if os.path.exists(local_cand):
            try:
                p_img = Image.open(local_cand).convert("RGB")
            except Exception:
                pass
        if not p_img:
            try:
                req = urllib.request.Request(photo_url, headers={"User-Agent": "Mozilla/5.0"})
                with urllib.request.urlopen(req, timeout=10) as resp:
                    p_img = Image.open(io.BytesIO(resp.read())).convert("RGB")
            except Exception as e:
                print(f"[!] Gagal unduh foto latar {photo_url}: {e}")

    # Anti-404 Multi-Layer Backup Photo Guarantee (tidak pernah menghasilkan kotak abu-abu kosong!)
    if not p_img:
        theme_backups = {
            "sports": [
                "https://images.unsplash.com/photo-1522778119026-d647f0596c20?w=1200&q=80",
                "https://images.unsplash.com/photo-1574629810360-7efbbe195018?w=1200&q=80",
            ],
            "tech": [
                "https://images.unsplash.com/photo-1519389950473-47ba0277781c?w=1200&q=80",
                "https://images.unsplash.com/photo-1518770660439-4636190af475?w=1200&q=80",
            ],
            "finance": [
                "https://images.unsplash.com/photo-1611974789855-9c2a0a7236a3?w=1200&q=80",
                "https://images.unsplash.com/photo-1590283603385-17ffb3a7f29f?w=1200&q=80",
            ],
            "justice": [
                "https://images.unsplash.com/photo-1589829545856-d10d557cf95f?w=1200&q=80",
                "https://images.unsplash.com/photo-1505664194779-8beaceb93744?w=1200&q=80",
            ],
            "daerah": [
                "https://images.unsplash.com/photo-1596402184320-417e7178b2cd?w=1200&q=80",
                "https://images.unsplash.com/photo-1541872703-74c5e44368f9?w=1200&q=80",
            ],
            "breaking": [
                "https://images.unsplash.com/photo-1504711434969-e33886168f5c?w=1200&q=80",
                "https://images.unsplash.com/photo-1526304640581-d334cdbbf45e?w=1200&q=80",
            ],
        }
        backup_candidates = list(theme_backups.get(theme, [])) + [
            "https://images.unsplash.com/photo-1504711434969-e33886168f5c?w=1200&q=80"
        ]
        for b_url in backup_candidates:
            try:
                req = urllib.request.Request(b_url, headers={"User-Agent": "Mozilla/5.0"})
                with urllib.request.urlopen(req, timeout=10) as resp:
                    p_img = Image.open(io.BytesIO(resp.read())).convert("RGB")
                print(f"[+] Foto utama gagal, otomatis pakai foto cadangan HD tema '{theme}': {b_url}")
                break
            except Exception as be:
                print(f"[!] Cadangan foto gagal ({b_url}): {be}")

    # Cadangan darurat lokal jika koneksi eksternal sedang terganggu
    if not p_img:
        local_fallbacks = [
            f"docs/test_banner_{theme}.jpg",
            "docs/test_banner_breaking.jpg",
            "assets/lion_anchor_closed.jpg",
        ]
        for lf in local_fallbacks:
            if os.path.exists(lf):
                try:
                    p_img = Image.open(lf).convert("RGB")
                    print(f"[+] Menggunakan cadangan foto lokal: {lf}")
                    break
                except Exception:
                    pass

    if not p_img:
        p_img = Image.new("RGB", (w, photo_box_h), (25, 30, 40))
        draw_p = ImageDraw.Draw(p_img)
        draw_p.text((w // 4, photo_box_h // 2), "DOKUMENTASI FOTO REDAKSI", font=get_system_font("bold", 32), fill=(180, 180, 180))
    else:
        # Resize proporsional dengan metode Lanczos tajam
        p_img = ImageOps.fit(p_img, (w, photo_box_h), method=Image.Resampling.LANCZOS)

    card.paste(p_img, (0, 250))

    # Aksen Diagonal Stripes pada Sudut Bawah Foto
    for i in range(3):
        ox = 0 + (i * 26)
        col = accent_color if i % 2 == 0 else top_bg
        draw.polygon([(ox, 890), (ox + 16, 890), (ox + 75, 800), (ox + 59, 800)], fill=col)

    for i in range(3):
        ox = w - 10 + (i * 26)
        col = accent_color if i % 2 == 0 else top_bg
        draw.polygon([(ox - 60, 890), (ox - 44, 890), (ox, 800), (ox - 16, 800)], fill=col)

    # -------------------------------------------------------------
    # 3. ZONA BAWAH (BOX JUDUL: 890 - 1150 px)
    # -------------------------------------------------------------
    draw.rectangle([0, 890, w, 1150], fill=bottom_bg)
    draw.line([(0, 890), (w, 890)], fill=(0, 0, 0), width=5)

    # Aksen Garis di Sisi Kiri Box
    for i in range(3):
        ox = 18 + (i * 26)
        draw.polygon([(ox, 1150), (ox + 15, 1150), (ox + 65, 890), (ox + 50, 890)], fill=accent_stripes)

    # Judul Berita Lengkap & Jelas
    title_text = data.get("title", "")
    f_title = get_system_font("bold", 43)
    lines = textwrap.wrap(title_text, width=37)
    y_t = 915 if len(lines) <= 2 else 905
    line_spacing = 58 if len(lines) <= 2 else 52
    for line in lines[:3]:
        draw.text((140, y_t), line, font=f_title, fill=bottom_fg)
        y_t += line_spacing

    # -------------------------------------------------------------
    # 4. METADATA SUB-BAR (1150 - 1225 px)
    # -------------------------------------------------------------
    draw.rectangle([0, 1150, w, 1225], fill=sub_bar_bg)

    # Ikon Info (i)
    draw.ellipse([30, 1166, 68, 1204], fill=accent_color)
    draw.text((45, 1172), "i", font=get_system_font("bold", 24), fill=(0, 0, 0) if theme in ["breaking", "daerah"] else (255, 255, 255))

    badge_cat = data.get("badge_gold", "TRENDING").upper()
    source_cr = data.get("source_credit", "Redaksi Media").upper()
    
    # Deteksi jangkauan wilayah (Global / Nasional / Daerah) dengan batas kata agar "AS" tidak salah tangkap "TIMNAS"/"KASUS"/"SAMBAS"
    title_upper = (data.get("title", "") + " " + badge_cat).upper()
    global_pattern = r"\b(DUNIA|GLOBAL|INTERNASIONAL|AS|AMERIKA|CHINA|TIONGKOK|TIMUR TENGAH|RUSIA|IRAN|ISRAEL|EROPA|JEPANG|KOREA|UKRAINA|TRUMP|PUTIN)\b"
    daerah_pattern = r"\b(KALBAR|SAMBAS|PONTIANAK|SINGKAWANG|KALIMANTAN BARAT)\b"
    if re.search(daerah_pattern, title_upper):
        region_tag = "KALIMANTAN BARAT"
    elif re.search(global_pattern, title_upper):
        region_tag = "BERITA GLOBAL"
    else:
        region_tag = "BERITA NASIONAL"

    # Label Desk Topik Pembahasan untuk Footer Resmi (menyesuaikan tema kartu, tidak lagi kaku BERITA NASIONAL)
    if theme == "sports":
        topic_footer_tag = "ARENA OLAHRAGA"
    elif theme == "tech":
        if any(k in title_upper for k in ["HP", "SMARTPHONE", "GADGET", "IPHONE", "SAMSUNG", "XIAOMI", "SNAPDRAGON", "LAPTOP", "KAMERA"]):
            topic_footer_tag = "GADGET & TEKNOLOGI"
        else:
            topic_footer_tag = "TEKNOLOGI & AI"
    elif theme == "finance":
        topic_footer_tag = "EKONOMI & BISNIS"
    elif theme == "justice":
        topic_footer_tag = "HUKUM & PUBLIK"
    elif theme == "daerah":
        topic_footer_tag = "KALIMANTAN BARAT"
    else:
        topic_footer_tag = region_tag

    sub_text = f"{badge_cat}  •  SUMBER: {source_cr}  •  {region_tag}"
    sub_size = 21
    max_sub_w = w - 220
    while sub_size > 13:
        f_sub_bar = get_system_font("bold", sub_size)
        if f_sub_bar.getbbox(sub_text)[2] - f_sub_bar.getbbox(sub_text)[0] <= max_sub_w:
            break
        sub_size -= 1
    draw.text((85, 1175), sub_text, font=f_sub_bar, fill=(240, 240, 240))

    # Aksen Dots Kanan
    for c in range(5):
        for r in range(2):
            cx = w - 40 - (c * 14)
            cy = 1178 + (r * 14)
            draw.ellipse([cx, cy, cx + 5, cy + 5], fill=accent_color)

    # -------------------------------------------------------------
    # 5. FOOTER RESMI (1225 - 1350 px) — Menyesuaikan Topik Pembahasan
    # -------------------------------------------------------------
    draw.rectangle([0, 1225, w, 1350], fill=footer_bg)
    draw.line([(0, 1225), (w, 1225)], fill=accent_color, width=4)

    foot_1 = "PADUKA SAMBAS"
    foot_sep = " | "
    foot_2 = topic_footer_tag

    foot_size = 44
    while foot_size > 26:
        f_foot = get_system_font("impact", foot_size)
        b1 = f_foot.getbbox(foot_1)
        b_s = f_foot.getbbox(foot_sep)
        b2 = f_foot.getbbox(foot_2)
        tot_w = (b1[2] - b1[0]) + (b_s[2] - b_s[0]) + (b2[2] - b2[0])
        if tot_w <= w - 80:
            break
        foot_size -= 2

    x_pos = (w - tot_w) // 2
    y_foot = 1225 + (125 - (b1[3] - b1[1])) // 2 - 4

    draw.text((x_pos, y_foot), foot_1, font=f_foot, fill=accent_color)
    x_pos += (b1[2] - b1[0])
    draw.text((x_pos, y_foot), foot_sep, font=f_foot, fill=(255, 255, 255))
    x_pos += (b_s[2] - b_s[0])
    draw.text((x_pos, y_foot), foot_2, font=f_foot, fill=(255, 255, 255))

    # Simpan dalam format PNG tanpa kompresi pecah
    card.save(output_path, "PNG")
    print(f"[+] Master News Card 4:5 Gaya Viral berhasil dibuat: {output_path}")
    return output_path


def generate_facebook_caption(data):
    """
    Menyusun narasi caption Facebook resmi berformat Zero-Link (5W+1H tuntas tanpa tautan luar).
    """
    title = data.get("title", "").strip()
    lead = data.get("lead", "").strip()
    body = data.get("body", "").strip()
    impact = data.get("impact", "").strip()
    discussion = data.get("discussion_prompt", "Bagaimana tanggapan Anda mengenai kabar ini? Sampaikan di kolom komentar!")
    source = data.get("source_credit", "Paduka Sambas")
    hashtags = data.get("hashtags", ["PadukaSambas", "KabarSambas", "SambasTerkini", "KalbarHariIni"])

    ht_str = " ".join([f"#{t.replace('#', '')}" for t in hashtags])

    caption = f"""📌 {title.upper()}

SAMBAS (PADUKA SAMBAS) — {lead}

{body}

{impact}

---
💬 {discussion}

(Foto / Sumber: {source})

{ht_str}"""
    return caption.strip()


# =====================================================================
# CONTOH DATA SIMULASI (UNTUK UJI COBA INTERNAL / DRY-RUN)
# =====================================================================
SAMPLE_DATA_NEWS = {
    "is_data_mode": True,
    "photo_url": "https://images.unsplash.com/photo-1486406146926-c627a92ad1ab?w=1200&q=80",
    "badge_red": "INFO SAMBAS",
    "badge_gold": "DATA BPS TERBARU",
    "kicker": "KABAR BAIK KETENAGAKERJAAN DAERAH",
    "headline_line1": "Pengangguran di Sambas",
    "headline_line2_prefix": "Turun Tajam ke ",
    "keyword_highlight": "3,92%",
    "box1_val": "96,08%",
    "box1_lbl": "Tingkat Kesempatan Kerja (TKK)",
    "box2_val": "UNGGULAN",
    "box2_lbl": "Perdagangan & Pertanian Lokal",
    "subtext": "Pemulihan ekonomi daerah serap ribuan tenaga kerja baru di usia produktif.",
    "source_credit": "BPS Kabupaten Sambas",
    "title": "Tingkat Pengangguran Terbuka di Sambas Turun ke 3,92%",
    "lead": "Berdasarkan rilis indikator ketenagakerjaan Badan Pusat Statistik (BPS) terbaru, Tingkat Pengangguran Terbuka (TPT) di Kabupaten Sambas berhasil ditekan hingga menyentuh angka 3,92%.",
    "body": "Penurunan ini selaras dengan meningkatnya Tingkat Kesempatan Kerja (TKK) yang kini mencapai 96,08%. Sektor pertanian, perdagangan lokal, dan hilirisasi produk unggulan daerah menjadi penyumbang terbesar penyerapan tenaga kerja produktif.",
    "impact": "Pemerintah daerah terus mengarahkan penguatan vokasi dan kemudahan berusaha bagi pelaku UMKM agar tren penyerapan tenaga kerja positif ini tetap berkesinambungan.",
    "discussion_prompt": "Bagaimana pandangan Anda mengenai geliat lapangan kerja dan iklim usaha di Sambas saat ini? Sampaikan di kolom komentar!",
    "hashtags": ["PadukaSambas", "EkonomiSambas", "KabarSambas", "SambasTerkini", "KalbarHariIni"]
}

SAMPLE_EVENT_NEWS = {
    "is_data_mode": False,
    "photo_url": "https://images.unsplash.com/photo-1474487548417-781cb71495f3?w=1200&q=80",
    "badge_red": "INFO SAMBAS",
    "badge_gold": "INFRASTRUKTUR",
    "kicker": "RESPON CEPAT KELUHAN WARGA",
    "headline_line1": "Jembatan Rusak di Sambas",
    "headline_line2_prefix": "Resmi ",
    "keyword_highlight": "MULAI DIPERBAIKI",
    "box1_title": "STATUS PEKERJAAN",
    "box1_body": "Pondasi Tiang Pancang",
    "box2_title": "JALUR ALTERNATIF",
    "box2_body": "Dialihkan ke Jalan Lingkar",
    "subtext": "Dinas PUPR targetkan akses transportasi warga segera normal kembali.",
    "source_credit": "Pemkab Sambas / PUPR",
    "title": "Jembatan Penghubung di Sambas Resmi Mulai Diperbaiki",
    "lead": "Pemerintah daerah melalui instansi teknis resmi memulai pengerjaan perbaikan jembatan penghubung utama yang sebelumnya mengalami kerusakan dan dikeluhkan masyarakat.",
    "body": "Fokus pengerjaan tahap awal mencakup pemasangan tiang pancang baja dan penguatan abutmen guna memastikan struktur jembatan kokoh dilalui kendaraan tonase sedang.",
    "impact": "Selama pengerjaan berlangsung, arus lalu lintas warga dialihkan sementara melalui jalan lingkar alternatif guna menghindari kemacetan dan menjaga keselamatan pengendara.",
    "discussion_prompt": "Bagaimana kondisi infrastruktur jembatan dan jalan di sekitar lingkungan Anda? Berikan laporan Anda di kolom komentar!",
    "hashtags": ["PadukaSambas", "InfrastrukturSambas", "KabarSambas", "SambasMaju", "KalbarHariIni"]
}


def post_first_comment(post_id, comment_text, page_token):
    """
    Menyematkan komentar pertama otomatis (First Comment) dari Halaman Facebook
    untuk memicu engagement algoritma Meta dan mengalirkan trafik ke ruang diskusi.
    """
    if not post_id or not comment_text or not page_token:
        return False
    try:
        url = f"https://graph.facebook.com/v19.0/{post_id}/comments"
        data = urllib.parse.urlencode({
            "message": comment_text,
            "access_token": page_token
        }).encode("utf-8")
        req = urllib.request.Request(url, data=data, method="POST")
        with urllib.request.urlopen(req, timeout=15) as resp:
            res = json.loads(resp.read().decode("utf-8"))
            cid = res.get("id")
            print(f"[💬 FIRST COMMENT] Berhasil menyematkan komentar pemicu diskusi (ID: {cid})")
            return True
    except Exception as e:
        print(f"[!] Gagal menyematkan first comment (non-fatal): {e}")
        return False


def publish_to_facebook(image_path, caption, page_id=None, page_token=None, first_comment=None, article=None, card_data=None):
    """
    Mengunggah foto dan caption berita secara otomatis ke Halaman Facebook via Meta Graph API,
    dan menyematkan First Comment Engagement Booster yang 100% RELEVAN dengan konten.
    """
    raw_page_id = page_id or os.environ.get("FB_PAGE_ID", "")
    raw_page_token = page_token or os.environ.get("FB_PAGE_ACCESS_TOKEN", "")

    page_id = str(raw_page_id).strip().strip('"\'')
    page_token = str(raw_page_token).strip().strip('"\'')

    # Safe debug format check
    prefix = page_token[:10] if len(page_token) >= 10 else page_token
    suffix = page_token[-4:] if len(page_token) >= 4 else ""
    print(f"[*] Validasi Token: Panjang={len(page_token)}, Format Awalan='{prefix}...{suffix}', Titik={page_token.count('.')}, Spasi={page_token.count(' ')}")

    if not page_id or not page_token:
        print("[!] Gagal: FB_PAGE_ID atau FB_PAGE_ACCESS_TOKEN belum disetel di environment.")
        return False

    try:
        from scripts.fb_token_helper import resolve_page_access_token
    except ImportError:
        from fb_token_helper import resolve_page_access_token
    page_token = resolve_page_access_token(page_id, page_token)

    url = f"https://graph.facebook.com/v19.0/{page_id}/photos"
    print(f"[*] Mengirim postingan otomatis ke Halaman Facebook ID: {page_id}...")

    # Membaca data gambar binary untuk multipart upload
    with open(image_path, "rb") as f:
        img_bytes = f.read()

    boundary = "----WebKitFormBoundaryPadukaSambas"
    body = io.BytesIO()

    # Part: caption
    body.write(f"--{boundary}\r\n".encode("utf-8"))
    body.write(b'Content-Disposition: form-data; name="caption"\r\n\r\n')
    body.write(caption.encode("utf-8"))
    body.write(b"\r\n")

    # Part: access_token
    body.write(f"--{boundary}\r\n".encode("utf-8"))
    body.write(b'Content-Disposition: form-data; name="access_token"\r\n\r\n')
    body.write(page_token.encode("utf-8"))
    body.write(b"\r\n")

    # Part: source (photo)
    body.write(f"--{boundary}\r\n".encode("utf-8"))
    body.write(b'Content-Disposition: form-data; name="source"; filename="news_card.png"\r\n')
    body.write(b"Content-Type: image/png\r\n\r\n")
    body.write(img_bytes)
    body.write(b"\r\n")

    body.write(f"--{boundary}--\r\n".encode("utf-8"))
    payload = body.getvalue()

    req = urllib.request.Request(
        url,
        data=payload,
        headers={
            "Content-Type": f"multipart/form-data; boundary={boundary}",
            "Content-Length": str(len(payload))
        }
    )

    try:
        with urllib.request.urlopen(req, timeout=30) as resp:
            res_data = json.loads(resp.read().decode("utf-8"))
            post_id = res_data.get("id") or res_data.get("post_id")
            print(f"[+] BERHASIL! Postingan otomatis telah terbit di Facebook dengan Post ID: {post_id}")
            
            # First Comment Engagement Booster (100% Relevan dengan Konten Berita)
            if post_id and first_comment is not False:
                comment_body = first_comment
                if not comment_body:
                    if article:
                        try:
                            try:
                                from first_comment_booster import generate_contextual_first_comment
                            except ImportError:
                                from scripts.first_comment_booster import generate_contextual_first_comment
                            comment_body = generate_contextual_first_comment(article, card_data=card_data)
                        except Exception as ce:
                            print(f"[!] Warning generate first comment: {ce}")
                    if not comment_body:
                        comment_body = (
                            "📌 RUANG DISKUSI WARGA — PADUKA SAMBAS\n\n"
                            "Bagaimana pandangan dan analisis objektif Anda mengenai perkembangan isu ini? "
                            "Sampaikan argumen santun dan solutif Anda di kolom komentar! 👇\n\n"
                            "---\n"
                            "⚖️ Catatan Etika Berdiskusi:\n"
                            "Mari jaga kolom komentar tetap santun, berimbang, dan saling menghargai demi ruang dialog publik yang sehat. 🤝"
                        )
                try:
                    post_first_comment(post_id, comment_body, page_token)
                except Exception as e_comm:
                    print(f"[!] Gagal kirim first comment: {e_comm}")

            return True
    except urllib.error.HTTPError as e:
        err_msg = e.read().decode("utf-8")
        print(f"[!] Gagal posting ke Facebook: {err_msg}")
        return False
    except Exception as e:
        print(f"[!] Terjadi kesalahan jaringan: {e}")
        return False


if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser(description="Generator Postingan Facebook Paduka Sambas")
    parser.add_argument("--test-data", action="store_true", help="Uji pembuatan kartu berita berbasis data angka")
    parser.add_argument("--test-event", action="store_true", help="Uji pembuatan kartu berita berbasis peristiwa non-angka")
    parser.add_argument("--publish-test", action="store_true", help="Uji coba otomatis posting 1 berita ke Halaman Facebook")
    args = parser.parse_args()

    out_dir = "posts/facebook_drafts"
    os.makedirs(out_dir, exist_ok=True)

    if args.publish_test:
        print("[*] MEMULAI UJI COBA OTOMATIS POSTING 1 BERITA KE FACEBOOK PAGE...")
        img_file = os.path.join(out_dir, "draft_data_news.png")
        cap_file = os.path.join(out_dir, "draft_data_caption.txt")
        if not os.path.exists(img_file) or not os.path.exists(cap_file):
            generate_facebook_news_card(SAMPLE_DATA_NEWS, img_file)
            with open(cap_file, "w", encoding="utf-8") as f:
                f.write(generate_facebook_caption(SAMPLE_DATA_NEWS))

        with open(cap_file, "r", encoding="utf-8") as f:
            caption_text = f.read()

        publish_to_facebook(img_file, caption_text)

    elif args.test_event:
        print("[*] Menjalankan uji coba: Berita Peristiwa Non-Angka...")
        img_file = generate_facebook_news_card(SAMPLE_EVENT_NEWS, os.path.join(out_dir, "draft_event_news.png"))
        caption = generate_facebook_caption(SAMPLE_EVENT_NEWS)
        with open(os.path.join(out_dir, "draft_event_caption.txt"), "w", encoding="utf-8") as f:
            f.write(caption)
        print(f"[+] Draf Berita Peristiwa selesai dibuat di: {out_dir}")
        print("\n--- CONTOH CAPTION ---")
        print(caption)

    else:
        # Default: Uji coba Berita Data Angka
        print("[*] Menjalankan uji coba: Berita Data Angka...")
        img_file = generate_facebook_news_card(SAMPLE_DATA_NEWS, os.path.join(out_dir, "draft_data_news.png"))
        caption = generate_facebook_caption(SAMPLE_DATA_NEWS)
        with open(os.path.join(out_dir, "draft_data_caption.txt"), "w", encoding="utf-8") as f:
            f.write(caption)
        print(f"[+] Draf Berita Data selesai dibuat di: {out_dir}")
        print("\n--- CONTOH CAPTION ---")
        print(caption)
