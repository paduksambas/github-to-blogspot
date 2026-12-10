#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Generator & Publisher Postingan Teks Diskusi Harian Facebook Page Paduka Sambas
=============================================================================
- Mengangkat isu berita terhangat hari ini dari katalog MD-V14.
- Dirancang khusus untuk memicu interaksi komentar netizen di jam istirahat.
- 100% Patuh Standar Komunitas Meta: Tanpa engagement-baiting murahan ("Ketik 1/Amin"),
  melainkan pertanyaan jurnalistik terbuka yang santun dan reflektif.
- Mempublikasikan status teks murni ke timeline Halaman Facebook via Meta Graph API POST /{page_id}/feed.
"""

import os
import sys
import json
import ssl
import random
import urllib.request
import urllib.parse
import urllib.error
from datetime import datetime, timezone, timedelta

def get_wib_now():
    return datetime.now(timezone(timedelta(hours=7)))

# Impor fungsi pengambil feed dan penyaring keamanan dari facebook_viral_publisher
try:
    from scripts.facebook_viral_publisher import (
        load_mdv14_feed_catalog,
        fetch_and_parse_feed,
        is_meta_compliant,
        calculate_virality_score,
        load_all_facebook_published_history,
        is_duplicate_news,
        sanitize_caption_anti_clickbait
    )
except ImportError:
    from facebook_viral_publisher import (
        load_mdv14_feed_catalog,
        fetch_and_parse_feed,
        is_meta_compliant,
        calculate_virality_score,
        load_all_facebook_published_history,
        is_duplicate_news,
        sanitize_caption_anti_clickbait
    )

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SSL_CONTEXT = ssl.create_default_context()
SSL_CONTEXT.check_hostname = False
SSL_CONTEXT.verify_mode = ssl.CERT_NONE

TEXT_HISTORY_FILE = os.path.join(REPO_ROOT, "facebook_text_history.json")


def load_text_history():
    if os.path.exists(TEXT_HISTORY_FILE):
        try:
            with open(TEXT_HISTORY_FILE, "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception:
            return []
    return []


def save_text_history(entry):
    history = load_text_history()
    history.append(entry)
    if len(history) > 200:
        history = history[-200:]
    with open(TEXT_HISTORY_FILE, "w", encoding="utf-8") as f:
        json.dump(history, f, indent=2, ensure_ascii=False)
    print(f"[+] Riwayat postingan teks diperbarui: {len(history)} entri.")


def generate_discussion_prompt_with_gemini(article, gemini_api_key=None):
    """
    Menggunakan Gemini AI untuk menyusun postingan teks diskusi Facebook
    yang cerdas, santun, dan sangat memicu respons netizen.
    """
    title = article["title"]
    summary = article.get("summary", "")
    source = article.get("source_name", "Media Nasional")

    # Fallback template cerdas jika API tidak tersedia
    t_lower = title.lower()
    if any(k in t_lower for k in ["gadget", "smartphone", "iphone", "samsung", "xiaomi", "ai", "laptop", "review", "chip"]):
        fallback_templates = [
            f"📱 DISKUSI GADGET & TEKNO WARGA\n\nSedang ramai diperbincangkan: \"{title}\".\n\nMenimbang spesifikasi dan kisaran harga yang ditawarkan, menurut Anda apakah inovasi ini benar-benar 'worth it' untuk upgrade, atau perangkat generasi sebelumnya masih sangat memadai untuk kebutuhan harian?\n\nTulis pendapat dan pengalaman teknologi Anda di kolom komentar! 👇\n\n#PadukaSambas #GadgetReview #TeknologiID #DiskusiWarga",
            f"⚡ RUANG TEKNOLOGI & AI\n\nKabar terkini: \"{title}\".\n\nBagaimana Anda melihat pengaruh teknologi baru ini terhadap produktivitas kerja sehari-hari kita? Apakah inovasi ini mempermudah atau justru membuat kita semakin konsumtif?\n\nYuk berbagi pandangan cerdas di kolom komentar! 👇\n\n(Referensi: {source})\n\n#PadukaSambas #InovasiDigital #GadgetUpdate"
        ]
    elif any(k in t_lower for k in ["timnas", "bola", "sepak", "badminton", "motogp", "marquez", "pembalap", "rider", "balap", "f1", "juara", "garuda", "gol", "atlet", "turnamen", "skor", "tanding", "laga", "klasemen", "liga"]):
        fallback_templates = [
            f"⚽ TRIBUN DISKUSI OLAHRAGA\n\nKabar panas arena olahraga: \"{title}\".\n\nBagaimana analisis dan prediksi Anda mengenai dinamika ini? Apakah strategi yang diterapkan sudah tepat atau perlu ada evaluasi taktik mendasar demi hasil maksimal ke depan?\n\nSampaikan pendapat sportif Anda di kolom komentar! 👇\n\n#PadukaSambas #SepakBolaID #TimnasGaruda #KabarOlahraga",
            f"🏆 ARENA DISKUSI SUPORTER\n\nMenyimak peristiwa teranyar: \"{title}\".\n\nDari sudut pandang Anda sebagai pecinta olahraga, apa kunci terpenting yang harus dibenahi dari performa ini?\n\nMari berdiskusi santun dan sportif di bawah ya! 👇\n\n(Referensi: {source})\n\n#PadukaSambas #OlahragaUpdate #SuaraSuporter"
        ]
    else:
        fallback_templates = [
            f"📢 POLLING WARGA PADUKA SAMBAS\n\nMengenai isu: \"{title}\".\n\nBagaimana pandangan dan pengalaman pribadi Anda mengenai hal ini di lingkungan sekitar Anda? Apakah kebijakan atau kondisi ini sudah terasa dampaknya?\n\nTulis tanggapan santun dan pendapat Anda di kolom komentar! 👇\n\n#PadukaSambas #SuaraWarga #DiskusiPublik #KalbarHariIni",
            f"💬 RUANG DISKUSI WARGA\n\nSedang ramai diperbincangkan: {title}.\n\nJika melihat kondisi riil di lapangan saat ini, menurut Anda langkah apa yang paling tepat dan mendesak untuk dilakukan?\n\nMari berbagi sudut pandang santun di kolom komentar ya! 👇\n\n#PadukaSambas #KabarTerkini #OpiniWarga",
            f"☕ OBROLAN SIANG PADUKA SAMBAS\n\nSimak isu terkini: \"{title}\".\n\nBagaimana penilaian Anda mengenai peristiwa ini? Tulis pendapat Anda secara bijak di bawah ya!\n\n(Referensi: {source})\n\n#PadukaSambas #DiskusiHangat #KalbarUpdate"
        ]

    if not gemini_api_key:
        return random.choice(fallback_templates)

    api_key_clean = str(gemini_api_key).strip().strip('"\'')
    prompt = f"""Kamu adalah Manajer Komunitas Halaman Facebook Paduka Sambas.
Tugasmu adalah membuat 1 postingan status teks murni (tanpa gambar) untuk memicu ratusan komentar warga di jam istirahat.

Topik Berita:
Judul: {title}
Ringkasan: {summary}
Sumber: {source}

ATURAN KETAT META & KOMUNITAS:
1. DILARANG menggunakan engagement-bait murahan seperti: "Ketik 1", "Share jika setuju", "Komentar Amin", "Tag temanmu".
2. Buat pembuka dengan emoji menarik dan judul singkat sesuai topik (contoh: 📱 DISKUSI GADGET & TEKNO, ⚽ TRIBUN OLAHRAGA, ☕ OBROLAN SIANG WARGA, atau 💬 SUARA PUBLIK SAMBAS).
3. Rangkum inti isu dalam 1-2 kalimat padat yang mudah dipahami orang awam.
4. Buat 1-2 pertanyaan dilema dua sudut pandang (Threaded Debate Driver) yang membuat warga bersemangat merespons:
   - Jika OLAHRAGA: Pancing debat taktik pelatih, peluang juara, mental bertanding, atau evaluasi pemain.
   - Jika GADGET / AI / TEKNO: Pancing komparasi kebutuhan riil vs gengsi, harga vs fitur, atau efektivitas alat di pekerjaan harian.
   - Jika OTOMOTIF: Pancing komparasi efisiensi biaya, kenyamanan, atau keandalan kendaraan di rute harian.
   - Jika ISU DAERAH / NASIONAL: Tanyakan pengalaman nyata warga di lingkungan mereka.
5. Gunakan bahasa Indonesia yang santun, ramah, bersahabat, dan kental nuansa kebersamaan warga.
6. Sertakan atribusi sumber singkat dan 3-4 tagar di akhir.
7. Panjang teks: 3-5 paragraf pendek (sekitar 70-130 kata).

Kirim HANYA teks status siap posting tanpa tanda petik pembuka/penutup."""

    candidate_models = ["gemini-3.5-flash-lite", "gemini-3.1-flash-lite", "gemini-3.8-flash", "gemini-2.5-flash", "gemini-2.0-flash"]
    for model in candidate_models:
        endpoint = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent?key={api_key_clean}"
        payload = {
            "contents": [{"parts": [{"text": prompt}]}],
            "generationConfig": {"temperature": 0.4}
        }
        req = urllib.request.Request(
            endpoint,
            data=json.dumps(payload).encode("utf-8"),
            headers={"Content-Type": "application/json"},
            method="POST"
        )
        try:
            with urllib.request.urlopen(req, timeout=18, context=SSL_CONTEXT) as resp:
                resp_json = json.loads(resp.read().decode("utf-8"))
                text = resp_json["candidates"][0]["content"]["parts"][0]["text"].strip()
                if len(text) > 50:
                    print(f"[+] Teks diskusi AI Gemini ({model}) sukses disusun!")
                    return text
        except Exception:
            continue

    return random.choice(fallback_templates)


def publish_text_post_to_facebook(message, page_id=None, page_token=None):
    """Mempublikasikan postingan teks murni ke timeline Halaman Facebook via Graph API."""
    raw_page_id = page_id or os.environ.get("FB_PAGE_ID", "")
    raw_page_token = page_token or os.environ.get("FB_PAGE_ACCESS_TOKEN", "")

    page_id = str(raw_page_id).strip().strip('"\'')
    page_token = str(raw_page_token).strip().strip('"\'')

    if not page_id or not page_token:
        print("[!] Gagal: FB_PAGE_ID atau FB_PAGE_ACCESS_TOKEN belum disetel.")
        return False

    try:
        from scripts.fb_token_helper import resolve_page_access_token
    except ImportError:
        from fb_token_helper import resolve_page_access_token
    page_token = resolve_page_access_token(page_id, page_token)

    url = f"https://graph.facebook.com/v19.0/{page_id}/feed"
    payload = urllib.parse.urlencode({
        "message": message,
        "access_token": page_token
    }).encode("utf-8")

    req = urllib.request.Request(url, data=payload, method="POST")
    try:
        with urllib.request.urlopen(req, timeout=25, context=SSL_CONTEXT) as resp:
            data = json.loads(resp.read().decode("utf-8"))
            post_id = data.get("id")
            print(f"[+] BERHASIL! Status teks diskusi terbit di Facebook dengan Post ID: {post_id}")

            # First Comment Engagement Booster (100% Relevan dengan Isu Diskusi)
            if post_id:
                try:
                    try:
                        from first_comment_booster import generate_contextual_first_comment, post_first_comment_to_facebook
                    except ImportError:
                        from scripts.first_comment_booster import generate_contextual_first_comment, post_first_comment_to_facebook
                    article_stub = {"title": title, "summary": text_content, "source_name": "Paduka Sambas"}
                    first_comm = generate_contextual_first_comment(article_stub)
                    post_first_comment_to_facebook(post_id, first_comm, page_token)
                except Exception as ce:
                    print(f"[!] Gagal first comment diskusi: {ce}")

            return post_id
    except urllib.error.HTTPError as e:
        err_msg = e.read().decode("utf-8")
        print(f"[!] Gagal posting status teks ke Facebook: {err_msg}")
        return False
    except Exception as e:
        print(f"[!] Terjadi kesalahan jaringan: {e}")
        return False


def run_daily_text_publisher(dry_run=False, force=False):
    """Menjalankan siklus postingan teks diskusi harian."""
    print("\n" + "=" * 70)
    print("PADUKA SAMBAS — DAILY FACEBOOK TEXT DISCUSSION PUBLISHER")
    print(f"Waktu Eksekusi: {get_wib_now().strftime('%Y-%m-%d %H:%M:%S WIB')}")
    print("=" * 70)

    all_published_items = load_all_facebook_published_history()

    # 1. Muat artikel dari katalog MD-V14
    feed_catalog = load_mdv14_feed_catalog()
    enabled_feeds = [f for f in feed_catalog if f.get("enabled", True)]

    all_articles = []
    for f_info in enabled_feeds:
        articles = fetch_and_parse_feed(f_info)
        all_articles.extend(articles)

    if not all_articles:
        print("[!] Tidak ada artikel yang berhasil dimuat.")
        return False

    all_titles = [a["title"].strip().lower() for a in all_articles]
    text_history = load_text_history()

    # 2. Filter Multi-Layer Anti-Duplikasi & Kepatuhan Standar Komunitas
    candidates = []
    for item in all_articles:
        url = item.get("url", "")
        title = item.get("title", "")

        # 1. ATURAN MUTLAK ANTI-DUPLIKASI POSTINGAN TEKS:
        # Topik yang SUDAH PERNAH terbit sebagai Post Teks TIDAK BOLEH terbit ulang,
        # bahkan jika parameter force=True diaktifkan.
        is_text_dup, _ = is_duplicate_news(title, url, text_history)
        if is_text_dup:
            continue

        # 2. Pengecekan Lintas Format (Blogger, Reels, Story, Card):
        if not force:
            is_dup, _ = is_duplicate_news(title, url, all_published_items)
            if is_dup:
                continue

        is_safe, _ = is_meta_compliant(item)
        if not is_safe:
            continue

        score = calculate_virality_score(item, all_titles)
        item["score"] = score
        candidates.append(item)

    if not candidates:
        print("[*] Semua topik terbaru sudah pernah diangkat di pilar Facebook/Blogger. Berhenti demi mencegah duplikasi.")
        return True

    candidates.sort(key=lambda x: x["score"], reverse=True)
    chosen = candidates[0]

    print(f"[★] Topik Diskusi Terpilih: {chosen['title']} ({chosen['source_name']})")

    gemini_key = os.environ.get("GEMINI_API_KEY", "")
    message_text = sanitize_caption_anti_clickbait(generate_discussion_prompt_with_gemini(chosen, gemini_key))

    print("\n" + "=" * 50)
    print("PREVIEW TEKS STATUS DISKUSI:")
    print("=" * 50)
    print(message_text)
    print("=" * 50 + "\n")

    if dry_run:
        print("[*] Mode DRY-RUN aktif: Status teks berhasil dibuat tanpa diposting.")
        return True

    post_id = publish_text_post_to_facebook(message_text)
    if post_id:
        record = {
            "title": chosen["title"],
            "url": chosen["url"],
            "published_at": get_wib_now().strftime("%Y-%m-%d %H:%M:%S WIB"),
            "post_id": post_id,
            "type": "text_discussion"
        }
        save_text_history(record)
        return True
    return False


if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser(description="Facebook Daily Text Discussion Publisher")
    parser.add_argument("--dry-run", action="store_true", help="Uji coba pembuatan teks tanpa posting")
    parser.add_argument("--force", action="store_true", help="Abaikan riwayat pernah tayang")
    args = parser.parse_args()

    ok = run_daily_text_publisher(dry_run=args.dry_run, force=args.force)
    if not ok:
        sys.exit(1)
