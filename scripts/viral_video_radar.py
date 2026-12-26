#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
PADUKA SAMBAS — RADAR VIDEO PALING NAIK (Autonomous Viral Video Discovery)
==========================================================================
Memindai feed Atom publik YouTube dari kanal berita Nasional & Regional Kalbar
tanpa membutuhkan API Key atau cookies, lalu menghitung skor momentum viral
berdasarkan kecepatan views/jam (velocity), lonjakan awal (surge), interaksi,
dan kecocokan audiens Sambas/Kalbar/kantong warga Indonesia.
"""

from __future__ import annotations

import argparse
import json
import math
import os
import re
import ssl
import sys
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional, Tuple

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SCRIPTS_DIR = os.path.dirname(os.path.abspath(__file__))
if SCRIPTS_DIR not in sys.path:
    sys.path.insert(0, SCRIPTS_DIR)
if REPO_ROOT not in sys.path:
    sys.path.insert(0, REPO_ROOT)

SSL_CONTEXT = ssl.create_default_context()
SSL_CONTEXT.check_hostname = False
SSL_CONTEXT.verify_mode = ssl.CERT_NONE

ATOM_NS = {
    "a": "http://www.w3.org/2005/Atom",
    "m": "http://search.yahoo.com/mrss/",
    "yt": "http://www.youtube.com/xml/schemas/2015",
}

# Daftar kanal YouTube resmi terverifikasi (ID channel diverifikasi langsung via RSS 200 OK)
VERIFIED_VIRAL_YOUTUBE_CHANNELS: List[Dict[str, Any]] = [
    # --- Regional Kalbar / Lokal ---
    {
        "id": "yt-kompastv-pontianak",
        "name": "KompasTV Pontianak",
        "channel_id": "UCVjMTVNEv9GxE4PHxRyqJww",
        "is_regional_kalbar": True,
    },
    {
        "id": "yt-pontianak-informasi",
        "name": "Pontianak Informasi",
        "channel_id": "UCe-59LqL6SLD21wlhOpe7_A",
        "is_regional_kalbar": True,
    },
    # --- Nasional Viral & Berita Cepat Naik ---
    {
        "id": "yt-kompas-tv",
        "name": "Kompas TV",
        "channel_id": "UC5BMIWZe9isJXLZZWPWvBlg",
        "is_regional_kalbar": False,
    },
    {
        "id": "yt-narasi",
        "name": "Narasi Newsroom",
        "channel_id": "UCnOf30K0d0e8M7mc4FUzR0A",
        "is_regional_kalbar": False,
    },
    {
        "id": "yt-metro-tv",
        "name": "Metro TV",
        "channel_id": "UCzl0OrB3-ehunyotIQvK77A",
        "is_regional_kalbar": False,
    },
    {
        "id": "yt-tvone",
        "name": "tvOne News",
        "channel_id": "UCER4rvDnRBPr_ncYW4UCZjg",
        "is_regional_kalbar": False,
    },
    {
        "id": "yt-kompascom",
        "name": "Kompas.com",
        "channel_id": "UCPAxpUn1mrn14xU0JpsLhDg",
        "is_regional_kalbar": False,
    },
    {
        "id": "yt-cnbc-id",
        "name": "CNBC Indonesia",
        "channel_id": "UCGN9JsnkvK05v2lnTI_-uGA",
        "is_regional_kalbar": False,
    },
    {
        "id": "yt-official-inews",
        "name": "Official iNews",
        "channel_id": "UCoSkllfpgmFHtbVK835QaQg",
        "is_regional_kalbar": False,
    },
    {
        "id": "yt-detikcom",
        "name": "detikcom",
        "channel_id": "UCuMAjEaSMj7q7YLf0xW1MjQ",
        "is_regional_kalbar": False,
    },
    {
        "id": "yt-tribunnews",
        "name": "Tribunnews",
        "channel_id": "UCmxAIW7RDDC88EPk4ry16Kg",
        "is_regional_kalbar": False,
    },
]

# Kanal birokrasi/seremonial yang di-skip dari radar viral klip cepat
LOW_VELOCITY_SKIP_IDS = {"yt-bps-ri"}

EXTRA_LIVE_PHRASES = [
    "#live",
    "live streaming",
    "breaking news -",
    "[live]",
    "(live)",
]

EXTRA_LONG_OR_FILLER_PHRASES = [
    "full episode",
    "podcast full",
    "sapa indonesia",
    "primetime news",
    "kompas malam",
    "kompas petang",
    "kompas pagi",
    "kompas siang",
    "kilas malam",
    "kilas pagi",
    "headline news",
    "top news",
]

LOCAL_KALBAR_KW = [
    "sambas", "kalimantan barat", "kalbar", "pontianak", "singkawang",
    "mempawah", "bengkayang", "ketapang", "sintang", "kapuas hulu", "kubu raya",
]

WALLET_KW = [
    "bbm", "pertalite", "pertamax", "lpg", "gas 3 kg", "bansos", "blt", "pkh", "bpnt",
    "sembako", "beras", "harga", "listrik", "pln", "bpjs", "gaji", "umr", "ump", "thr",
    "pajak", "ppn", "subsidi", "tarif", "tol", "tiket", "mudik", "cpns", "pppk",
    "beasiswa", "kur", "pinjol", "penipuan", "rekening",
]

VIRAL_CITIZEN_KW = [
    "viral", "aturan baru", "tilang", "etle", "sim", "stnk", "kpk", "korupsi", "ott",
    "polisi", "tersangka", "vonis", "cuaca ekstrem", "bmkg", "banjir", "longsor", "gempa",
    "jalan rusak", "jembatan", "sekolah", "umkm", "petani", "nelayan", "sawit", "karet",
]

ID_ANCHOR_KW = ["indonesia", "wni", "rupiah", "sambas", "kalbar", "pontianak", "jakarta", "prabowo", "kemlu"]

GLOBAL_KW = [
    "argentina", "ekuador", "lebanon", "hizbullah", "israel", "gaza", "palestina",
    "ukraina", "rusia", "iran", "nato", "uni eropa", "xi jinping", "donald trump",
    "as-china", "amerika serikat", "timur tengah", "venezuela", "kolombia", "peru",
    "chile", "suriah", "yaman", "sudan", "afrika selatan", "meksiko", "kanada",
    "prancis", "jerman", "inggris", "korea utara", "taiwan",
]


def _extract_channel_id_from_url(url: str) -> str:
    m = re.search(r"channel_id=(UC[a-zA-Z0-9_-]{22})", str(url or ""))
    return m.group(1) if m else ""


def _extract_youtube_video_id(url: str) -> str:
    u = str(url or "").strip()
    if not u:
        return ""
    m = re.search(r"(?:v=|/shorts/|youtu\.be/)([A-Za-z0-9_-]{11})", u)
    return m.group(1) if m else ""


def _build_channel_list() -> List[Dict[str, Any]]:
    """Gabungkan VERIFIED_VIRAL_YOUTUBE_CHANNELS dengan kanal YouTube dari katalog MD-V14 (deduplikasi channel_id)."""
    channels: List[Dict[str, Any]] = []
    seen_ids = set()

    for ch in VERIFIED_VIRAL_YOUTUBE_CHANNELS:
        cid = ch["channel_id"]
        if cid in seen_ids:
            continue
        seen_ids.add(cid)
        channels.append(dict(ch))

    try:
        try:
            from facebook_viral_publisher import load_mdv14_feed_catalog
        except ImportError:
            from scripts.facebook_viral_publisher import load_mdv14_feed_catalog

        mdv14_feeds = load_mdv14_feed_catalog()
        for f in mdv14_feeds:
            if not isinstance(f, dict) or not f.get("enabled", True):
                continue
            fid = str(f.get("id") or "").strip().lower()
            if fid in LOW_VELOCITY_SKIP_IDS:
                continue
            furl = str(f.get("url") or "")
            if "youtube.com/feeds/videos.xml" not in furl.lower():
                continue
            cid = _extract_channel_id_from_url(furl)
            if not cid or cid in seen_ids:
                continue
            seen_ids.add(cid)
            fname = str(f.get("name") or f.get("publisher") or cid).replace("YouTube ", "").strip()
            is_kalbar = any(k in fname.lower() for k in ("kalbar", "pontianak", "sambas", "singkawang"))
            channels.append({
                "id": fid or f"yt-{cid}",
                "name": fname,
                "channel_id": cid,
                "is_regional_kalbar": is_kalbar,
            })
    except Exception as exc:
        print(f"[*] Radar info: gagal membaca tambahan kanal MD-V14 ({str(exc)[:80]}), memakai daftar terverifikasi.")

    return channels


def _parse_iso_utc(raw_dt: str) -> Optional[datetime]:
    s = str(raw_dt or "").strip()
    if not s:
        return None
    try:
        dt = datetime.fromisoformat(s.replace("Z", "+00:00"))
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        return dt.astimezone(timezone.utc)
    except Exception:
        return None


def fetch_youtube_channel_videos(channel_info: Dict[str, Any], timeout: int = 10) -> List[Dict[str, Any]]:
    """Ambil daftar video terbaru beserta views/likes/umur dari Atom RSS publik YouTube."""
    cid = str(channel_info.get("channel_id") or "").strip()
    ch_name = str(channel_info.get("name") or cid).strip()
    is_regional = bool(channel_info.get("is_regional_kalbar", False))
    if not cid:
        return []

    feed_url = f"https://www.youtube.com/feeds/videos.xml?channel_id={urllib.parse.quote(cid)}"
    req = urllib.request.Request(
        feed_url,
        headers={
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (PadukaRadar/1.0)",
            "Accept": "application/atom+xml,application/xml,text/xml;q=0.9,*/*;q=0.8",
        },
    )
    items: List[Dict[str, Any]] = []
    now_utc = datetime.now(timezone.utc)

    try:
        with urllib.request.urlopen(req, timeout=timeout, context=SSL_CONTEXT) as resp:
            xml_bytes = resp.read()
        root = ET.fromstring(xml_bytes)
    except Exception as exc:
        print(f"[*] Radar skip '{ch_name}': {str(exc)[:90]}")
        return []

    for entry in root.findall("a:entry", ATOM_NS):
        video_id = (entry.findtext("yt:videoId", default="", namespaces=ATOM_NS) or "").strip()
        title = re.sub(r"\s+", " ", (entry.findtext("a:title", default="", namespaces=ATOM_NS) or "")).strip()
        pub_raw = (entry.findtext("a:published", default="", namespaces=ATOM_NS) or "").strip()
        pub_dt = _parse_iso_utc(pub_raw)
        if not video_id or not title or not pub_dt:
            continue

        age_hours = max(0.25, (now_utc - pub_dt).total_seconds() / 3600.0)
        url = f"https://www.youtube.com/watch?v={video_id}"

        group = entry.find("m:group", ATOM_NS)
        summary = ""
        views = 0
        likes = 0
        if group is not None:
            raw_desc = group.findtext("m:description", default="", namespaces=ATOM_NS) or ""
            summary = re.sub(r"\s+", " ", raw_desc).strip()[:350]
            community = group.find("m:community", ATOM_NS)
            if community is not None:
                stats_el = community.find("m:statistics", ATOM_NS)
                if stats_el is not None:
                    try:
                        views = int(stats_el.attrib.get("views") or 0)
                    except ValueError:
                        views = 0
                rating_el = community.find("m:starRating", ATOM_NS)
                if rating_el is not None:
                    try:
                        likes = int(rating_el.attrib.get("count") or 0)
                    except ValueError:
                        likes = 0

        items.append({
            "video_id": video_id,
            "url": url,
            "title": title,
            "channel": ch_name,
            "channel_id": cid,
            "published_at": pub_dt.isoformat(),
            "age_hours": round(age_hours, 2),
            "views": views,
            "likes": likes,
            "summary": summary,
            "is_regional_kalbar": is_regional,
        })

    return items


def _load_safety_helpers():
    try:
        from facebook_viral_publisher import is_duplicate_news, is_meta_compliant
    except ImportError:
        from scripts.facebook_viral_publisher import is_duplicate_news, is_meta_compliant

    try:
        from facebook_reels_publisher import is_boring_or_ceremonial_reels_topic, is_live_video
    except ImportError:
        from scripts.facebook_reels_publisher import is_boring_or_ceremonial_reels_topic, is_live_video

    return is_duplicate_news, is_meta_compliant, is_live_video, is_boring_or_ceremonial_reels_topic


def _is_video_id_in_history(video_id: str, history: Optional[List[Dict[str, Any]]]) -> bool:
    if not video_id or not history:
        return False
    for entry in history:
        if not isinstance(entry, dict):
            continue
        hist_url = str(entry.get("url") or "")
        if video_id in hist_url:
            return True
    return False


def _is_live_or_filler(
    title: str,
    summary: str,
    channel: str,
    is_live_fn,
    is_boring_fn,
) -> Tuple[bool, str]:
    t_low = str(title or "").lower()
    if is_live_fn(title) or any(p in t_low for p in EXTRA_LIVE_PHRASES):
        return True, "live"
    if is_boring_fn(title, summary, channel):
        return True, "ceremonial"
    if any(p in t_low for p in EXTRA_LONG_OR_FILLER_PHRASES):
        return True, "tv_filler"
    return False, ""


def score_viral_video_candidate(item: Dict[str, Any]) -> Dict[str, Any]:
    """Hitung skor momentum viral (kecepatan views/jam + lonjakan + interaksi + kecocokan audiens)."""
    views = max(0, int(item.get("views") or 0))
    likes = max(0, int(item.get("likes") or 0))
    age_hours = max(0.25, float(item.get("age_hours") or 1.0))
    title = str(item.get("title") or "")
    summary = str(item.get("summary") or "")
    is_regional = bool(item.get("is_regional_kalbar", False))

    views_per_hour = views / max(age_hours, 0.35)
    velocity_score = min(95.0, math.log10(max(1.0, views_per_hour)) * 24.0)

    surge_bonus = 0.0
    if age_hours <= 3.0 and views_per_hour >= 300.0:
        surge_bonus = 25.0
    elif age_hours <= 6.0 and views_per_hour >= 200.0:
        surge_bonus = 18.0
    elif age_hours <= 12.0 and views_per_hour >= 150.0:
        surge_bonus = 10.0

    engagement_bonus = 0.0
    if views >= 200 and likes > 0:
        engagement_bonus = min(15.0, (likes / views) * 350.0)

    hay = f"{title} {summary}".lower()
    audience_fit = 0.0
    if is_regional:
        audience_fit += 25.0

    local_hits = sum(1 for kw in LOCAL_KALBAR_KW if kw in hay)
    audience_fit += min(56.0, 28.0 * local_hits)

    wallet_hits = sum(1 for kw in WALLET_KW if kw in hay)
    audience_fit += min(54.0, 18.0 * wallet_hits)

    citizen_hits = sum(1 for kw in VIRAL_CITIZEN_KW if kw in hay)
    audience_fit += min(42.0, 14.0 * citizen_hits)

    if any(kw in hay for kw in GLOBAL_KW) and not any(ak in hay for ak in ID_ANCHOR_KW):
        audience_fit -= 60.0

    if "#shorts" in hay:
        audience_fit += 8.0

    total_score = velocity_score + surge_bonus + engagement_bonus + audience_fit

    scored = dict(item)
    scored["views_per_hour"] = round(views_per_hour, 1)
    scored["velocity_score"] = round(velocity_score, 2)
    scored["surge_bonus"] = round(surge_bonus, 2)
    scored["engagement_bonus"] = round(engagement_bonus, 2)
    scored["audience_fit"] = round(audience_fit, 2)
    scored["score"] = round(total_score, 2)
    return scored


def _filter_and_score(
    raw_videos: List[Dict[str, Any]],
    max_age_hours: float,
    min_regional_views: int,
    min_national_views: int,
    reels_history: List[Dict[str, Any]],
    all_published_items: List[Dict[str, Any]],
    force: bool,
) -> List[Dict[str, Any]]:
    is_duplicate_news, is_meta_compliant, is_live_fn, is_boring_fn = _load_safety_helpers()
    candidates: List[Dict[str, Any]] = []
    seen_vids = set()

    for vid in raw_videos:
        video_id = vid.get("video_id", "")
        if not video_id or video_id in seen_vids:
            continue
        seen_vids.add(video_id)

        if float(vid.get("age_hours", 999.0)) > max_age_hours:
            continue

        title = vid.get("title", "")
        url = vid.get("url", "")
        summary = vid.get("summary", "")
        channel = vid.get("channel", "")

        # Anti-duplikasi mutlak terhadap riwayat Reels
        if _is_video_id_in_history(video_id, reels_history):
            continue
        is_r_dup, _ = is_duplicate_news(title, url, reels_history)
        if is_r_dup:
            continue

        # Anti-duplikasi lintas pilar (diabaikan bila force=True)
        if not force and all_published_items:
            if _is_video_id_in_history(video_id, all_published_items):
                continue
            is_all_dup, _ = is_duplicate_news(title, url, all_published_items)
            if is_all_dup:
                continue

        # Kepatuhan Meta
        safe, _ = is_meta_compliant({"title": title, "summary": summary})
        if not safe:
            continue

        # Filter LIVE & filler/seremonial
        bad_topic, _ = _is_live_or_filler(title, summary, channel, is_live_fn, is_boring_fn)
        if bad_topic:
            continue

        # Minimal traksi awal
        views = int(vid.get("views") or 0)
        min_v = min_regional_views if vid.get("is_regional_kalbar") else min_national_views
        if views < min_v:
            continue

        candidates.append(score_viral_video_candidate(vid))

    candidates.sort(key=lambda x: (x["score"], x["views_per_hour"]), reverse=True)
    return candidates


def discover_top_viral_videos(
    reels_history: Optional[List[Dict[str, Any]]] = None,
    all_published_items: Optional[List[Dict[str, Any]]] = None,
    force: bool = False,
    max_age_hours: float = 48.0,
    top_k: int = 5,
) -> List[Dict[str, Any]]:
    """
    Pindai paralel semua kanal YouTube Nasional & Kalbar terverifikasi,
    saring live/seremonial/duplikat, urutkan berdasarkan momentum viral,
    dan tampilkan Top K Radar Video Paling Naik.
    """
    channels = _build_channel_list()
    print(f"\n[📡 RADAR VIDEO VIRAL] Memindai {len(channels)} kanal YouTube (Nasional & Kalbar)...")

    raw_videos: List[Dict[str, Any]] = []
    with ThreadPoolExecutor(max_workers=6) as pool:
        futs = {pool.submit(fetch_youtube_channel_videos, ch, 10): ch for ch in channels}
        for fut in as_completed(futs):
            try:
                raw_videos.extend(fut.result())
            except Exception as exc:
                ch = futs[fut]
                print(f"[*] Radar error pada '{ch.get('name')}': {str(exc)[:80]}")

    print(f"[+] Total video mentah terkumpul dari RSS publik YouTube: {len(raw_videos)}")
    if not raw_videos:
        return []

    r_hist = list(reels_history or [])
    a_hist = list(all_published_items or [])

    # Pass 1: ketat (48 jam, min 100 views regional / 500 views nasional)
    candidates = _filter_and_score(
        raw_videos, max_age_hours=max_age_hours,
        min_regional_views=100, min_national_views=500,
        reels_history=r_hist, all_published_items=a_hist, force=force,
    )

    # Pass 2: bila kosong, relaksasi umur ke 72 jam
    if not candidates and max_age_hours < 72.0:
        print(f"[*] Radar: 0 kandidat pada jendela {max_age_hours:.0f} jam, relaksasi ke 72 jam...")
        candidates = _filter_and_score(
            raw_videos, max_age_hours=72.0,
            min_regional_views=100, min_national_views=500,
            reels_history=r_hist, all_published_items=a_hist, force=force,
        )

    # Pass 3: bila masih kosong (feed sangat baru), turunkan ambang views ke 50
    if not candidates:
        print("[*] Radar: relaksasi ambang traksi awal ke min 50 views...")
        candidates = _filter_and_score(
            raw_videos, max_age_hours=72.0,
            min_regional_views=50, min_national_views=50,
            reels_history=r_hist, all_published_items=a_hist, force=force,
        )

    top_list = candidates[:max(1, int(top_k))]
    print(f"[🔥 TOP {len(top_list)} RADAR VIDEO PALING NAIK]")
    for rank, c in enumerate(top_list, 1):
        reg_tag = " [KALBAR]" if c.get("is_regional_kalbar") else ""
        print(
            f"  {rank}. [Skor {c['score']:.1f}] {c['views']:,} views | {c['age_hours']:.1f}j | "
            f"{c['views_per_hour']:,.0f}/jam | {c['channel']}{reg_tag} — {c['title']}"
        )
        print(f"     URL: {c['url']}")

    return top_list


def main() -> int:
    parser = argparse.ArgumentParser(description="Paduka Sambas Viral Video Radar")
    parser.add_argument("--top", type=int, default=5, help="Jumlah kandidat teratas yang ditampilkan")
    parser.add_argument("--max-age", type=float, default=48.0, help="Batas umur video (jam)")
    parser.add_argument("--force", action="store_true", help="Abaikan riwayat lintas pilar (tetap anti-duplikat Reels)")
    parser.add_argument("--json", action="store_true", help="Cetak hasil JSON mentah")
    args = parser.parse_args()

    try:
        from facebook_reels_publisher import load_reels_history
        from facebook_viral_publisher import load_all_facebook_published_history
        r_hist = load_reels_history()
        a_hist = load_all_facebook_published_history()
    except Exception:
        r_hist, a_hist = [], []

    top = discover_top_viral_videos(
        reels_history=r_hist,
        all_published_items=a_hist,
        force=args.force,
        max_age_hours=args.max_age,
        top_k=args.top,
    )
    if args.json:
        print(json.dumps(top, ensure_ascii=False, indent=2))
    return 0 if top else 1


if __name__ == "__main__":
    sys.exit(main())
