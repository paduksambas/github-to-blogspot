#!/usr/bin/env python3
"""
TikTok Shop Affiliate Product Research Radar — Paduka Sambas
Memperbarui database riset produk paling dicari di TikTok Shop Indonesia
dengan sinyal tren live dari Google Trends Indonesia & Berita Lifestyle/Tekno,
lalu menyinkronkannya ke docs/tiktok_affiliate_db.json agar dapat dicari & disaring
langsung dari Dashboard Paduka Sambas (Tab TikTok Studio).
"""

import json
import os
import re
import urllib.request
import xml.etree.ElementTree as ET
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Dict, List

ROOT_DIR = Path(__file__).resolve().parent.parent
SRC_DB = ROOT_DIR / "data" / "tiktok_affiliate_research_db.json"
DOCS_DB = ROOT_DIR / "docs" / "tiktok_affiliate_db.json"

TREND_FEEDS = [
    ("Google Trends ID", "https://trends.google.co.id/trending/rss?geo=ID"),
    ("Google News Tekno & Gadget", "https://news.google.com/rss/search?q=gadget+OR+smartphone+OR+charger+OR+powerbank+indonesia&hl=id&gl=ID&ceid=ID:id"),
    ("Google News Cuaca & Hujan", "https://news.google.com/rss/search?q=hujan+deras+OR+cuaca+panas+BMKG+indonesia&hl=id&gl=ID&ceid=ID:id"),
    ("Google News Finansial & Hemat", "https://news.google.com/rss/search?q=tips+keuangan+OR+menabung+OR+gaji+indonesia&hl=id&gl=ID&ceid=ID:id"),
]

CATEGORY_KEYWORDS = {
    "Gadget & Elektronik": ["hp", "smartphone", "charger", "baterai", "gadget", "ai", "teknologi", "laptop", "game", "kamera"],
    "Otomotif & Harian": ["hujan", "motor", "mobil", "mudik", "ban", "jalan", "banjir", "otomotif", "cuaca"],
    "Rumah Tangga & Solutif": ["hujan", "panas", "listrik", "padam", "bmkg", "rumah", "cuaca", "hemat", "air"],
    "Buku & Finansial": ["gaji", "keuangan", "nabung", "menabung", "ekonomi", "inflasi", "bisnis", "investasi", "uang"],
    "Kesehatan & Oral/Hair Care": ["flu", "kesehatan", "cuaca", "pancaroba", "tidur", "imun", "kopi", "rambut"],
    "Skincare & Personal Care": ["panas", "uv", "kulit", "skincare", "parfum", "sunscreen", "viral"],
}


def get_wib_now() -> str:
    wib = timezone(timedelta(hours=7))
    return datetime.now(wib).strftime("%Y-%m-%d %H:%M:%S WIB")


def fetch_live_headlines() -> List[Dict[str, str]]:
    headlines: List[Dict[str, str]] = []
    for name, url in TREND_FEEDS:
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
            with urllib.request.urlopen(req, timeout=12) as resp:
                xml_bytes = resp.read()
            root = ET.fromstring(xml_bytes)
            for item in root.findall(".//item")[:15]:
                title_el = item.find("title")
                if title_el is not None and title_el.text:
                    headlines.append({"source": name, "title": title_el.text.strip()})
        except Exception as e:
            print(f"[!] Gagal baca feed tren ({name}): {e}")
    return headlines


def enrich_and_sync_db() -> Dict:
    if not SRC_DB.exists():
        raise FileNotFoundError(f"Database sumber tidak ditemukan: {SRC_DB}")

    db = json.loads(SRC_DB.read_text(encoding="utf-8"))
    headlines = fetch_live_headlines()
    print(f"[*] Berhasil menarik {len(headlines)} sinyal tren live Indonesia.")

    for prod in db.get("products", []):
        cat = prod.get("category", "")
        kws = CATEGORY_KEYWORDS.get(cat, [])
        matched_titles = []
        for h in headlines:
            t_low = h["title"].lower()
            if any(re.search(rf"\b{re.escape(k)}\b", t_low) for k in kws):
                matched_titles.append(h["title"])
                if len(matched_titles) >= 2:
                    break

        boost = min(8, len(matched_titles) * 4)
        prod["live_trend_boost"] = boost
        prod["total_priority_score"] = round(
            (prod.get("demand_score", 85) * 0.45)
            + (prod.get("paduka_lara_fit_score", 85) * 0.35)
            + (min(25, prod.get("commission_num", 12)) * 0.8)
            + boost,
            1,
        )
        prod["live_trend_hook"] = matched_titles[0] if matched_titles else "Evergreen High-Demand Indonesia"

    # Urutkan default berdasarkan total_priority_score tertinggi
    db["products"].sort(key=lambda x: x.get("total_priority_score", 0), reverse=True)
    db["updated_at"] = get_wib_now()
    db["live_signals_scanned"] = len(headlines)

    SRC_DB.write_text(json.dumps(db, indent=2, ensure_ascii=False), encoding="utf-8")
    DOCS_DB.write_text(json.dumps(db, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"[+] Database riset produk TikTok ({len(db['products'])} produk) disinkronkan ke {DOCS_DB}")
    return db


if __name__ == "__main__":
    enrich_and_sync_db()
