#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Kalender pilar konten Paduka Sambas + anti-kelelahan kategori.
Pagi: harga/cuaca/lokal. Siang: nasional berdampak/ekonomi.
Malam: diskusi warga/viral ringan. Kategori yang terlalu sering tayang
hari ini diturunkan skornya agar penonton tidak bosan.
"""
from __future__ import annotations

import json
import os
from datetime import datetime, timedelta, timezone

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

PILLARS = {
    "pagi": ["harga", "cuaca", "banjir", "sembako", "pasar", "jalan", "sambas", "kalbar", "sekolah", "listrik", "air"],
    "siang": ["ekonomi", "kebijakan", "pemerintah", "bantuan", "blt", "harga", "nasional", "hukum"],
    "malam": ["viral", "warga", "diskusi", "unik", "lucu", "olahraga", "hiburan", "sambas"],
}

HISTORY_FILES = [
    "facebook_reels_history.json",
    "facebook_story_history.json",
    "facebook_published_history.json",
]


def _wib_hour() -> int:
    return datetime.now(timezone(timedelta(hours=7))).hour


def current_pillar(hour: int | None = None) -> str:
    h = _wib_hour() if hour is None else hour
    if h < 11:
        return "pagi"
    if h < 17:
        return "siang"
    return "malam"


def _today_category_counts() -> dict:
    today = datetime.now(timezone(timedelta(hours=7))).strftime("%Y-%m-%d")
    counts: dict = {}
    for name in HISTORY_FILES:
        path = os.path.join(REPO_ROOT, name)
        try:
            with open(path, encoding="utf-8") as fh:
                items = json.load(fh)
            if isinstance(items, dict):
                items = items.get("history", []) or list(items.values())
            for item in items if isinstance(items, list) else []:
                if not isinstance(item, dict):
                    continue
                if today not in str(item.get("published_at", "")):
                    continue
                cat = str(item.get("category", "")).lower()
                if cat:
                    counts[cat] = counts.get(cat, 0) + 1
        except Exception:
            continue
    return counts


def pillar_score_adjustment(title: str, summary: str = "", category: str = "") -> float:
    """Bonus pilar jam tayang, penalti kategori yang sudah sering tayang hari ini."""
    hay = f"{title} {summary} {category}".lower()
    pillar = current_pillar()
    bonus = 12.0 * sum(1 for kw in PILLARS[pillar] if kw in hay)
    # Lokal selalu dihargai di semua jam
    if "sambas" in hay or "kalimantan barat" in hay or "kalbar" in hay:
        bonus += 20.0
    counts = _today_category_counts()
    cat = str(category).lower()
    if cat and counts.get(cat, 0) >= 3:
        bonus -= 15.0 * (counts[cat] - 2)
    return bonus
