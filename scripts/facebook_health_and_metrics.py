#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Facebook Token Health & Page Metrics Collector - Paduka Sambas
==============================================================
Memeriksa kesehatan token akses Facebook Page (ONLINE / EXPIRED)
serta mencatat jumlah pengikut (followers) dan likes secara berkala
untuk ditampilkan pada Dashboard Monitoring Live.
"""

import os
import sys
import json
import ssl
import urllib.request
import urllib.parse
import urllib.error
from datetime import datetime, timezone, timedelta

try:
    from scripts.telegram_notifier import send_telegram_alert
except ImportError:
    from telegram_notifier import send_telegram_alert

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
METRICS_FILE = os.path.join(REPO_ROOT, "facebook_metrics.json")
ACTIONS_STATUS_FILE = os.path.join(REPO_ROOT, "facebook_actions_status.json")

SSL_CONTEXT = ssl.create_default_context()
SSL_CONTEXT.check_hostname = False
SSL_CONTEXT.verify_mode = ssl.CERT_NONE


def get_wib_now():
    wib_tz = timezone(timedelta(hours=7))
    return datetime.now(wib_tz)


def load_metrics():
    if os.path.exists(METRICS_FILE):
        try:
            with open(METRICS_FILE, "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception:
            pass
    return {
        "page_name": "Paduka Sambas",
        "followers_count": 948,
        "fan_count": 0,
        "token_status": "CHECKING",
        "error_message": "",
        "checked_at": "-",
        "history": []
    }


def check_and_collect_metrics():
    raw_page_id = os.environ.get("FB_PAGE_ID", "")
    raw_page_token = os.environ.get("FB_PAGE_ACCESS_TOKEN", "")
    page_id = str(raw_page_id).strip().strip('"\'')
    page_token = str(raw_page_token).strip().strip('"\'')

    data = load_metrics()
    now_wib = get_wib_now()
    today_str = now_wib.strftime("%Y-%m-%d")
    checked_str = now_wib.strftime("%Y-%m-%d %H:%M:%S WIB")
    data["checked_at"] = checked_str

    if not page_id or not page_token:
        data["token_status"] = "MISSING_SECRETS"
        data["error_message"] = "FB_PAGE_ID atau FB_PAGE_ACCESS_TOKEN belum disetel."
        with open(METRICS_FILE, "w", encoding="utf-8") as f:
            json.dump(data, f, indent=2, ensure_ascii=False)
        print("[!] Secrets Facebook belum disetel.")
        return False

    try:
        from scripts.fb_token_helper import resolve_page_access_token
    except ImportError:
        from fb_token_helper import resolve_page_access_token
    page_token = resolve_page_access_token(page_id, page_token)

    url = (
        f"https://graph.facebook.com/v19.0/{page_id}"
        f"?fields=name,followers_count,fan_count,instagram_business_account{{id,username,followers_count}}"
        f"&access_token={urllib.parse.quote(page_token)}"
    )

    try:
        req = urllib.request.Request(url, method="GET")
        with urllib.request.urlopen(req, timeout=20, context=SSL_CONTEXT) as resp:
            res = json.loads(resp.read().decode("utf-8"))
            followers = res.get("followers_count", data.get("followers_count", 0))
            fans = res.get("fan_count", data.get("fan_count", 0))
            name = res.get("name", "Paduka Sambas")
            ig_acct = res.get("instagram_business_account") or {}

            data["page_name"] = name
            data["followers_count"] = followers
            data["fan_count"] = fans
            data["token_status"] = "ONLINE"
            data["error_message"] = ""
            data["instagram"] = {
                "connected": bool(ig_acct.get("id")),
                "ig_user_id": ig_acct.get("id", ""),
                "username": ig_acct.get("username", ""),
                "followers_count": ig_acct.get("followers_count", 0),
            }

            # Tarik Page Insights nyata (membutuhkan izin read_insights — fallback aman bila belum aktif)
            insights_summary = {"available": False, "period": "days_28", "metrics": {}}
            try:
                ins_url = (
                    f"https://graph.facebook.com/v19.0/{page_id}/insights"
                    f"?metric=page_impressions_unique,page_post_engagements,page_views_total"
                    f"&period=days_28&access_token={urllib.parse.quote(page_token)}"
                )
                ireq = urllib.request.Request(ins_url, method="GET")
                with urllib.request.urlopen(ireq, timeout=15, context=SSL_CONTEXT) as iresp:
                    ins_res = json.loads(iresp.read().decode("utf-8"))
                    for m_item in ins_res.get("data", []):
                        m_name = m_item.get("name")
                        vals = m_item.get("values") or []
                        if m_name and vals:
                            latest_val = vals[-1].get("value", 0)
                            if isinstance(latest_val, (int, float)):
                                insights_summary["metrics"][m_name] = latest_val
                    if insights_summary["metrics"]:
                        insights_summary["available"] = True
            except Exception as ie:
                insights_summary["note"] = f"read_insights belum aktif/tersedia: {str(ie)[:100]}"
            data["insights_28d"] = insights_summary

            # Simpan riwayat harian (maks 30 hari terakhir)
            hist = data.get("history", [])
            updated_today = False
            for h in hist:
                if h.get("date") == today_str:
                    h["followers_count"] = followers
                    h["fan_count"] = fans
                    updated_today = True
                    break
            if not updated_today:
                hist.append({
                    "date": today_str,
                    "followers_count": followers,
                    "fan_count": fans
                })
            data["history"] = hist[-30:]

            with open(METRICS_FILE, "w", encoding="utf-8") as f:
                json.dump(data, f, indent=2, ensure_ascii=False)

            ig_info = f" | IG: @{ig_acct.get('username')} ({ig_acct.get('followers_count', 0)})" if ig_acct.get("id") else " | IG: belum terhubung"
            ins_info = f" | Insights 28h: {insights_summary['metrics']}" if insights_summary["available"] else " | Insights: butuh izin read_insights"
            print(f"[+] Token Facebook ONLINE! Halaman: {name} | Pengikut: {followers} | Suka: {fans}{ig_info}{ins_info}")
            return True

    except urllib.error.HTTPError as e:
        err_body = e.read().decode("utf-8")
        print(f"[!] Token Facebook bermasalah (HTTP {e.code}): {err_body}")
        data["token_status"] = "EXPIRED"
        data["error_message"] = err_body[:240]
        with open(METRICS_FILE, "w", encoding="utf-8") as f:
            json.dump(data, f, indent=2, ensure_ascii=False)

        send_telegram_alert(
            "PERINGATAN TOKEN FACEBOOK BERMASALAH",
            f"⚠️ Status Token: *EXPIRED / ERROR*\n🔍 Detail: `{err_body[:180]}`\n\nSegera perbarui secret `FB_PAGE_ACCESS_TOKEN` di GitHub agar postingan otomatis tidak terhenti."
        )
        return False

    except Exception as e:
        print(f"[!] Gagal memeriksa metrik Facebook: {e}")
        data["token_status"] = "ERROR"
        data["error_message"] = str(e)[:200]
        with open(METRICS_FILE, "w", encoding="utf-8") as f:
            json.dump(data, f, indent=2, ensure_ascii=False)
        return False


def collect_github_actions_status():
    """Mengambil daftar workflow aktif dan riwayat run terbaru via GITHUB_TOKEN agar dashboard bebas rate-limit."""
    gh_token = os.environ.get("GITHUB_TOKEN", "").strip()
    repo = os.environ.get("GITHUB_REPOSITORY", "paduksambas/github-to-blogspot").strip()

    headers = {
        "Accept": "application/vnd.github+json",
        "User-Agent": "PadukaSambas-Monitor/1.0"
    }
    if gh_token:
        headers["Authorization"] = f"Bearer {gh_token}"

    status_payload = {
        "updated_at": get_wib_now().strftime("%Y-%m-%d %H:%M:%S WIB"),
        "workflows": [],
        "runs": []
    }

    try:
        req_wf = urllib.request.Request(f"https://api.github.com/repos/{repo}/actions/workflows", headers=headers)
        with urllib.request.urlopen(req_wf, timeout=15, context=SSL_CONTEXT) as r:
            wf_data = json.loads(r.read().decode("utf-8"))
            for w in wf_data.get("workflows", []):
                status_payload["workflows"].append({
                    "id": w.get("id"),
                    "name": w.get("name"),
                    "path": w.get("path"),
                    "state": w.get("state"),
                    "html_url": w.get("html_url")
                })

        req_runs = urllib.request.Request(f"https://api.github.com/repos/{repo}/actions/runs?per_page=15", headers=headers)
        with urllib.request.urlopen(req_runs, timeout=15, context=SSL_CONTEXT) as r:
            runs_data = json.loads(r.read().decode("utf-8"))
            for run in runs_data.get("workflow_runs", []):
                status_payload["runs"].append({
                    "id": run.get("id"),
                    "name": run.get("name"),
                    "event": run.get("event"),
                    "status": run.get("status"),
                    "conclusion": run.get("conclusion"),
                    "created_at": run.get("created_at"),
                    "html_url": run.get("html_url")
                })

        with open(ACTIONS_STATUS_FILE, "w", encoding="utf-8") as f:
            json.dump(status_payload, f, indent=2, ensure_ascii=False)
        print(f"[+] Status GitHub Actions tersinkron ({len(status_payload['workflows'])} workflows, {len(status_payload['runs'])} runs).")
        return True
    except Exception as e:
        print(f"[!] Gagal sinkronisasi status GitHub Actions: {e}")
        return False


if __name__ == "__main__":
    ok = check_and_collect_metrics()
    collect_github_actions_status()
    if not ok:
        sys.exit(1)
