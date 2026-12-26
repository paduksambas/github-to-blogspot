#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Generator & Publisher Video Facebook Reels 9:16 Otomatis Paduka Sambas
=====================================================================
- Mengangkat berita viral terhangat dari MD-V14.
- Menghasilkan narasi suara berita alami (Indonesian News Broadcaster) via edge-tts (100% Gratis).
- Mengolah video vertikal 9:16 (1080 x 1920 px) dengan efek visual dan teks berjalan menggunakan FFmpeg.
- Mengunggah langsung ke tab Facebook Reels Halaman via 3-Phase Meta Video Reels API.
"""

import os
import io
import re
import sys
import json
import ssl
import asyncio
import subprocess
import urllib.request
import urllib.parse
import urllib.error
from datetime import datetime, timezone, timedelta

def get_wib_now():
    return datetime.now(timezone(timedelta(hours=7)))
from PIL import Image, ImageDraw, ImageFont, ImageOps

import shutil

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
    from scripts.facebook_viral_publisher import (
        load_mdv14_feed_catalog,
        fetch_and_parse_feed,
        is_meta_compliant,
        calculate_virality_score,
        extract_opengraph_image,
        EDITORIAL_FALLBACK_IMAGES,
        load_all_facebook_published_history,
        is_duplicate_news,
        sanitize_caption_anti_clickbait,
        get_dynamic_hashtags
    )
    from scripts.generate_facebook_post import get_system_font, detect_card_theme
except ImportError:
    from facebook_viral_publisher import (
        load_mdv14_feed_catalog,
        fetch_and_parse_feed,
        is_meta_compliant,
        calculate_virality_score,
        extract_opengraph_image,
        EDITORIAL_FALLBACK_IMAGES,
        load_all_facebook_published_history,
        is_duplicate_news,
        sanitize_caption_anti_clickbait,
        get_dynamic_hashtags
    )
    from generate_facebook_post import get_system_font, detect_card_theme

try:
    from scripts.reels_podcast_engine import (
        generate_podcast_dialogue_with_gemini,
        create_dual_host_podcast_audio_and_cues,
        render_dual_host_podcast_video
    )
except ImportError:
    from reels_podcast_engine import (
        generate_podcast_dialogue_with_gemini,
        create_dual_host_podcast_audio_and_cues,
        render_dual_host_podcast_video
    )

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SSL_CONTEXT = ssl.create_default_context()
SSL_CONTEXT.check_hostname = False
SSL_CONTEXT.verify_mode = ssl.CERT_NONE

REELS_HISTORY_FILE = os.path.join(REPO_ROOT, "facebook_reels_history.json")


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
    # Hapus tag kurung siku di awal (mis. [FULL], [BREAKING])
    t = re.sub(r"^\s*\[[^\]]+\]\s*", "", t)
    # Hapus awalan program TV
    t = re.sub(
        r"^(?:special\s+program|kilas\s+siang|kilas\s+pagi|kilas\s+malam|breaking\s+news|"
        r"live\s+report|top\s+news|headline\s+news|kompas\s+petang|kompas\s+siang|kompas\s+pagi)"
        r"\s*[-:|•]+\s*",
        "",
        t,
        flags=re.IGNORECASE,
    )
    # Hapus hashtag umum YouTube Shorts
    t = re.sub(r"#(?:shorts?|viral|news|youtube|breakingnews|fyp)\b", "", t, flags=re.IGNORECASE)
    # Hapus tanggal dalam kurung mis. (12/12/2026)
    t = re.sub(r"\(\s*\d{1,2}[/-]\d{1,2}[/-]\d{2,4}\s*\)", "", t)
    # Hapus akhiran segmen - [Prioritas Indonesia] atau - [...] di akhir judul
    t = re.sub(r"\s*[-–—]\s*\[[^\]]+\]\s*$", "", t)
    # Hapus akhiran kanal TV/media di belakang tanda pipa |
    t = re.sub(
        r"\s*\|\s*(?:ma\s*news|fakta\s+tvone|jmp|tvone[^|]*|kompas[^|]*|metro\s*tv[^|]*|"
        r"cnn\s*indonesia[^|]*|detik[^|]*|tribun[^|]*|narasi[^|]*|antara[^|]*|"
        r"inews[^|]*|liputan\s*6[^|]*|cnbc\s*indonesia[^|]*|sindo[^|]*)\s*$",
        "",
        t,
        flags=re.IGNORECASE,
    )
    # Ulangi sekali jika ada akhiran ganda (mis. "| Fakta tvOne | JMP")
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


def generate_reels_script_with_gemini(article, gemini_api_key=None):
    """
    Menyusun naskah suara berita Reels berorientasi High-Engagement & Retensi Tinggi (15-20 detik).
    Menggunakan formula Viral Hook (Detik 0-3) + Fakta Inti (Detik 4-15) + Debate Trigger CTA (Detik 16-20).
    """
    title = article["title"]
    summary = article.get("summary", "")

    fallback_script = f"Kabar mengejutkan hari ini! {title}. Peristiwa ini langsung menuai sorotan luas masyarakat. Menurut Anda, bagaimana langkah terbaik menyikapi hal ini? Tulis pendapat jujur Anda di kolom komentar!"

    if not gemini_api_key:
        return fallback_script

    api_key_clean = str(gemini_api_key).strip().strip('"\'')
    prompt = f"""Kamu adalah Scriptwriter Video Pendek (Facebook Reels / TikTok) Berita Viral Profesional untuk Paduka Sambas.
Tugasmu: Tulis naskah suara berita yang sangat memikat dan energik, berdurasi emas 18-24 detik (sekitar 45-58 kata) untuk mencapai retensi penonton di atas 70% dan memicu debat komentar publik.

Judul Berita: {title}
Ringkasan: {summary}

STRUKTUR WAJIB NASKAH (FORMULA VIRAL HOOK & LOOPING):
1. HOOK EXPLOSIVE (Detik 0-3): TANPA SALAM! Langsung mulai dengan kalimat pembuka yang menyengat rasa penasaran atau fakta mengejutkan!
   - Topik Olahraga: "Kabar mengejutkan baru saja pecah dari panggung olahraga!" / "Banyak suporter tidak menyangka keputusan ini diambil!"
   - Topik Gadget/Tekno: "Gebrakan baru akhirnya resmi diumumkan!" / "Bikin kaget pasar teknologi, fitur ini resmi meluncur!"
   - Topik Umum/Nasional: "Fakta mengejutkan baru saja terungkap soal isu ini!" / "Keputusan mendadak ini langsung bikin geger publik!"
2. INTI FAKTA CEPAT (Detik 4-16): Paparkan 2 poin peristiwa paling krusial secara padat, lugas, bertempo cepat, dan mudah dimengerti.
3. DEBATE TRIGGER & CTA (Detik 17-22): Tutup dengan pertanyaan dua kubu yang memancing netizen beradu argumen di kolom komentar!
   - Topik Olahraga: "Apakah langkah ini sudah tepat atau justru merugikan tim? Tulis analisis Anda di bawah!"
   - Topik Gadget: "Menurut Anda, apakah ini worth it dibeli atau mending bertahan di HP lama? Tulis pendapat Anda di bawah!"
   - Topik Umum: "Apakah Anda setuju dengan langkah ini, atau punya pandangan lain? Tulis alasan Anda di bawah!"

ATURAN KETAT:
- Panjang total naskah: tepat 45 sampai 58 kata (kecepatan bicara ideal 20 detik).
- Bahasa Indonesia lugas, bertempo dinamis, dan enak didengar.
- HANYA kirimkan teks naskah suara murni yang akan dibacakan, tanpa tanda petik, tanpa label (seperti [Hook]), dan tanpa penjelasan tambahan."""

    candidate_models = ["gemini-3.5-flash-lite", "gemini-3.1-flash-lite", "gemini-3.8-flash", "gemini-2.5-flash"]
    for model in candidate_models:
        endpoint = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent?key={api_key_clean}"
        payload = {
            "contents": [{"parts": [{"text": prompt}]}],
            "generationConfig": {"temperature": 0.3}
        }
        req = urllib.request.Request(
            endpoint,
            data=json.dumps(payload).encode("utf-8"),
            headers={"Content-Type": "application/json"},
            method="POST"
        )
        try:
            with urllib.request.urlopen(req, timeout=18, context=SSL_CONTEXT) as resp:
                resp_json = json.loads(resp.read().decode("utf-8"))
                script = resp_json["candidates"][0]["content"]["parts"][0]["text"].strip()
                if 20 < len(script) < 350:
                    print(f"[+] Naskah Reels High-Engagement AI Gemini ({model}) sukses disusun!")
                    return script
        except Exception:
            continue

    return fallback_script


async def create_voiceover_and_cues(text, output_audio_path, voice="id-ID-ArdiNeural"):
    """
    Menghasilkan file audio MP3 narasi suara menggunakan edge-tts,
    sekaligus mengekstrak penanda waktu per kalimat (cues) untuk subtitle & sinkronisasi animasi bibir.
    """
    import edge_tts
    communicate = edge_tts.Communicate(text, voice)
    cues = []
    with open(output_audio_path, "wb") as f:
        async for chunk in communicate.stream():
            if chunk["type"] == "audio":
                f.write(chunk["data"])
            elif chunk["type"] == "SentenceBoundary":
                start_sec = chunk["offset"] / 10000000.0
                dur_sec = chunk["duration"] / 10000000.0
                cues.append({
                    "start": start_sec,
                    "end": start_sec + dur_sec,
                    "text": chunk["text"]
                })
    print(f"[+] Audio narasi suara berhasil dibuat: {output_audio_path}")
    print(f"[+] Penanda waktu subtitle ({len(cues)} kalimat) berhasil diekstrak.")
    return cues


def get_audio_duration(audio_path):
    """Mendapatkan durasi audio dalam detik menggunakan ffprobe / ffmpeg."""
    cmd = [
        FFMPEG_EXE, "-i", audio_path
    ]
    try:
        proc = subprocess.run(cmd, stderr=subprocess.PIPE, stdout=subprocess.PIPE, text=True)
        m = re.search(r"Duration:\s*(\d+):(\d+):(\d+\.?\d*)", proc.stderr)
        if m:
            hours, mins, secs = float(m.group(1)), float(m.group(2)), float(m.group(3))
            return hours * 3600 + mins * 60 + secs
    except Exception:
        pass
    return 15.0


def extract_youtube_video_frames(youtube_url, target_dir, fps=10, target_duration=15):
    """
    Mengunduh cuplikan video YouTube 10-15 detik menggunakan aturan Golden Offset (Fair Use)
    dan mengekstrak frame-framenya ke target_dir dengan resolusi 1080x810 px.
    """
    if not youtube_url or ("youtube.com" not in youtube_url and "youtu.be" not in youtube_url):
        return []

    try:
        import yt_dlp
    except ImportError:
        print("[!] yt-dlp belum terpasang, beralih ke mode foto HD.")
        return []

    video_snippet_base = os.path.join(target_dir, "yt_snippet_raw")
    outtmpl_pattern = video_snippet_base + ".%(ext)s"
    
    # Deteksi Cookies YouTube (dari file lokal atau GitHub Secret YOUTUBE_COOKIES)
    cookie_file = None
    if os.path.exists("youtube_cookies.txt") and os.path.getsize("youtube_cookies.txt") > 20:
        cookie_file = os.path.abspath("youtube_cookies.txt")
    elif os.environ.get("YOUTUBE_COOKIES"):
        c_path = os.path.join(target_dir, "yt_cookies_env.txt")
        try:
            with open(c_path, "w", encoding="utf-8") as f:
                f.write(os.environ["YOUTUBE_COOKIES"])
            cookie_file = c_path
        except Exception:
            pass

    if cookie_file:
        print("[+] Menggunakan Cookies Terotentikasi untuk mengunduh YouTube.")

    # Smart Peak Retention (Heatmap Most Replayed) -> Fallback Golden Offset 00:25
    start_sec = 25
    try:
        probe_opts = {
            'quiet': True,
            'no_warnings': True,
            'skip_download': True,
            'js_runtimes': {'deno': {}, 'node': {}},
            'remote_components': {'ejs': 'github'},
            'extractor_args': {'youtube': {'player_client': ['android_vr', 'mweb']}}
        }
        if cookie_file:
            probe_opts['cookiefile'] = cookie_file
        with yt_dlp.YoutubeDL(probe_opts) as ydl_probe:
            meta = ydl_probe.extract_info(youtube_url, download=False)
            hm = (meta or {}).get("heatmap") or []
            vid_dur = float((meta or {}).get("duration") or 0)
            if hm:
                # Cari titik puncak retensi tertinggi (hindari 10 detik pertama intro)
                candidates_hm = [pt for pt in hm if float(pt.get("start_time", 0)) >= 10.0] or hm
                peak = max(candidates_hm, key=lambda x: float(x.get("value", 0)))
                peak_st = int(max(0, float(peak.get("start_time", 25)) - 3))
                if vid_dur > target_duration + 5:
                    peak_st = min(peak_st, int(vid_dur - target_duration - 2))
                start_sec = max(5, peak_st)
                print(f"[🔥 PEAK RETENTION TERDETEKSI] Memotong pada momen Most Replayed YouTube mulai detik {start_sec}s!")
            elif vid_dur > 0 and vid_dur <= 25 + target_duration:
                start_sec = max(0, int((vid_dur - target_duration) // 2))
    except Exception:
        start_sec = 25

    sm, ss = divmod(start_sec, 60)
    start_time_str = f"{sm:02d}:{ss:02d}"
    end_sec = start_sec + int(target_duration)
    em, es = divmod(end_sec, 60)
    end_time_str = f"{em:02d}:{es:02d}"

    print(f"[*] Mengunduh cuplikan video YouTube Fair Use ({start_time_str} - {end_time_str})...")

    # Multi-client anti-crash ladder (menghindari bug 'new_player_ytcfg' dari tv_samsung di yt-dlp 2026)
    strategies = [
        ("android_vr+mweb (tanpa cookies)", ["android_vr", "mweb"], False),
        ("default+deno (dengan cookies)", None, True),
        ("ios+web_embedded", ["ios", "web_embedded"], True),
        ("web+deno (tanpa cookies)", ["web"], False),
    ]

    downloaded_ok = False
    for strat_label, clients, use_cookies in strategies:
        # Bersihkan sisa file partial sebelum mencoba strategi berikutnya
        for fn in os.listdir(target_dir):
            if fn.startswith("yt_snippet_raw"):
                try:
                    os.remove(os.path.join(target_dir, fn))
                except Exception:
                    pass

        ydl_opts = {
            'format': 'bestvideo[height<=720][ext=mp4]/best[height<=720][ext=mp4]/bestvideo[height<=720]/best[height<=720]/best',
            'download_ranges': yt_dlp.utils.download_range_func(None, [(float(start_sec), float(end_sec))]),
            'outtmpl': outtmpl_pattern,
            'quiet': True,
            'no_warnings': True,
            'ffmpeg_location': FFMPEG_EXE,
            'js_runtimes': {'deno': {}, 'node': {}},
            'remote_components': {'ejs': 'github'},
        }
        if clients:
            ydl_opts['extractor_args'] = {'youtube': {'player_client': clients}}
        if use_cookies and cookie_file:
            ydl_opts['cookiefile'] = cookie_file

        try:
            with yt_dlp.YoutubeDL(ydl_opts) as ydl:
                ydl.download([youtube_url])
            found = [
                os.path.join(target_dir, f) for f in os.listdir(target_dir)
                if f.startswith("yt_snippet_raw") and not f.endswith(".part") and os.path.getsize(os.path.join(target_dir, f)) > 10000
            ]
            if found:
                print(f"[+] Strategi yt-dlp '{strat_label}' berhasil mengunduh video!")
                downloaded_ok = True
                break
        except Exception as e:
            print(f"[!] Strategi yt-dlp '{strat_label}' gagal: {str(e)[:140]}")

    if not downloaded_ok:
        # Fallback terakhir via CLI dengan android_vr,mweb (tanpa tv_samsung)
        try:
            cmd_dl = [
                sys.executable, "-m", "yt_dlp",
                "--ffmpeg-location", FFMPEG_EXE,
                "--js-runtimes", "deno",
                "--remote-components", "ejs:github",
                "--extractor-args", "youtube:player_client=android_vr,mweb",
                "--download-sections", f"*{start_time_str}-{end_time_str}",
                "-f", "bestvideo[height<=720]/best[height<=720]/best",
                youtube_url,
                "-o", outtmpl_pattern,
                "--quiet"
            ]
            subprocess.run(cmd_dl, timeout=60, check=True)
        except Exception as e2:
            print(f"[!] CLI yt-dlp juga terkendala: {e2}")
            return []

    # Cari file cuplikan yang berhasil diunduh (bisa .mp4, .webm, atau .mkv)
    matching_snippets = [
        os.path.join(target_dir, f) for f in os.listdir(target_dir)
        if f.startswith("yt_snippet_raw") and not f.endswith(".part") and os.path.getsize(os.path.join(target_dir, f)) > 10000
    ]

    if not matching_snippets:
        print("[!] File cuplikan video tidak ditemukan atau terlalu kecil.")
        return []

    video_snippet_path = matching_snippets[0]
    print(f"[+] Cuplikan video YouTube berhasil diunduh: {os.path.basename(video_snippet_path)} ({os.path.getsize(video_snippet_path)} bytes).")

    # Ekstrak frame-frame video berskala 1080x810
    yt_frames_folder = os.path.join(target_dir, "yt_video_frames")
    os.makedirs(yt_frames_folder, exist_ok=True)
    
    cmd_extract = [
        FFMPEG_EXE, "-y",
        "-i", video_snippet_path,
        "-vf", f"fps={fps},scale=1080:1920:force_original_aspect_ratio=increase,crop=1080:1920",
        os.path.join(yt_frames_folder, "frame_%04d.jpg").replace("\\", "/")
    ]
    res = subprocess.run(cmd_extract, capture_output=True, text=True)
    if res.returncode == 0:
        extracted = sorted([os.path.join(yt_frames_folder, f) for f in os.listdir(yt_frames_folder) if f.endswith(".jpg")])
        print(f"[+] Berhasil mengekstrak {len(extracted)} frame video bergerak dari YouTube.")
        return extracted
    else:
        print(f"[!] Ekstraksi frame video gagal: {res.stderr[-200:]}")
        return []


def render_and_compile_reels_video(article, script_text, audio_path, cues, output_video_path):
    """
    Merender video Reels 1080x1920 (9:16) berorientasi HIGH-ENGAGEMENT:
    1. Header Bar: Glowing Live Broadcast Alert & Punchy Mega Title
    2. Visual Utama (Atas): Foto Liputan Aktual dengan Dinamika Ken Burns Slow Zoom
    3. Live Subtitle Box (Tengah): High-Contrast Bold Subtitles bergaya Dopamin-Reading
    4. Presenter Singa Berjas (Bawah): Studio News Desk TV dengan animasi gerak bibir (Lip-Sync)
    5. Footer CTA (Bawah): Banner Interaksi Penggerak Komentar & Debat Warga
    Mengalirkan frame secara efisien ke FFmpeg stdin tanpa membebani disk/RAM.
    """
    import textwrap
    w, h = 1080, 1920
    fps = 10  # 10 fps sangat stabil untuk animasi maskot dan takarir teks

    duration = get_audio_duration(audio_path) + 0.6
    total_frames = int(duration * fps)
    theme = detect_card_theme(article.get("title", ""), article.get("category", ""))

    print(f"[*] Merender {total_frames} frame video Reels High-Engagement ({duration:.1f} detik)...")

    # Palet Warna Sesuai Tema Berita
    if theme == "finance":
        theme_bg = (10, 25, 50)
        accent = (0, 220, 255)
        tag_label = "KABAR EKONOMI"
    elif theme == "justice":
        theme_bg = (20, 22, 28)
        accent = (239, 68, 68)
        tag_label = "HUKUM & KEADILAN"
    elif theme == "daerah":
        theme_bg = (10, 48, 30)
        accent = (250, 204, 21)
        tag_label = "KABAR SAMBAS"
    elif theme == "tech":
        theme_bg = (15, 23, 42)
        accent = (6, 182, 212)
        tag_label = "SAINS & TEKNOLOGI"
    else:  # breaking
        theme_bg = (185, 20, 20)
        accent = (255, 220, 0)
        tag_label = "BREAKING NEWS"

    # Muat Aset Maskot Singa Dinamis
    assets_dir = os.path.join(REPO_ROOT, "assets")
    mascot_map = {
        "finance": ("lion_finance_closed.jpg", "lion_finance_speaking.jpg", "ANALIS EKONOMI SAMBAS"),
        "justice": ("lion_justice_closed.jpg", "lion_justice_speaking.jpg", "REPORTER INVESTIGASI"),
        "daerah": ("lion_daerah_closed.jpg", "lion_daerah_speaking.jpg", "DUTA KABAR SAMBAS"),
        "tech": ("lion_tech_closed.jpg", "lion_tech_speaking.jpg", "PRESENTER SAINS & AI"),
        "breaking": ("lion_anchor_closed.jpg", "lion_anchor_speaking.jpg", "PRESENTER UTAMA SAMBAS"),
    }
    closed_file, open_file, presenter_label = mascot_map.get(theme, mascot_map["breaking"])
    closed_path = os.path.join(assets_dir, closed_file)
    open_path = os.path.join(assets_dir, open_file)

    if not (os.path.exists(closed_path) and os.path.exists(open_path)):
        closed_path = os.path.join(assets_dir, "lion_anchor_closed.jpg")
        open_path = os.path.join(assets_dir, "lion_anchor_speaking.jpg")

    print(f"[+] Maskot Presenter: {presenter_label} (Tema: {theme})")

    # Layout Model 3: Hybrid Cinematic Anchor (Presenter PiP di Sudut Bawah + Full-Screen 9:16 Video)
    lion_size = (360, 360)
    if os.path.exists(closed_path) and os.path.exists(open_path):
        lion_closed = Image.open(closed_path).convert("RGB").resize(lion_size, Image.Resampling.LANCZOS)
        lion_open = Image.open(open_path).convert("RGB").resize(lion_size, Image.Resampling.LANCZOS)
    else:
        lion_closed = Image.new("RGB", lion_size, (25, 35, 55))
        lion_open = Image.new("RGB", lion_size, (35, 45, 65))

    lion_mask = Image.new("L", lion_size, 0)
    mask_draw = ImageDraw.Draw(lion_mask)
    mask_draw.rounded_rectangle([0, 0, lion_size[0], lion_size[1]], radius=45, fill=255)

    # Muat Foto Berita Utama untuk efek Ken Burns Full 9:16 (Jika video YouTube tidak tersedia)
    photo_url = article.get("image_url", "")
    p_img_raw = None
    if photo_url and photo_url.startswith("http"):
        try:
            req = urllib.request.Request(photo_url, headers={"User-Agent": "Mozilla/5.0"})
            with urllib.request.urlopen(req, timeout=10, context=SSL_CONTEXT) as resp:
                p_img_raw = Image.open(io.BytesIO(resp.read())).convert("RGB")
        except Exception:
            pass
    if not p_img_raw:
        p_img_raw = Image.new("RGB", (w, h), (20, 26, 38))
    else:
        p_img_raw = ImageOps.fit(p_img_raw, (w, h), method=Image.Resampling.LANCZOS)

    # Pre-render Static Base Components
    f_impact_l = get_system_font("impact", 36)
    f_bold_l = get_system_font("bold", 30)
    f_bold_m = get_system_font("bold", 24)
    f_sub = get_system_font("bold", 38)
    f_cta = get_system_font("impact", 30)

    # 2. Siapkan Direktori Frame Sementara
    import tempfile
    import shutil
    tmp_frames_dir = tempfile.mkdtemp(prefix="reels_frames_")

    # Ekstrak cuplikan video bergerak jika berita bersumber dari YouTube
    yt_url = article.get("url") or article.get("link", "")
    yt_frames = extract_youtube_video_frames(yt_url, tmp_frames_dir, fps=fps, target_duration=duration)
    total_yt_frames = len(yt_frames)

    # Posisi Floating News Anchor PiP di Pojok Kiri Bawah
    lion_pos_x = 45
    lion_pos_y = 1420

    # 3. Render Setiap Frame Berdasarkan Waktu t
    for frame_idx in range(total_frames):
        t = frame_idx / float(fps)

        # Frame Base (Layar Penuh 1080 x 1920)
        frame = Image.new("RGB", (w, h), (10, 14, 24))
        draw = ImageDraw.Draw(frame)

        # ========================================================
        # 1. VIDEO FOOTAGE YOUTUBE PENUH (100% FULL-SCREEN 9:16)
        # ========================================================
        if total_yt_frames > 0:
            yt_frame_file = yt_frames[min(frame_idx, total_yt_frames - 1)]
            try:
                yt_img = Image.open(yt_frame_file).convert("RGB")
                if yt_img.size != (w, h):
                    yt_img = ImageOps.fit(yt_img, (w, h), method=Image.Resampling.BILINEAR)
                frame.paste(yt_img, (0, 0))
            except Exception:
                frame.paste(p_img_raw, (0, 0))
        else:
            # Ken Burns Cinematic Slow Zoom pada Foto HD (Zoom 1.0 ke 1.06)
            zoom = 1.0 + (t / max(duration, 1.0)) * 0.06
            crop_w = int(w / zoom)
            crop_h = int(h / zoom)
            crop_x = (w - crop_w) // 2
            crop_y = (h - crop_h) // 2
            
            p_cropped = p_img_raw.crop((crop_x, crop_y, crop_x + crop_w, crop_y + crop_h))
            p_resized = p_cropped.resize((w, h), Image.Resampling.BILINEAR)
            frame.paste(p_resized, (0, 0))

        # ========================================================
        # 2. VIGNETTE OVERLAY ATAS & BAWAH UNTUK KONTRAS TAJAM
        # ========================================================
        # Overlay Atas untuk Header Berita (0 - 240 px)
        top_overlay = Image.new("RGBA", (w, 240), (8, 12, 22, 215))
        frame.paste(top_overlay, (0, 0), top_overlay)
        draw.line([(0, 240), (w, 240)], fill=accent, width=3)

        # Overlay Bawah untuk Presenter & Footer (1340 - 1920 px)
        bottom_overlay = Image.new("RGBA", (w, 580), (6, 10, 18, 195))
        frame.paste(bottom_overlay, (0, 1340), bottom_overlay)

        # Live Red Beaming Pill
        draw.rounded_rectangle([35, 25, 340, 68], radius=22, fill=(220, 38, 38), outline=(255, 255, 255), width=2)
        draw.text((60, 32), "LIVE REPORT | SAMBAS", font=get_system_font("bold", 22), fill=(255, 255, 255))

        # Channel Tag Pill
        draw.rounded_rectangle([w - 300, 25, w - 35, 68], radius=22, fill=(15, 23, 42), outline=accent, width=2)
        draw.text((w - 280, 33), "PADUKA SAMBAS", font=get_system_font("bold", 20), fill=accent)

        # Mega Headline Banner (2 lines max)
        title_text = article.get("title", "")
        title_lines = textwrap.wrap(title_text, width=32)
        title_y = 85
        for tl in title_lines[:2]:
            bbox = f_impact_l.getbbox(tl)
            tw = bbox[2] - bbox[0]
            tx = max(35, (w - tw) // 2)
            # Heavy drop shadow
            draw.text((tx + 2, title_y + 2), tl, font=f_impact_l, fill=(0, 0, 0))
            draw.text((tx, title_y), tl, font=f_impact_l, fill=(255, 255, 255))
            title_y += 48

        # Fair Use Source Attribution Badge
        src_name = article.get("source") or article.get("publisher") or "Portal Berita Terverifikasi"
        if "youtube" in str(article.get("link", "")).lower() or "youtube" in str(src_name).lower():
            src_label = f"SUMBER: {src_name.upper()} • YOUTUBE (FAIR USE)"
        else:
            src_label = f"DOKUMENTASI: {src_name.upper()}"
        
        f_src = get_system_font("bold", 17)
        bbox_src = f_src.getbbox(src_label)
        sw = bbox_src[2] - bbox_src[0]
        sx = (w - sw - 24) // 2
        draw.rounded_rectangle([sx, 188, sx + sw + 24, 226], radius=10, fill=(10, 15, 28), outline=accent, width=1)
        draw.text((sx + 12, 196), src_label, font=f_src, fill=(241, 245, 249))

        # ========================================================
        # 3. LIVE HIGH-DOPAMINE SUBTITLE BOX (1040 - 1240 px)
        # ========================================================
        is_speaking = False
        active_subtitle = ""
        for cue in cues:
            if cue["start"] <= t <= cue["end"]:
                is_speaking = True
                active_subtitle = cue["text"]
                break

        if active_subtitle:
            sub_lines = textwrap.wrap(active_subtitle, width=28)
            box_h = 52 * len(sub_lines) + 26
            box_y = 1140 - (box_h // 2)

            sub_overlay = Image.new("RGBA", (w - 80, box_h), (6, 10, 18, 235))
            sub_d = ImageDraw.Draw(sub_overlay)
            sub_d.rounded_rectangle([0, 0, w - 80, box_h], radius=18, outline=accent, width=3)
            frame.paste(sub_overlay, (40, box_y), sub_overlay)

            # Teks Kuning Neon Berbayang Kuat
            text_y = box_y + 14
            for s_line in sub_lines:
                bbox_s = f_sub.getbbox(s_line)
                lw = bbox_s[2] - bbox_s[0]
                lx = (w - lw) // 2
                for dx, dy in [(-2,0), (2,0), (0,-2), (0,2), (2,2)]:
                    draw.text((lx + dx, text_y + dy), s_line, font=f_sub, fill=(0, 0, 0))
                draw.text((lx, text_y), s_line, font=f_sub, fill=(255, 234, 0))
                text_y += 52

        # ========================================================
        # 4. PRESENTER SINGA BERJAS (FLOATING NEWS ANCHOR PiP)
        # ========================================================
        mouth_open = is_speaking and (int(t * 7) % 2 == 1)
        current_lion = lion_open if mouth_open else lion_closed

        # Glow Border Frame untuk Anchor
        draw.rounded_rectangle(
            [lion_pos_x - 6, lion_pos_y - 6, lion_pos_x + lion_size[0] + 6, lion_pos_y + lion_size[1] + 6],
            radius=48, fill=accent
        )
        frame.paste(current_lion, (lion_pos_x, lion_pos_y), lion_mask)

        # Anchor Microphone Badge di Dada Singa
        f_badge = get_system_font("bold", 18)
        badge_txt = presenter_label
        bbox_p = f_badge.getbbox(badge_txt)
        pw = bbox_p[2] - bbox_p[0]
        badge_w = pw + 28
        badge_x = lion_pos_x + (lion_size[0] - badge_w) // 2
        draw.rounded_rectangle(
            [badge_x, lion_pos_y + lion_size[1] - 32, badge_x + badge_w, lion_pos_y + lion_size[1] + 8],
            radius=12, fill=(10, 15, 28), outline=accent, width=2
        )
        draw.text((badge_x + 14, lion_pos_y + lion_size[1] - 27), badge_txt, font=f_badge, fill=accent)

        # ========================================================
        # 5. FOOTER CALL-TO-ACTION FOR HIGH ENGAGEMENT (1820 - 1920 px)
        # ========================================================
        draw.rectangle([0, 1820, w, 1920], fill=(220, 38, 38))
        cta_text = "TULIS PENDAPAT ANDA DI KOLOM KOMENTAR!"
        bbox_cta = f_cta.getbbox(cta_text)
        cw = bbox_cta[2] - bbox_cta[0]
        draw.text(((w - cw) // 2, 1850), cta_text, font=f_cta, fill=(255, 255, 255))

        # Simpan frame JPEG ke direktori sementara
        frame_file = os.path.join(tmp_frames_dir, f"frame_{frame_idx:04d}.jpg")
        frame.save(frame_file, "JPEG", quality=85)

    # 4. Kompilasi Video MP4 dengan FFmpeg
    cmd = [
        FFMPEG_EXE, "-y",
        "-framerate", str(fps),
        "-i", f"{tmp_frames_dir}/frame_%04d.jpg".replace("\\", "/"),
        "-i", audio_path,
        "-c:v", "libx264",
        "-preset", "ultrafast",
        "-pix_fmt", "yuv420p",
        "-c:a", "aac",
        "-b:a", "192k",
        "-shortest",
        output_video_path
    ]
    res = subprocess.run(cmd, capture_output=True, text=True)
    shutil.rmtree(tmp_frames_dir, ignore_errors=True)

    if res.returncode != 0:
        raise RuntimeError(f"FFmpeg render error: {res.stderr[-300:]}")

    print(f"[+] Video Reels High-Engagement Singa Berjas berhasil dirender: {output_video_path} ({os.path.getsize(output_video_path)} bytes)")
    return output_video_path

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

    # Fase 1: Inisialisasi Session Reels
    init_url = f"https://graph.facebook.com/v19.0/{page_id}/video_reels"
    init_data = urllib.parse.urlencode({
        "upload_phase": "start",
        "access_token": page_token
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

        # Fase 2: Upload Binary ke rupload.facebook.com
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
                "Content-Type": "application/octet-stream"
            },
            method="POST"
        )
        with urllib.request.urlopen(req2, timeout=60, context=SSL_CONTEXT) as resp2:
            res2 = json.loads(resp2.read().decode("utf-8"))
            print(f"[+] Unggah binary Reels selesai: {res2}")

        # Fase 3: Selesaikan dan Terbitkan (Finish)
        print("[*] Reels Fase 3: Memproses dan menerbitkan Reels ke Facebook...")
        finish_data = urllib.parse.urlencode({
            "upload_phase": "finish",
            "video_id": video_id,
            "video_state": "PUBLISHED",
            "description": caption,
            "access_token": page_token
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


def run_reels_publisher(dry_run=False, force=False, mode="podcast", layout="berita", clip_strategy="auto_viral_clip"):
    """Menjalankan siklus otomatisasi Facebook Reels (Utama: Auto-Radar Viral Clipper Model Utama -> fallback B-Roll Berita)."""
    print("\n" + "=" * 70)
    print(f"PADUKA SAMBAS — FACEBOOK REELS (9:16) PUBLISHER [MODE: {mode.upper()} | STRATEGI: {clip_strategy.upper()}]")
    print(f"Waktu Eksekusi: {get_wib_now().strftime('%Y-%m-%d %H:%M:%S WIB')}")
    print("=" * 70)

    all_published_items = load_all_facebook_published_history()
    reels_history = load_reels_history()

    if not force and not dry_run:
        in_cd, mins_ago = is_reels_in_cooldown(reels_history, cooldown_hours=5.0)
        if in_cd:
            print(f"[🛡️ ANTI-SPAM COOLDOWN] Reel terakhir baru terbit {mins_ago:.0f} menit lalu (< 300 mnt). Melewati publikasi agar reach tidak terpecah.")
            return True

    # Jalur Utama: Radar Video Viral Otomatis + Cloud Clipper (Model Utama)
    if clip_strategy == "auto_viral_clip" and mode == "podcast":
        print("\n[*] Menjalankan Radar Video Paling Naik + Cloud Clipper (format: model_utama)...")
        try:
            try:
                from scripts.github_reels_clipper import run_cloud_clipper
            except ImportError:
                from github_reels_clipper import run_cloud_clipper

            clip_res = run_cloud_clipper(
                url="auto",
                start="auto",
                duration=35,
                format_mode="model_utama",
                publish_fb=(not dry_run),
                dry_run=dry_run,
                force=force,
                output_dir=os.path.join(REPO_ROOT, "posts", "clips_output"),
                check_cooldown=False,
                send_telegram=False,
                max_candidates_to_try=3,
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
            chosen_c = clip_res.get("chosen_candidate") or {}
            print(f"\n[!] Auto-Radar Clipper beralih ke fallback B-Roll Berita (alasan: {reason}).")
            if chosen_c:
                print(
                    f"    Kandidat #1 Radar: '{chosen_c.get('title')}' "
                    f"| {chosen_c.get('views', 0):,} views | {chosen_c.get('views_per_hour', 0):,.0f}/jam "
                    f"| Skor {chosen_c.get('score', '-')} | {chosen_c.get('url')}"
                )
            if reason == "youtube_bot_check" and not dry_run:
                try:
                    try:
                        from telegram_notifier import send_telegram_alert
                    except ImportError:
                        from scripts.telegram_notifier import send_telegram_alert
                    send_telegram_alert(
                        "⚠️ YouTube Cookies Kadaluarsa — Reels Dialihkan ke Mode Berita B-Roll",
                        f"Radar menemukan video paling naik: {chosen_c.get('title', '-')}\n"
                        f"({chosen_c.get('views', 0):,} views | {chosen_c.get('views_per_hour', 0):,.0f} views/jam)\n"
                        f"{chosen_c.get('url', '')}\n\n"
                        "Namun YouTube menolak unduhan dari server GitHub (bot-check).\n"
                        "Slot tayang tetap aman karena dialihkan otomatis ke mode Berita B-Roll.\n"
                        "Perbarui GitHub Secret YOUTUBE_COOKIES dari jendela Incognito agar klip video YouTube asli kembali aktif."
                    )
                except Exception:
                    pass
        except Exception as radar_exc:
            print(f"[!] Auto-Radar Clipper error ({str(radar_exc)[:180]}), fallback ke mode Berita B-Roll...")

    # 1. Muat artikel dari katalog MD-V14
    feed_catalog = load_mdv14_feed_catalog()
    enabled_feeds = [f for f in feed_catalog if f.get("enabled", True)]

    all_articles = []
    for f_info in enabled_feeds:
        articles = fetch_and_parse_feed(f_info)
        all_articles.extend(articles)

    if not all_articles:
        print("[!] Tidak ada artikel yang berhasil dimuat.")
        return False

    all_titles = [a["title"].strip().lower() for a in all_articles]

    candidates = []
    for item in all_articles:
        url = item.get("url", "")
        title = item.get("title", "")

        # 1. ATURAN MUTLAK ANTI-DUPLIKASI FACEBOOK REELS:
        # Berita yang SUDAH PERNAH tayang di Facebook Reels TIDAK BOLEH tayang ulang,
        # bahkan jika parameter force=True diaktifkan.
        is_reels_dup, reels_reason = is_duplicate_news(title, url, reels_history)
        if is_reels_dup:
            continue

        # 2. Pengecekan Lintas Pilar (Blogger, Facebook Card Foto, Facebook Story):
        # Hanya diabaikan jika force=True untuk memungkinkan admin mengangkat topik lintas pilar ke Reels.
        if not force:
            is_dup, _ = is_duplicate_news(title, url, all_published_items)
            if is_dup:
                continue

        is_safe, _ = is_meta_compliant(item)
        if not is_safe:
            continue

        if is_live_video(title):
            continue

        if is_boring_or_ceremonial_reels_topic(title, item.get("summary", ""), item.get("source_name", "")):
            continue

        score = calculate_virality_score(item, all_titles)
        # V5 Engagement: utamakan berita Kalbar/Sambas, dampak kantong warga, & hukum/viral Indonesia;
        # beri penalti berat pada geopolitik luar negeri yang tidak menyentuh Indonesia.
        _hay = f"{title} {item.get('summary', '')} {item.get('category', '')}".lower()

        _local_kw = [
            "sambas", "kalimantan barat", "kalbar", "pontianak", "singkawang",
            "mempawah", "bengkayang", "ketapang", "sintang", "kapuas hulu", "kubu raya",
        ]
        score += min(70, 35 * sum(1 for kw in _local_kw if kw in _hay))

        _wallet_kw = [
            "bbm", "pertalite", "pertamax", "lpg", "gas 3 kg", "bansos", "blt", "pkh", "bpnt",
            "sembako", "beras", "harga", "listrik", "pln", "bpjs", "gaji", "umr", "ump", "thr",
            "pajak", "ppn", "subsidi", "tarif", "tol", "tiket", "mudik", "cpns", "pppk",
            "beasiswa", "kur", "pinjol", "penipuan", "rekening",
        ]
        score += min(66, 22 * sum(1 for kw in _wallet_kw if kw in _hay))

        _viral_citizen_kw = [
            "viral", "aturan baru", "tilang", "etle", "sim", "stnk", "kpk", "korupsi", "ott",
            "polisi", "tersangka", "vonis", "cuaca ekstrem", "bmkg", "banjir", "longsor", "gempa",
            "jalan rusak", "jembatan", "sekolah", "kesehatan", "umkm", "petani", "nelayan",
            "pasar", "sawit", "karet",
        ]
        score += min(48, 16 * sum(1 for kw in _viral_citizen_kw if kw in _hay))

        _id_anchor_kw = ["indonesia", "wni", "rupiah", "sambas", "kalbar", "jakarta", "prabowo", "kemlu"]
        _global_kw = [
            "argentina", "ekuador", "lebanon", "hizbullah", "israel", "gaza", "palestina",
            "ukraina", "rusia", "iran", "nato", "uni eropa", "xi jinping", "donald trump",
            "as-china", "amerika serikat", "timur tengah", "venezuela", "kolombia", "peru",
            "chile", "suriah", "yaman", "sudan", "afrika selatan", "meksiko", "kanada",
            "prancis", "jerman", "inggris", "korea utara", "taiwan",
        ]
        if any(kw in _hay for kw in _global_kw) and not any(ak in _hay for ak in _id_anchor_kw):
            score -= 65

        item["score"] = score
        candidates.append(item)

    if not candidates:
        print("[*] Semua berita terbaru sudah pernah diangkat atau disaring. Berhenti demi menjaga kualitas Reels.")
        return True

    # Urutkan SEMUA kandidat berdasarkan skor tertinggi (tanpa override paksa YouTube TV filler)
    candidates.sort(key=lambda x: x["score"], reverse=True)
    print("[*] Top 3 Kandidat Reels berdasarkan Skor Engagement:")
    for rank, cand in enumerate(candidates[:3], 1):
        print(f"    {rank}. [Skor {cand['score']}] {cand['title']} ({cand.get('source_name', '-')})")
    chosen = candidates[0]
    chosen["raw_title"] = chosen["title"]
    chosen["title"] = clean_reels_headline(chosen["title"])
    if chosen["title"] != chosen["raw_title"]:
        print(f"[+] Judul hook dibersihkan: '{chosen['raw_title']}' -> '{chosen['title']}'")

    # Pastikan foto tersedia
    final_img = chosen.get("image_url")
    if not final_img or not final_img.startswith("http"):
        final_img = extract_opengraph_image(chosen.get("url"))
    if not final_img or not final_img.startswith("http"):
        final_img = EDITORIAL_FALLBACK_IMAGES.get(chosen.get("category", "Default"), EDITORIAL_FALLBACK_IMAGES["Default"])
    chosen["image_url"] = final_img

    print(f"[★] Berita Terpilih untuk Reels: {chosen['title']}")

    draft_dir = os.path.join(REPO_ROOT, "posts", "facebook_drafts")
    os.makedirs(draft_dir, exist_ok=True)
    timestamp_id = int(datetime.now().timestamp())

    # 2. Susun Naskah, Audio, & Render Video MP4 (Mode Podcast 2-Suara atau Single Anchor)
    gemini_key = os.environ.get("GEMINI_API_KEY", "")
    audio_path = os.path.join(draft_dir, f"reel_voice_{timestamp_id}.mp3")
    video_output_path = os.path.join(draft_dir, f"reel_video_{timestamp_id}.mp4")

    if mode == "podcast":
        podcast_wav_path = os.path.join(draft_dir, f"reel_voice_{timestamp_id}.wav")
        dialogue = generate_podcast_dialogue_with_gemini(chosen, gemini_key)
        cues, exact_dur = asyncio.run(
            create_dual_host_podcast_audio_and_cues(dialogue, podcast_wav_path, FFMPEG_EXE)
        )
        # Mesin utama: Remotion sinematik (ilustrasi AI + karaoke eksak).
        # Bila gagal, fallback otomatis ke renderer PIL V4 agar Reels tetap tayang.
        try:
            try:
                from scripts.remotion_renderer import render_remotion_reels
            except ImportError:
                from remotion_renderer import render_remotion_reels
            render_remotion_reels(
                chosen, dialogue, podcast_wav_path, cues, video_output_path,
                ffmpeg_exe=FFMPEG_EXE, exact_duration=exact_dur,
                gemini_api_key=gemini_key,
                theme=detect_card_theme(chosen.get("title", ""), chosen.get("category", "")),
                layout_mode=layout,
            )
        except Exception as remotion_exc:
            print(f"[!] Render Remotion gagal ({str(remotion_exc)[:200]}), fallback ke PIL V4...")
            render_dual_host_podcast_video(
                chosen, dialogue, podcast_wav_path, cues, video_output_path,
                ffmpeg_exe=FFMPEG_EXE, extract_yt_fn=extract_youtube_video_frames,
                exact_duration=exact_dur, gemini_api_key=gemini_key
            )
        try:
            if os.path.exists(podcast_wav_path):
                os.remove(podcast_wav_path)
        except Exception:
            pass
        # Format deskripsi Reels ringkas & profesional (tidak menampilkan transkrip skrip mentah)
        # Ambil 1 kalimat ringkas konteks + 1 pertanyaan penutup pemicu diskusi dari dialog
        closing_q = dialogue[-1]["text"] if dialogue else "Bagaimana pendapat Anda tentang kabar ini? Tulis di kolom komentar!"
        if "?" not in closing_q:
            closing_q = f"{closing_q} Bagaimana menurut Anda?"
        lead_fact = dialogue[1]["text"] if len(dialogue) >= 2 else ""
        # Giliran manfaat praktis = dialog Paduka terakhir sebelum CTA penutup
        benefit_line = dialogue[-2]["text"] if len(dialogue) >= 4 else ""
        caption_parts = [f"💬 {closing_q}"]
        if lead_fact:
            caption_parts.append(lead_fact)
        if benefit_line and benefit_line != lead_fact:
            caption_parts.append(f"✅ Manfaatnya: {benefit_line}")
        caption_parts.append("📌 Simpan & bagikan ke keluarga atau warga yang perlu tahu info ini.")
        reels_script_caption = "\n\n".join(caption_parts)
        headline_prefix = "📌"
    else:
        reels_script = generate_reels_script_with_gemini(chosen, gemini_key)
        cues = asyncio.run(create_voiceover_and_cues(reels_script, audio_path, voice="id-ID-ArdiNeural"))
        render_and_compile_reels_video(chosen, reels_script, audio_path, cues, video_output_path)
        reels_script_caption = reels_script
        headline_prefix = "📌"

    theme_detected = detect_card_theme(chosen.get("title", ""), chosen.get("category", ""))
    dynamic_tags = build_locked_reels_hashtags(theme_detected, title=chosen.get("title", ""), max_tags=5)
    src_title = chosen.get("source_name") or chosen.get("publisher") or "Media Terverifikasi"
    is_yt = "youtube" in str(chosen.get("url", "")).lower() or "youtube" in str(src_title).lower()
    if is_yt:
        clean_src = re.sub(r"\byoutube\b", "", str(src_title), flags=re.IGNORECASE).strip(" -|•") or "YouTube"
        src_clause = f"Dokumentasi: {clean_src} (YouTube) • Diulas untuk telaah jurnalisme publik (Fair Use / Pasal 44 UU Hak Cipta No. 28/2014)"
    else:
        src_clause = f"Sumber: {src_title}"
    raw_caption = f"{headline_prefix} {chosen['title']}\n\n{reels_script_caption}\n\n⚖️ {src_clause}\n\n{dynamic_tags}"
    caption = sanitize_caption_anti_clickbait(raw_caption)

    if dry_run:
        print("\n" + "=" * 50)
        print("PREVIEW CAPTION REELS:")
        print("=" * 50)
        print(caption)
        print("=" * 50)
        print(f"[*] Mode DRY-RUN aktif: Video Reels berhasil dibuat di {video_output_path} tanpa diunggah.")
        return True

    video_id = publish_reels_to_facebook(video_output_path, caption)
    if video_id:
        # First-Comment API dinonaktifkan: Meta Graph API mengembalikan Error #200
        # (pages_read_user_content memerlukan App Review). CTA debat sudah diletakkan di
        # baris atas caption dan audio penutup Reels.
        print("[*] Auto First-Comment dilewati (Meta #200 memerlukan App Review pages_read_user_content; CTA debat sudah diletakkan di baris atas caption & audio penutup).")

        # Cross-Post Instagram Reels dinonaktifkan sementara (hanya publish ke Facebook Page)
        ig_media_id = None
        print("[IG-CROSSPOST] Dinonaktifkan (hanya publish ke Facebook Page).")

        broll_src = chosen.get("_broll_source_type", "unknown")
        yt_cookie_ok = broll_src in ("youtube", "pixabay", "pexels", "gemini_ai")

        # Hanya kirim peringatan cookies jika SEMUA sumber video bergerak (YouTube, Pixabay, Pexels) gagal!
        if not yt_cookie_ok and os.environ.get("YOUTUBE_COOKIES"):
            try:
                try:
                    from telegram_notifier import send_telegram_alert
                except ImportError:
                    from scripts.telegram_notifier import send_telegram_alert
                send_telegram_alert(
                    "⚠️ YouTube Cookies Perlu Diperbarui",
                    "YouTube menolak cookies di server Cloud saat merender Reels barusan, sehingga Reels otomatis beralih ke mode Foto Motion Camera.\n"
                    "Jika ingin video bergerak YouTube aktif kembali, ekspor ulang cookies via Mode Incognito lalu perbarui GitHub Secret YouTube Cookies."
                )
            except Exception:
                pass

        record = {
            "title": chosen["title"],
            "url": chosen["url"],
            "video_id": video_id,
            "published_at": get_wib_now().strftime("%Y-%m-%d %H:%M:%S WIB"),
            "video_file": video_output_path,
            "video_source": broll_src,
            "youtube_cookie_ok": yt_cookie_ok
        }
        save_reels_history(record)
        
        # Bersihkan audio narasi dan berkas sementara agar repositori tetap ramping
        try:
            from storage_housekeeper import run_storage_cleanup
            run_storage_cleanup(keep_latest_drafts=5, verbose=True)
        except Exception:
            pass
        return True
    return False


if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser(description="Facebook Reels 9:16 Video Publisher")
    parser.add_argument("--dry-run", action="store_true", help="Render video tanpa unggah ke Facebook")
    parser.add_argument("--force", action="store_true", help="Abaikan riwayat Reels")
    parser.add_argument("--mode", choices=["podcast", "single"], default="podcast", help="Mode format video: podcast (2-Suara AI) atau single (1 Anchor)")
    parser.add_argument("--layout", choices=["berita", "clipping"], default="berita", help="Template visual Paduka Sambas: berita (maskot singa tunggal + 3 fakta) atau clipping (full layar tanpa maskot)")
    parser.add_argument("--clip-strategy", choices=["auto_viral_clip", "berita_only"], default="auto_viral_clip", help="Strategi sumber: auto_viral_clip (Radar YouTube otomatis + Model Utama, fallback B-Roll) atau berita_only")
    args = parser.parse_args()

    ok = run_reels_publisher(
        dry_run=args.dry_run,
        force=args.force,
        mode=args.mode,
        layout=args.layout,
        clip_strategy=args.clip_strategy,
    )
    if not ok:
        sys.exit(1)
