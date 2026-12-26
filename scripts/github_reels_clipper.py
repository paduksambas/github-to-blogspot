#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
PADUKA SAMBAS — CLOUD VIDEO CLIPPER & REELS STUDIO (GitHub Actions)
===================================================================
Memotong video langsung dari link YouTube / Facebook di server GitHub Actions
menjadi video vertikal 9:16 (1080×1920 @ 30fps, AAC 48.000 Hz stereo, ~-20 LUFS)
mengikuti standar studio-reels-lokal/PANDUAN_SISTEM.md.

3 Format Produksi:
  1. clip_full   : Clipping Viral Full Layar (audio asli utuh, Titan One hook, tanpa maskot)
  2. model_utama : Hook suara asli 0–4.5s -> narasi AI (suara asli di-mute!) + musik penuh + subtitle 2–3 kata
  3. clip_raw    : Potongan cepat langsung 9:16 dari video asli + audio 48kHz stereo (-20 LUFS)

Secara default TIDAK mengunggah ke Facebook Page — output disimpan sebagai artifact
GitHub Actions (+ kirim preview Telegram bila token tersedia) agar Grafity bisa QC dulu.
"""

from __future__ import annotations

import argparse
import asyncio
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import urllib.parse
import urllib.request
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, List, Optional, Tuple

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SCRIPTS_DIR = os.path.dirname(os.path.abspath(__file__))
if SCRIPTS_DIR not in sys.path:
    sys.path.insert(0, SCRIPTS_DIR)
if REPO_ROOT not in sys.path:
    sys.path.insert(0, REPO_ROOT)

WIB = timezone(timedelta(hours=7))
REMOTION_DIR = os.path.join(REPO_ROOT, "remotion")
PUBLIC_DIR = os.path.join(REMOTION_DIR, "public")
SAMPLE_RATE = 48000


class YouTubeBotCheckError(RuntimeError):
    """Dilemparkan bila YouTube menolak download karena login/bot-check (YOUTUBE_COOKIES kadaluarsa)."""


VALID_URL_RE = re.compile(
    r"^https://(?:"
    r"(?:www\.|m\.|web\.)?(?:youtube\.com|youtu\.be|facebook\.com|fb\.watch)/"
    r"|drive\.google\.com/"
    r"|(?:www\.)?dropbox\.com/"
    r"|res\.cloudinary\.com/"
    r"|objects\.githubusercontent\.com/"
    r"|github\.com/[^/]+/[^/]+/releases/download/"
    r"|[^/\s]+/.*\.(?:mp4|mov|webm|m4v)(?:\?.*)?$"
    r")",
    re.IGNORECASE,
)


def now_wib_str() -> str:
    return datetime.now(WIB).strftime("%Y-%m-%d %H:%M:%S WIB")


def is_valid_source_url(url: str) -> bool:
    return bool(VALID_URL_RE.match(str(url or "").strip()))


def _is_direct_video_url(url: str) -> bool:
    u = str(url or "").strip().lower()
    return not any(h in u for h in ("youtube.com/", "youtu.be/", "facebook.com/", "fb.watch/"))


def _normalize_direct_video_url(url: str) -> str:
    u = str(url or "").strip()
    gd_match = re.search(r"drive\.google\.com/file/d/([a-zA-Z0-9_-]+)", u)
    if gd_match:
        return f"https://drive.google.com/uc?export=download&id={gd_match.group(1)}"
    if "dropbox.com/" in u.lower():
        if "dl=0" in u:
            return u.replace("dl=0", "dl=1")
        if "dl=1" not in u:
            return u + ("&dl=1" if "?" in u else "?dl=1")
    return u


def _download_direct_video(url: str, tmp_dir: str) -> str:
    target_url = _normalize_direct_video_url(url)
    out_path = os.path.join(tmp_dir, "src_direct.mp4")
    print(f"[*] Mengunduh file video langsung: {target_url}")
    req = urllib.request.Request(target_url, headers={"User-Agent": "Mozilla/5.0 (PadukaSambas-Clipper/1.0)"})
    with urllib.request.urlopen(req, timeout=120) as resp, open(out_path, "wb") as fh:
        while True:
            chunk = resp.read(256 * 1024)
            if not chunk:
                break
            fh.write(chunk)
    if not os.path.exists(out_path) or os.path.getsize(out_path) <= 30_000:
        raise RuntimeError("[STATUS: BUTUH FILE ASLI] File video langsung kosong atau terlalu kecil (<30 KB).")
    qc = _probe_media(out_path)
    if not qc.get("video_codec"):
        raise RuntimeError(
            "[STATUS: BUTUH FILE ASLI] Link tidak mengembalikan stream video MP4 yang valid "
            "(pastikan akses link publik / direct download)."
        )
    print(f"[+] Unduh video langsung berhasil: {qc.get('width')}x{qc.get('height')} ({qc.get('video_codec')}), {os.path.getsize(out_path) / 1048576:.2f} MB")
    return out_path


def parse_start_seconds(raw_start: str) -> Optional[float]:
    """Kembalikan None jika 'auto', atau float detik (>= 0) dari '45' / '01:30' / '00:01:30'."""
    s = str(raw_start or "auto").strip().lower()
    if not s or s == "auto":
        return None
    if ":" in s:
        parts = s.split(":")
        try:
            nums = [float(p) for p in parts]
        except ValueError:
            raise ValueError(f"Format waktu mulai tidak valid: {raw_start!r}")
        if len(nums) == 2:
            return max(0.0, nums[0] * 60.0 + nums[1])
        if len(nums) == 3:
            return max(0.0, nums[0] * 3600.0 + nums[1] * 60.0 + nums[2])
        raise ValueError(f"Format waktu mulai tidak valid: {raw_start!r}")
    try:
        return max(0.0, float(s))
    except ValueError:
        raise ValueError(f"Format waktu mulai tidak valid: {raw_start!r}")


def format_hhmmss(seconds: float) -> str:
    sec_i = max(0, int(round(seconds)))
    h = sec_i // 3600
    m = (sec_i % 3600) // 60
    s = sec_i % 60
    return f"{h:02d}:{m:02d}:{s:02d}"


def resolve_ffmpeg() -> str:
    exe = shutil.which("ffmpeg")
    if exe:
        return exe
    try:
        import imageio_ffmpeg
        return imageio_ffmpeg.get_ffmpeg_exe()
    except Exception:
        return "ffmpeg"


def clean_headline(raw: str, max_words: int = 7) -> str:
    t = re.sub(r"^\s*\[[^\]]+\]\s*", "", str(raw or "").strip())
    t = re.sub(r"#\w+", "", t)
    t = re.sub(
        r"\s*\|\s*(?:ma\s*news|tvone[^|]*|kompas[^|]*|metro\s*tv[^|]*|cnn[^|]*|detik[^|]*|tribun[^|]*|narasi[^|]*)\s*$",
        "",
        t,
        flags=re.IGNORECASE,
    )
    t = re.sub(r"\s+", " ", t).strip(" -–—|:•")
    words = t.split()
    if not words:
        return "KLIP VIRAL PADUKA SAMBAS"
    return " ".join(words[:max_words]).rstrip(",;:-")


def build_copy_package(
    title: str,
    source_url: str,
    credit: str,
    format_mode: str,
    hook_note: str = "",
    closing_question: str = "",
) -> Dict[str, str]:
    """Bangun 4 blok paket siap kopi sesuai PANDUAN_SISTEM.md §7 (terintegrasi anti-clickbait & hashtag terkunci)."""
    clean_title = clean_headline(title, max_words=10)
    short_yt = clean_headline(title, max_words=5)
    credit_clean = re.sub(r"\s+", " ", str(credit or "Sumber Video")).strip()

    try:
        from facebook_reels_publisher import build_locked_reels_hashtags
        from facebook_viral_publisher import sanitize_caption_anti_clickbait
        from generate_facebook_post import detect_card_theme
        theme = detect_card_theme(clean_title, "Berita")
        fb_tags = build_locked_reels_hashtags(theme, title=clean_title, max_tags=5)
    except Exception:
        sanitize_caption_anti_clickbait = lambda s: s  # noqa: E731
        fb_tags = "#PadukaSambas #Sambas #Kalbar #KabarTerkini #ReelsIndonesia"

    ai_note = "\n\nCatatan: Narasi dibantu AI (aktifkan label AI saat upload)." if format_mode == "model_utama" else ""
    if closing_question and closing_question.strip():
        lead_prompt = closing_question.strip()
    elif hook_note and hook_note.strip():
        lead_prompt = hook_note.strip()
    else:
        lead_prompt = "Bagaimana pendapat kalian melihat momen ini?"

    fb_block_raw = (
        f"📌 {clean_title}\n\n"
        f"💬 {lead_prompt}\n\n"
        f"⚖️ Sumber video: {credit_clean}\n"
        f"🔗 {source_url}{ai_note}\n\n"
        f"{fb_tags}"
    )
    fb_block = sanitize_caption_anti_clickbait(fb_block_raw)
    pin_block = "Menurut kalian gimana melihat kejadian ini? Tulis tanggapan paling jujur kalian di bawah! 👇"
    shorts_block = (
        f"JUDUL: {short_yt} #Shorts\n\n"
        f"DESKRIPSI:\n{clean_title}\n"
        f"Sumber video: {credit_clean} ({source_url})\n"
        f"Ikuti @PadukaSambas untuk info & berita terbaru Sambas, Kalbar, dan Indonesia.{ai_note}\n\n"
        f"{fb_tags}"
    )
    yt_tags = "Paduka Sambas, Sambas, Kalbar, Kalimantan Barat, kabar terkini, shorts indonesia, reels indonesia"
    return {
        "fb": fb_block,
        "pin": pin_block,
        "shorts": shorts_block,
        "tags": yt_tags,
    }


def _find_cookie_file(tmp_dir: str) -> Optional[str]:
    if os.path.exists("youtube_cookies.txt") and os.path.getsize("youtube_cookies.txt") > 20:
        return os.path.abspath("youtube_cookies.txt")
    env_ck = os.environ.get("YOUTUBE_COOKIES", "").strip()
    if env_ck:
        p = os.path.join(tmp_dir, "yt_cookies_env.txt")
        with open(p, "w", encoding="utf-8") as fh:
            fh.write(env_ck)
        return p
    return None


def _probe_video_meta(url: str, cookie_file: Optional[str]) -> Dict[str, Any]:
    import yt_dlp

    attempts = [
        ("with-cookies", True, None),
        ("android_vr-mweb", False, ["android_vr", "mweb"]),
        ("default-nocookies", False, None),
    ]
    for label, use_ck, clients in attempts:
        if use_ck and not cookie_file:
            continue
        opts: Dict[str, Any] = {
            "quiet": True,
            "no_warnings": True,
            "skip_download": True,
            "noplaylist": True,
            "js_runtimes": {"deno": {}, "node": {}},
            "remote_components": {"ejs": "github"},
        }
        if use_ck and cookie_file:
            opts["cookiefile"] = cookie_file
        if clients:
            opts["extractor_args"] = {"youtube": {"player_client": clients}}
        try:
            with yt_dlp.YoutubeDL(opts) as ydl:
                info = ydl.extract_info(url, download=False)
                if isinstance(info, dict):
                    print(f"[+] Metadata video terbaca ({label}): '{str(info.get('title', ''))[:70]}'")
                    return info
        except Exception as exc:
            print(f"[*] Probe metadata '{label}' gagal: {str(exc)[:140]}")
    return {}


def _pick_auto_start(meta: Dict[str, Any], clip_dur: float) -> float:
    vid_dur = float(meta.get("duration") or 0.0)
    hm = meta.get("heatmap") or []
    if hm:
        cand = [pt for pt in hm if float(pt.get("start_time", 0)) >= 5.0] or hm
        peak = max(cand, key=lambda x: float(x.get("value", 0)))
        start_s = max(0.0, float(peak.get("start_time", 0)) - 2.0)
        if vid_dur > clip_dur + 2.0:
            start_s = min(start_s, vid_dur - clip_dur)
        print(f"[🔥 AUTO HOOK] Titik Most Replayed terdeteksi di {start_s:.1f}s!")
        return round(start_s, 1)
    if vid_dur > clip_dur + 20.0:
        return 10.0
    return 0.0


def _download_source_video(
    url: str,
    start_sec: float,
    clip_dur: float,
    tmp_dir: str,
    ffmpeg_exe: str,
    cookie_file: Optional[str],
) -> Tuple[str, bool]:
    """Unduh potongan video (atau video penuh bila section gagal). Return (path, is_pretrimmed)."""
    import yt_dlp

    start_hh = format_hhmmss(start_sec)
    end_hh = format_hhmmss(start_sec + clip_dur + 2.0)
    strategies = [
        ("cookies-section", True, None, True),
        ("android_vr-section", False, ["android_vr", "mweb"], True),
        ("cookies-full", True, None, False),
        ("android_vr-full", False, ["android_vr", "mweb"], False),
        ("default-full", False, None, False),
    ]

    last_err = ""
    bot_check_detected = False
    for idx, (label, use_ck, clients, use_section) in enumerate(strategies):
        if use_ck and not cookie_file:
            continue
        base_name = f"src_{idx}"
        outtmpl = os.path.join(tmp_dir, f"{base_name}.%(ext)s")
        opts: Dict[str, Any] = {
            "format": "bv*[height<=1080][ext=mp4]+ba[ext=m4a]/bv*[height<=1080]+ba/b[height<=1080]/best",
            "merge_output_format": "mp4",
            "outtmpl": outtmpl,
            "noplaylist": True,
            "quiet": True,
            "no_warnings": True,
            "ffmpeg_location": ffmpeg_exe,
            "js_runtimes": {"deno": {}, "node": {}},
            "remote_components": {"ejs": "github"},
        }
        if use_ck and cookie_file:
            opts["cookiefile"] = cookie_file
        if clients:
            opts["extractor_args"] = {"youtube": {"player_client": clients}}
        if use_section:
            opts["download_ranges"] = yt_dlp.utils.download_range_func(None, [(start_sec, start_sec + clip_dur + 2.0)])
            opts["force_keyframes_at_cuts"] = True

        try:
            print(f"[*] Mengunduh video via yt-dlp ({label}, {start_hh}-{end_hh})...")
            with yt_dlp.YoutubeDL(opts) as ydl:
                ydl.download([url])
            found = [
                os.path.join(tmp_dir, fn)
                for fn in os.listdir(tmp_dir)
                if fn.startswith(base_name + ".")
                and not fn.endswith(".part")
                and os.path.getsize(os.path.join(tmp_dir, fn)) > 30_000
            ]
            if found:
                print(f"[+] Unduh video berhasil via '{label}': {found[0]} ({os.path.getsize(found[0]) / 1048576:.2f} MB)")
                return found[0], use_section
        except Exception as exc:
            err_txt = str(exc)
            last_err = err_txt
            err_low = err_txt.lower()
            if "not a bot" in err_low or "sign in to confirm" in err_low:
                bot_check_detected = True
            print(f"[*] Strategi '{label}' gagal: {err_txt[:180]}")

    is_youtube_url = any(h in str(url or "").lower() for h in ("youtube.com/", "youtu.be/"))
    msg = (
        "[STATUS: BUTUH FILE ASLI] Link terkunci login/bot-check di server GitHub "
        "(perbarui GitHub Secret YOUTUBE_COOKIES dari browser Incognito, atau gunakan link MP4 langsung / Google Drive / Cloudinary). "
        "Video tidak diganti foto sesuai aturan PANDUAN_SISTEM.md §2."
    )
    if bot_check_detected or is_youtube_url:
        detail = f" Detail terakhir: {last_err[:140]}" if last_err else ""
        raise YouTubeBotCheckError(msg + detail)
    raise RuntimeError(msg)


def _probe_media(path: str) -> Dict[str, Any]:
    ffprobe_exe = shutil.which("ffprobe")
    if not ffprobe_exe or not os.path.exists(path):
        return {}
    res = subprocess.run(
        [
            ffprobe_exe, "-v", "error",
            "-show_entries", "format=duration,size:stream=codec_type,codec_name,width,height,sample_rate,channels",
            "-of", "json",
            path,
        ],
        capture_output=True,
        text=True,
        timeout=25,
    )
    if res.returncode != 0 or not res.stdout.strip():
        return {}
    try:
        data = json.loads(res.stdout)
    except Exception:
        return {}
    out: Dict[str, Any] = {
        "duration": float((data.get("format") or {}).get("duration") or 0.0),
        "size_bytes": int((data.get("format") or {}).get("size") or os.path.getsize(path)),
    }
    for s in data.get("streams") or []:
        if s.get("codec_type") == "video" and "video_codec" not in out:
            out["video_codec"] = s.get("codec_name")
            out["width"] = s.get("width")
            out["height"] = s.get("height")
        elif s.get("codec_type") == "audio" and "audio_codec" not in out:
            out["audio_codec"] = s.get("codec_name")
            out["sample_rate"] = int(s.get("sample_rate") or 0)
            out["channels"] = int(s.get("channels") or 0)
    return out


def _trim_video_9_16_muted(
    src_path: str,
    start_sec: float,
    duration: float,
    out_mp4: str,
    ffmpeg_exe: str,
) -> None:
    cmd = [
        ffmpeg_exe, "-y",
        "-stream_loop", "-1",
        "-ss", f"{max(0.0, start_sec):.2f}",
        "-i", src_path,
        "-t", f"{duration:.2f}",
        "-vf", "fps=30,scale=1080:1920:force_original_aspect_ratio=increase,crop=1080:1920,setsar=1",
        "-an", "-c:v", "libx264", "-preset", "veryfast", "-crf", "22", "-pix_fmt", "yuv420p",
        "-movflags", "+faststart",
        out_mp4,
    ]
    res = subprocess.run(cmd, capture_output=True, text=True, timeout=300)
    if res.returncode != 0 or not os.path.exists(out_mp4):
        raise RuntimeError(f"FFmpeg trim video gagal: {res.stderr[-300:]}")


def _extract_audio_48k_stereo(
    src_path: str,
    start_sec: float,
    duration: float,
    out_wav: str,
    ffmpeg_exe: str,
) -> bool:
    cmd = [
        ffmpeg_exe, "-y",
        "-ss", f"{max(0.0, start_sec):.2f}",
        "-i", src_path,
        "-t", f"{duration:.2f}",
        "-vn",
        "-af", "loudnorm=I=-20:TP=-1.5:LRA=9",
        "-ar", str(SAMPLE_RATE), "-ac", "2", "-c:a", "pcm_s16le",
        out_wav,
    ]
    res = subprocess.run(cmd, capture_output=True, text=True, timeout=120)
    return res.returncode == 0 and os.path.exists(out_wav) and os.path.getsize(out_wav) > 1000


def _ensure_silent_wav(duration: float, out_wav: str, ffmpeg_exe: str) -> None:
    subprocess.run(
        [
            ffmpeg_exe, "-y",
            "-f", "lavfi",
            "-i", f"anullsrc=r={SAMPLE_RATE}:cl=stereo",
            "-t", f"{duration:.2f}",
            "-c:a", "pcm_s16le",
            out_wav,
        ],
        capture_output=True,
        text=True,
        check=True,
        timeout=60,
    )


def _render_clip_raw(
    src_path: str,
    start_sec: float,
    duration: float,
    out_mp4: str,
    ffmpeg_exe: str,
) -> None:
    cmd = [
        ffmpeg_exe, "-y",
        "-ss", f"{max(0.0, start_sec):.2f}",
        "-i", src_path,
        "-t", f"{duration:.2f}",
        "-vf", "fps=30,scale=1080:1920:force_original_aspect_ratio=increase,crop=1080:1920,setsar=1",
        "-af", "loudnorm=I=-20:TP=-1.5:LRA=9",
        "-c:v", "libx264", "-preset", "veryfast", "-crf", "22", "-pix_fmt", "yuv420p",
        "-c:a", "aac", "-ar", str(SAMPLE_RATE), "-ac", "2", "-b:a", "128k",
        "-movflags", "+faststart",
        out_mp4,
    ]
    res = subprocess.run(cmd, capture_output=True, text=True, timeout=360)
    if res.returncode != 0 or not os.path.exists(out_mp4):
        raise RuntimeError(f"FFmpeg clip_raw gagal: {res.stderr[-300:]}")


def _mix_model_utama_audio(
    orig_hook_wav: str,
    narration_wav: str,
    hook_dur: float,
    total_dur: float,
    out_wav: str,
    ffmpeg_exe: str,
) -> None:
    """
    Standar Model Utama (PANDUAN_SISTEM.md §3 & §4):
      - 0..hook_dur: suara asli utuh menonjol di depan
      - hook_dur..end: suara asli benar-benar di-mute, narasi AI jelas di depan
      - 0..end: musik identitas Paduka Sambas penuh (-21 dB)
      - Final: 48.000 Hz stereo, loudnorm ~-20 LUFS
    """
    delay_ms = int(round(hook_dur * 1000))
    fade_out_start = max(0.5, total_dur - 1.4)
    custom_bgm = os.path.join(REPO_ROOT, "assets", "news_bgm.mp3")

    if os.path.exists(custom_bgm):
        bgm_input = ["-i", custom_bgm]
        bgm_chain = (
            f"[2:a]aloop=loop=-1:size=2e+09,atrim=0:{total_dur:.3f},"
            f"lowpass=f=2400,volume=-21dB,afade=t=in:st=0:d=0.6,afade=t=out:st={fade_out_start:.3f}:d=1.4[bgm];"
        )
    else:
        synth_expr = (
            "aevalsrc="
            "'0.34*sin(2*PI*146.83*t)*(0.82+0.18*sin(2*PI*1.5*t))"
            "+0.26*sin(2*PI*220.00*t)*(0.85+0.15*sin(2*PI*0.75*t))"
            "+0.22*sin(2*PI*293.66*t)*(0.88+0.12*sin(2*PI*0.5*t))"
            "+0.18*sin(2*PI*329.63*t)*(0.80+0.20*sin(2*PI*2.0*t))'"
            f":s={SAMPLE_RATE}:d={total_dur:.3f}"
        )
        bgm_input = ["-f", "lavfi", "-i", synth_expr]
        bgm_chain = (
            f"[2:a]lowpass=f=680,volume=-21dB,afade=t=in:st=0:d=0.6,afade=t=out:st={fade_out_start:.3f}:d=1.4[bgm];"
        )

    fc = (
        f"[0:a]atrim=0:{hook_dur:.3f},asetpts=PTS-STARTPTS,apad=whole_dur={total_dur:.3f}[hook];"
        f"[1:a]adelay={delay_ms}|{delay_ms},apad=whole_dur={total_dur:.3f}[narr];"
        f"{bgm_chain}"
        f"[hook][narr][bgm]amix=inputs=3:duration=first:dropout_transition=0:normalize=0,"
        f"loudnorm=I=-20:TP=-1.5:LRA=9[out]"
    )
    cmd = [
        ffmpeg_exe, "-y",
        "-i", orig_hook_wav,
        "-i", narration_wav,
        *bgm_input,
        "-filter_complex", fc,
        "-map", "[out]",
        "-t", f"{total_dur:.3f}",
        "-ar", str(SAMPLE_RATE), "-ac", "2", "-c:a", "pcm_s16le",
        out_wav,
    ]
    res = subprocess.run(cmd, capture_output=True, text=True, timeout=180)
    if res.returncode != 0 or not os.path.exists(out_wav):
        raise RuntimeError(f"Mix audio model_utama gagal: {res.stderr[-300:]}")


def _render_via_remotion(
    video_file_src: str,
    audio_file_src: str,
    poster_src: str,
    headline: str,
    source_label: str,
    cues: List[Dict[str, Any]],
    duration: float,
    output_mp4: str,
    ffmpeg_exe: str,
    category_badge: str = "KLIP VIRAL",
) -> None:
    from remotion_renderer import _ensure_aac_48k_stereo

    if not shutil.which("node") or not shutil.which("npx"):
        raise RuntimeError("Node.js/npx tidak tersedia untuk Remotion")
    os.makedirs(PUBLIC_DIR, exist_ok=True)
    assets_dir = os.path.join(REPO_ROOT, "assets")

    copies = [
        (video_file_src, "broll.mp4"),
        (audio_file_src, "voice.wav"),
        (poster_src, "ilustrasi.jpg"),
        (os.path.join(assets_dir, "logo_paduka_sambas_512x512.png"), "brand_logo.png"),
        (os.path.join(assets_dir, "lion_anchor_speaking.jpg"), "lion_speaking.jpg"),
        (os.path.join(assets_dir, "lion_anchor_closed.jpg"), "lion_closed.jpg"),
        (os.path.join(assets_dir, "fonts", "TitanOne-Regular.ttf"), "TitanOne-Regular.ttf"),
        (os.path.join(assets_dir, "fonts", "Anton-Regular.ttf"), "Anton-Regular.ttf"),
        (os.path.join(assets_dir, "fonts", "Poppins-Bold.ttf"), "Poppins-Bold.ttf"),
    ]
    for src, dst_name in copies:
        if src and os.path.exists(src):
            shutil.copyfile(src, os.path.join(PUBLIC_DIR, dst_name))

    props = {
        "headline": clean_headline(headline, max_words=7),
        "categoryBadge": category_badge,
        "facts": [],
        "factTitle": "",
        "sourceLabel": source_label,
        "impactText": "",
        "checklist": [],
        "choiceLeft": "SETUJU",
        "choiceRight": "KURANG SETUJU",
        "cues": cues,
        "audioFile": "voice.wav",
        "imageFile": "ilustrasi.jpg",
        "videoFile": "broll.mp4",
        "brandLogoFile": "brand_logo.png",
        "lionSpeakingFile": "lion_speaking.jpg",
        "lionClosedFile": "lion_closed.jpg",
        "layoutMode": "clipping",
        "imageLabel": "",
        "audioDuration": duration,
    }
    props_path = os.path.join(REMOTION_DIR, "props_clipper.json")
    with open(props_path, "w", encoding="utf-8") as fh:
        json.dump(props, fh, ensure_ascii=False)

    if not os.path.isdir(os.path.join(REMOTION_DIR, "node_modules")):
        print("[*] Menginstal dependensi Remotion...")
        subprocess.run(
            ["npm", "install", "--no-audit", "--no-fund"],
            cwd=REMOTION_DIR,
            check=True,
            timeout=600,
        )
    cmd = [
        "npx", "remotion", "render", "src/index.ts", "PadukaNews",
        os.path.abspath(output_mp4),
        f"--props={props_path}",
        "--codec=h264",
        "--crf=23",
        "--pixel-format=yuv420p",
        "--audio-codec=aac",
        "--audio-bitrate=128k",
        "--scale=1",
        "--concurrency=2",
    ]
    print(f"[*] Merender klip Paduka Sambas via Remotion ({duration:.1f}s, layout=clipping)...")
    res = subprocess.run(cmd, cwd=REMOTION_DIR, capture_output=True, text=True, timeout=1200)
    if res.returncode != 0 or not os.path.exists(output_mp4):
        raise RuntimeError(f"Remotion render gagal: {(res.stderr or res.stdout)[-400:]}")
    _ensure_aac_48k_stereo(output_mp4, ffmpeg_exe)


def _send_telegram_video_preview(video_path: str, caption: str) -> bool:
    token = os.environ.get("TELEGRAM_BOT_TOKEN", "").strip()
    chat_id = os.environ.get("TELEGRAM_CHAT_ID", "").strip()
    if not token or not chat_id or not os.path.exists(video_path):
        return False
    size_mb = os.path.getsize(video_path) / 1048576.0
    if size_mb > 48.0:
        print(f"[*] Skip kirim Telegram: ukuran {size_mb:.1f} MB melebihi batas 48 MB bot API.")
        return False
    try:
        boundary = "----PadukaClipperBoundary7MA4YWxkTrZu0gW"
        parts: List[bytes] = []
        for k, v in (("chat_id", chat_id), ("caption", caption[:950]), ("supports_streaming", "true")):
            parts.append(f"--{boundary}\r\nContent-Disposition: form-data; name=\"{k}\"\r\n\r\n{v}\r\n".encode("utf-8"))
        with open(video_path, "rb") as vf:
            vid_bytes = vf.read()
        parts.append(
            f"--{boundary}\r\nContent-Disposition: form-data; name=\"video\"; filename=\"{os.path.basename(video_path)}\"\r\n"
            f"Content-Type: video/mp4\r\n\r\n".encode("utf-8") + vid_bytes + f"\r\n--{boundary}--\r\n".encode("utf-8")
        )
        body = b"".join(parts)
        req = urllib.request.Request(
            f"https://api.telegram.org/bot{token}/sendVideo",
            data=body,
            headers={"Content-Type": f"multipart/form-data; boundary={boundary}"},
            method="POST",
        )
        with urllib.request.urlopen(req, timeout=90) as resp:
            if resp.status == 200:
                print("[+] Preview video berhasil dikirim ke Telegram!")
                return True
    except Exception as exc:
        print(f"[!] Peringatan kirim Telegram (non-fatal): {str(exc)[:140]}")
    return False


def _process_single_video_url(
    url: str,
    requested_start: Optional[float],
    clip_dur: int,
    format_mode: str,
    headline_override: str,
    credit_override: str,
    note: str,
    output_dir: str,
    ffmpeg_exe: str,
    publish_fb: bool = False,
    dry_run: bool = False,
    send_telegram: bool = True,
    radar_candidate: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    """Unduh, potong, render, QC, buat paket siap kopi, dan opsional publikasikan 1 video."""
    tmp_dir = tempfile.mkdtemp(prefix="paduka_clip_")
    closing_question = ""
    try:
        if _is_direct_video_url(url):
            raw_title = headline_override.strip() or "Klip Viral Paduka Sambas"
            credit = credit_override.strip() or "Sumber Video"
            start_sec = requested_start if requested_start is not None else 0.0
            print("\n=== STUDIO POTONG VIDEO CLOUD PADUKA SAMBAS (DIRECT MP4) ===")
            print(f"URL      : {url}")
            print(f"Format   : {format_mode} | Mulai: {start_sec:.1f}s | Durasi: {clip_dur}s")
            print(f"Headline : {clean_headline(raw_title, 7)} | Kredit: {credit}")
            src_path = _download_direct_video(url, tmp_dir)
            is_pretrimmed = False
        else:
            cookie_file = _find_cookie_file(tmp_dir)
            meta = _probe_video_meta(url, cookie_file)
            radar_title = str((radar_candidate or {}).get("title") or "").strip()
            radar_channel = str((radar_candidate or {}).get("channel") or "").strip()
            raw_title = headline_override.strip() or str(meta.get("title") or radar_title or "Klip Viral Paduka Sambas")
            credit = credit_override.strip() or str(meta.get("channel") or meta.get("uploader") or radar_channel or "Sumber Video")
            start_sec = requested_start if requested_start is not None else _pick_auto_start(meta, float(clip_dur))

            print("\n=== STUDIO POTONG VIDEO CLOUD PADUKA SAMBAS ===")
            print(f"URL      : {url}")
            print(f"Format   : {format_mode} | Mulai: {start_sec:.1f}s | Durasi: {clip_dur}s")
            print(f"Headline : {clean_headline(raw_title, 7)} | Kredit: {credit}")

            src_path, is_pretrimmed = _download_source_video(url, start_sec, float(clip_dur), tmp_dir, ffmpeg_exe, cookie_file)
        effective_start = 0.0 if is_pretrimmed else start_sec

        stamp = datetime.now(WIB).strftime("%Y%m%d_%H%M%S")
        out_mp4 = os.path.abspath(os.path.join(output_dir, f"paduka_clip_{format_mode}_{stamp}.mp4"))

        if format_mode == "clip_raw":
            _render_clip_raw(src_path, effective_start, float(clip_dur), out_mp4, ffmpeg_exe)
        else:
            video_muted = os.path.join(tmp_dir, "clip_muted.mp4")
            poster_jpg = os.path.join(tmp_dir, "poster.jpg")

            if format_mode == "clip_full":
                audio_wav = os.path.join(tmp_dir, "orig_audio.wav")
                _trim_video_9_16_muted(src_path, effective_start, float(clip_dur), video_muted, ffmpeg_exe)
                if not _extract_audio_48k_stereo(src_path, effective_start, float(clip_dur), audio_wav, ffmpeg_exe):
                    _ensure_silent_wav(float(clip_dur), audio_wav, ffmpeg_exe)
                subprocess.run(
                    [ffmpeg_exe, "-y", "-ss", "0.5", "-i", video_muted, "-frames:v", "1", "-q:v", "3", poster_jpg],
                    capture_output=True, text=True, timeout=30,
                )
                _render_via_remotion(
                    video_muted, audio_wav, poster_jpg,
                    headline=raw_title,
                    source_label=f"Sumber: {credit}",
                    cues=[],
                    duration=float(clip_dur),
                    output_mp4=out_mp4,
                    ffmpeg_exe=ffmpeg_exe,
                    category_badge="KLIP VIRAL",
                )
            else:
                # model_utama: hook suara asli 0–4.5s -> narasi AI + musik penuh (suara asli di-mute)
                from reels_podcast_engine import (
                    create_dual_host_podcast_audio_and_cues,
                    generate_podcast_dialogue_with_gemini,
                )
                hook_dur = min(4.5, max(2.5, float(clip_dur) * 0.18))
                orig_hook_wav = os.path.join(tmp_dir, "hook_orig.wav")
                if not _extract_audio_48k_stereo(src_path, effective_start, hook_dur, orig_hook_wav, ffmpeg_exe):
                    _ensure_silent_wav(hook_dur, orig_hook_wav, ffmpeg_exe)

                summary_note = note.strip() or str((radar_candidate or {}).get("summary") or "").strip() or f"Cuplikan video dari {credit}."
                article_stub = {
                    "title": clean_headline(raw_title, 10),
                    "summary": summary_note,
                    "category": "Kabar Terkini",
                }
                gemini_key = os.environ.get("GEMINI_API_KEY", "").strip()
                dialogue = generate_podcast_dialogue_with_gemini(article_stub, gemini_key)
                if dialogue and isinstance(dialogue[-1], dict):
                    closing_question = str(dialogue[-1].get("text") or "").strip()
                    if closing_question and "?" not in closing_question:
                        closing_question = f"{closing_question} Bagaimana menurut Anda?"

                narr_wav = os.path.join(tmp_dir, "narration.wav")
                raw_cues, narr_dur = asyncio.run(
                    create_dual_host_podcast_audio_and_cues(dialogue, narr_wav, ffmpeg_exe, mix_bgm=False)
                )
                total_dur = min(60.0, hook_dur + narr_dur)
                shifted_cues: List[Dict[str, Any]] = []
                for c in raw_cues:
                    sc = dict(c)
                    sc["start"] = round(float(c["start"]) + hook_dur, 4)
                    sc["end"] = round(min(total_dur, float(c["end"]) + hook_dur), 4)
                    sc["words"] = [
                        {
                            "text": w["text"],
                            "start": round(float(w["start"]) + hook_dur, 4),
                            "end": round(min(total_dur, float(w["end"]) + hook_dur), 4),
                        }
                        for w in (c.get("words") or [])
                    ]
                    if sc["start"] < total_dur:
                        shifted_cues.append(sc)

                master_wav = os.path.join(tmp_dir, "master_model_utama.wav")
                _mix_model_utama_audio(orig_hook_wav, narr_wav, hook_dur, total_dur, master_wav, ffmpeg_exe)
                _trim_video_9_16_muted(src_path, effective_start, total_dur, video_muted, ffmpeg_exe)
                subprocess.run(
                    [ffmpeg_exe, "-y", "-ss", "0.5", "-i", video_muted, "-frames:v", "1", "-q:v", "3", poster_jpg],
                    capture_output=True, text=True, timeout=30,
                )
                _render_via_remotion(
                    video_muted, master_wav, poster_jpg,
                    headline=raw_title,
                    source_label=f"Sumber: {credit} • Narasi AI",
                    cues=shifted_cues,
                    duration=total_dur,
                    output_mp4=out_mp4,
                    ffmpeg_exe=ffmpeg_exe,
                    category_badge="SOROTAN PADUKA",
                )

        qc = _probe_media(out_mp4)
        size_mb = float(qc.get("size_bytes") or os.path.getsize(out_mp4)) / 1048576.0
        pack = build_copy_package(
            raw_title, url, credit, format_mode,
            hook_note=note, closing_question=closing_question,
        )

        pack_txt_path = os.path.join(output_dir, "paket_siap_kopi.txt")
        with open(pack_txt_path, "w", encoding="utf-8") as fh:
            fh.write(
                "=== 1. DESKRIPSI FACEBOOK + HASHTAG ===\n"
                f"{pack['fb']}\n\n"
                "=== 2. KOMEN PIN ===\n"
                f"{pack['pin']}\n\n"
                "=== 3. YOUTUBE SHORTS (JUDUL + DESKRIPSI) ===\n"
                f"{pack['shorts']}\n\n"
                "=== 4. TAG YOUTUBE (KOMA SIAP TEMPEL) ===\n"
                f"{pack['tags']}\n"
            )

        meta_out: Dict[str, Any] = {
            "created_at": now_wib_str(),
            "source_url": url,
            "format_mode": format_mode,
            "start_seconds": start_sec,
            "duration_requested": clip_dur,
            "headline": clean_headline(raw_title, 7),
            "credit": credit,
            "video_file": os.path.basename(out_mp4),
            "size_mb": round(size_mb, 2),
            "qc": qc,
            "packages": pack,
        }
        if radar_candidate:
            meta_out["radar_metrics"] = {
                "views": radar_candidate.get("views", 0),
                "views_per_hour": radar_candidate.get("views_per_hour", 0),
                "age_hours": radar_candidate.get("age_hours", 0),
                "score": radar_candidate.get("score", 0),
            }
        with open(os.path.join(output_dir, "clip_metadata.json"), "w", encoding="utf-8") as fh:
            json.dump(meta_out, fh, ensure_ascii=False, indent=2)

        print("\n=== QC HASIL POTONG VIDEO ===")
        print(f"File    : {out_mp4} ({size_mb:.2f} MB)")
        print(f"Video   : {qc.get('width')}x{qc.get('height')} ({qc.get('video_codec')}) | {qc.get('duration', 0):.2f}s")
        print(f"Audio   : {qc.get('audio_codec')} / {qc.get('sample_rate')} Hz / {qc.get('channels')} ch")
        print(f"Paket   : {pack_txt_path}")

        summary_path = os.environ.get("GITHUB_STEP_SUMMARY", "")
        if summary_path:
            radar_line = ""
            if radar_candidate:
                radar_line = (
                    f"- **Radar Viral:** Skor `{radar_candidate.get('score')}` | "
                    f"`{radar_candidate.get('views', 0):,}` views | "
                    f"`{radar_candidate.get('views_per_hour', 0):,.0f}` views/jam | "
                    f"Umur `{radar_candidate.get('age_hours', 0):.1f}` jam\n"
                )
            with open(summary_path, "a", encoding="utf-8") as sf:
                sf.write(
                    f"## Studio Potong Video Paduka Sambas — Selesai\n\n"
                    f"- **File:** `{os.path.basename(out_mp4)}` ({size_mb:.2f} MB)\n"
                    f"- **Format:** `{format_mode}` | **Video:** `{qc.get('width')}x{qc.get('height')} {qc.get('video_codec')}` | **Durasi:** `{qc.get('duration', 0):.1f}s`\n"
                    f"- **Audio QC:** `{qc.get('audio_codec')} / {qc.get('sample_rate')} Hz / {qc.get('channels')} ch`\n"
                    f"{radar_line}"
                    f"- **Sumber:** {credit} ({url})\n\n"
                    f"### 1. Deskripsi Facebook\n```\n{pack['fb']}\n```\n\n"
                    f"### 2. Komen Pin\n```\n{pack['pin']}\n```\n\n"
                    f"### 3. YouTube Shorts\n```\n{pack['shorts']}\n```\n\n"
                    f"### 4. Tag YouTube\n```\n{pack['tags']}\n```\n"
                )

        if send_telegram:
            _send_telegram_video_preview(out_mp4, pack["fb"])

        vid_id = None
        if publish_fb and not dry_run:
            from facebook_reels_publisher import publish_reels_to_facebook, save_reels_history
            vid_id = publish_reels_to_facebook(out_mp4, pack["fb"])
            if not vid_id:
                return {
                    "ok": False,
                    "reason": "fb_publish_failed",
                    "video_path": out_mp4,
                    "source_url": url,
                    "headline": clean_headline(raw_title, 10),
                    "credit": credit,
                    "qc": qc,
                    "radar_candidate": radar_candidate,
                }
            record: Dict[str, Any] = {
                "title": clean_headline(raw_title, 10),
                "url": url,
                "video_id": vid_id,
                "published_at": now_wib_str(),
                "video_file": out_mp4,
                "video_source": f"auto_radar_{format_mode}" if radar_candidate else f"clipper_{format_mode}",
                "youtube_cookie_ok": True,
            }
            if radar_candidate:
                record["radar_metrics"] = {
                    "views": radar_candidate.get("views", 0),
                    "views_per_hour": radar_candidate.get("views_per_hour", 0),
                    "age_hours": radar_candidate.get("age_hours", 0),
                    "score": radar_candidate.get("score", 0),
                }
            save_reels_history(record)
            try:
                from storage_housekeeper import run_storage_cleanup
                run_storage_cleanup(keep_latest_drafts=5, verbose=True)
            except Exception:
                pass
        elif dry_run:
            print(f"[*] Mode DRY-RUN aktif: klip berhasil dirender di {out_mp4} tanpa posting ke Facebook.")

        return {
            "ok": True,
            "video_path": out_mp4,
            "source_url": url,
            "headline": clean_headline(raw_title, 10),
            "credit": credit,
            "qc": qc,
            "video_id": vid_id,
            "radar_candidate": radar_candidate,
            "packages": pack,
        }
    finally:
        shutil.rmtree(tmp_dir, ignore_errors=True)


def run_cloud_clipper(
    url: str = "auto",
    start: str = "auto",
    duration: int = 35,
    format_mode: str = "model_utama",
    headline: str = "",
    credit: str = "",
    note: str = "",
    publish_fb: bool = False,
    dry_run: bool = False,
    force: bool = False,
    output_dir: Optional[str] = None,
    check_cooldown: bool = False,
    send_telegram: bool = True,
    max_candidates_to_try: int = 3,
) -> Dict[str, Any]:
    """
    Orkestrator utama Cloud Video Clipper:
      - Bila url == 'auto' (atau kosong), Radar AI memilih video YouTube paling cepat naik.
      - Bila YouTube menolak cookies (YouTubeBotCheckError), langsung berhenti tanpa spam
        dan mengembalikan reason='youtube_bot_check' agar scheduler bisa fallback aman.
    """
    out_dir = output_dir or os.path.join(REPO_ROOT, "posts", "clips_output")
    os.makedirs(out_dir, exist_ok=True)
    clip_dur = max(10, min(60, int(duration)))
    requested_start = parse_start_seconds(start)
    ffmpeg_exe = resolve_ffmpeg()

    reels_history: List[Dict[str, Any]] = []
    all_published_items: List[Dict[str, Any]] = []
    try:
        from facebook_reels_publisher import is_reels_in_cooldown, load_reels_history
        from facebook_viral_publisher import load_all_facebook_published_history
        reels_history = load_reels_history()
        all_published_items = load_all_facebook_published_history()
        if check_cooldown and publish_fb and not dry_run and not force:
            in_cd, mins_ago = is_reels_in_cooldown(reels_history, cooldown_hours=5.0)
            if in_cd:
                print(f"[🛡️ ANTI-SPAM COOLDOWN] Reel terakhir baru terbit {mins_ago:.0f} menit lalu (< 300 mnt). Melewati clipper.")
                return {"ok": True, "skipped_cooldown": True}
    except Exception:
        pass

    target_url = str(url or "auto").strip()
    if not target_url or target_url.lower() == "auto":
        from viral_video_radar import discover_top_viral_videos
        candidates = discover_top_viral_videos(
            reels_history=reels_history,
            all_published_items=all_published_items,
            force=force,
            top_k=max(5, int(max_candidates_to_try)),
        )
        if not candidates:
            print("[*] Radar Video Viral: tidak ada kandidat video baru yang lolos filter.")
            return {"ok": False, "reason": "no_candidates", "top_candidates": []}

        last_err = ""
        for idx, cand in enumerate(candidates[:max(1, int(max_candidates_to_try))], 1):
            cand_url = cand.get("url", "")
            print(
                f"\n[🎯 RADAR PILIHAN #{idx}] Skor {cand.get('score')} | "
                f"{cand.get('views', 0):,} views | {cand.get('views_per_hour', 0):,.0f}/jam | "
                f"{cand.get('channel')} — {cand.get('title')}"
            )
            try:
                res = _process_single_video_url(
                    url=cand_url,
                    requested_start=requested_start,
                    clip_dur=clip_dur,
                    format_mode=format_mode,
                    headline_override=headline,
                    credit_override=credit,
                    note=note,
                    output_dir=out_dir,
                    ffmpeg_exe=ffmpeg_exe,
                    publish_fb=publish_fb,
                    dry_run=dry_run,
                    send_telegram=send_telegram,
                    radar_candidate=cand,
                )
                if res.get("ok"):
                    res["top_candidates"] = candidates[:5]
                    return res
                last_err = str(res.get("reason") or "failed")
            except YouTubeBotCheckError as exc:
                print(f"[!] Bot-check YouTube terdeteksi pada kandidat #{idx}; hentikan percobaan kandidat lain agar tidak spam.")
                return {
                    "ok": False,
                    "reason": "youtube_bot_check",
                    "error": str(exc),
                    "chosen_candidate": cand,
                    "top_candidates": candidates[:5],
                }
            except Exception as exc:
                last_err = str(exc)
                print(f"[*] Kandidat #{idx} gagal diproses ({last_err[:180]}), mencoba kandidat berikutnya...")

        return {
            "ok": False,
            "reason": "all_candidates_failed",
            "error": last_err,
            "top_candidates": candidates[:5],
        }

    if not is_valid_source_url(target_url):
        msg = (
            f"URL tidak didukung: {target_url}. Harus 'auto' atau link https:// YouTube, Facebook, "
            "atau link langsung file video (.mp4/.mov/.webm, Google Drive, Dropbox, Cloudinary, GitHub Release)."
        )
        print(f"[!] {msg}")
        return {"ok": False, "reason": "invalid_url", "error": msg}

    try:
        return _process_single_video_url(
            url=target_url,
            requested_start=requested_start,
            clip_dur=clip_dur,
            format_mode=format_mode,
            headline_override=headline,
            credit_override=credit,
            note=note,
            output_dir=out_dir,
            ffmpeg_exe=ffmpeg_exe,
            publish_fb=publish_fb,
            dry_run=dry_run,
            send_telegram=send_telegram,
            radar_candidate=None,
        )
    except YouTubeBotCheckError as exc:
        print(f"[!] {exc}")
        return {"ok": False, "reason": "youtube_bot_check", "error": str(exc)}
    except Exception as exc:
        print(f"[!] Clipper gagal: {exc}")
        return {"ok": False, "reason": "clip_error", "error": str(exc)}


def main() -> int:
    parser = argparse.ArgumentParser(description="Paduka Sambas Cloud Video Clipper & Reels Studio")
    parser.add_argument("--url", default="auto", help="'auto' (Radar Viral otomatis), atau link YouTube/Facebook/MP4")
    parser.add_argument("--start", default="auto", help="Detik mulai (angka, MM:SS, atau 'auto')")
    parser.add_argument("--duration", type=int, default=35, help="Durasi klip (10-60 detik)")
    parser.add_argument("--format", dest="format_mode", choices=["clip_full", "model_utama", "clip_raw"], default="model_utama")
    parser.add_argument("--headline", default="", help="Override judul hook Titan One (maks 7 kata)")
    parser.add_argument("--credit", default="", help="Override kredit sumber video")
    parser.add_argument("--note", default="", help="Catatan sudut berita/fakta untuk Model Utama")
    parser.add_argument("--publish-fb", action="store_true", help="Terbitkan langsung ke Facebook Page Reels")
    parser.add_argument("--dry-run", action="store_true", help="Render video tanpa posting ke Facebook")
    parser.add_argument("--force", action="store_true", help="Abaikan riwayat lintas pilar & cooldown")
    parser.add_argument("--check-cooldown", action="store_true", help="Hormati jeda anti-spam 5 jam")
    parser.add_argument("--no-telegram", action="store_true", help="Jangan kirim preview video ke Telegram")
    parser.add_argument("--output-dir", default=os.path.join(REPO_ROOT, "posts", "clips_output"))
    args = parser.parse_args()

    res = run_cloud_clipper(
        url=args.url,
        start=args.start,
        duration=args.duration,
        format_mode=args.format_mode,
        headline=args.headline,
        credit=args.credit,
        note=args.note,
        publish_fb=args.publish_fb,
        dry_run=args.dry_run,
        force=args.force,
        output_dir=args.output_dir,
        check_cooldown=args.check_cooldown,
        send_telegram=(not args.no_telegram),
    )
    return 0 if res.get("ok") else 1


if __name__ == "__main__":
    sys.exit(main())
