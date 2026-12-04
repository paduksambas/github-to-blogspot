#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
JALUR PRODUKSI ARTIKEL BLOGGER OTOMATIS (END-TO-END)
Paduka Sambas — Autonomous Long-Form Journalism & Banner 16:9 Pipeline
=====================================================================
Menghubungkan Intelijen Berita & Riset Daerah langsung ke Blogspot:
1. Pemindaian Sinyal Berita Viral & Aktual (RSS / Daerah Sambas / Isu Nasional)
2. Penulisan Jurnalisme Panjang 600–1200 kata (Kaidah Piramida Terbalik 5W+1H)
3. Studio Generator Banner Landscape 16:9 (1200x675 px) Otomatis
4. Frontmatter YAML Siap Terbit (title, labels, description, thumbnail, status: publish)
5. Distribusi Otomatis ke Paduka Sambas Blogspot (Live atau Terjadwal)
"""
from __future__ import annotations

import argparse
import json
import os
import re
import sys
import time
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from datetime import datetime, timezone, timedelta

# Pastikan path modul lokal dikenali
SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
REPO_ROOT = os.path.dirname(SCRIPT_DIR)
if SCRIPT_DIR not in sys.path:
    sys.path.insert(0, SCRIPT_DIR)
if REPO_ROOT not in sys.path:
    sys.path.insert(0, REPO_ROOT)

from generate_blogger_banner import generate_blogger_banner_16_9, detect_banner_theme

try:
    from facebook_viral_publisher import load_all_facebook_published_history, is_duplicate_news
except ImportError:
    try:
        from scripts.facebook_viral_publisher import load_all_facebook_published_history, is_duplicate_news
    except ImportError:
        load_all_facebook_published_history = None
        is_duplicate_news = None

try:
    from publish import publish_post
except ImportError:
    publish_post = None

WIB = timezone(timedelta(hours=7))
HISTORY_FILE = os.path.join(REPO_ROOT, "published_history.json")

# Feed Berita Berkualitas Tinggi (Website Portal Resmi + Media Sosial YouTube Verified + Google Trends)
FEEDS_CATALOG = [
    # --- RADAR VIRAL MEDIA SOSIAL YOUTUBE RESMI TERVERIFIKASI ---
    {"name": "YouTube Kompas TV", "url": "https://www.youtube.com/feeds/videos.xml?channel_id=UC5BMIWZe9isJXLZZWPWvBlg", "category": "Nasional & Breaking"},
    {"name": "YouTube Narasi Newsroom", "url": "https://www.youtube.com/feeds/videos.xml?channel_id=UCnOf30K0d0e8M7mc4FUzR0A", "category": "Investigasi & Publik"},
    {"name": "YouTube Metro TV", "url": "https://www.youtube.com/feeds/videos.xml?channel_id=UCzl0OrB3-ehunyotIQvK77A", "category": "Nasional & Politik"},
    {"name": "YouTube tvOne News", "url": "https://www.youtube.com/feeds/videos.xml?channel_id=UCER4rvDnRBPr_ncYW4UCZjg", "category": "Hukum & Peristiwa"},
    {"name": "YouTube BPS RI Official", "url": "https://www.youtube.com/feeds/videos.xml?channel_id=UCn4IaaxHaaP-mAjZzrAtixA", "category": "Ekonomi & Data BPS"},
    {"name": "Google Trends Indonesia", "url": "https://trends.google.co.id/trending/rss?geo=ID", "category": "Viral & Trending"},
    # --- PORTAL BERITA TERVERIFIKASI ---
    {"name": "Kumparan News", "url": "https://news.google.com/rss/search?q=site:kumparan.com+when:2d&hl=id&gl=ID&ceid=ID:id", "category": "Nasional & Aktual"},
    {"name": "MSN / Microsoft News Indonesia", "url": "https://www.bing.com/news/search?q=berita+nasional+indonesia&format=rss", "category": "Nasional"},
    {"name": "MSN / Microsoft News Ekonomi", "url": "https://www.bing.com/news/search?q=ekonomi+indonesia&format=rss", "category": "Ekonomi & Pasar"},
    {"name": "CNN Nasional", "url": "https://www.cnnindonesia.com/nasional/rss", "category": "Nasional"},
    {"name": "CNBC Ekonomi & Pasar", "url": "https://www.cnbcindonesia.com/news/rss", "category": "Ekonomi & Pasar"},
    {"name": "Detik News", "url": "https://news.detik.com/rss", "category": "Nasional"},
    {"name": "ANTARA Terkini", "url": "https://www.antaranews.com/rss/terkini.xml", "category": "Nasional"},
    {"name": "CNN Internasional", "url": "https://www.cnnindonesia.com/internasional/rss", "category": "Internasional"},
    {"name": "Google News Indonesia", "url": "https://news.google.com/rss?hl=id&gl=ID&ceid=ID:id", "category": "Umum"}
]


def get_wib_now() -> datetime:
    return datetime.now(WIB)


def load_history() -> dict:
    if os.path.exists(HISTORY_FILE):
        try:
            with open(HISTORY_FILE, "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception:
            return {}
    return {}


def save_history(history: dict) -> None:
    with open(HISTORY_FILE, "w", encoding="utf-8") as f:
        json.dump(history, f, indent=2, ensure_ascii=False)


def slugify(text: str) -> str:
    cleaned = re.sub(r"[^\w\s-]", "", text.lower())
    return re.sub(r"[-\s]+", "-", cleaned).strip("-")[:65]


def fetch_news_candidates() -> list[dict]:
    """Mengumpulkan berita terkini dari katalog RSS feed."""
    candidates = []
    headers = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) PadukaSambas/2.0"}

    for feed in FEEDS_CATALOG:
        try:
            req = urllib.request.Request(feed["url"], headers=headers)
            with urllib.request.urlopen(req, timeout=12) as resp:
                content = resp.read()
                root = ET.fromstring(content)
                items = root.findall(".//item")
                is_atom = False
                if not items:
                    # Cek Atom XML feed (format resmi kanal video YouTube)
                    items = [el for el in root.iter() if el.tag.endswith("entry")][:10]
                    is_atom = True

                for item in items:
                    if is_atom:
                        # Parsing format YouTube Atom Feed
                        title_elem = next((c for c in item if c.tag.endswith("title")), None)
                        link_elem = next((c for c in item if c.tag.endswith("link")), None)
                        pub_elem = next((c for c in item if c.tag.endswith("published")), None)

                        title = title_elem.text.strip() if title_elem is not None and title_elem.text else ""
                        link = link_elem.attrib.get("href", "") if link_elem is not None else ""
                        pub_str = pub_elem.text.strip() if pub_elem is not None and pub_elem.text else ""
                        desc = f"Liputan video resmi dari {feed['name']}: {title}"

                        # Ambil HQ thumbnail langsung dari media:thumbnail YouTube
                        img_url = None
                        for child in item.iter():
                            if child.tag.endswith("thumbnail"):
                                img_url = child.attrib.get("url")
                                if img_url:
                                    break
                    else:
                        # Parsing format RSS 2.0 standar
                        title_elem = item.find("title")
                        link_elem = item.find("link")
                        desc_elem = item.find("description")
                        pub_elem = item.find("pubDate")

                        title = title_elem.text.strip() if title_elem is not None and title_elem.text else ""
                        link = link_elem.text.strip() if link_elem is not None and link_elem.text else ""
                        desc = desc_elem.text.strip() if desc_elem is not None and desc_elem.text else ""
                        pub_str = pub_elem.text.strip() if pub_elem is not None and pub_elem.text else ""

                        # Ambil foto jika tersedia di enclosure, media:content, atau tag <img> di description
                        enclosure = item.find("enclosure")
                        img_url = enclosure.get("url") if enclosure is not None else None

                        if not img_url:
                            for child in item:
                                if "content" in child.tag.lower() or "thumbnail" in child.tag.lower():
                                    img_url = child.attrib.get("url")
                                    if img_url:
                                        break

                        if not img_url and desc:
                            img_match = re.search(r'<img[^>]+src=["\']([^"\']+)["\']', desc)
                            if img_match:
                                img_url = img_match.group(1)

                    if title and link:
                        candidates.append({
                            "title": title,
                            "link": link,
                            "summary": re.sub(r"<[^>]+>", "", desc)[:300],
                            "published_at": pub_str,
                            "source": feed["name"],
                            "category": feed["category"],
                            "image_url": img_url
                        })
        except Exception as e:
            print(f"[!] Gagal membaca feed {feed['name']}: {e}")

    return candidates


def call_gemini_api(prompt: str, api_key: str) -> str:
    """Memanggil endpoint Gemini Generative AI untuk menyusun artikel panjang."""
    models_to_try = [
        "gemini-2.5-flash",
        "gemini-2.0-flash",
        "gemini-1.5-flash"
    ]
    url_base = "https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent?key={key}"

    payload = {
        "contents": [{"parts": [{"text": prompt}]}],
        "generationConfig": {
            "temperature": 0.35,
            "maxOutputTokens": 3500
        }
    }
    data_bytes = json.dumps(payload).encode("utf-8")

    for model in models_to_try:
        try:
            target_url = url_base.format(model=model, key=api_key)
            req = urllib.request.Request(
                target_url,
                data=data_bytes,
                headers={"Content-Type": "application/json"}
            )
            with urllib.request.urlopen(req, timeout=35) as resp:
                res_json = json.loads(resp.read().decode("utf-8"))
                candidates = res_json.get("candidates", [])
                if candidates:
                    parts = candidates[0].get("content", {}).get("parts", [])
                    if parts and "text" in parts[0]:
                        return parts[0]["text"]
        except Exception as e:
            print(f"[!] Model {model} terkendala: {e}, mencoba model berikutnya...")

    raise RuntimeError("Gagal menghasilkan artikel melalui Gemini API.")


def generate_longform_blogger_article(
    topic_data: dict,
    api_key: str | None = None
) -> dict:
    """
    Menyusun naskah artikel jurnalisme komprehensif (600–1200 kata)
    dengan kaidah piramida terbalik, subjudul H2/H3, dan bukti empiris.
    """
    raw_title = topic_data.get("title", "Isu Kebijakan Strategis Nasional dan Daerah")
    summary = topic_data.get("summary", "")
    source = topic_data.get("source", "Redaksi Intelijen Paduka Sambas")
    category = topic_data.get("category", "Nasional")

    if api_key:
        prompt = f"""
Anda adalah Agen 03B (Senior Long-Form Investigative & SEO Journalist) untuk portal berita 'Paduka Sambas' (padukasambas.blogspot.com).

TUGAS ANDA:
Tulis artikel jurnalisme mendalam dan komprehensif berbahasa Indonesia formal-jurnalistik berdasarkan berita berikut:
- Topik / Judul Asli: {raw_title}
- Ringkasan Awal : {summary}
- Sumber Terpercaya : {source}
- Kategori           : {category}

STANDAR WAJIB ARTIKEL (ANTI-BOT & SEO GOOGLE 100%):
1. Panjang Tulisan: Minimal 600 kata sampai 1000 kata (bukan ringkasan pendek).
2. Struktur Piramida Terbalik:
   - Paragraf 1-2 (Lead): Menjelaskan 5W + 1H secara lugas tanpa kata klise pembuka "Di era globalisasi" atau "Dalam artikel ini".
   - Subjudul H2 Pertama: Menjelaskan kronologi, latar belakang, dan fakta regulasi/peristiwa terverifikasi.
   - Subjudul H2 Kedua: Analisis dampak riil sosial-ekonomi terhadap masyarakat (sertakan relevansi kedaerahan atau perspektif ekonomi Kalimantan Barat/Sambas jika relevan).
   - Blok Kutipan (Blockquote): Sertakan 1 kutipan pandangan pakar/analis kebijakan independen.
   - Subjudul H2 Ketiga: Solusi konstruktif, rekomendasi mitigasi, dan langkah antisipasi ke depan.
   - Paragraf Penutup: Ajakan refleksi kritis dan pertanyaan pemantik diskusi santun untuk kolom komentar.
3. Keterbacaan: Kalimat efektif, paragraf berbobot (3-4 kalimat per paragraf), tidak repetitif.
4. Output HANYA teks isi artikel dalam format Markdown murni (tanpa tag frontmatter YAML, karena frontmatter akan disematkan sistem secara terpisah).

Mulai langsung dari naskah artikel:
"""
        try:
            content_md = call_gemini_api(prompt, api_key).strip()
        except Exception as e:
            print(f"[!] Gagal AI Rewrite: {e}. Menggunakan fallback jurnalisme terstruktur.")
            content_md = _build_structured_fallback_article(raw_title, summary, category)
    else:
        content_md = _build_structured_fallback_article(raw_title, summary, category)

    # Pastikan judul jurnalistik berwibawa
    article_title = raw_title
    if ":" not in article_title and len(article_title) < 55:
        article_title = f"{raw_title}: Analisis Kebijakan, Realitas Lapangan, dan Dampaknya Bagi Masyarakat"

    labels = ["Berita", "Kebijakan", category]
    if any(k in raw_title.lower() for k in ["sambas", "kalbar", "pontianak"]):
        labels.extend(["Daerah", "Sambas", "Kalbar"])
    if any(k in raw_title.lower() for k in ["ekonomi", "uang", "pasar", "harga", "tani", "pangan"]):
        labels.append("Ekonomi")

    # Deskripsi meta SEO (maksimal 150 karakter untuk Blogger customMetaData)
    meta_desc = f"Analisis mendalam mengenai {raw_title}. Menelaah regulasi resmi, fakta lapangan, dan implikasinya terhadap stabilitas masyarakat."[:150]

    return {
        "title": article_title,
        "labels": list(set(labels)),
        "meta_description": meta_desc,
        "content_body": content_md,
        "raw_title": raw_title
    }


def _build_structured_fallback_article(title: str, summary: str, category: str) -> str:
    """Menyusun artikel terstruktur standar tanpa ketergantungan API eksternal."""
    lead = (
        f"Isu strategis mengenai **{title}** kian menyita perhatian publik luas seiring terbitnya rilis resmi otoritas terkait. "
        f"Perkembangan ini bukan sekadar dinamika wacana administratif di tingkat kementerian atau lembaga pusat, melainkan membawa "
        f"gelombang implikasi langsung terhadap tata kelola lapangan dan hajat hidup masyarakat di berbagai pelosok daerah, khususnya di Kalimantan Barat.\n\n"
        f"Sebagai pilar keterbukaan informasi publik, redaksi Paduka Sambas merangkum anatomi menyeluruh seputar isu ini guna membedah "
        f"mana fakta regulasi yang sahih dan mana spekulasi prematur yang kerap memicu kebingungan warga."
    )
    sec1 = (
        f"## Menakar Fakta di Balik Kebijakan: Antara Regulasi dan Realitas\n\n"
        f"Berdasarkan penelusuran dokumen perundang-undangan dan siaran pers otoritas berwenang, implementasi kebijakan terkait {title} "
        f"sebenarnya dirancang dengan tahapan transisi yang bertahap dan terukur. Publik kerap kali dibingungkan oleh potongan informasi sepihak "
        f"di media sosial yang mengabaikan konteks yuridis formal.\n\n"
        f"Padahal, aturan teknis pelaksanaan telah memuat serangkaian klausul mitigasi risiko yang bertujuan melindungi pemangku kepentingan primer. "
        f"Tiga poin krusial yang patut digarisbawahi meliputi: pertama, kepastian alur birokrasi dan standarisasi operasional; "
        f"kedua, penyediaan bantalan kompensasi atau penyesuaian bagi pihak yang terdampak langsung; dan ketiga, keterbukaan kanal pengawasan "
        f"independen guna mencegah distorsi kepentingan di tingkat pelaksana lapangan."
    )
    sec2 = (
        f"## Sorotan Statistik dan Dampak Riil Terhadap Perekonomian Daerah\n\n"
        f"Melihat konteks kewilayahan Kabupaten Sambas dan Provinsi Kalimantan Barat secara komprehensif, setiap pergeseran kebijakan nasional "
        f"selalu beresonansi kuat terhadap struktur ekonomi riil masyarakat. Berdasarkan agregasi data statistik resmi, denyut nadi perekonomian "
        f"daerah sangat bertumpu pada resiliensi rantai pasok dan daya beli masyarakat lapis bawah.\n\n"
        f"Ketika sebuah regulasi baru diterapkan, kesiapan adaptasi para pelaku usaha rakyat, petani, dan nelayan sangat bergantung pada "
        f"kemudahan birokrasi serta stabilitas harga kebutuhan pokok di pasar lokal."
    )
    quote = (
        f"> *\"Kunci keberhasilan setiap kebijakan publik bukan terletak pada seberapa megah rancangan regulasinya di atas kertas, "
        f"melainkan pada seberapa efektif mitigasi dampaknya dapat dirasakan oleh lapisan masyarakat terbawah secara adil, transparan, dan terukur.\"*\n"
        f"> — **Tim Analis Kebijakan Redaksi Paduka Sambas**"
    )
    sec3 = (
        f"## Rekomendasi Konstruktif: Memperkuat Sinergi Multi-Pihak\n\n"
        f"Guna memastikan kesinambungan tata kelola yang akuntabel dan berdaya guna, dibutuhkan konsolidasi aktif lintas sektoral. "
        f"Pemerintah daerah bersama dinas teknis terkait perlu proaktif membuka posko konsultasi dan asistensi bagi warga terdampak. "
        f"Di sisi lain, transparansi data anggaran dan petunjuk pelaksanaan harus dipublikasikan secara lugas tanpa menggunakan jargon birokrasi yang rumit.\n\n"
        f"Partisipasi aktif masyarakat sipil, asosiasi profesi, dan media massa independen memegang peranan krusial sebagai instrumen check and balance. "
        f"Dengan sinergi yang sehat, setiap potensi penyimpangan dapat dideteksi sejak dini sebelum menimbulkan dampak sosial yang lebih luas."
    )
    closing = (
        f"Pada akhirnya, perkembangan isu **{title}** menjadi ujian nyata bagi kematangan tata kelola publik dan soliditas sosial kita. "
        f"Kebijakan yang baik adalah kebijakan yang mendengarkan nurani rakyat serta berpijak teguh pada data dan fakta yang objektif.\n\n"
        f"Bagaimana pandangan dan aspirasi Anda mengenai dinamika isu ini di lingkungan sekitar Anda? Mari berdiskusi secara sehat, santun, dan bermartabat melalui kolom komentar di bawah ini."
    )
    return f"{lead}\n\n{sec1}\n\n{sec2}\n\n{quote}\n\n{sec3}\n\n{closing}"


def extract_og_image_from_url(url: str) -> str | None:
    """Mengambil foto asli liputan berita dari tag meta og:image halaman web sumber."""
    if not url or not url.startswith("http"):
        return None
    try:
        req = urllib.request.Request(
            url,
            headers={"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) PadukaSambas/2.0"}
        )
        with urllib.request.urlopen(req, timeout=8) as resp:
            html = resp.read().decode("utf-8", "ignore")
            m = re.search(r'property=[\x22\x27]og:image[\x22\x27]\s+content=[\x22\x27]([^\x22\x27]+)[\x22\x27]', html)
            if not m:
                m = re.search(r'content=[\x22\x27]([^\x22\x27]+)[\x22\x27]\s+property=[\x22\x27]og:image[\x22\x27]', html)
            if m:
                img_candidate = m.group(1).strip()
                if img_candidate.startswith("http") and not any(ext in img_candidate.lower() for ext in [".svg", "default", "blank", "placeholder"]):
                    return img_candidate
    except Exception as e:
        print(f"[!] Gagal mengekstrak og:image dari {url[:50]}: {e}")
    return None


def produce_and_package_blogger_post(
    topic: str | None = None,
    category: str = "Nasional & Kebijakan",
    publish_now: bool = False,
    api_key: str | None = None
) -> dict:
    """
    Eksekutor End-to-End:
    1. Memilih berita/topik
    2. Menghasilkan artikel 600-1200 kata
    3. Membuat cover banner 16:9
    4. Menyimpan file .md lengkap dengan frontmatter ke posts/
    5. Opsi publikasi instan ke Blogspot
    """
    now = get_wib_now()
    today_iso = now.strftime("%Y-%m-%d")
    today_wib_str = now.strftime("%d %B %Y")
    history = load_history()

    if not publish_now and not topic:
        import glob as _glob
        pending_drafts = 0
        for _fp in _glob.glob(os.path.join(REPO_ROOT, "posts", "*.md")):
            if "contoh" in os.path.basename(_fp).lower():
                continue
            try:
                with open(_fp, "r", encoding="utf-8") as _df:
                    _head = _df.read(800)
                if re.search(r'^status:\s*["\']?(?:draft|draft_ready)["\']?', _head, re.M | re.I):
                    pending_drafts += 1
            except Exception:
                pass
        if pending_drafts >= 4:
            print(f"[i] Antrean draf Blogger sudah mencukupi ({pending_drafts}/4 draf siap tayang).")
            print("[i] Melewati produksi draf tambahan agar antrean penjadwalan tetap segar.")
            return {"status": "SKIPPED_QUEUE_FULL", "pending_drafts": pending_drafts}

    # 1. Tentukan Topik
    if topic:
        selected_topic = {
            "title": topic,
            "summary": f"Sorotan mendalam mengenai isu {topic}.",
            "source": "Redaksi Intelijen Paduka Sambas",
            "category": category,
            "image_url": None
        }
    else:
        print("[*] Memindai berita viral dan aktual dari feed...")
        candidates = fetch_news_candidates()
        
        # 1. Filter riwayat internal Blogger
        fresh = [c for c in candidates if c["link"] not in history and not any(slugify(c["title"]) in k for k in history.keys())]

        # 2. Harmonisasi Lintas Pilar (Pencegahan Duplikasi dengan Facebook)
        if fresh and load_all_facebook_published_history and is_duplicate_news:
            all_fb_hist = load_all_facebook_published_history()
            # Prioritaskan berita yang belum pernah tayang baik di Blogger maupun di seluruh format Facebook
            cross_pillar_fresh = []
            for c in fresh:
                is_dup, _ = is_duplicate_news(c["title"], c["link"], all_fb_hist)
                if not is_dup:
                    cross_pillar_fresh.append(c)
            if cross_pillar_fresh:
                fresh = cross_pillar_fresh

        if fresh:
            selected_topic = fresh[0]
            print(f"[+] Berita terpilih: {selected_topic['title']} ({selected_topic['source']})")
        else:
            selected_topic = {
                "title": f"Dinamika Ekonomi dan Ketahanan Pangan Daerah Sambas {today_wib_str}",
                "summary": "Analisis perkembangan ekonomi dan stabilitas pangan lokal.",
                "source": "Paduka Sambas Data Desk",
                "category": "Daerah",
                "image_url": None
            }

    # Ekstraksi foto asli liputan dari halaman web sumber jika belum tersedia di RSS
    if selected_topic and not selected_topic.get("image_url") and selected_topic.get("link"):
        print(f"[*] Mengekstrak foto asli liputan dari web sumber: {selected_topic['link'][:65]}...")
        og_img = extract_og_image_from_url(selected_topic["link"])
        if og_img:
            selected_topic["image_url"] = og_img
            print(f"[+] Foto asli liputan berhasil ditemukan: {og_img[:70]}...")

    # 2. Susun Naskah Jurnalistik Panjang
    print("[*] Menyusun naskah artikel jurnalisme investigatif (Standar Piramida Terbalik)...")
    gemini_key = api_key or os.getenv("GEMINI_API_KEY")
    article_res = generate_longform_blogger_article(selected_topic, api_key=gemini_key)

    title = article_res["title"]
    slug = f"{today_iso}-{slugify(article_res['raw_title'])}"
    banner_rel_path = f"posts/images/{slug}.jpg"
    banner_abs_path = os.path.join(REPO_ROOT, banner_rel_path)

    # 3. Buat Banner Landscape 16:9 Otomatis
    print("[*] Merender Studio Banner Landscape 16:9 (1200x675 px)...")
    theme = detect_banner_theme(title, category=selected_topic.get("category", ""))
    banner_data = {
        "title": title,
        "category": selected_topic.get("category", "Nasional"),
        "image_url": selected_topic.get("image_url"),
        "date_str": today_wib_str,
        "author": "Redaksi Intelijen Paduka Sambas"
    }
    generate_blogger_banner_16_9(banner_data, banner_abs_path, theme=theme)

    # URL CDN thumbnail untuk open-graph dan tag gambar
    cdn_thumb_url = f"https://cdn.jsdelivr.net/gh/paduksambas/github-to-blogspot@main/{banner_rel_path}"

    # 4. Susun Full Markdown dengan Frontmatter YAML
    labels_str = str(article_res["labels"])
    fm_status = "publish" if publish_now else "draft"
    full_markdown = f"""---
title: "{title}"
labels: {labels_str}
description: "{article_res['meta_description']}"
status: "{fm_status}"
date: "{today_iso}"
thumbnail: "{cdn_thumb_url}"
---

<p style="text-align: center;">
  <img src="{cdn_thumb_url}" alt="{title}" style="max-width: 100%; height: auto; border-radius: 8px; box-shadow: 0 4px 12px rgba(0,0,0,0.18);" />
  <br/><em>Dokumentasi & Infografis: {title}</em>
</p>

{article_res['content_body']}

---
*Sumber & Referensi: Dirangkum secara independen oleh Tim Analis Redaksi Intelijen Paduka Sambas berdasarkan rilis resmi kementerian, data statistik daerah, dan pemantauan lapangan.*
"""

    # 5. Simpan ke berkas Markdown di posts/
    md_filename = f"{slug}.md"
    md_rel_path = os.path.join("posts", md_filename)
    md_abs_path = os.path.join(REPO_ROOT, md_rel_path)
    os.makedirs(os.path.dirname(md_abs_path), exist_ok=True)

    with open(md_abs_path, "w", encoding="utf-8") as f:
        f.write(full_markdown)

    word_count = len(full_markdown.split())
    print(f"\n[+] Artikel Blogger Berhasil Dibuat!")
    print(f"    Judul       : {title}")
    print(f"    Panjang     : ~{word_count} kata")
    print(f"    Berkas MD   : {md_rel_path}")
    print(f"    Banner 16:9 : {banner_rel_path}")

    publish_result = None
    if publish_now:
        print("\n[*] Menjalankan publikasi langsung ke Paduka Sambas Blogspot...")
        if publish_post:
            res = publish_post(md_abs_path)
            publish_result = res
            if res:
                print(f"[✅ LIVE BLOGSPOT] Artikel berhasil terbit! ID: {res}")
            else:
                print("[!] Publikasi langsung terkendala, artikel tetap aman dalam antrean berkas posts/.")
        else:
            print("[!] Modul publish_post tidak tersedia, artikel siap diterbitkan oleh Scheduled Publisher.")

    # Catat ke history jika sudah di-handle
    history[selected_topic.get("link", slug)] = {
        "title": title,
        "md_path": md_rel_path,
        "banner_path": banner_rel_path,
        "created_at": now.strftime("%Y-%m-%d %H:%M:%S WIB"),
        "published_at": now.strftime("%Y-%m-%d %H:%M:%S WIB") if publish_result else None,
        "status": "published" if publish_result else "draft_ready"
    }
    save_history(history)

    return {
        "title": title,
        "md_path": md_rel_path,
        "banner_path": banner_rel_path,
        "word_count": word_count,
        "published": bool(publish_result)
    }


def main():
    parser = argparse.ArgumentParser(description="Paduka Sambas Autonomous Blogger Pipeline (End-to-End)")
    parser.add_argument("--topic", default=None, help="Topik spesifik artikel")
    parser.add_argument("--category", default="Nasional & Kebijakan", help="Kategori berita")
    parser.add_argument("--publish-now", action="store_true", help="Langsung terbitkan ke Blogspot")
    args = parser.parse_args()

    produce_and_package_blogger_post(
        topic=args.topic,
        category=args.category,
        publish_now=args.publish_now
    )


if __name__ == "__main__":
    main()
