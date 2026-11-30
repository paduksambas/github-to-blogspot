#!/usr/bin/env python3
"""
PADUKA SAMBAS — FIRST COMMENT ENGAGEMENT BOOSTER (ALGORITHM ACCELERATOR)
Modul Cerdas Pemicu Komentar Pertama yang 100% RELEVAN DENGAN KONTEN (Anti-Melenceng)
dan Jembatan Trafik Organik ke Portal Blogspot Paduka Sambas.

Fungsi Utama:
1. Menghasilkan pertanyaan diskusi/debat dua arah yang secara spesifik mengikat isu berita (bukan generik).
2. Mencari atau mencocokkan tautan artikel / arsip topik terkait di https://padukasambas.blogspot.com/
3. Mematuhi 100% Standar Komunitas Meta (Bebas Engagement-Bait, Ramah Rekomendasi Algoritma).
"""
import os
import sys
import json
import re
import ssl
import urllib.request
import urllib.parse
from typing import Optional, Dict, Any, Tuple

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SSL_CONTEXT = ssl.create_default_context()
SSL_CONTEXT.check_hostname = False
SSL_CONTEXT.verify_mode = ssl.CERT_NONE


def find_most_relevant_blogspot_link(article_title: str) -> str:
    """
    Mencari tautan Blogspot yang paling relevan dengan judul berita.
    1. Mencari di published_history.json (artikel yang sudah terbit).
    2. Jika tidak ada yang cocok sempurna, buat tautan pencarian topik spesifik di Blogspot.
    """
    history_file = os.path.join(REPO_ROOT, "published_history.json")
    best_match_url = None
    highest_jaccard = 0.0

    # Stopwords sederhana Bahasa Indonesia & kata penghubung umum
    stopwords = {
        "dan", "di", "ke", "dari", "yang", "untuk", "pada", "adalah", "ini", "itu", 
        "atau", "dengan", "oleh", "saat", "soal", "usai", "bisa", "akan", "telah",
        "ada", "tak", "tidak", "jadi", "juga", "pakai", "demi", "masih", "dalam",
        "para", "nomor", "lebih", "hari", "baru", "bukan"
    }

    # Ambil kata-kata penting sesuai urutan asli judul berita (bukan set acak)
    raw_tokens = re.findall(r"\b[a-zA-Z0-9]{3,}\b", article_title)
    title_words_ordered = [w for w in raw_tokens if w.lower() not in stopwords]
    title_words_set = set(w.lower() for w in title_words_ordered)

    if os.path.exists(history_file) and title_words_set:
        try:
            with open(history_file, "r", encoding="utf-8") as f:
                b_items = json.load(f)
                if isinstance(b_items, dict):
                    for k, v in b_items.items():
                        if not isinstance(v, dict):
                            continue
                        b_url = v.get("blogger_url")
                        b_title = v.get("title") or v.get("published_title") or ""
                        if b_url and b_title:
                            b_words = set(re.findall(r"\b[a-zA-Z0-9]{3,}\b", b_title.lower())) - stopwords
                            if b_words:
                                intersection = len(title_words_set & b_words)
                                union = len(title_words_set | b_words)
                                sim = intersection / union if union > 0 else 0
                                if sim > highest_jaccard:
                                    highest_jaccard = sim
                                    best_match_url = b_url
        except Exception:
            pass

    # Jika kemiripan kata kunci >= 25%, gunakan tautan artikel langsung
    if best_match_url and highest_jaccard >= 0.25:
        return best_match_url

    # Fallback: Buat tautan pencarian kata kunci terpenting sesuai urutan aslinya
    if title_words_ordered:
        search_query = " ".join(title_words_ordered[:3])
        encoded_q = urllib.parse.quote_plus(search_query)
        return f"https://padukasambas.blogspot.com/search?q={encoded_q}"

    return "https://padukasambas.blogspot.com/"


def generate_fallback_contextual_comment(title: str, summary: str, theme: str = "breaking") -> str:
    """
    Menyusun komentar redaksi kontekstual yang 100% alami tanpa struktur template
    dan tanpa pembuka/penutup kaku jika Gemini API sedang tidak aktif.
    """
    title_lower = title.lower()

    if any(k in title_lower for k in ["dituntut", "vonis", "hukuman", "bui", "penjara", "denda"]):
        return (
            "Tuntutan hukum dalam perkara ini menjadi salah satu babak krusial yang paling disorot masyarakat, "
            "terutama mengenai seberapa efektif sanksi pidana dan pemulihan kerugian negara dalam memberikan efek jera. "
            "Menurut Anda, apakah bobot tuntutan jaksa ini sudah proporsional mencerminkan rasa keadilan publik, "
            "atau ada aspek pertanggungjawaban lain yang semestinya diusut lebih jauh?"
        )
    elif theme == "daerah" or any(k in title_lower for k in ["sambas", "kalbar", "pontianak", "singkawang"]):
        return (
            "Langkah hilirisasi dan dinamika kebijakan daerah seperti ini bersentuhan langsung dengan denyut ekonomi warga "
            "serta kepastian usaha para pelaku di tingkat tapak. Dari pengamatan rekan-rekan yang berada di lapangan, "
            "kendala apa yang paling mendesak untuk dibenahi agar manfaatnya benar-benar dirasakan masyarakat secara luas?"
        )
    elif theme == "justice" or any(k in title_lower for k in ["hukum", "polri", "kpk", "korupsi", "sidang", "tersangka", "tahanan", "kasus"]):
        return (
            "Proses hukum dalam penanganan perkara ini menarik perhatian publik luas karena menyangkut konsistensi penegakan aturan "
            "serta komitmen transparansi aparat. Menurut pengamatan Anda, apakah langkah penanganan yang berjalan saat ini "
            "sudah berada di jalur yang tepat dan adil bagi semua pihak?"
        )
    elif theme == "finance" or any(k in title_lower for k in ["ekonomi", "apbn", "rupiah", "pasar", "harga", "subsidi", "pajak", "investasi", "inflasi"]):
        return (
            "Dinamika ekonomi dan penyesuaian pasar ini menjadi faktor penting yang memengaruhi daya beli masyarakat "
            "serta ketahanan sektor riil. Bagaimana Anda melihat dampak kebijakan ini terhadap perputaran roda usaha kecil "
            "dan pengeluaran rumah tangga sehari-hari?"
        )
    elif theme == "tech" or any(k in title_lower for k in ["ai", "teknologi", "sains", "digital", "data", "siber"]):
        return (
            "Percepatan inovasi teknologi digital ini membuka peluang efisiensi besar sekaligus menuntut kesiapan regulasi "
            "dan perlindungan data publik. Menurut pandangan Anda, sektor apa yang paling mendesak untuk segera beradaptasi "
            "dengan perkembangan ini?"
        )
    else:
        return (
            "Perkembangan kabar ini menjadi perbincangan hangat publik karena membawa pengaruh signifikan bagi kepentingan masyarakat luas. "
            "Menimbang beragam sudut pandang yang ada, bagaimana Anda melihat arah penyelesaian terbaik untuk persoalan ini ke depan?"
        )


def generate_contextual_first_comment(
    article: Dict[str, Any],
    card_data: Optional[Dict[str, Any]] = None,
    gemini_api_key: Optional[str] = None
) -> str:
    """
    Menyusun naskah First Comment yang 100% spesifik, relevan, alami, dan bebas template.
    1. Mengutamakan first_comment organik dari hasil kurasi Gemini AI jika tersedia.
    2. Jika belum ada, memanggil Gemini AI dengan prompt jurnalistik alami (anti-template).
    3. Jika offline, menggunakan fallback kontekstual alami tanpa boilerplate kaku.
    """
    title = article.get("title", "").strip()
    summary = article.get("summary", "").strip()
    source = article.get("source_name", "Media Terverifikasi")
    theme = (card_data.get("theme") if card_data else None) or "breaking"

    # 1. Cek apakah card_data dari Gemini sudah menghasilkan first_comment organik yang alami
    if card_data and card_data.get("first_comment"):
        c = str(card_data["first_comment"]).strip()
        # Pastikan tidak mengandung template boilerplate
        if len(c) > 40 and not any(k in c.lower() for k in ["ruang diskusi", "catatan etika", "peristiwa ini"]):
            return c

    # 2. Jika belum ada, coba panggil Gemini AI dengan prompt jurnalistik organik
    api_key_clean = str(gemini_api_key or os.environ.get("GEMINI_API_KEY", "")).strip().strip('"\'')
    if api_key_clean:
        prompt = f"""Kamu adalah jurnalis dan pengelola komunitas Halaman Facebook Paduka Sambas.
Tugasmu: Tulis 1 komentar pertama yang 100% ALAMI, ORGANIK, dan SEPENUHNYA MEMBAHAS ISI BERITA INI.

Judul Berita: {title}
Sumber: {source}
Isi/Ringkasan: {summary[:500]}

ATURAN SANGAT KETAT (ANTI-TEMPLATE):
1. DILARANG MENGGUNAKAN TEMPLATE APAPUN.
2. DILARANG memakai pembuka seperti 'Ruang Diskusi', 'Catatan Redaksi', 'Halo Sahabat', atau emoji framing kaku.
3. DILARANG memakai penutup boilerplate kaku seperti 'Mari jaga kolom komentar...', 'Catatan Etika...', atau 'Hindari ujaran kebencian...'.
4. DILARANG mengutip ulang judul berita di dalam tanda kutip ("...").
5. DILARANG mencantumkan tautan/link apapun.
6. STRUKTUR ALAMI:
   - Kalimat 1-2: Ulas cerdas fakta menarik atau tokoh/persoalan spesifik dari berita (sebut langsung nama tokoh, instansi, atau pokok sengketanya secara mengalir).
   - Kalimat 3-4: Ajukan pertanyaan terbuka yang tajam dan memancing warganet berdiskusi dari 2 sudut pandang berbeda.
7. GAYA BAHASA: Santai, cerdas, berwibawa, seperti seorang jurnalis senior yang membuka obrolan santun di warung kopi digital.

Balas HANYA dengan teks komentar tersebut, tanpa pengantar, tanpa tanda kutip."""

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
                with urllib.request.urlopen(req, timeout=12, context=SSL_CONTEXT) as resp:
                    resp_json = json.loads(resp.read().decode("utf-8"))
                    cand_text = resp_json["candidates"][0]["content"]["parts"][0]["text"].strip()
                    cand_clean = cand_text.strip('"\'')
                    if len(cand_clean) > 30 and not any(k in cand_clean.lower() for k in ["ruang diskusi", "catatan etika"]):
                        return cand_clean
            except Exception:
                continue

    # 3. Fallback cerdas tanpa template kaku
    return generate_fallback_contextual_comment(title, summary, theme)


def post_first_comment_to_facebook(post_id: str, comment_text: str, page_token: str) -> bool:
    """
    Mengirim komentar pertama ke postingan Facebook via Meta Graph API.
    """
    if not post_id or not comment_text or not page_token:
        return False

    clean_token = str(page_token).strip().strip('"\'')
    clean_post_id = str(post_id).strip().strip('"\'')

    url = f"https://graph.facebook.com/v19.0/{clean_post_id}/comments"
    data = urllib.parse.urlencode({
        "message": comment_text,
        "access_token": clean_token
    }).encode("utf-8")

    req = urllib.request.Request(url, data=data, method="POST")
    try:
        with urllib.request.urlopen(req, timeout=20, context=SSL_CONTEXT) as resp:
            res = json.loads(resp.read().decode("utf-8"))
            cid = res.get("id")
            print(f"[💬 FIRST COMMENT BOOSTER] Berhasil menyematkan komentar diskusi relevan (ID: {cid})")
            return True
    except urllib.error.HTTPError as e:
        err_msg = e.read().decode("utf-8")
        print(f"[!] Gagal menyematkan first comment Facebook: {err_msg}")
        return False
    except Exception as e:
        print(f"[!] Error koneksi first comment: {e}")
        return False
