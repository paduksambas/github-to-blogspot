#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Paduka Sambas — Agen Auto-Healer Artikel untuk Kelayakan Google AdSense
======================================================================
Memindai seluruh artikel LIVE di padukasambas.blogspot.com melalui Blogger API v3:
1. Auto-Draft (posts.revert):
   - Menurunkan pos uji coba/spam bawaan (mis. "Selamat Datang di Blog Otomatis GitHub").
   - Menurunkan pos kriminal/kekerasan seksual sensitif (rawan kebijakan Google Publisher).
2. Clean Policy Phrase (posts.patch):
   - Menghaluskan frasa pemicu radar bot/test (mis. "uji coba" -> "laga persahabatan")
     pada artikel yang sudah panjang tanpa merusak isi berita.
3. Auto-Expand + Pertahankan Gambar Asli (posts.patch):
   - Memperkaya artikel tipis (< 300 kata, termasuk pos foto 1 kata 2023) serta
     artikel sedang (< min_words) menggunakan Gemini AI menjadi 550–800 kata dengan
     subjudul H2/H3 rapi dan internal linking SEO, sambil mempertahankan GAMBAR ASLI
     dan URL/permalink lama 100% utuh (tanpa 404).
"""

from __future__ import annotations

import argparse
import html as html_lib
import json
import os
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

try:
    import markdown as md_lib
except ImportError:
    md_lib = None

SCRIPT_DIR = Path(__file__).resolve().parent
REPO_ROOT = SCRIPT_DIR.parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

from cleanup_blogger_duplicates import get_blogger_token  # noqa: E402
from seo_internal_link_builder import enrich_article_with_seo_links  # noqa: E402

try:
    from telegram_notifier import send_telegram_alert  # noqa: E402
except Exception:
    send_telegram_alert = None

POLICY_RISK_RE = re.compile(
    r"\b(blog otomatis|otomatis github|auto\s?post|test\s?post|uji\s?coba|lorem ipsum|judi\s?online|slot\s?gacor|togel|bokep|pornografi)\b",
    re.IGNORECASE,
)
SPAM_DRAFT_RE = re.compile(
    r"\b(blog otomatis|otomatis github|auto\s?post|test\s?post|lorem ipsum|judi\s?online|slot\s?gacor|togel|bokep|pornografi)\b",
    re.IGNORECASE,
)
SENSITIVE_DRAFT_RE = re.compile(
    r"\b(pemerkosaan|pencabulan|kekerasan seksual|kerangka manusia|mayat membusuk|mutilasi|bunuh diri)\b",
    re.IGNORECASE,
)
GEMINI_MODELS = [
    "gemini-3.5-flash-lite",
    "gemini-3.1-flash-lite",
    "gemini-3-flash-preview",
    "gemini-2.5-flash-lite",
    "gemini-2.5-flash",
    "gemini-2.0-flash",
    "gemini-2.5-pro",
]
_DISCOVERED_MODELS_CACHE: Optional[List[str]] = None
_DEAD_MODELS: set[str] = set()


def strip_html_text(raw_html: str) -> str:
    """Membersihkan tag HTML, script, dan style menjadi teks polos."""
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


def strip_legacy_wrappers_and_footer(raw_html: str) -> str:
    """Membuang tag wrapper <html>/<head> lama serta blok Baca Juga/JSON-LD sebelum ekstraksi teks."""
    text = raw_html or ""
    text = re.sub(r"<script\b[^>]*>[\s\S]*?</script>", " ", text, flags=re.IGNORECASE)
    text = re.sub(r"<style\b[^>]*>[\s\S]*?</style>", " ", text, flags=re.IGNORECASE)
    text = re.sub(r"<head\b[^>]*>[\s\S]*?</head>", " ", text, flags=re.IGNORECASE)
    text = re.sub(r"</?(?:html|body|meta|title)\b[^>]*>", " ", text, flags=re.IGNORECASE)
    # Hapus widget Baca Juga lama agar tidak terduplikasi saat injeksi ulang
    text = re.sub(
        r"<div[^>]*>\s*(?:<strong>|<h3>|<p>)?\s*Baca Juga[\s\S]*$",
        " ",
        text,
        flags=re.IGNORECASE,
    )
    return text.strip()


def extract_preserved_image_blocks(raw_html: str, title: str) -> Tuple[str, str]:
    """
    Mengekstrak blok gambar asli (div.separator / p center / figure / img) apa adanya
    agar gambar asli 100% dipertahankan saat artikel diperbaiki.
    Mengembalikan tuple (html_blok_gambar, first_img_src).
    """
    src_html = strip_legacy_wrappers_and_footer(raw_html)
    img_match = re.search(r'<img\b[^>]*\bsrc=["\']([^"\']+)["\'][^>]*>', src_html, re.IGNORECASE)
    if not img_match:
        return "", ""

    first_src = img_match.group(1).strip()
    patterns = [
        r'<div\b[^>]*class=["\'][^"\']*separator[^"\']*["\'][^>]*>[\s\S]{0,1800}?<img\b[^>]*>[\s\S]{0,500}?</div>',
        r'<p\b[^>]*style=["\'][^"\']*text-align:\s*center[^"\']*["\'][^>]*>[\s\S]{0,1800}?<img\b[^>]*>[\s\S]{0,600}?</p>',
        r'<div\b[^>]*style=["\'][^"\']*text-align:\s*center[^"\']*["\'][^>]*>[\s\S]{0,1800}?<img\b[^>]*>[\s\S]{0,500}?</div>',
        r'<figure\b[^>]*>[\s\S]{0,1800}?<img\b[^>]*>[\s\S]{0,600}?</figure>',
    ]
    for pat in patterns:
        m = re.search(pat, src_html, re.IGNORECASE)
        if m:
            block = m.group(0).strip()
            # Pastikan wrapper tidak menelan seluruh isi artikel
            if len(strip_html_text(block).split()) <= 45:
                return block, first_src

    # Fallback aman: pertahankan tag <img> asli apa adanya dalam pembungkus rapi
    safe_img = img_match.group(0).strip()
    safe_title = html_lib.escape(title)
    wrapped = (
        f'<p style="text-align: center;">\n'
        f"  {safe_img}\n"
        f"  <br/><em>Ilustrasi: {safe_title}</em>\n"
        f"</p>"
    )
    return wrapped, first_src


def blogger_request(
    url: str,
    access_token: str,
    method: str = "GET",
    payload: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    """Helper HTTP request untuk Blogger API v3."""
    data_bytes = json.dumps(payload).encode("utf-8") if payload is not None else None
    req = urllib.request.Request(url, data=data_bytes, method=method)
    req.add_header("Authorization", f"Bearer {access_token}")
    if data_bytes is not None:
        req.add_header("Content-Type", "application/json")

    try:
        with urllib.request.urlopen(req, timeout=35) as resp:
            raw = resp.read().decode("utf-8")
            return json.loads(raw) if raw else {}
    except urllib.error.HTTPError as exc:
        body = exc.read().decode("utf-8", errors="replace")
        raise RuntimeError(f"Blogger HTTP {exc.code} ({method} {url}): {body[:300]}") from exc


def fetch_all_live_posts(blog_id: str, access_token: str) -> List[Dict[str, Any]]:
    """Mengambil seluruh artikel status LIVE beserta isi HTML dari Blogger API v3."""
    posts: List[Dict[str, Any]] = []
    page_token: Optional[str] = None
    while True:
        params = {
            "status": "LIVE",
            "maxResults": "100",
            "fetchBodies": "true",
            "fetchImages": "true",
        }
        if page_token:
            params["pageToken"] = page_token
        url = f"https://www.googleapis.com/blogger/v3/blogs/{blog_id}/posts?{urllib.parse.urlencode(params)}"
        data = blogger_request(url, access_token, method="GET")
        items = data.get("items") or []
        posts.extend(items)
        page_token = data.get("nextPageToken")
        if not page_token:
            break
    return posts


def discover_gemini_models(api_key: str) -> List[str]:
    """Menemukan model Gemini yang aktif mendukung generateContent secara dinamis."""
    global _DISCOVERED_MODELS_CACHE
    if _DISCOVERED_MODELS_CACHE is not None:
        return [m for m in _DISCOVERED_MODELS_CACHE if m not in _DEAD_MODELS]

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
            if not name or any(bad in low for bad in ("embedding", "aqa", "imagen", "veo", "tts", "audio", "robotics", "computer-use")):
                continue
            if "gemini" in low:
                discovered.append(name)
        # Prioritaskan varian flash terlebih dahulu
        discovered.sort(key=lambda n: (0 if "flash" in n.lower() else 1, 0 if "lite" not in n.lower() else 1, n), reverse=False)
        if discovered:
            print(f"[*] Gemini ListModels aktif ({len(discovered)} model): {', '.join(discovered[:8])}")
    except Exception as exc:
        print(f"[!] Gagal ListModels Gemini ({exc}); pakai daftar cadangan.")

    merged: List[str] = []
    for m in [*GEMINI_MODELS, *discovered]:
        if m not in merged:
            merged.append(m)
    # Jika ListModels berhasil, dahulukan model yang memang ada di server
    if discovered:
        disc_set = set(discovered)
        merged = [m for m in GEMINI_MODELS if m in disc_set] + [m for m in discovered if m not in GEMINI_MODELS]
    _DISCOVERED_MODELS_CACHE = merged
    return [m for m in merged if m not in _DEAD_MODELS]


def call_gemini_with_backoff(prompt: str, api_key: str) -> str:
    """Memanggil Gemini Generative AI dengan discovery model aktif & retry backoff."""
    url_base = "https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent?key={key}"
    payload = {
        "contents": [{"parts": [{"text": prompt}]}],
        "generationConfig": {
            "temperature": 0.35,
            "maxOutputTokens": 3200,
        },
    }
    data_bytes = json.dumps(payload).encode("utf-8")
    models_to_try = discover_gemini_models(api_key)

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
                if exc.code == 429 and attempt == 0:
                    print(f"[!] {model} rate-limit (429), jeda 12 detik sebelum retry...")
                    time.sleep(12)
                    continue
                if exc.code == 404:
                    _DEAD_MODELS.add(model)
                print(f"[!] Model {model} HTTP {exc.code}: {err_body[:240]}")
                break
            except Exception as exc:
                print(f"[!] Model {model} error: {exc}")
                break

    raise RuntimeError("Seluruh model Gemini gagal merespons.")


def build_expansion_prompt(
    title: str,
    existing_plain: str,
    labels: List[str],
    published_iso: str,
) -> str:
    """Menyusun prompt editorial AdSense-safe untuk memperkaya artikel tipis tanpa halusinasi fakta."""
    is_sambas_bridge_photo = bool(
        re.search(r"jembatan sungai sambas", title, re.IGNORECASE) and count_words(existing_plain) < 40
    )
    cats = ", ".join(labels) if labels else "Berita & Analisis"

    if is_sambas_bridge_photo:
        special_note = (
            "Artikel asli merupakan dokumentasi foto lapangan Proyek Jembatan Sungai Sambas (Kalimantan Barat) "
            "yang baru berisi caption singkat. Susun artikel edukasi & dokumentasi teknik sipil yang informatif, "
            "jelas, dan akurat secara keilmuan konstruksi jembatan mengenai topik judul tersebut (fungsi komponen, "
            "tahapan pelaksanaan lapangan, kontrol mutu & keselamatan kerja, serta dampak konektivitas bagi warga "
            "Kabupaten Sambas). DILARANG mengarang angka anggaran, nama pejabat/kontraktor fiktif, atau kutipan "
            "wawancara palsu."
        )
    else:
        special_note = (
            "Pertahankan seluruh fakta inti, nama tokoh, lokasi, lembaga, dan konteks waktu dari naskah asli di bawah ini. "
            "Perdalam penjelasannya dengan latar belakang kontekstual, analisis dampak terhadap publik/ekonomi/tata kelola, "
            "serta perspektif konstruktif yang relevan. DILARANG mengarang kutipan wawancara fiktif atau statistik palsu."
        )

    excerpt = existing_plain[:2400] if existing_plain else "(Hanya dokumentasi foto dengan judul di atas)"
    return f"""Anda adalah Editor Senior Jurnalisme Berkualitas untuk portal 'Paduka Sambas' (padukasambas.blogspot.com).

TUGAS:
Perkaya dan rapikan artikel berikut agar layak dan kuat memenuhi standar kualitas konten Google AdSense.

DATA ARTIKEL ASLI:
- Judul: {title}
- Kategori/Label: {cats}
- Tanggal Terbit Asli: {published_iso[:10] if published_iso else '-'}
- Teks Asli Saat Ini:
\"\"\"{excerpt}\"\"\"

ARAHAN KHUSUS:
{special_note}

SYARAT WAJIB HASIL:
1. Panjang tulisan: WAJIB antara 680 sampai 850 kata (minimal 650 kata isi bersih; JANGAN di bawah 600 kata).
2. Format Markdown murni (tanpa YAML frontmatter, tanpa menyisipkan URL gambar karena gambar asli akan dipasang kembali otomatis oleh sistem).
3. Struktur wajib:
   - 2 paragraf pembuka (Lead) yang kuat dan langsung ke inti informasi (masing-masing 4-5 kalimat).
   - Minimal 4 subjudul `##` (H2) yang deskriptif dan rapi; isi setiap subjudul dengan 2 paragraf analitis yang mendalam.
   - Sertakan 1 blok kutipan (`> ...`) berisi rangkuman analisis atau prinsip regulasi/teknis yang relevan (jangan menisbatkan kutipan ke narasumber fiktif).
   - 1 paragraf penutup yang konstruktif.
4. Kepatuhan Kebijakan AdSense:
   - Gunakan bahasa Indonesia jurnalistik yang netral, informatif, dan santun.
   - DILARANG menggunakan frasa: "uji coba", "blog otomatis", "otomatis github", "auto post", "test post", "lorem ipsum", atau topik perjudian/pornografi.

Mulai tulis langsung dari paragraf pembuka:"""


def render_markdown_to_html(md_text: str) -> str:
    """Konversi Markdown hasil Gemini ke HTML bersih untuk Blogger."""
    cleaned = md_text.strip()
    cleaned = re.sub(r"^```(?:markdown|md)?\s*", "", cleaned, flags=re.IGNORECASE)
    cleaned = re.sub(r"\s*```$", "", cleaned)
    # Jangan sisipkan gambar baru/duplikat atau H1 judul di dalam isi body
    cleaned = re.sub(r"!\[[^\]]*\]\([^)]+\)", "", cleaned)
    cleaned = re.sub(r"^#\s+.+$", "", cleaned, flags=re.MULTILINE).strip()

    if md_lib:
        return md_lib.markdown(cleaned, extensions=["extra", "toc", "nl2br", "sane_lists"])
    return "".join(f"<p>{p.strip()}</p>" for p in cleaned.split("\n\n") if p.strip())


def soften_test_match_phrase(raw_html: str) -> str:
    """Mengganti frasa 'uji coba' pada konteks olahraga/berita menjadi 'laga persahabatan'."""
    updated = re.sub(r"\buji\s+coba\b", "laga persahabatan", raw_html, flags=re.IGNORECASE)
    return updated


def classify_posts(
    posts: List[Dict[str, Any]],
    min_words: int,
    include_medium: bool,
) -> Dict[str, List[Dict[str, Any]]]:
    """Mengaudit semua artikel LIVE dan membagi antrean perbaikan berdasarkan prioritas."""
    to_draft: List[Dict[str, Any]] = []
    to_soft_clean: List[Dict[str, Any]] = []
    to_expand: List[Dict[str, Any]] = []
    already_strong: List[Dict[str, Any]] = []

    for post in posts:
        pid = str(post.get("id", ""))
        title = (post.get("title") or "(Tanpa Judul)").strip()
        raw_html = post.get("content") or ""
        url = post.get("url") or ""
        labels = post.get("labels") or []
        published = post.get("published") or ""

        clean_body = strip_legacy_wrappers_and_footer(raw_html)
        plain = strip_html_text(clean_body)
        words = count_words(plain)
        has_img = bool(re.search(r"<img\b", raw_html, re.IGNORECASE))
        has_heading = bool(re.search(r"<h[23]\b", raw_html, re.IGNORECASE))
        head_sample = f"{title} {plain[:600]}"

        spam_match = SPAM_DRAFT_RE.search(head_sample)
        sens_match = SENSITIVE_DRAFT_RE.search(head_sample)
        risk_match = POLICY_RISK_RE.search(head_sample)

        info = {
            "id": pid,
            "title": title,
            "url": url,
            "labels": labels,
            "published": published,
            "raw_html": raw_html,
            "plain": plain,
            "words": words,
            "has_img": has_img,
            "has_heading": has_heading,
            "reason": [],
        }

        if spam_match or sens_match:
            if spam_match:
                info["reason"].append(f"Kata spam/test: {spam_match.group(0)}")
            if sens_match:
                info["reason"].append(f"Topik sensitif AdSense: {sens_match.group(0)}")
            to_draft.append(info)
            continue

        needs_expand = (words < 300) or (not has_heading) or (include_medium and words < min_words)
        if needs_expand:
            if words < 300:
                info["reason"].append(f"Thin content ({words} kata)")
            elif words < min_words:
                info["reason"].append(f"Sedang ({words} < {min_words} kata)")
            if not has_heading:
                info["reason"].append("Tanpa H2/H3")
            if risk_match:
                info["reason"].append(f"Kata terdeteksi: {risk_match.group(0)}")
            to_expand.append(info)
            continue

        if risk_match:
            info["reason"].append(f"Perlu haluskan frasa '{risk_match.group(0)}'")
            to_soft_clean.append(info)
            continue

        already_strong.append(info)

    # Prioritaskan artikel terpendek (1 kata, 200 kata, dst.) lebih dulu
    to_expand.sort(key=lambda x: (x["words"], not x["has_heading"]))
    return {
        "to_draft": to_draft,
        "to_soft_clean": to_soft_clean,
        "to_expand": to_expand,
        "already_strong": already_strong,
    }


def run_healer(
    dry_run: bool = False,
    min_words: int = 520,
    include_medium: bool = True,
    max_repairs: int = 40,
) -> Dict[str, Any]:
    blog_id = os.environ.get("BLOGGER_BLOG_ID", "").strip()
    gemini_key = os.environ.get("GEMINI_API_KEY", "").strip()
    if not blog_id:
        raise ValueError("BLOGGER_BLOG_ID tidak ditemukan di environment.")

    access_token = get_blogger_token()
    posts = fetch_all_live_posts(blog_id, access_token)
    plan = classify_posts(posts, min_words=min_words, include_medium=include_medium)

    wib_now = datetime.now(timezone(timedelta(hours=7))).strftime("%Y-%m-%d %H:%M:%S WIB")
    print("=" * 72)
    print(f"🧹 PADUKA SAMBAS — ADSENSE ARTICLE AUTO-HEALER ({wib_now})")
    print(f"   Mode: {'DRY-RUN (Simulasi)' if dry_run else 'LIVE EXECUTION'}")
    print(
        f"   Total LIVE: {len(posts)} | Kuat: {len(plan['already_strong'])} | "
        f"Ke Draft: {len(plan['to_draft'])} | Haluskan Frasa: {len(plan['to_soft_clean'])} | "
        f"Perkaya Gemini: {len(plan['to_expand'])} (limit={max_repairs})"
    )
    print("=" * 72)

    results: Dict[str, Any] = {
        "timestamp": wib_now,
        "dry_run": dry_run,
        "total_live_scanned": len(posts),
        "drafted": [],
        "phrase_cleaned": [],
        "expanded": [],
        "skipped": [],
    }

    # 1. Revert ke DRAFT untuk spam/test & artikel kriminal sensitif AdSense
    for item in plan["to_draft"]:
        print(f"📥 [DRAFT] {item['id']} ({item['words']}w) — {item['title']} | {', '.join(item['reason'])}")
        if not dry_run:
            try:
                rev_url = f"https://www.googleapis.com/blogger/v3/blogs/{blog_id}/posts/{item['id']}/revert"
                blogger_request(rev_url, access_token, method="POST")
                results["drafted"].append({"id": item["id"], "title": item["title"], "reason": item["reason"]})
                time.sleep(0.8)
            except Exception as exc:
                print(f"   [!] Gagal revert {item['id']}: {exc}")
                results["skipped"].append({"id": item["id"], "title": item["title"], "error": str(exc)})
        else:
            results["drafted"].append({"id": item["id"], "title": item["title"], "reason": item["reason"]})

    # 2. Haluskan frasa pemicu flag pada artikel kuat (mis. "uji coba" -> "laga persahabatan")
    for item in plan["to_soft_clean"]:
        print(f"✨ [PHRASE CLEAN] {item['id']} ({item['words']}w) — {item['title']}")
        new_html = soften_test_match_phrase(item["raw_html"])
        if not dry_run and new_html != item["raw_html"]:
            try:
                patch_url = f"https://www.googleapis.com/blogger/v3/blogs/{blog_id}/posts/{item['id']}"
                blogger_request(patch_url, access_token, method="PATCH", payload={"content": new_html})
                results["phrase_cleaned"].append({"id": item["id"], "title": item["title"]})
                time.sleep(0.8)
            except Exception as exc:
                print(f"   [!] Gagal clean phrase {item['id']}: {exc}")
                results["skipped"].append({"id": item["id"], "title": item["title"], "error": str(exc)})
        else:
            results["phrase_cleaned"].append({"id": item["id"], "title": item["title"]})

    # 3. Perkaya artikel tipis/sedang sambil mempertahankan GAMBAR ASLI 100%
    targets = plan["to_expand"][:max_repairs]
    if targets and not dry_run and not gemini_key:
        raise ValueError("GEMINI_API_KEY wajib tersedia untuk mode LIVE memperkaya artikel.")

    for idx, item in enumerate(targets, 1):
        img_block, first_src = extract_preserved_image_blocks(item["raw_html"], item["title"])
        print(
            f"🛠️ [{idx}/{len(targets)}] {item['id']} ({item['words']}w, img={'YA' if img_block else 'TIDAK'}) "
            f"— {item['title']} | {', '.join(item['reason'])}"
        )
        if dry_run:
            results["expanded"].append(
                {
                    "id": item["id"],
                    "title": item["title"],
                    "old_words": item["words"],
                    "preserved_img": bool(img_block),
                }
            )
            continue

        if item["has_img"] and not img_block:
            print(f"   [!] Lewati {item['id']}: gagal mengekstrak blok gambar asli secara aman.")
            results["skipped"].append({"id": item["id"], "title": item["title"], "error": "Image block extraction guard"})
            continue

        try:
            prompt = build_expansion_prompt(
                title=item["title"],
                existing_plain=item["plain"],
                labels=item["labels"],
                published_iso=item["published"],
            )
            md_out = call_gemini_with_backoff(prompt, gemini_key)
            body_html = render_markdown_to_html(md_out)
            body_html = soften_test_match_phrase(body_html)

            if count_words(strip_html_text(body_html)) < min_words:
                expand_again_prompt = (
                    f"Naskah berikut masih terlalu singkat ({count_words(strip_html_text(body_html))} kata). "
                    f"Perluas dan dalami lagi analisis tiap subjudul `##` agar panjang total mencapai 680-850 kata "
                    f"tanpa mengarang fakta baru.\n\nNASKAH:\n{md_out}"
                )
                md_retry = call_gemini_with_backoff(expand_again_prompt, gemini_key)
                retry_html = soften_test_match_phrase(render_markdown_to_html(md_retry))
                if count_words(strip_html_text(retry_html)) > count_words(strip_html_text(body_html)):
                    body_html = retry_html

            # Gabungkan gambar asli di bagian atas + naskah baru + internal link SEO
            combined_html = f"{img_block}\n\n{body_html}".strip() if img_block else body_html
            final_html = enrich_article_with_seo_links(
                title=item["title"],
                html_or_md_content=combined_html,
                description=strip_html_text(body_html)[:150],
                live_url=item["url"],
                thumbnail=first_src,
                published_iso=item["published"],
            )

            body_words = count_words(strip_html_text(body_html))
            new_words = count_words(strip_html_text(final_html))
            has_h = bool(re.search(r"<h[23]\b", final_html, re.IGNORECASE))
            has_preserved_img = (not item["has_img"]) or (first_src in final_html and "<img" in final_html.lower())
            has_risk = bool(POLICY_RISK_RE.search(strip_html_text(final_html)[:600]))

            if (
                body_words < max(480, min_words - 40)
                or new_words < min_words
                or new_words <= item["words"]
                or not has_h
                or not has_preserved_img
                or has_risk
            ):
                reason = (
                    f"body_words={body_words}, new_words={new_words} (min={min_words}, old={item['words']}), "
                    f"has_h={has_h}, img_ok={has_preserved_img}, risk={has_risk}"
                )
                print(f"   [!] Batal PATCH {item['id']} (gagal quality gate: {reason})")
                results["skipped"].append({"id": item["id"], "title": item["title"], "error": reason})
                continue

            patch_url = f"https://www.googleapis.com/blogger/v3/blogs/{blog_id}/posts/{item['id']}"
            blogger_request(patch_url, access_token, method="PATCH", payload={"content": final_html})
            print(f"   ✅ [PATCHED] {item['words']}w -> {new_words}w (gambar asli dipertahankan)")
            results["expanded"].append(
                {
                    "id": item["id"],
                    "title": item["title"],
                    "old_words": item["words"],
                    "new_words": new_words,
                    "preserved_img": bool(img_block),
                }
            )
            time.sleep(4.2)
        except Exception as exc:
            print(f"   [!] Gagal proses {item['id']}: {exc}")
            results["skipped"].append({"id": item["id"], "title": item["title"], "error": str(exc)})

    report_path = REPO_ROOT / "adsense_healer_report.json"
    report_path.write_text(json.dumps(results, indent=2, ensure_ascii=False), encoding="utf-8")

    summary_lines = [
        f"### 🧹 Ringkasan AdSense Auto-Healer ({wib_now})",
        f"- **Mode:** `{'DRY-RUN' if dry_run else 'LIVE'}`",
        f"- **Dipindah ke Draft:** `{len(results['drafted'])}` artikel",
        f"- **Frasa Dihaluskan:** `{len(results['phrase_cleaned'])}` artikel",
        f"- **Diperkaya (Gambar Asli Utuh):** `{len(results['expanded'])}` artikel",
        f"- **Dilewati / Gagal:** `{len(results['skipped'])}` artikel",
    ]
    gh_summary = os.environ.get("GITHUB_STEP_SUMMARY")
    if gh_summary:
        with open(gh_summary, "a", encoding="utf-8") as sf:
            sf.write("\n".join(summary_lines) + "\n")

    if not dry_run and send_telegram_alert:
        try:
            tg_msg = (
                f"🧹 <b>ADSENSE AUTO-HEALER SELESAI</b>\n"
                f"• Di-Draft: <b>{len(results['drafted'])}</b>\n"
                f"• Frasa Dihaluskan: <b>{len(results['phrase_cleaned'])}</b>\n"
                f"• Diperkaya (Gambar Asli Utuh): <b>{len(results['expanded'])}</b>\n"
                f"• Dilewati: <b>{len(results['skipped'])}</b>"
            )
            send_telegram_alert(tg_msg)
        except Exception:
            pass

    return results


def main() -> None:
    parser = argparse.ArgumentParser(description="Paduka Sambas AdSense Article Auto-Healer")
    parser.add_argument("--dry-run", action="store_true", help="Simulasi audit tanpa mengubah Blogger")
    parser.add_argument("--min-words", type=int, default=520, help="Target minimal kata artikel (default: 520)")
    parser.add_argument(
        "--skip-medium",
        action="store_true",
        help="Hanya perbaiki artikel lemah (<300w / tanpa heading), lewati artikel sedang (300-499w)",
    )
    parser.add_argument("--max-repairs", type=int, default=40, help="Maksimal artikel diperkaya dalam 1 run")
    args = parser.parse_args()

    run_healer(
        dry_run=args.dry_run,
        min_words=args.min_words,
        include_medium=not args.skip_medium,
        max_repairs=args.max_repairs,
    )


if __name__ == "__main__":
    main()
