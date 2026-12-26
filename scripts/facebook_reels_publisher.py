#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Publisher Video Facebook Reels 9:16 Otomatis Paduka Sambas (Mode A — 0% B-Roll)
===============================================================================
- Murni Format Baru sesuai studio-reels-lokal/PANDUAN_SISTEM.md:
  * Radar Video Paling Naik memindai 11 kanal YouTube Nasional & Kalbar.
  * 3-Layer Viral Moment Picker (Heatmap -> Transkrip AI Gemini -> Puncak Energi Audio).
  * Cloud Video Clipper merender format `model_utama` (atau `clip_full`) 1080×1920 @ 30fps,
    AAC 48.000 Hz stereo ~-20 LUFS.
  * Mode A: TIDAK pernah fallback ke B-Roll/foto. Bila semua kandidat YouTube gagal
    (mis. cookies kadaluarsa), slot dilewati secara bersih dan notifikasi dikirim ke Telegram.
- Semua sisa format lama (`single` 1 Anchor & fallback PIL V4) telah dihapus total.
"""

import json
import os
import re
import shutil
import ssl
import sys
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timedelta, timezone

system_ffmpeg = shutil.which("ffmpeg")
if system_ffmpeg:
    FFMPEG_EXE = system_ffmpeg
else:
    try:
        import imageio_ffmpeg
        FFMPEG_EXE = imageio_ffmpeg.get_ffmpeg_exe()
        ffmpeg_dir = os.path.dirname(FFMPEG_EXE)
        standard_ffmpeg_exe = os.path.join(ffmpeg_dir, "ffmpeg.exe" if os.name == "nt" else "ffmpeg")
        if not os.path.exists(standard_ffmpeg_exe):
            try:
                shutil.copyfile(FFMPEG_EXE, standard_ffmpeg_exe)
            except Exception:
                pass
        if ffmpeg_dir not in os.environ.get("PATH", ""):
            os.environ["PATH"] = ffmpeg_dir + os.pathsep + os.environ.get("PATH", "")
    except Exception:
        FFMPEG_EXE = "ffmpeg"

try:
    from scripts.facebook_viral_publisher import get_dynamic_hashtags
except ImportError:
    from facebook_viral_publisher import get_dynamic_hashtags

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SSL_CONTEXT = ssl.create_default_context()
SSL_CONTEXT.check_hostname = False
SSL_CONTEXT.verify_mode = ssl.CERT_NONE

REELS_HISTORY_FILE = os.path.join(REPO_ROOT, "facebook_reels_history.json")


def get_wib_now():
    return datetime.now(timezone(timedelta(hours=7)))


def load_reels_history():
    if os.path.exists(REELS_HISTORY_FILE):
        try:
            with open(REELS_HISTORY_FILE, "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception:
            return []
    return []


def save_reels_history(entry):
    history = load_reels_history()
    history.append(entry)
    if len(history) > 200:
        history = history[-200:]
    with open(REELS_HISTORY_FILE, "w", encoding="utf-8") as f:
        json.dump(history, f, indent=2, ensure_ascii=False)
    print(f"[+] Riwayat Reels Facebook diperbarui ({len(history)} entri).")


def is_reels_in_cooldown(reels_history, cooldown_hours=5.0):
    """Cek apakah Reel terakhir masih dalam masa jeda anti-spam (default 5 jam)."""
    wib_tz = timezone(timedelta(hours=7))
    latest_dt = None
    for entry in (reels_history or []):
        if not isinstance(entry, dict):
            continue
        raw_ts = str(entry.get("published_at") or entry.get("timestamp") or "").strip()
        if not raw_ts:
            continue
        cleaned = raw_ts.replace(" WIB", "").strip()
        dt_obj = None
        for fmt in (
            "%Y-%m-%d %H:%M:%S",
            "%Y-%m-%dT%H:%M:%S",
            "%Y-%m-%dT%H:%M:%S.%f",
            "%Y-%m-%d %H:%M",
        ):
            try:
                dt_obj = datetime.strptime(cleaned, fmt).replace(tzinfo=wib_tz)
                break
            except ValueError:
                pass
        if dt_obj is None:
            try:
                parsed = datetime.fromisoformat(cleaned.replace("Z", "+00:00"))
                dt_obj = parsed.astimezone(wib_tz) if parsed.tzinfo else parsed.replace(tzinfo=wib_tz)
            except ValueError:
                continue
        if latest_dt is None or dt_obj > latest_dt:
            latest_dt = dt_obj

    if latest_dt is None:
        return False, None

    mins_since = (get_wib_now() - latest_dt).total_seconds() / 60.0
    if 0 <= mins_since < (cooldown_hours * 60.0):
        return True, mins_since
    return False, mins_since


def clean_reels_headline(title):
    """Bersihkan embel-embel siaran TV/YouTube agar judul hook Reels tajam & enak dibaca."""
    raw = str(title or "").strip()
    t = raw
    t = re.sub(r"^\s*\[[^\]]+\]\s*", "", t)
    t = re.sub(
        r"^(?:special\s+program|kilas\s+siang|kilas\s+pagi|kilas\s+malam|breaking\s+news|"
        r"live\s+report|top\s+news|headline\s+news|kompas\s+petang|kompas\s+siang|kompas\s+pagi)"
        r"\s*[-:|•]+\s*",
        "",
        t,
        flags=re.IGNORECASE,
    )
    t = re.sub(r"#(?:shorts?|viral|news|youtube|breakingnews|fyp)\b", "", t, flags=re.IGNORECASE)
    t = re.sub(r"\(\s*\d{1,2}[/-]\d{1,2}[/-]\d{2,4}\s*\)", "", t)
    t = re.sub(r"\s*[-–—]\s*\[[^\]]+\]\s*$", "", t)
    for _ in range(2):
        t = re.sub(
            r"\s*\|\s*(?:ma\s*news|fakta\s+tvone|jmp|tvone[^|]*|kompas[^|]*|metro\s*tv[^|]*|"
            r"cnn\s*indonesia[^|]*|detik[^|]*|tribun[^|]*|narasi[^|]*|antara[^|]*|"
            r"inews[^|]*|liputan\s*6[^|]*|cnbc\s*indonesia[^|]*|sindo[^|]*)\s*$",
            "",
            t,
            flags=re.IGNORECASE,
        )
    t = re.sub(r"\s+", " ", t).strip(" -–—|:•")
    return t or raw


def is_live_video(title):
    """Deteksi siaran langsung / live streaming yang tidak cocok untuk Reels."""
    t_str = str(title or "")
    t_up = t_str.upper()
    live_keywords = ["🔴", "LIVE", "SIARAN LANGSUNG", "STREAMING", "BERLANGSUNG", "SIDANG TUNTUTAN"]
    return any(kw in t_up or kw in t_str for kw in live_keywords)


def is_boring_or_ceremonial_reels_topic(title, summary="", source=""):
    """Saring topik TV filler/seremonial yang terbukti sepi engagement di Facebook Reels."""
    blob = f"{title} {summary} {source}".lower()
    banned_phrases = [
        "special program",
        "kilas siang",
        "ma news",
        "peradilan militer",
        "terima penghargaan",
        "raih penghargaan",
        "meraih penghargaan",
        "penghargaan kategori",
        "apresiasi kinerja",
        "rapat paripurna",
        "serah terima jabatan",
        "sertijab",
        "pelantikan pejabat",
        "seminar nasional",
        "webinar",
        "talkshow",
        "profil tokoh",
        "hari jadi instansi",
        "kunjungan kerja",
        "satwa langka argentina",
    ]
    return any(p in blob for p in banned_phrases)


def build_locked_reels_hashtags(theme_detected, title="", max_tags=5):
    """Standar PANDUAN_SISTEM.md §7: maksimal 5 hashtag, selalu diawali #PadukaSambas."""
    candidates = ["PadukaSambas"]
    if any(k in str(title or "").lower() for k in ("sambas", "kalbar", "pontianak", "singkawang")):
        candidates.append("Sambas")
    candidates.append("Kalbar")
    for t in get_dynamic_hashtags(theme_detected):
        clean_t = re.sub(r"[^A-Za-z0-9]", "", str(t).lstrip("#"))
        if clean_t:
            candidates.append(clean_t)
    candidates.append("ReelsIndonesia")

    out = []
    seen = set()
    for t in candidates:
        low = t.lower()
        if low in seen:
            continue
        seen.add(low)
        out.append(f"#{t}")
        if len(out) >= max_tags:
            break
    return " ".join(out)


def publish_reels_to_facebook(video_path, caption, page_id=None, page_token=None):
    """
    Menerbitkan Video Facebook Reels via Meta 3-Phase Resumable API:
    Fase 1: Inisialisasi -> POST /{page-id}/video_reels (upload_phase=start) -> video_id
    Fase 2: Upload Binary -> POST https://rupload.facebook.com/video-upload/v19.0/{video_id}
    Fase 3: Publikasi -> POST /{page-id}/video_reels (upload_phase=finish, video_state=PUBLISHED)
    """
    raw_page_id = page_id or os.environ.get("FB_PAGE_ID", "")
    raw_page_token = page_token or os.environ.get("FB_PAGE_ACCESS_TOKEN", "")

    page_id = str(raw_page_id).strip().strip('"\'')
    page_token = str(raw_page_token).strip().strip('"\'')

    if not page_id or not page_token:
        print("[!] Gagal: FB_PAGE_ID atau FB_PAGE_ACCESS_TOKEN belum disetel.")
        return False

    try:
        from scripts.fb_token_helper import resolve_page_access_token
    except ImportError:
        from fb_token_helper import resolve_page_access_token
    page_token = resolve_page_access_token(page_id, page_token)

    file_size = os.path.getsize(video_path)
    init_url = f"https://graph.facebook.com/v19.0/{page_id}/video_reels"
    init_data = urllib.parse.urlencode({
        "upload_phase": "start",
        "access_token": page_token,
    }).encode("utf-8")

    try:
        print("[*] Reels Fase 1: Menginisialisasi sesi unggah video Reels...")
        req1 = urllib.request.Request(init_url, data=init_data, method="POST")
        with urllib.request.urlopen(req1, timeout=25, context=SSL_CONTEXT) as resp:
            res1 = json.loads(resp.read().decode("utf-8"))
            video_id = res1.get("video_id")
            if not video_id:
                print(f"[!] Gagal inisialisasi sesi Reels: {res1}")
                return False
            print(f"[+] Sesi Reels aktif dengan Video ID: {video_id}")

        upload_url = f"https://rupload.facebook.com/video-upload/v19.0/{video_id}"
        print(f"[*] Reels Fase 2: Mengunggah binary MP4 ({file_size} bytes) ke rupload.facebook.com...")
        with open(video_path, "rb") as vf:
            video_bytes = vf.read()

        req2 = urllib.request.Request(
            upload_url,
            data=video_bytes,
            headers={
                "Authorization": f"OAuth {page_token}",
                "offset": "0",
                "file_size": str(file_size),
                "Content-Type": "application/octet-stream",
            },
            method="POST",
        )
        with urllib.request.urlopen(req2, timeout=60, context=SSL_CONTEXT) as resp2:
            res2 = json.loads(resp2.read().decode("utf-8"))
            print(f"[+] Unggah binary Reels selesai: {res2}")

        print("[*] Reels Fase 3: Memproses dan menerbitkan Reels ke Facebook...")
        finish_data = urllib.parse.urlencode({
            "upload_phase": "finish",
            "video_id": video_id,
            "video_state": "PUBLISHED",
            "description": caption,
            "access_token": page_token,
        }).encode("utf-8")

        req3 = urllib.request.Request(init_url, data=finish_data, method="POST")
        with urllib.request.urlopen(req3, timeout=30, context=SSL_CONTEXT) as resp3:
            res3 = json.loads(resp3.read().decode("utf-8"))
            if res3.get("success") or res3.get("id"):
                print(f"[+] SUKSES BESAR! Facebook Reel telah resmi terbit (Video ID: {video_id})")
                return video_id
            print(f"[!] Respon fase finish: {res3}")
            return video_id

    except urllib.error.HTTPError as e:
        err_msg = e.read().decode("utf-8")
        print(f"[!] Gagal menerbitkan Facebook Reel: {err_msg}")
        return False
    except Exception as e:
        print(f"[!] Terjadi kesalahan jaringan Reels: {e}")
        return False


def _notify_clip_skipped(reason, detail, chosen_candidate):
    try:
        try:
            from telegram_notifier import send_telegram_alert
        except ImportError:
            from scripts.telegram_notifier import send_telegram_alert

        top_title = (chosen_candidate or {}).get("title") or "-"
        top_url = (chosen_candidate or {}).get("url") or ""
        if reason == "youtube_bot_check":
            title = "⚠️ YouTube Cookies Kadaluarsa — Slot Reels Dilewati (Tanpa B-Roll)"
            body = (
                f"Kandidat #1 Radar: {top_title}\n{top_url}\n\n"
                "YouTube menolak cookies di server GitHub (bot-check).\n"
                "Sesuai aturan Mode A, slot ini dilewati tanpa memakai B-Roll.\n"
                "Perbarui GitHub Secret YOUTUBE_COOKIES dari profil Chrome khusus agar klip kembali terbit otomatis."
            )
        else:
            title = "ℹ️ Slot Reels Dilewati — Mode Klip YouTube Saja (Tanpa B-Roll)"
            body = (
                f"Alasan: {reason}\n"
                f"Kandidat #1 Radar: {top_title}\n{top_url}\n\n"
                f"Detail: {str(detail or '-')[:260]}\n"
                "Sesuai aturan Mode A, bot tidak memposting B-Roll pengganti."
            )
        send_telegram_alert(title, body)
    except Exception as exc:
        print(f"[!] Gagal mengirim peringatan Telegram: {str(exc)[:120]}")


def run_reels_publisher(dry_run=False, force=False, format_mode="model_utama"):
    """
    Siklus otomatisasi Facebook Reels Paduka Sambas (Mode A — 100% Klip YouTube Format Baru, 0% B-Roll).
    """
    print("\n" + "=" * 70)
    print(f"PADUKA SAMBAS — FACEBOOK REELS PUBLISHER [MODE A: KLIP YOUTUBE ONLY | FORMAT: {format_mode.upper()}]")
    print(f"Waktu Eksekusi: {get_wib_now().strftime('%Y-%m-%d %H:%M:%S WIB')}")
    print("=" * 70)

    reels_history = load_reels_history()
    if not force and not dry_run:
        in_cd, mins_ago = is_reels_in_cooldown(reels_history, cooldown_hours=5.0)
        if in_cd:
            print(
                f"[🛡️ ANTI-SPAM COOLDOWN] Reel terakhir baru terbit {mins_ago:.0f} menit lalu (< 300 mnt). "
                "Melewati publikasi agar reach tidak terpecah."
            )
            return True

    try:
        from scripts.github_reels_clipper import run_cloud_clipper
    except ImportError:
        from github_reels_clipper import run_cloud_clipper

    clip_res = run_cloud_clipper(
        url="auto",
        start="auto",
        duration=35,
        format_mode=format_mode,
        publish_fb=(not dry_run),
        dry_run=dry_run,
        force=force,
        output_dir=os.path.join(REPO_ROOT, "posts", "clips_output"),
        check_cooldown=False,
        send_telegram=False,
        max_candidates_to_try=5,
    )

    if clip_res.get("ok"):
        cand = clip_res.get("radar_candidate") or {}
        print(
            f"\n[★ AUTO-RADAR CLIP SUKSES] '{clip_res.get('headline')}' "
            f"| Sumber: {clip_res.get('source_url')} "
            f"| Skor: {cand.get('score', '-')} ({cand.get('views_per_hour', '-')} views/jam)"
        )
        return True

    reason = clip_res.get("reason", "unknown")
    err_detail = clip_res.get("error", "")
    chosen_c = clip_res.get("chosen_candidate") or ((clip_res.get("top_candidates") or [{}])[0] if clip_res.get("top_candidates") else {})
    print(f"\n[🛑 SLOT REELS DILEWATI — MODE TANPA B-ROLL] alasan={reason}")
    if err_detail:
        print(f"    Detail: {str(err_detail)[:260]}")
    if chosen_c:
        print(
            f"    Kandidat #1 Radar: '{chosen_c.get('title', '-')}' "
            f"| {chosen_c.get('views', 0):,} views | {chosen_c.get('views_per_hour', 0):,.0f}/jam "
            f"| Skor {chosen_c.get('score', '-')} | {chosen_c.get('url', '')}"
        )

    if dry_run:
        return False

    _notify_clip_skipped(reason, err_detail, chosen_c)
    return True


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description="Paduka Sambas Facebook Reels Publisher (Mode A: Klip YouTube Only)")
    parser.add_argument("--dry-run", action="store_true", help="Render video tanpa unggah ke Facebook")
    parser.add_argument("--force", action="store_true", help="Abaikan riwayat lintas pilar & cooldown")
    parser.add_argument(
        "--format",
        dest="format_mode",
        choices=["model_utama", "clip_full"],
        default="model_utama",
        help="Format video baru: model_utama (hook suara asli + narasi AI) atau clip_full (suara asli utuh)",
    )
    args = parser.parse_args()

    ok = run_reels_publisher(dry_run=args.dry_run, force=args.force, format_mode=args.format_mode)
    if not ok:
        sys.exit(1)
