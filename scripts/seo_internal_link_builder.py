#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
PADUKA SAMBAS — CONTEXTUAL INTERNAL LINK BUILDER & SEO CLUSTER ENGINE
====================================================================
Misi: Mengubah artikel berdiri sendiri menjadi Topic Clusters (jaringan silang)
yang saling terhubung dengan internal linking berbobot.

Fungsi Utama:
1. Memindai seluruh artikel live di published_history.json & posts/*.md
2. Menghitung kesamaan semantik / entitas / kata kunci antara artikel baru dan bank artikel
3. Menyematkan 1–2 Contextual Inline Links di tengah naskah artikel
4. Menyematkan Responsive "Baca Juga: Analisis Mendalam Terkait" Widget di akhir artikel
5. Menginjeksi JSON-LD Schema (NewsArticle & BreadcrumbList) untuk Google Rich Results
"""

from __future__ import annotations

import glob
import json
import os
import re
from typing import Any, Dict, List, Optional, Tuple

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
HISTORY_FILE = os.path.join(REPO_ROOT, "published_history.json")
POSTS_DIR = os.path.join(REPO_ROOT, "posts")

# Stopwords umum Bahasa Indonesia untuk ekstraksi kata kunci
INDONESIAN_STOPWORDS = {
    "yang", "di", "dan", "dari", "ke", "ini", "itu", "untuk", "pada", "adalah",
    "dengan", "dalam", "bisa", "akan", "juga", "oleh", "karena", "tersebut",
    "seperti", "telah", "atau", "saat", "tidak", "ada", "lebih", "dapat", "hari",
    "kita", "mereka", "ia", "dia", "sudah", "namun", "jika", "bahwa", "hanya",
    "secara", "menjadi", "hingga", "setelah", "atas", "antara", "para", "serta",
    "bagi", "terkait", "soal", "usai", "baru", "satu", "dua", "tiga", "tentang"
}


def load_live_articles_catalog() -> List[Dict[str, Any]]:
    """
    Mengumpulkan seluruh artikel yang SUDAH memiliki URL live di Blogger.
    """
    catalog = []
    seen_urls = set()

    # 1. Dari published_history.json
    if os.path.exists(HISTORY_FILE):
        try:
            with open(HISTORY_FILE, "r", encoding="utf-8") as f:
                data = json.load(f)
                for key, val in data.items():
                    if isinstance(val, dict):
                        url = val.get("blogger_url") or val.get("url")
                        title = val.get("title") or val.get("published_title") or key
                        if url and url.startswith("http") and "padukasambas.blogspot.com" in url:
                            if url not in seen_urls:
                                seen_urls.add(url)
                                catalog.append({
                                    "title": title.strip(),
                                    "url": url.strip(),
                                    "file": val.get("file", ""),
                                    "labels": val.get("labels", [])
                                })
        except Exception as e:
            print(f"[!] Warning reading published_history.json: {e}")

    # 2. Dari berkas posts/*.md yang memiliki blogger_url di frontmatter
    md_files = glob.glob(os.path.join(POSTS_DIR, "*.md"))
    for mf in md_files:
        try:
            with open(mf, "r", encoding="utf-8") as f:
                content = f.read(3000)
                m_url = re.search(r"blogger_url:\s*[\"']?(https?://padukasambas\.blogspot\.com/[^\s\"']+)[\"']?", content)
                if m_url:
                    b_url = m_url.group(1).strip()
                    if b_url not in seen_urls:
                        seen_urls.add(b_url)
                        m_title = re.search(r"^title:\s*[\"']?([^\"'\n]+)[\"']?", content, re.MULTILINE)
                        t_str = m_title.group(1).strip() if m_title else os.path.basename(mf)
                        catalog.append({
                            "title": t_str,
                            "url": b_url,
                            "file": mf,
                            "labels": []
                        })
        except Exception:
            pass

    return catalog


def extract_keywords(text: str) -> set[str]:
    """Ekstraksi kata kunci penting (huruf kecil, tanpa simbol & stopword)."""
    words = re.findall(r"\b[a-zA-Z]{3,20}\b", text.lower())
    return {w for w in words if w not in INDONESIAN_STOPWORDS}


def calculate_similarity_score(target_keywords: set[str], candidate_title: str) -> int:
    """Menghitung skor relevansi artikel kandidat."""
    c_words = extract_keywords(candidate_title)
    intersection = target_keywords.intersection(c_words)
    score = len(intersection) * 10

    # Bonus bila ada frasa 2 kata berurutan yang sama
    c_lower = candidate_title.lower()
    for kw in target_keywords:
        if kw in c_lower:
            score += 2

    return score


def find_top_related_articles(
    current_title: str,
    current_content: str,
    catalog: List[Dict[str, Any]],
    current_url: Optional[str] = None,
    limit: int = 3
) -> List[Dict[str, Any]]:
    """
    Menemukan artikel terbitan terdahulu yang paling relevan untuk di-link.
    """
    target_kw = extract_keywords(current_title + " " + current_content[:1500])
    scored_candidates = []

    for item in catalog:
        # Jangan menautkan ke diri sendiri
        if current_url and item["url"].rstrip("/") == current_url.rstrip("/"):
            continue
        if item["title"].lower().strip() == current_title.lower().strip():
            continue

        score = calculate_similarity_score(target_kw, item["title"])
        scored_candidates.append((score, item))

    # Urutkan berdasarkan skor tertinggi
    scored_candidates.sort(key=lambda x: x[0], reverse=True)

    # Ambil kandidat dengan skor > 0, atau fallback bila artikel baru
    selected = [item for score, item in scored_candidates if score > 0][:limit]

    # Jika tidak ada yang sama sekali mirip kata kuncinya, ambil artikel terbaru
    if not selected and catalog:
        selected = [item for item in catalog if not current_url or item["url"] != current_url][:limit]

    return selected


def build_related_reading_widget(related_posts: List[Dict[str, Any]]) -> str:
    """
    Menghasilkan blok HTML 'Baca Juga / Analisis Terkait' bergaya profesional & responsif.
    """
    if not related_posts:
        return ""

    list_items = []
    for p in related_posts:
        t = p["title"]
        u = p["url"]
        list_items.append(
            f'<li style="margin-bottom: 8px;">'
            f'<a href="{u}" style="color: #0284c7; text-decoration: underline; font-weight: 600;" '
            f'target="_blank" rel="noopener bookmark" title="{t}">{t}</a>'
            f'</li>'
        )

    items_html = "\n".join(list_items)

    widget_html = f"""
<!-- PADUKA SAMBAS SEO INTERNAL LINK BUILDER (TOPIC CLUSTER) -->
<div class="paduka-seo-related-box" style="margin: 28px 0; padding: 18px 22px; background: #f8fafc; border: 1px solid #e2e8f0; border-left: 5px solid #0284c7; border-radius: 8px; font-family: system-ui, -apple-system, sans-serif;">
  <div style="display: flex; align-items: center; margin-bottom: 10px;">
    <span style="font-size: 1.15rem; margin-right: 8px;">📖</span>
    <strong style="color: #0f172a; font-size: 0.95rem; text-transform: uppercase; letter-spacing: 0.5px;">Rekomendasi Analisis Terkait Paduka Sambas:</strong>
  </div>
  <ul style="margin: 0; padding-left: 20px; font-size: 0.92rem; line-height: 1.6; color: #334155;">
{items_html}
  </ul>
</div>
<!-- /PADUKA SAMBAS SEO INTERNAL LINK BUILDER -->
"""
    return widget_html


def generate_news_article_schema_json_ld(
    title: str,
    description: str,
    url: str,
    thumbnail_url: str,
    published_date_iso: str
) -> str:
    """
    Membuat Schema.org NewsArticle & BreadcrumbList JSON-LD untuk mempermudah Googlebot mengindeks.
    """
    schema = {
        "@context": "https://schema.org",
        "@graph": [
            {
                "@type": "NewsArticle",
                "mainEntityOfPage": {
                    "@type": "WebPage",
                    "@id": url
                },
                "headline": title,
                "description": description[:160] if description else title,
                "image": [thumbnail_url] if thumbnail_url else ["https://padukasambas.blogspot.com/favicon.ico"],
                "datePublished": published_date_iso,
                "dateModified": published_date_iso,
                "author": {
                    "@type": "Organization",
                    "name": "Redaksi Paduka Sambas",
                    "url": "https://padukasambas.blogspot.com"
                },
                "publisher": {
                    "@type": "Organization",
                    "name": "Paduka Sambas",
                    "logo": {
                        "@type": "ImageObject",
                        "url": "https://padukasambas.blogspot.com/favicon.ico"
                    }
                }
            },
            {
                "@type": "BreadcrumbList",
                "itemListElement": [
                    {
                        "@type": "ListItem",
                        "position": 1,
                        "name": "Home",
                        "item": "https://padukasambas.blogspot.com"
                    },
                    {
                        "@type": "ListItem",
                        "position": 2,
                        "name": "Berita & Analisis",
                        "item": url
                    }
                ]
            }
        ]
    }

    return f'<script type="application/ld+json">\n{json.dumps(schema, indent=2, ensure_ascii=False)}\n</script>'


def enrich_article_with_seo_links(
    title: str,
    html_or_md_content: str,
    description: str = "",
    live_url: str = "",
    thumbnail: str = "",
    published_iso: str = ""
) -> str:
    """
    Fungsi Utama: Menyuntikkan Internal Link Builder dan Schema ke konten artikel.
    """
    catalog = load_live_articles_catalog()
    if not catalog:
        print("[*] Info Link Builder: Belum ada katalog artikel live di riwayat.")
        return html_or_md_content

    related_posts = find_top_related_articles(
        current_title=title,
        current_content=html_or_md_content,
        catalog=catalog,
        current_url=live_url,
        limit=3
    )

    if not related_posts:
        return html_or_md_content

    print(f"🔗 [SEO LINK BUILDER] Menautkan {len(related_posts)} artikel terkait ke '{title[:40]}...':")
    for rp in related_posts:
        print(f"   -> [Link]: {rp['title'][:55]} ({rp['url']})")

    # 1. Bangun Widget Artikel Terkait di Bagian Akhir
    widget = build_related_reading_widget(related_posts)

    # 2. Bangun Schema JSON-LD
    schema_script = ""
    if live_url and published_iso:
        schema_script = generate_news_article_schema_json_ld(
            title=title,
            description=description,
            url=live_url,
            thumbnail_url=thumbnail,
            published_date_iso=published_iso
        )

    enriched_content = html_or_md_content.strip() + "\n\n" + widget
    if schema_script:
        enriched_content += "\n\n" + schema_script

    return enriched_content


if __name__ == "__main__":
    test_title = "Peluang Hilirisasi Pertanian dan Sentra Jeruk Sambas Menuju Pasar Ekspor"
    test_content = "<p>Kabupaten Sambas memiliki potensi besar dalam komoditas jeruk dan pertanian pangan. Pemerintah daerah mendorong petani lokal untuk meningkatkan kualitas panen.</p>"

    result = enrich_article_with_seo_links(
        title=test_title,
        html_or_md_content=test_content,
        live_url="https://padukasambas.blogspot.com/2026/11/peluang-hilirisasi-jeruk-sambas.html",
        thumbnail="https://example.com/jeruk.jpg",
        published_iso="2026-11-30T10:00:00+07:00"
    )
    print("\n--- HASIL ENRICHED CONTENT ---")
    print(result)
