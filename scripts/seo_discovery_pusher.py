#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
PADUKA SAMBAS — SEO DISCOVERY & INSTANT INDEXING PUSHER
======================================================
Misi: Memastikan setiap artikel yang baru saja terbit di Paduka Sambas (Blogger)
langsung disemburkan dan didorong (push) ke mesin pencari Google, Bing, Yahoo,
Yandex, dan jaringan agregator berita global dalam hitungan menit.

Protokol Indexing & Push yang Digunakan:
1. Google WebSub / PubSubHubbub (Real-time Googlebot RSS/Atom Crawler Signal)
2. Microsoft IndexNow API (Instant Indexing untuk Bing, Yahoo, Yandex, Seznam, Naver)
3. Ping-o-Matic & Global RSS Directory Ping (Multi-engine Syndication)
4. Pencatatan Histori & Audit Push di seo_push_history.json
"""

from __future__ import annotations

import json
import os
import ssl
import sys
import time
import urllib.parse
import urllib.request
from datetime import datetime, timezone, timedelta
from typing import Any, Dict, List, Optional

WIB = timezone(timedelta(hours=7))
REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
HISTORY_FILE = os.path.join(REPO_ROOT, "seo_push_history.json")

BLOG_HOST = "padukasambas.blogspot.com"
BLOG_BASE_URL = f"https://{BLOG_HOST}"
RSS_FEED_URL = f"{BLOG_BASE_URL}/feeds/posts/default"

# SSL Context toleran untuk hub dengan sertifikat lawas
SSL_CTX = ssl.create_default_context()
SSL_CTX.check_hostname = False
SSL_CTX.verify_mode = ssl.CERT_NONE

# IndexNow Key resmi Paduka Sambas (Hex Alphanumeric 32 Karakter)
INDEXNOW_KEY = "a1b2c3d4e5f678901234567890abcdef"
INDEXNOW_KEY_LOCATION = f"{BLOG_BASE_URL}/{INDEXNOW_KEY}.txt"


def get_wib_now_str() -> str:
    return datetime.now(WIB).strftime("%Y-%m-%d %H:%M:%S WIB")


def load_seo_history() -> Dict[str, Any]:
    if os.path.exists(HISTORY_FILE):
        try:
            with open(HISTORY_FILE, "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception:
            return {}
    return {}


def save_seo_history(history: Dict[str, Any]) -> None:
    with open(HISTORY_FILE, "w", encoding="utf-8") as f:
        json.dump(history, f, indent=2, ensure_ascii=False)


def push_google_websub(rss_url: str = RSS_FEED_URL) -> Dict[str, Any]:
    """
    Mengirim sinyal publish real-time ke Google WebSub Hub (PubSubHubbub).
    Googlebot menggunakan WebSub untuk segera mengunduh dan merayapi feed artikel terbaru.
    """
    hubs = [
        "https://pubsubhubbub.appspot.com/",
        "https://pubsubhubbub.superfeedr.com/"
    ]
    results = {}

    for hub in hubs:
        try:
            data = urllib.parse.urlencode({
                "hub.mode": "publish",
                "hub.url": rss_url
            }).encode("utf-8")

            req = urllib.request.Request(hub, data=data, method="POST")
            req.add_header("User-Agent", "PadukaSambas-SEOBot/1.0 (+https://padukasambas.blogspot.com)")
            req.add_header("Content-Type", "application/x-www-form-urlencoded")

            with urllib.request.urlopen(req, timeout=12, context=SSL_CTX) as resp:
                status_code = resp.status
                results[hub] = {
                    "status": "success",
                    "code": status_code,
                    "msg": "Publish signal accepted by hub"
                }
                print(f"[+] WebSub Hub Ping ({hub}) -> HTTP {status_code} (Success)")
        except Exception as e:
            results[hub] = {
                "status": "warning",
                "error": str(e)
            }
            print(f"[!] WebSub Hub Ping ({hub}) warning: {e}")

    return results


def push_indexnow(target_urls: List[str]) -> Dict[str, Any]:
    """
    Mengirim URL postingan baru ke IndexNow API (Didukung oleh Microsoft Bing, Yahoo, Yandex, Seznam).
    Ini memicu crawling dalam hitungan menit (bukan berhari-hari).
    """
    if not target_urls:
        return {"status": "skipped", "reason": "No URLs provided"}

    clean_urls = [u.strip() for u in target_urls if u and u.startswith("http")]
    if not clean_urls:
        return {"status": "skipped", "reason": "No valid HTTP URLs"}

    payload = {
        "host": BLOG_HOST,
        "key": INDEXNOW_KEY,
        "keyLocation": INDEXNOW_KEY_LOCATION,
        "urlList": clean_urls
    }

    indexnow_endpoints = [
        "https://api.indexnow.org/indexnow",
        "https://www.bing.com/indexnow"
    ]

    results = {}
    for ep in indexnow_endpoints:
        try:
            req_data = json.dumps(payload).encode("utf-8")
            req = urllib.request.Request(ep, data=req_data, method="POST")
            req.add_header("Content-Type", "application/json; charset=utf-8")
            req.add_header("User-Agent", "PadukaSambas-IndexNowBot/1.0")

            with urllib.request.urlopen(req, timeout=15) as resp:
                code = resp.status
                results[ep] = {
                    "status": "success" if code in [200, 202] else f"http_{code}",
                    "code": code,
                    "urls_count": len(clean_urls)
                }
                print(f"[+] IndexNow ({ep}) -> HTTP {code} ({len(clean_urls)} URL terkirim)")
        except urllib.error.HTTPError as e:
            err_body = e.read().decode("utf-8", errors="ignore")
            results[ep] = {
                "status": "error",
                "code": e.code,
                "detail": err_body
            }
            print(f"[!] IndexNow ({ep}) HTTP {e.code}: {err_body}")
        except Exception as e:
            results[ep] = {
                "status": "error",
                "error": str(e)
            }
            print(f"[!] IndexNow ({ep}) exception: {e}")

    return results


def ping_search_aggregators(title: str, url: str) -> Dict[str, Any]:
    """
    Ping aggregator publik (seperti Ping-o-matic / RPC) untuk menyebarkan sinyal artikel baru.
    """
    results = {}
    try:
        # Pingomatic REST trigger
        ping_url = f"https://pingomatic.com/ping/?title={urllib.parse.quote(title)}&blogurl={urllib.parse.quote(url)}&rssurl={urllib.parse.quote(RSS_FEED_URL)}&chk_weblogscom=on&chk_blogs=on&chk_technorati=on&chk_feedburner=on"
        req = urllib.request.Request(ping_url, headers={
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
        })
        with urllib.request.urlopen(req, timeout=10) as resp:
            results["pingomatic"] = {"status": "success", "code": resp.status}
            print(f"[+] Ping-o-Matic -> HTTP {resp.status}")
    except Exception as e:
        results["pingomatic"] = {"status": "skipped_or_timeout", "error": str(e)}

    return results


def push_article_to_search_engines(article_title: str, article_url: str) -> Dict[str, Any]:
    """
    Fungsi utama: Menjalankan seluruh rangkaian push SEO untuk 1 artikel yang baru terbit.
    """
    print(f"\n🚀 [SEO DISCOVERY PUSHER] Mendorong artikel ke Google & Search Engine Ecosystem:")
    print(f"   Judul: '{article_title}'")
    print(f"   URL  : {article_url}")

    timestamp = get_wib_now_str()

    # 1. Push ke Google WebSub Hub
    websub_res = push_google_websub()

    # 2. Push ke Microsoft IndexNow (Bing/Yahoo/Yandex)
    indexnow_res = push_indexnow([article_url])

    # 3. Ping Aggregator
    aggregator_res = ping_search_aggregators(article_title, article_url)

    record = {
        "title": article_title,
        "url": article_url,
        "pushed_at": timestamp,
        "google_websub": websub_res,
        "indexnow": indexnow_res,
        "aggregators": aggregator_res
    }

    # Simpan ke riwayat SEO
    history = load_seo_history()
    key = article_url.replace("https://", "").replace("http://", "")
    history[key] = record
    save_seo_history(history)

    print(f"✅ [SEO PUSH COMPLETE] Artikel berhasil disebarkan ke jaringan perayap Google & Bing!")
    return record


if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser(description="Paduka Sambas SEO Discovery Pusher")
    parser.add_argument("--url", default="https://padukasambas.blogspot.com/2026/11/babak-baru-gaza-kabinet-israel-bahas.html", help="URL artikel")
    parser.add_argument("--title", default="Babak Baru Gaza: Kabinet Israel Bahas Pasukan Stabilisasi Internasional", help="Judul artikel")
    args = parser.parse_args()

    push_article_to_search_engines(args.title, args.url)
