#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Paduka Sambas — Modul Aturan Editorial & Kebijakan Google AdSense
==================================================================
Pusat aturan tunggal yang dipakai oleh seluruh jalur produksi artikel & Auto-Healer:
1. Filter topik berisiko kebijakan Google Publisher / AdSense sebelum terbit.
2. Pembersih judul YouTube/RSS (#short, [FULL], kapital penuh, akhiran template).
3. Penemuan model Gemini aktif (ListModels) + backoff rate-limit (anti-404 & anti-429).
4. Detektor template boilerplate agar tidak ada artikel ber-H2 seragam.
5. Quality Gate wajib (>= 520 kata, >= 2 H2 unik non-template, bebas frasa pemicu).
"""

from __future__ import annotations

import html as html_lib
import json
import re
import time
import urllib.error
import urllib.parse
import urllib.request
from typing import Dict, List, Optional, Tuple

POLICY_RISK_RE = re.compile(
    r"\b(blog otomatis|otomatis github|auto\s?post|test\s?post|uji\s?coba|lorem ipsum|"
    r"judi\s?online|slot\s?gacor|togel|bokep|pornografi)\b",
    re.IGNORECASE,
)

ADSENSE_SENSITIVE_LIVE_RE = re.compile(
    r"\b(pemerkosaan|pencabulan|kekerasan seksual|asusila|kerangka manusia|"
    r"mayat membusuk|mutilasi|bunuh diri|tewas dianiaya|dibunuh sadis|judol|judi\s?online|narkoba)\b",
    re.IGNORECASE,
)

ADSENSE_CANDIDATE_BLOCK_RE = re.compile(
    r"\b(pemerkosaan|pencabulan|kekerasan seksual|asusila|cabul|mesum|pornografi|bokep|"
    r"kerangka manusia|mayat membusuk|mutilasi|bunuh diri|tewas dianiaya|dibunuh sadis|"
    r"judi\s?online|judol|slot\s?gacor|togel|kasino|narkoba|sabu-sabu|ganja)\b",
    re.IGNORECASE,
)

TEMPLATE_BOILERPLATE_RE = re.compile(
    r"(Menakar Fakta di Balik Kebijakan|Sorotan Statistik dan Dampak Riil Terhadap Perekonomian Daerah|"
    r"Rekomendasi Konstruktif:\s*Memperkuat Sinergi Multi-Pihak|"
    r"Isu strategis mengenai .{3,160} kian menyita perhatian publik)",
    re.IGNORECASE,
)

GENERIC_H2_TITLES = {
    "pendahuluan",
    "latar belakang",
    "kesimpulan",
    "penutup",
    "fakta dan kronologi",
    "kronologi dan fakta",
    "analisis dampak",
    "rekomendasi konstruktif",
    "solusi konstruktif",
}

PRESERVE_ACRONYMS = {
    "RI", "MPR", "DPR", "DPD", "MK", "MA", "KPK", "TNI", "POLRI", "BPS", "FIFA",
    "AFC", "PSSI", "ASEAN", "PBB", "NATO", "AS", "ASIAN", "BUMN", "UMKM", "IKN",
    "BBM", "PLTU", "PLN", "BTN", "BRI", "BNI", "BCA", "OJK", "BI", "LPS", "AI",
    "CPU", "GPU", "RAM", "USB", "HTML", "SEO", "HAM", "ASN", "PNS", "UU", "RUU",
    "UUD", "DKPP", "UGM", "UI", "ITB", "BMKG", "BNPB", "ADB", "IMF", "WTO", "WHO",
    "MBG", "SPPG", "DJKA", "ODGJ", "SMA", "SMP", "SD", "S1", "S2", "S3", "TV", "PT",
    "CS", "UKRI", "BAKOM", "PARASOT", "EV", "5G", "4G",
}

DEFAULT_GEMINI_MODELS = [
    "gemini-3.5-flash-lite",
    "gemini-3.1-flash-lite",
    "gemini-3-flash-preview",
    "gemini-3.5-flash",
    "gemini-3.6-flash",
    "gemini-2.5-flash",
    "gemini-2.5-flash-lite",
    "gemini-2.0-flash",
    "gemini-2.5-pro",
]

_DISCOVERED_MODELS_CACHE: Dict[str, List[str]] = {}
_DEAD_MODELS: set[str] = set()


def strip_html_text(raw_html: str) -> str:
    cleaned = re.sub(
        r"<script[\s\S]*?</script>|<style[\s\S]*?</style>|<[^>]+>",
        " ",
        raw_html or "",
        flags=re.IGNORECASE,
    )
    cleaned = html_lib.unescape(cleaned)
    return re.sub(r"\s+", " ", cleaned).strip()


def count_words(text: str) -> int:
    return len(text.split()) if text else 0


def is_adsense_safe_topic(title: str, summary: str = "", strict_candidate: bool = True) -> Tuple[bool, str]:
    """Memeriksa apakah topik aman terhadap kebijakan Google Publisher / AdSense."""
    combined = f"{title or ''} {summary or ''}"
    spam = POLICY_RISK_RE.search(combined)
    if spam:
        return False, f"Kata berisiko: {spam.group(0)}"
    rx = ADSENSE_CANDIDATE_BLOCK_RE if strict_candidate else ADSENSE_SENSITIVE_LIVE_RE
    sens = rx.search(combined)
    if sens:
        return False, f"Topik sensitif AdSense: {sens.group(0)}"
    return True, ""


def has_boilerplate_template(text_or_html: str) -> bool:
    """Mendeteksi apakah artikel memakai naskah template statis lama."""
    return bool(TEMPLATE_BOILERPLATE_RE.search(text_or_html or ""))


def clean_editorial_title(title: str) -> str:
    """Membersihkan judul dari tag YouTube (#short, [FULL]), akhiran template, dan kapital berlebih."""
    t = (title or "").strip()
    # Buang akhiran template kaku yang dulu ditambahkan otomatis
    t = re.sub(
        r":\s*Analisis Kebijakan,\s*Realitas Lapangan,\s*dan Dampaknya Bagi Masyarakat\s*$",
        "",
        t,
        flags=re.IGNORECASE,
    )
    # Buang emoji/tag YouTube / live / nama kanal ekor
    t = re.sub(r"^[🔴🟡🚨⚡🎬📢]+\s*", "", t)
    t = re.sub(r"#shorts?\b", "", t, flags=re.IGNORECASE)
    t = re.sub(r"\[(?:FULL|LIVE|BREAKING NEWS|VIDEO|TERBARU|DELAY)\]\s*", "", t, flags=re.IGNORECASE)
    t = re.sub(r"^(?:LIVE|BREAKING NEWS)\s*[:|\-–]+\s*", "", t, flags=re.IGNORECASE)
    t = re.sub(r"\s*\|\s*(?:PARASOT|KOMPAS\s?TV|METRO\s?TV|TVONE|NARASI)\b.*$", "", t, flags=re.IGNORECASE)
    t = re.sub(r"\s{2,}", " ", t).strip(" -|")

    # Jika judul terlalu berteriak (mayoritas huruf kapital), rapikan ke Title Case cerdas
    letters = [c for c in t if c.isalpha()]
    if letters and (sum(1 for c in letters if c.isupper()) / len(letters)) > 0.65:
        words = t.split()
        normalized = []
        small_words = {"di", "ke", "dari", "dan", "atau", "yang", "untuk", "pada", "dalam", "saat", "usai", "soal"}
        for idx, w in enumerate(words):
            core = re.sub(r"^[^\w]+|[^\w]+$", "", w)
            upper_core = core.upper()
            if upper_core in PRESERVE_ACRONYMS:
                normalized.append(w.replace(core, upper_core) if core else w)
            elif idx > 0 and core.lower() in small_words:
                normalized.append(w.lower())
            else:
                normalized.append(w[:1].upper() + w[1:].lower() if w else w)
        t = " ".join(normalized)

    return t.strip() or (title or "").strip()


def discover_gemini_models(api_key: str) -> List[str]:
    """Menemukan model Gemini yang aktif mendukung generateContent secara dinamis."""
    key_sig = api_key[-8:] if len(api_key) >= 8 else api_key
    if key_sig in _DISCOVERED_MODELS_CACHE:
        return [m for m in _DISCOVERED_MODELS_CACHE[key_sig] if m not in _DEAD_MODELS]

    discovered: List[str] = []
    try:
        list_url = f"https://generativelanguage.googleapis.com/v1beta/models?key={urllib.parse.quote(api_key)}"
        req = urllib.request.Request(list_url, method="GET")
        with urllib.request.urlopen(req, timeout=20) as resp:
            data = json.loads(resp.read().decode("utf-8"))
        for m in data.get("models") or []:
            methods = m.get("supportedGenerationMethods") or []
            if "generateContent" not in methods:
                continue
            name = (m.get("name") or "").split("/")[-1]
            low = name.lower()
            if not name or any(
                bad in low
                for bad in ("embedding", "aqa", "imagen", "veo", "tts", "audio", "robotics", "computer-use", "-image")
            ):
                continue
            if "gemini" in low:
                discovered.append(name)
        discovered.sort(key=lambda n: (0 if "flash" in n.lower() else 1, 0 if "lite" in n.lower() else 1, n))
        if discovered:
            print(f"[*] Gemini ListModels aktif ({len(discovered)} model teks): {', '.join(discovered[:6])}")
    except Exception as exc:
        print(f"[!] Info ListModels Gemini ({exc}); memakai daftar kandidat aktif.")

    if discovered:
        disc_set = set(discovered)
        merged = [m for m in DEFAULT_GEMINI_MODELS if m in disc_set] + [
            m for m in discovered if m not in DEFAULT_GEMINI_MODELS
        ]
    else:
        merged = list(DEFAULT_GEMINI_MODELS)

    _DISCOVERED_MODELS_CACHE[key_sig] = merged
    return [m for m in merged if m not in _DEAD_MODELS]


def call_gemini_text(
    prompt: str,
    api_key: str,
    temperature: float = 0.45,
    max_output_tokens: int = 3400,
    response_mime_type: Optional[str] = None,
) -> str:
    """Memanggil Gemini Generative AI dengan discovery model dinamis & backoff 429/503."""
    if not api_key:
        raise ValueError("GEMINI_API_KEY kosong.")

    url_base = "https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent?key={key}"
    gen_cfg: Dict[str, object] = {
        "temperature": temperature,
        "maxOutputTokens": max_output_tokens,
    }
    if response_mime_type:
        gen_cfg["response_mime_type"] = response_mime_type

    payload = {
        "contents": [{"parts": [{"text": prompt}]}],
        "generationConfig": gen_cfg,
    }
    data_bytes = json.dumps(payload).encode("utf-8")
    models_to_try = discover_gemini_models(api_key)

    last_error: Optional[Exception] = None
    for model in models_to_try:
        if model in _DEAD_MODELS:
            continue
        for attempt in range(2):
            try:
                target_url = url_base.format(model=model, key=api_key)
                req = urllib.request.Request(
                    target_url,
                    data=data_bytes,
                    headers={"Content-Type": "application/json"},
                    method="POST",
                )
                with urllib.request.urlopen(req, timeout=45) as resp:
                    res_json = json.loads(resp.read().decode("utf-8"))
                    candidates = res_json.get("candidates") or []
                    if candidates:
                        parts = candidates[0].get("content", {}).get("parts") or []
                        if parts and parts[0].get("text"):
                            return parts[0]["text"].strip()
            except urllib.error.HTTPError as exc:
                err_body = exc.read().decode("utf-8", errors="replace")
                last_error = exc
                if exc.code in (429, 503) and attempt == 0:
                    wait_s = 12 if exc.code == 429 else 4
                    print(f"[!] {model} HTTP {exc.code}, jeda {wait_s} detik sebelum retry...")
                    time.sleep(wait_s)
                    continue
                if exc.code == 404:
                    _DEAD_MODELS.add(model)
                print(f"[!] Model {model} HTTP {exc.code}: {err_body[:200]}")
                break
            except Exception as exc:
                last_error = exc
                print(f"[!] Model {model} error: {exc}")
                break

    raise RuntimeError(f"Seluruh model Gemini gagal merespons ({last_error}).")


def build_adsense_editorial_guidelines() -> str:
    """Pedoman wajib kualitas Google AdSense, Helpful Content, serta AEO & GEO."""
    return """ATURAN MUTLAK LOLOS GOOGLE ADSENSE, HELPFUL CONTENT, AEO & GEO:
1. H2 WAJIB UNIK & SPESIFIK TOPIK:
   - Buat 3 sampai 4 subjudul `##` (H2) yang BETUL-BETUL MENCERMINKAN nama tokoh, lembaga, peristiwa, atau solusi khusus dari artikel ini.
   - DILARANG KERAS memakai subjudul template umum seperti: "Pendahuluan", "Latar Belakang", "Kesimpulan", "Penutup", "Fakta dan Kronologi", "Menakar Fakta di Balik Kebijakan", "Sorotan Statistik dan Dampak Riil", atau "Rekomendasi Konstruktif".
2. AEO DIRECT ANSWER & ANSWER-FIRST (UNTUK AI OVERVIEW & FEATURED SNIPPET):
   - Paragraf pembuka: kalimat pertama WAJIB langsung menjawab inti peristiwa/pertanyaan (5W+1H) secara lugas tanpa basa-basi.
   - Kalimat pertama tepat di bawah SETIAP subjudul `##` (H2) WAJIB langsung memberi inti jawaban/kesimpulan bagian tersebut (*Answer-First*, formula "1 ide = 1 kalimat kuat"), baru diikuti kalimat alasan, konteks, atau pengecualian.
3. FOLLOW-UP QUESTIONS / MINI FAQ (KUNCI CHATGPT, PERPLEXITY, GEMINI & AI OVERVIEW):
   - Menjelang penutup, sisipkan 1 subjudul `##` tanya-jawab spesifik topik (atau `### Pertanyaan yang Sering Muncul Seputar ...`) berisi **2 sampai 3 pertanyaan lanjutan pembaca yang paling wajar muncul** (misal mekanisme, dampak nyata, atau langkah antisipasi) beserta jawaban langsung 2–3 kalimat per poin.
4. NILAI TAMBAH ORISINAL (INFORMATION GAIN & CITATION-WORTHY):
   - Jelaskan konteks penyebab, dampak riil ke masyarakat/ekonomi/tata kelola, serta prospek ke depan dengan bahasa tegas dan data terverifikasi.
   - DILARANG mengarang angka statistik fiktif, kutipan wawancara fiktif, atau nama pejabat fiktif yang tidak ada pada fakta sumber.
5. KEDALAMAN & STRUKTUR NYAMAN DIBACA:
   - Panjang naskah WAJIB 650 sampai 850 kata bersih.
   - Paragraf ringkas (2–4 kalimat per paragraf), beri **bold** secara wajar pada entitas/poin penting, gunakan daftar poin `-` atau `###` bila merinci beberapa poin, serta 1 blok kutipan (`> ...`) berisi intisari analisis netral.
6. BAHASA JURNALISTIK BERSIH & META SEO:
   - Netral, objektif, santun, dan bebas sensasionalisme/clickbait berlebihan.
   - Pastikan judul artikel padat maksimal 50–64 karakter agar tidak terpotong atau memicu "Title too long" di Bing/Google.
   - DILARANG menulis kata klise AI ("Di era digital...", "Dalam artikel ini...", "Kesimpulannya...", "Mari kita telaah...") serta frasa terlarang ("uji coba", "blog otomatis", "test post", "auto post", "lorem ipsum")."""


def validate_adsense_quality(
    title: str,
    body_html: str,
    min_words: int = 520,
    require_image: bool = False,
) -> Tuple[bool, List[str]]:
    """Memvalidasi artikel terhadap standar Google AdSense sebelum di-publish/di-patch."""
    reasons: List[str] = []
    plain = strip_html_text(body_html)
    words = count_words(plain)
    if words < min_words:
        reasons.append(f"Panjang artikel kurang ({words} < {min_words} kata)")

    if has_boilerplate_template(f"{title} {plain}"):
        reasons.append("Masih mengandung frasa template boilerplate")

    h2_texts = re.findall(r"<h2\b[^>]*>(.*?)</h2>", body_html or "", flags=re.IGNORECASE | re.DOTALL)
    clean_h2s = [strip_html_text(h).lower().strip(" :-") for h in h2_texts if strip_html_text(h)]
    if len(clean_h2s) < 2:
        reasons.append(f"Subjudul H2 kurang ({len(clean_h2s)} < 2)")
    if any(h in GENERIC_H2_TITLES for h in clean_h2s):
        reasons.append("Ada H2 generik/template")

    safe_ok, safe_reason = is_adsense_safe_topic(title, plain[:1000], strict_candidate=False)
    if not safe_ok:
        reasons.append(safe_reason)

    if require_image and not re.search(r"<img\b", body_html or "", flags=re.IGNORECASE):
        reasons.append("Gambar artikel belum terpasang")

    return len(reasons) == 0, reasons
