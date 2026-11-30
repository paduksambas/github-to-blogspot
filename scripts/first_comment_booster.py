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


def generate_fallback_contextual_question(title: str, summary: str, theme: str = "breaking") -> str:
    """
    Menghasilkan pertanyaan diskusi kontekstual berbasis heuristik cerdas
    jika Gemini API tidak tersedia, menjamin pertanyaan TETAP RELEVAN
    dan menyebutkan konteks berita secara eksplisit (tidak melenceng).
    """
    # Bersihkan judul dari tanda baca berlebih untuk disematkan dalam kalimat
    clean_title = title.strip().rstrip(".!?:")
    title_lower = title.lower()

    if theme == "daerah" or any(k in title_lower for k in ["sambas", "kalbar", "pontianak", "singkawang"]):
        return (
            f"Melihat dinamika seputar \"{clean_title}\" di wilayah kita, bagaimana dampak langsung yang dirasakan masyarakat di lapangan? "
            f"Menurut Anda, langkah perbaikan atau kebijakan apa yang paling mendesak untuk segera diambil pemerintah daerah? "
            f"Bagikan fakta lapangan dan aspirasi Anda di kolom komentar! 👇"
        )
    elif any(k in title_lower for k in ["dituntut", "vonis", "hukuman", "bui", "penjara", "denda"]):
        return (
            f"Terkait tuntutan hukum dalam perkara \"{clean_title}\", bagaimana pandangan Anda mengenai beratnya tuntutan tersebut? "
            f"Apakah menurut Anda tuntutan jaksa sudah proporsional mencerminkan rasa keadilan masyarakat dan efek jera, atau ada aspek lain yang perlu dipertimbangkan? "
            f"Sampaikan opini dan analisis objektif Anda di kolom komentar! 👇"
        )
    elif theme == "justice" or any(k in title_lower for k in ["hukum", "polri", "kpk", "korupsi", "sidang", "tersangka", "tahanan", "kasus", "penyidikan"]):
        return (
            f"Mencermati perkembangan proses hukum dalam perkara \"{clean_title}\", bagaimana pandangan Anda mengenai transparansi dan kepastian hukum saat ini? "
            f"Apakah langkah yang diambil aparat penegak hukum sudah mencerminkan keadilan bagi semua pihak, atau masih ada fakta yang perlu dibuka terang benderang? "
            f"Sampaikan analisis objektif Anda di kolom komentar! 👇"
        )
    elif theme == "finance" or any(k in title_lower for k in ["ekonomi", "apbn", "rupiah", "pasar", "harga", "subsidi", "pajak", "investasi", "inflasi", "bunga", "keuangan"]):
        return (
            f"Menanggapi isu ekonomi terkait \"{clean_title}\", menurut Anda bagaimana dampaknya terhadap daya beli masyarakat dan kestabilan usaha kecil ke depan? "
            f"Langkah atau kebijakan mitigasi apa yang paling dibutuhkan warga saat ini? "
            f"Tulis pendapat dan kalkulasi Anda di kolom komentar! 👇"
        )
    elif theme == "tech" or any(k in title_lower for k in ["ai", "teknologi", "sains", "digital", "data", "siber", "inovasi"]):
        return (
            f"Mencermati terobosan dalam \"{clean_title}\", sejauh mana kesiapan kita dalam beradaptasi dengan transformasi teknologi ini? "
            f"Peluang atau risiko apa yang paling penting untuk diantisipasi masyarakat luas? "
            f"Bagikan pandangan dan keahlian Anda di kolom komentar! 👇"
        )
    else:
        return (
            f"Menanggapi sorotan publik terkait isu \"{clean_title}\", bagaimana perspektif Anda melihat dampak peristiwa ini bagi masyarakat luas ke depan? "
            f"Apakah langkah penanganan yang ada saat ini sudah berada di jalur yang tepat? "
            f"Sampaikan argumen santun dan solutif Anda di kolom komentar! 👇"
        )


def generate_contextual_first_comment(
    article: Dict[str, Any],
    card_data: Optional[Dict[str, Any]] = None,
    gemini_api_key: Optional[str] = None
) -> str:
    """
    Menyusun naskah First Comment yang 100% spesifik dan relevan terhadap berita:
    1. Menggunakan AI Gemini untuk merumuskan pertanyaan debat kontekstual yang berbobot.
    2. Menyematkan tautan artikel Blogspot atau portal arsip Paduka Sambas yang relevan.
    """
    title = article.get("title", "").strip()
    summary = article.get("summary", "").strip()
    source = article.get("source_name", "Media Terverifikasi")
    theme = (card_data.get("theme") if card_data else None) or "breaking"

    # 1. Cari tautan Blogspot yang paling relevan
    relevant_blog_url = find_most_relevant_blogspot_link(title)

    # 2. Rumuskan pertanyaan diskusi kontekstual spesifik
    contextual_question = None

    # Cek apakah kartu data dari Gemini sudah punya discussion_prompt yang kaya, spesifik, dan menyebut isu nyata
    if card_data and card_data.get("discussion_prompt"):
        candidate_dp = str(card_data["discussion_prompt"]).strip()
        # Filter ketat: Jangan izinkan pertanyaan generik tanpa konteks spesifik
        is_generic = any(g in candidate_dp.lower() for g in [
            "peristiwa ini", "topik ini", "isu ini", "situasi ini", "kejadian ini",
            "bagaimana tanggapan", "apa pendapat anda", "sampaikan pendapat anda"
        ])
        # Hanya gunakan jika panjang memadai dan TIDAK generik
        if len(candidate_dp) > 50 and not is_generic:
            contextual_question = candidate_dp

    # Jika belum ada pertanyaan spesifik dan API key tersedia, tanyakan ke Gemini AI
    api_key_clean = str(gemini_api_key or os.environ.get("GEMINI_API_KEY", "")).strip().strip('"\'')
    if not contextual_question and api_key_clean:
        prompt = f"""Kamu adalah Manajer Komunitas & Redaktur Diskusi Publik Paduka Sambas.
Tugasmu: Buat 1 komentar pertama (First Comment) di postingan Facebook yang 100% RELEVAN dengan isi berita berikut, untuk memicu diskusi berbalas antar-netizen secara cerdas, santun, dan aktif.

Judul Berita: {title}
Sumber: {source}
Ringkasan: {summary[:400]}

PANDUAN KETAT (WAJIB DIPATUHI - ANTI MELENCENG):
1. WAJIB RELEVAN & SPESIFIK: Harus merujuk langsung pada subjek, tokoh, kebijakan, atau peristiwa dalam berita ini. DILARANG menggunakan pertanyaan klise generik (seperti "Bagaimana menurut Anda tentang ini?", "Apa pendapat Anda?").
2. PEMANTIK DEBAT BERIMBANG (DUA KUTUB): Sajikan pertanyaan dilema etis, keadilan sosial, efektivitas kebijakan, atau dampak nyata di lapangan yang memicu dua kubu argumen berbobot.
3. BEBAS ENGAGEMENT BAIT: Dilarang memakai kata "Ketik 1", "Ketik Amin", "Share jika setuju", "Wajib bagikan".
4. PANJANG: Tepat 2-3 kalimat tajam dan menggugah. Diakhiri ajakan santun seperti "Tulis analisis atau sudut pandang Anda di kolom komentar! 👇".

Balas HANYA dengan teks pertanyaan diskusi tersebut, tanpa pengantar, tanpa tanda kutip."""

        candidate_models = ["gemini-3.5-flash-lite", "gemini-3.1-flash-lite", "gemini-3.8-flash", "gemini-2.5-flash", "gemini-2.0-flash"]
        for model in candidate_models:
            endpoint = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent?key={api_key_clean}"
            payload = {
                "contents": [{"parts": [{"text": prompt}]}],
                "generationConfig": {"temperature": 0.35}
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
                    if len(cand_text) > 30:
                        contextual_question = cand_text
                        break
            except Exception:
                continue

    # Fallback cerdas jika Gemini tidak menghasilkan teks
    if not contextual_question:
        contextual_question = generate_fallback_contextual_question(title, summary, theme)

    # 3. Susun naskah First / Pinned Comment Sesuai Standar Rekomendasi Resmi Meta
    # Menghilangkan seluruh link eksternal (100% Native Facebook) untuk memaksimalkan retensi algoritma.
    first_comment_body = (
        f"📌 RUANG DISKUSI WARGA — PADUKA SAMBAS\n\n"
        f"{contextual_question}\n\n"
        f"---\n"
        f"⚖️ Catatan Etika Berdiskusi:\n"
        f"Mari jaga kolom komentar tetap santun, berimbang, dan saling menghargai perbedaan sudut pandang. "
        f"Hindari ujaran kebencian, fitnah, dan provokasi demi terciptanya ruang dialog publik yang sehat dan mencerdaskan. 🤝"
    )

    return first_comment_body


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
