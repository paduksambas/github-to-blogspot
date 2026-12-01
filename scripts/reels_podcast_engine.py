#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
PADUKA SAMBAS — DUAL-HOST AI PODCAST REELS ENGINE (2-SUARA: PADUKA & LARA)
==========================================================================
Studio Video Pendek Vertikal 9:16 (1080 x 1920 px) dengan:
1. Naskah Dialog 2 Presenter AI (Pria 'PADUKA' & Wanita 'LARA') bertempo cepat & memicu debat.
2. Audio 2-Suara Alami Bahasa Indonesia via edge-tts (id-ID-ArdiNeural & id-ID-GadisNeural).
3. Visual Studio Podcast Split-Host dengan Dynamic Spotlight, Lip-Sync, & Animated Equalizer.
4. Subtitle Dinamis Berwarna Per Pembicara (High-Dopamine Reading) + Footage/Foto Ken Burns.
"""

from __future__ import annotations

import asyncio
import io
import json
import math
import os
import re
import shutil
import ssl
import subprocess
import tempfile
import textwrap
import urllib.request
from typing import Any, Dict, List, Optional, Tuple

from PIL import Image, ImageDraw, ImageEnhance, ImageOps

try:
    from scripts.generate_facebook_post import get_system_font, detect_card_theme
except ImportError:
    from generate_facebook_post import get_system_font, detect_card_theme

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SSL_CONTEXT = ssl.create_default_context()
SSL_CONTEXT.check_hostname = False
SSL_CONTEXT.verify_mode = ssl.CERT_NONE

VOICE_PADUKA = "id-ID-ArdiNeural"
VOICE_LARA = "id-ID-GadisNeural"
PODCAST_RATE = "+8%"


def _clean_tts_text(text: str) -> str:
    """Membersihkan karakter non-verbal agar dibaca mulus oleh edge-tts."""
    t = re.sub(r"\[.*?\]|\(.*?\)", "", str(text))
    t = re.sub(r"[*_~`#\"“”]", "", t)
    t = re.sub(r"\s+", " ", t).strip()
    return t


def _build_fallback_dialogue(article: Dict[str, Any]) -> List[Dict[str, str]]:
    """Menyusun dialog 2-suara natural yang relevan bila Gemini API sedang tidak tersedia."""
    title = _clean_tts_text(article.get("title", "Kabar terbaru hari ini"))
    summary = _clean_tts_text(article.get("summary", ""))
    theme = detect_card_theme(title, article.get("category", ""))

    # Ambil 1 kalimat ringkas dari summary bila tersedia
    detail_sentence = ""
    if summary and len(summary) > 25:
        first_sent = re.split(r"(?<=[.!?])\s+", summary)[0]
        if len(first_sent) > 125:
            first_sent = first_sent[:120].rsplit(" ", 1)[0]
            # Hapus kata sambung menggantung di ujung
            first_sent = re.sub(r"\b(dan|yang|di|ke|dari|untuk|dengan|pada|atau|serta|agar|karena)\s*$", "", first_sent, flags=re.IGNORECASE).strip(" ,;:-")
            first_sent += "."
        detail_sentence = first_sent
    else:
        detail_sentence = "Kabar ini langsung memicu perbincangan hangat di berbagai kalangan masyarakat hari ini."

    if theme == "sports":
        return [
            {"speaker": "LARA", "text": f"Eh, baru dengar kabar panas dunia olahraga hari ini? {title}!"},
            {"speaker": "PADUKA", "text": f"Serius, ini bikin heboh suporter. {detail_sentence}"},
            {"speaker": "LARA", "text": "Waduh, banyak fans pasti kaget banget. Efeknya ke kompetisi bakal besar dong?"},
            {"speaker": "PADUKA", "text": "Jelas! Peta persaingan bakal berubah total dan semua mata kini tertuju ke langkah selanjutnya."},
            {"speaker": "LARA", "text": "Kalau menurut kalian gimana? Keputusan ini sudah tepat atau justru bikin kecewa? Komen di bawah ya!"}
        ]
    elif theme in ("gadget", "tech"):
        return [
            {"speaker": "LARA", "text": f"Tunggu dulu, pecinta teknologi wajib tahu kabar ini! {title}!"},
            {"speaker": "PADUKA", "text": f"Benar banget! {detail_sentence}"},
            {"speaker": "LARA", "text": "Wah menarik nih, tapi kira-kira sepadan nggak sama ekspektasi pengguna di Indonesia?"},
            {"speaker": "PADUKA", "text": "Itu yang bikin ramai dibahas netizen, karena persaingannya sekarang makin ketat soal fitur dan harga."},
            {"speaker": "LARA", "text": "Menurut kalian gimana? Worth it ditunggu atau mending pakai yang lama dulu? Tulis di kolom komentar!"}
        ]
    else:
        return [
            {"speaker": "LARA", "text": f"Eh, sudah dengar kabar mengejutkan barusan? {title}!"},
            {"speaker": "PADUKA", "text": f"Betul, isu ini langsung jadi sorotan besar. {detail_sentence}"},
            {"speaker": "LARA", "text": "Serius bisa sampai begitu? Lalu dampaknya ke masyarakat luas kira-kira gimana?"},
            {"speaker": "PADUKA", "text": "Ini yang sekarang jadi perhatian utama banyak pihak, apalagi publik menanti langkah tegas dan transparansi."},
            {"speaker": "LARA", "text": "Kalau pandangan kalian gimana nih? Setuju atau punya pendapat berbeda? Tulis di kolom komentar ya!"}
        ]


def generate_podcast_dialogue_with_gemini(
    article: Dict[str, Any],
    gemini_api_key: Optional[str] = None
) -> List[Dict[str, str]]:
    """
    Menyusun naskah dialog Podcast Kilat 2-Suara (PADUKA & LARA) dalam format JSON array.
    Target: 5-6 giliran cepat, total 65-85 kata (~25-33 detik), hook eksplosif + debat netizen.
    """
    fallback = _build_fallback_dialogue(article)
    if not gemini_api_key:
        return fallback

    title = article.get("title", "")
    summary = article.get("summary", "")
    api_key_clean = str(gemini_api_key).strip().strip("\"'")

    prompt = f"""Kamu adalah Produser Podcast Berita Pendek (Facebook Reels) paling viral untuk kanal Paduka Sambas.
Tugasmu: Tulis naskah DIALOG 2 PRESENTER (Pria bernama PADUKA dan Wanita bernama LARA) yang mengobrol cepat, hidup, dan seru membahas berita berikut!

Judul Berita: {title}
Ringkasan: {summary}

KARAKTER HOST:
- LARA (Wanita): Ekspresif, spontan, mewakili rasa penasaran netizen ("Eh, serius nih?", "Kok bisa gitu?", penutup pancingan komentar).
- PADUKA (Pria): Tegas, cerdas, lugas menyampaikan fakta inti dan analisis tajam.

ATURAN STRUKTUR WAJIB (5 GILIRAN BOLAK-BALIK):
1. LARA (Hook 0-4 detik): TANPA SALAM ("Halo guys" DILARANG)! Langsung lempar kalimat pembuka bikin penasaran tentang topik berita ini (10-14 kata).
2. PADUKA (Fakta 1): Jawab singkat & tajam dengan fakta paling krusial dari berita (14-18 kata).
3. LARA (Reaksi Kritis Netizen): Menyahut spontan mempertanyakan dampak atau sisi menariknya (9-13 kata).
4. PADUKA (Fakta 2 / Analisis): Berikan konteks penting, angka, atau konsekuensi utamanya (14-18 kata).
5. LARA (Debate Trigger CTA): Tutup dengan pertanyaan 2 kubu yang memancing penonton berkomentar (11-15 kata).

SYARAT FORMAT KETAT:
- Kembalikan HANYA JSON Array valid tanpa penjelasan lain!
- Bahasa Indonesia obrolan podcast modern yang sopan, alami, dan enak didengar (bukan bahasa kaku).
- Jangan pakai emoji, jangan pakai markdown, jangan pakai singkatan aneh yang susah dibaca suara AI.
- Contoh format output:
[
  {{"speaker": "LARA", "text": "..."}},
  {{"speaker": "PADUKA", "text": "..."}},
  {{"speaker": "LARA", "text": "..."}},
  {{"speaker": "PADUKA", "text": "..."}},
  {{"speaker": "LARA", "text": "..."}}
]"""

    candidate_models = [
        "gemini-2.5-flash",
        "gemini-3.5-flash-lite",
        "gemini-3.1-flash-lite",
        "gemini-2.0-flash"
    ]

    for model in candidate_models:
        endpoint = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent?key={api_key_clean}"
        payload = {
            "contents": [{"parts": [{"text": prompt}]}],
            "generationConfig": {"temperature": 0.45}
        }
        req = urllib.request.Request(
            endpoint,
            data=json.dumps(payload).encode("utf-8"),
            headers={"Content-Type": "application/json"},
            method="POST"
        )
        try:
            with urllib.request.urlopen(req, timeout=20, context=SSL_CONTEXT) as resp:
                resp_json = json.loads(resp.read().decode("utf-8"))
                raw_text = resp_json["candidates"][0]["content"]["parts"][0]["text"].strip()
                # Ekstrak JSON array meski dibungkus ```json ... ```
                m = re.search(r"\[.*\]", raw_text, re.DOTALL)
                if not m:
                    continue
                parsed = json.loads(m.group(0))
                cleaned_dialogue = []
                for item in parsed:
                    if not isinstance(item, dict):
                        continue
                    sp = str(item.get("speaker", "")).strip().upper()
                    if sp not in ("PADUKA", "LARA"):
                        sp = "LARA" if len(cleaned_dialogue) % 2 == 0 else "PADUKA"
                    tx = _clean_tts_text(item.get("text", ""))
                    if len(tx) >= 8:
                        cleaned_dialogue.append({"speaker": sp, "text": tx})

                if 4 <= len(cleaned_dialogue) <= 7:
                    print(f"[+] Naskah Podcast 2-Suara AI ({model}) sukses disusun ({len(cleaned_dialogue)} giliran)!")
                    return cleaned_dialogue
        except Exception:
            continue

    print("[*] Menggunakan fallback dialog Podcast 2-Suara terstruktur.")
    return fallback


def get_audio_duration_ffmpeg(audio_path: str, ffmpeg_exe: str) -> float:
    """Mendapatkan durasi audio akurat dalam detik."""
    try:
        proc = subprocess.run(
            [ffmpeg_exe, "-i", audio_path],
            stderr=subprocess.PIPE,
            stdout=subprocess.PIPE,
            text=True
        )
        m = re.search(r"Duration:\s*(\d+):(\d+):(\d+\.?\d*)", proc.stderr)
        if m:
            return float(m.group(1)) * 3600 + float(m.group(2)) * 60 + float(m.group(3))
    except Exception:
        pass
    return 3.0


def _split_text_to_short_chunks(text: str, max_words: int = 6) -> List[str]:
    """Memecah kalimat menjadi potongan pendek 4-6 kata agar subtitle pop-up cepat & enak dibaca."""
    words = text.split()
    if len(words) <= max_words:
        return [text]

    chunks = []
    cur = []
    for w in words:
        cur.append(w)
        # Putus natural di tanda baca bila sudah >= 3 kata, atau saat mencapai max_words
        if len(cur) >= max_words or (len(cur) >= 3 and w[-1] in ",.?!;:"):
            chunks.append(" ".join(cur))
            cur = []
    if cur:
        if len(cur) <= 2 and chunks:
            chunks[-1] = chunks[-1] + " " + " ".join(cur)
        else:
            chunks.append(" ".join(cur))
    return chunks


async def _generate_single_tts_segment(text: str, voice: str, out_path: str, rate: str = PODCAST_RATE) -> None:
    import edge_tts
    communicate = edge_tts.Communicate(text, voice, rate=rate)
    await communicate.save(out_path)


async def create_dual_host_podcast_audio_and_cues(
    dialogue: List[Dict[str, str]],
    output_audio_path: str,
    ffmpeg_exe: str,
    pause_between_turns: float = 0.16
) -> Tuple[List[Dict[str, Any]], float]:
    """
    Menghasilkan audio podcast 2-suara (PADUKA + LARA) yang digabung mulus via FFmpeg,
    sekaligus menghasilkan timestamp subtitle (cues) akurat per pembicara.
    """
    tmp_audio_dir = tempfile.mkdtemp(prefix="podcast_audio_")
    segment_files: List[str] = []
    cues: List[Dict[str, Any]] = []
    cursor_time = 0.0

    # Buat 1 file jeda mikro hening (silence) untuk transisi antar pembicara
    silence_path = os.path.join(tmp_audio_dir, "micro_pause.mp3")
    subprocess.run(
        [
            ffmpeg_exe, "-y",
            "-f", "lavfi",
            "-i", "anullsrc=r=44100:cl=mono",
            "-t", f"{pause_between_turns:.2f}",
            "-c:a", "libmp3lame",
            "-b:a", "192k",
            silence_path
        ],
        capture_output=True,
        check=False
    )

    try:
        for idx, turn in enumerate(dialogue):
            speaker = turn["speaker"]
            text = _clean_tts_text(turn["text"])
            if not text:
                continue

            voice = VOICE_PADUKA if speaker == "PADUKA" else VOICE_LARA
            raw_seg = os.path.join(tmp_audio_dir, f"turn_{idx:02d}_raw.mp3")
            norm_seg = os.path.join(tmp_audio_dir, f"turn_{idx:02d}.mp3")

            await _generate_single_tts_segment(text, voice, raw_seg, rate=PODCAST_RATE)

            # Normalisasi sample rate & trim silence ujung berlebihan agar dialog rapat & energik
            trim_cmd = [
                ffmpeg_exe, "-y",
                "-i", raw_seg,
                "-af", "silenceremove=start_periods=1:start_silence=0.05:start_threshold=-45dB,areverse,silenceremove=start_periods=1:start_silence=0.08:start_threshold=-45dB,areverse",
                "-ar", "44100",
                "-ac", "1",
                "-c:a", "libmp3lame",
                "-b:a", "192k",
                norm_seg
            ]
            tr = subprocess.run(trim_cmd, capture_output=True, text=True)
            chosen_seg = norm_seg if (tr.returncode == 0 and os.path.exists(norm_seg) and os.path.getsize(norm_seg) > 1000) else raw_seg

            seg_dur = get_audio_duration_ffmpeg(chosen_seg, ffmpeg_exe)
            if seg_dur < 0.4:
                seg_dur = get_audio_duration_ffmpeg(raw_seg, ffmpeg_exe)
                chosen_seg = raw_seg

            # Bagi segmen teks ke potongan subtitle cepat proporsional berdasarkan panjang karakter
            chunks = _split_text_to_short_chunks(text, max_words=6)
            total_chars = max(sum(len(c) for c in chunks), 1)
            local_t = cursor_time
            for c_idx, chunk_txt in enumerate(chunks):
                frac = len(chunk_txt) / float(total_chars)
                c_dur = seg_dur * frac
                c_end = (cursor_time + seg_dur) if (c_idx == len(chunks) - 1) else (local_t + c_dur)
                cues.append({
                    "speaker": speaker,
                    "start": round(local_t, 3),
                    "end": round(c_end, 3),
                    "text": chunk_txt
                })
                local_t = c_end

            segment_files.append(chosen_seg)
            cursor_time += seg_dur

            # Tambahkan jeda mikro hening antar giliran (kecuali giliran terakhir)
            if idx < len(dialogue) - 1 and os.path.exists(silence_path) and os.path.getsize(silence_path) > 200:
                segment_files.append(silence_path)
                cursor_time += pause_between_turns

        # Gabungkan seluruh segmen menggunakan FFmpeg filter_complex concat agar mulus tanpa glitch
        if not segment_files:
            raise RuntimeError("Tidak ada segmen audio podcast yang berhasil dibuat.")

        cmd_concat = [ffmpeg_exe, "-y"]
        for sf in segment_files:
            cmd_concat.extend(["-i", sf])

        n_seg = len(segment_files)
        filter_inputs = "".join(f"[{i}:a]" for i in range(n_seg))
        filter_str = f"{filter_inputs}concat=n={n_seg}:v=0:a=1[aout]"

        cmd_concat.extend([
            "-filter_complex", filter_str,
            "-map", "[aout]",
            "-ar", "44100",
            "-ac", "2",
            "-c:a", "libmp3lame",
            "-b:a", "192k",
            output_audio_path
        ])
        res = subprocess.run(cmd_concat, capture_output=True, text=True)
        if res.returncode != 0:
            raise RuntimeError(f"FFmpeg concat podcast audio error: {res.stderr[-300:]}")

        final_dur = get_audio_duration_ffmpeg(output_audio_path, ffmpeg_exe)
        print(f"[+] Audio Podcast 2-Suara (PADUKA + LARA) sukses dibuat: {output_audio_path} ({final_dur:.1f} detik, {len(cues)} cues)")
        return cues, final_dur
    finally:
        shutil.rmtree(tmp_audio_dir, ignore_errors=True)


def _load_host_images(
    assets_dir: str,
    closed_name: str,
    open_name: str,
    size: Tuple[int, int],
    fallback_color: Tuple[int, int, int]
) -> Tuple[Image.Image, Image.Image, Image.Image]:
    """Memuat sprite host (open, closed, dan versi dimmed saat sedang mendengarkan)."""
    c_path = os.path.join(assets_dir, closed_name)
    o_path = os.path.join(assets_dir, open_name)

    if os.path.exists(c_path) and os.path.exists(o_path):
        img_closed = Image.open(c_path).convert("RGB").resize(size, Image.Resampling.LANCZOS)
        img_open = Image.open(o_path).convert("RGB").resize(size, Image.Resampling.LANCZOS)
    elif os.path.exists(c_path):
        img_closed = Image.open(c_path).convert("RGB").resize(size, Image.Resampling.LANCZOS)
        img_open = img_closed.copy()
    else:
        img_closed = Image.new("RGB", size, fallback_color)
        img_open = Image.new("RGB", size, fallback_color)

    # Versi redup elegan saat host sedang menyimak giliran partnernya
    img_dim = ImageEnhance.Brightness(img_closed).enhance(0.62)
    return img_open, img_closed, img_dim


def render_dual_host_podcast_video(
    article: Dict[str, Any],
    dialogue: List[Dict[str, str]],
    audio_path: str,
    cues: List[Dict[str, Any]],
    output_video_path: str,
    ffmpeg_exe: str,
    extract_yt_fn=None
) -> str:
    """
    Merender Video Facebook Reels Podcast 2-Suara (1080 x 1920 px, 9:16):
    - Full-screen Footage YouTube / Foto HD Berita Ken Burns
    - Header ON AIR Podcast Kilat + Headline + Sumber
    - Subtitle Dinamis Berwarna Per Pembicara (PADUKA = Emas, LARA = Magenta Neon)
    - Dual-Host Studio Deck: PADUKA (Kiri) vs LARA (Kanan) + Spotlight + Lip-Sync + Live Equalizer
    """
    w, h = 1080, 1920
    fps = 12

    duration = get_audio_duration_ffmpeg(audio_path, ffmpeg_exe) + 0.5
    total_frames = int(duration * fps)
    theme = detect_card_theme(article.get("title", ""), article.get("category", ""))

    print(f"[*] Merender {total_frames} frame Video Reels Podcast 2-Suara ({duration:.1f} detik @ {fps}fps)...")

    # Palet Warna Tema Berita & Warna Host
    theme_accents = {
        "finance": (0, 220, 255),
        "justice": (239, 68, 68),
        "daerah": (250, 204, 21),
        "tech": (6, 182, 212),
        "gadget": (56, 189, 248),
        "sports": (34, 197, 94),
        "breaking": (250, 204, 21),
    }
    accent = theme_accents.get(theme, (250, 204, 21))

    color_paduka = (250, 204, 21)    # Emas Paduka
    color_lara = (244, 114, 182)     # Magenta Podcast Neon
    color_idle = (71, 85, 105)       # Slate abu saat mendengarkan

    # 1. Muat Aset 2 Host (PADUKA kiri & LARA kanan)
    assets_dir = os.path.join(REPO_ROOT, "assets")
    paduka_map = {
        "finance": ("lion_finance_closed.jpg", "lion_finance_speaking.jpg"),
        "justice": ("lion_justice_closed.jpg", "lion_justice_speaking.jpg"),
        "daerah": ("lion_daerah_closed.jpg", "lion_daerah_speaking.jpg"),
        "tech": ("lion_tech_closed.jpg", "lion_tech_speaking.jpg"),
        "gadget": ("lion_tech_closed.jpg", "lion_tech_speaking.jpg"),
        "sports": ("lion_anchor_closed.jpg", "lion_anchor_speaking.jpg"),
        "breaking": ("lion_anchor_closed.jpg", "lion_anchor_speaking.jpg"),
    }
    p_closed_f, p_open_f = paduka_map.get(theme, paduka_map["breaking"])
    if not os.path.exists(os.path.join(assets_dir, p_closed_f)):
        p_closed_f, p_open_f = "lion_anchor_closed.jpg", "lion_anchor_speaking.jpg"

    host_size = (340, 340)
    paduka_open, paduka_closed, paduka_dim = _load_host_images(
        assets_dir, p_closed_f, p_open_f, host_size, (30, 41, 59)
    )

    # Co-Host Wanita LARA (fallback ke lion_daerah jika file khusus belum tersedia)
    if os.path.exists(os.path.join(assets_dir, "lioness_cohost_closed.jpg")):
        l_closed_f, l_open_f = "lioness_cohost_closed.jpg", "lioness_cohost_speaking.jpg"
    else:
        l_closed_f, l_open_f = "lion_daerah_closed.jpg", "lion_daerah_speaking.jpg"

    lara_open, lara_closed, lara_dim = _load_host_images(
        assets_dir, l_closed_f, l_open_f, host_size, (59, 30, 50)
    )

    # Masker sudut membulat untuk kedua host
    host_mask = Image.new("L", host_size, 0)
    ImageDraw.Draw(host_mask).rounded_rectangle([0, 0, host_size[0], host_size[1]], radius=44, fill=255)

    # 2. Muat Foto Berita Utama (Ken Burns fallback)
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
        p_img_raw = Image.new("RGB", (w, h), (15, 23, 42))
    else:
        p_img_raw = ImageOps.fit(p_img_raw, (w, h), method=Image.Resampling.LANCZOS)

    # 3. Fonts & Static Overlays
    f_impact_l = get_system_font("impact", 36)
    f_pill = get_system_font("bold", 21)
    f_src = get_system_font("bold", 17)
    f_speaker_tag = get_system_font("bold", 22)
    f_sub = get_system_font("bold", 40)
    f_name = get_system_font("bold", 20)
    f_onair = get_system_font("bold", 18)
    f_cta = get_system_font("impact", 30)

    top_overlay = Image.new("RGBA", (w, 240), (8, 12, 22, 220))
    bottom_overlay = Image.new("RGBA", (w, 580), (6, 10, 20, 225))

    title_lines = textwrap.wrap(article.get("title", ""), width=32)[:2]
    src_name = article.get("source") or article.get("source_name") or article.get("publisher") or "Portal Berita Terverifikasi"
    if "youtube" in str(article.get("url", "") or article.get("link", "")).lower() or "youtube" in str(src_name).lower():
        src_label = f"SUMBER: {src_name.upper()} • YOUTUBE (FAIR USE)"
    else:
        src_label = f"DOKUMENTASI: {src_name.upper()}"

    # 4. Direktori frame sementara & opsional cuplikan YouTube
    tmp_frames_dir = tempfile.mkdtemp(prefix="podcast_reels_frames_")
    yt_frames = []
    if extract_yt_fn:
        yt_url = article.get("url") or article.get("link", "")
        if yt_url and ("youtube.com" in yt_url or "youtu.be" in yt_url):
            yt_frames = extract_yt_fn(yt_url, tmp_frames_dir, fps=fps, target_duration=duration)
    total_yt_frames = len(yt_frames)

    # Koordinat Dual-Host Studio Deck
    paduka_x, host_y = 40, 1415
    lara_x = w - 40 - host_size[0]  # 700

    try:
        for frame_idx in range(total_frames):
            t = frame_idx / float(fps)
            frame = Image.new("RGB", (w, h), (10, 14, 24))
            draw = ImageDraw.Draw(frame)

            # A. Background Visual (YouTube Footage atau Ken Burns Foto HD)
            if total_yt_frames > 0:
                yt_f = yt_frames[min(frame_idx, total_yt_frames - 1)]
                try:
                    yt_img = Image.open(yt_f).convert("RGB")
                    if yt_img.size != (w, h):
                        yt_img = ImageOps.fit(yt_img, (w, h), method=Image.Resampling.BILINEAR)
                    frame.paste(yt_img, (0, 0))
                except Exception:
                    frame.paste(p_img_raw, (0, 0))
            else:
                zoom = 1.0 + (t / max(duration, 1.0)) * 0.07
                cw_z = int(w / zoom)
                ch_z = int(h / zoom)
                cx_z = (w - cw_z) // 2
                cy_z = (h - ch_z) // 2
                p_crop = p_img_raw.crop((cx_z, cy_z, cx_z + cw_z, cy_z + ch_z)).resize((w, h), Image.Resampling.BILINEAR)
                frame.paste(p_crop, (0, 0))

            # B. Overlay Atas & Bawah
            frame.paste(top_overlay, (0, 0), top_overlay)
            draw.line([(0, 240), (w, 240)], fill=accent, width=3)

            frame.paste(bottom_overlay, (0, 1340), bottom_overlay)
            draw.line([(0, 1340), (w, 1340)], fill=(51, 65, 85), width=2)

            # Pill ON AIR Berkedip (Kiri Atas)
            blink_on = int(t * 2) % 2 == 0
            draw.rounded_rectangle([35, 24, 385, 68], radius=22, fill=(220, 38, 38), outline=(255, 255, 255), width=2)
            dot_col = (255, 255, 255) if blink_on else (252, 165, 165)
            draw.ellipse([54, 38, 70, 54], fill=dot_col)
            draw.text((82, 33), "PODCAST KILAT • 2 HOST", font=f_pill, fill=(255, 255, 255))

            # Pill Brand (Kanan Atas) - Presisi rata tengah
            draw.rounded_rectangle([w - 295, 24, w - 35, 68], radius=22, fill=(15, 23, 42), outline=accent, width=2)
            brand_txt = "PADUKA SAMBAS"
            bb_br = f_pill.getbbox(brand_txt)
            br_w = bb_br[2] - bb_br[0]
            draw.text((w - 295 + (260 - br_w) // 2, 33), brand_txt, font=f_pill, fill=accent)

            # Mega Headline 2 Baris
            ty = 84
            for tl in title_lines:
                bb = f_impact_l.getbbox(tl)
                tw = bb[2] - bb[0]
                tx = max(35, (w - tw) // 2)
                draw.text((tx + 2, ty + 2), tl, font=f_impact_l, fill=(0, 0, 0))
                draw.text((tx, ty), tl, font=f_impact_l, fill=(255, 255, 255))
                ty += 48

            # Atribusi Sumber
            bb_s = f_src.getbbox(src_label)
            sw = bb_s[2] - bb_s[0]
            sx = (w - sw - 26) // 2
            draw.rounded_rectangle([sx, 188, sx + sw + 26, 224], radius=10, fill=(10, 15, 28), outline=accent, width=1)
            draw.text((sx + 13, 195), src_label, font=f_src, fill=(241, 245, 249))

            # C. Deteksi Pembicara & Subtitle Aktif
            active_speaker = None
            active_subtitle = ""
            for cue in cues:
                if cue["start"] <= t <= cue["end"]:
                    active_speaker = cue["speaker"]
                    active_subtitle = cue["text"]
                    break

            is_speaking = active_speaker is not None
            active_color = color_paduka if active_speaker == "PADUKA" else (color_lara if active_speaker == "LARA" else accent)

            # D. Kotak Subtitle Dialog Dinamis (Tengah, Y ~ 1050 - 1270)
            if active_subtitle:
                sub_lines = textwrap.wrap(active_subtitle, width=25)
                box_h = 54 * len(sub_lines) + 34
                box_y = 1150 - (box_h // 2)

                sub_overlay = Image.new("RGBA", (w - 80, box_h), (6, 10, 20, 238))
                ImageDraw.Draw(sub_overlay).rounded_rectangle(
                    [0, 0, w - 80, box_h], radius=22, outline=active_color, width=4
                )
                frame.paste(sub_overlay, (40, box_y), sub_overlay)

                # Pill Nama Pembicara di atas Kotak Subtitle (Kiri jika PADUKA, Kanan jika LARA)
                sp_label = "PADUKA BICARA" if active_speaker == "PADUKA" else "LARA BICARA"
                bb_sp = f_speaker_tag.getbbox(sp_label)
                sp_w = (bb_sp[2] - bb_sp[0]) + 34
                sp_x = 68 if active_speaker == "PADUKA" else (w - 68 - sp_w)
                draw.rounded_rectangle(
                    [sp_x, box_y - 26, sp_x + sp_w, box_y + 14],
                    radius=14, fill=active_color, outline=(10, 15, 28), width=2
                )
                draw.text((sp_x + 17, box_y - 20), sp_label, font=f_speaker_tag, fill=(10, 15, 28))

                # Teks Subtitle High-Contrast
                text_fill = (255, 240, 110) if active_speaker == "PADUKA" else (255, 232, 245)
                text_y = box_y + 22
                for s_line in sub_lines:
                    bb_l = f_sub.getbbox(s_line)
                    lw = bb_l[2] - bb_l[0]
                    lx = (w - lw) // 2
                    for dx, dy in [(-2, 0), (2, 0), (0, -2), (0, 2), (2, 2)]:
                        draw.text((lx + dx, text_y + dy), s_line, font=f_sub, fill=(0, 0, 0))
                    draw.text((lx, text_y), s_line, font=f_sub, fill=text_fill)
                    text_y += 54

            # E. Dual-Host Studio Deck (PADUKA Kiri & LARA Kanan)
            mouth_open = is_speaking and (int(t * 8) % 2 == 1)

            # --- HOST KIRI: PADUKA ---
            paduka_active = (active_speaker == "PADUKA")
            paduka_border = color_paduka if paduka_active else color_idle
            paduka_pad = 8 if paduka_active else 3
            draw.rounded_rectangle(
                [paduka_x - paduka_pad, host_y - paduka_pad, paduka_x + host_size[0] + paduka_pad, host_y + host_size[1] + paduka_pad],
                radius=48, fill=paduka_border
            )
            p_sprite = (paduka_open if mouth_open else paduka_closed) if paduka_active else paduka_dim
            frame.paste(p_sprite, (paduka_x, host_y), host_mask)

            # Nameplate PADUKA
            p_name = "PADUKA • ANCHOR"
            bb_pn = f_name.getbbox(p_name)
            pn_w = (bb_pn[2] - bb_pn[0]) + 28
            pn_x = paduka_x + (host_size[0] - pn_w) // 2
            draw.rounded_rectangle(
                [pn_x, host_y + host_size[1] - 26, pn_x + pn_w, host_y + host_size[1] + 16],
                radius=14, fill=(10, 15, 28), outline=paduka_border, width=2
            )
            draw.text((pn_x + 14, host_y + host_size[1] - 18), p_name, font=f_name, fill=paduka_border)

            # --- HOST KANAN: LARA ---
            lara_active = (active_speaker == "LARA")
            lara_border = color_lara if lara_active else color_idle
            lara_pad = 8 if lara_active else 3
            draw.rounded_rectangle(
                [lara_x - lara_pad, host_y - lara_pad, lara_x + host_size[0] + lara_pad, host_y + host_size[1] + lara_pad],
                radius=48, fill=lara_border
            )
            l_sprite = (lara_open if mouth_open else lara_closed) if lara_active else lara_dim
            frame.paste(l_sprite, (lara_x, host_y), host_mask)

            # Nameplate LARA
            l_name = "LARA • CO-HOST"
            bb_ln = f_name.getbbox(l_name)
            ln_w = (bb_ln[2] - bb_ln[0]) + 28
            ln_x = lara_x + (host_size[0] - ln_w) // 2
            draw.rounded_rectangle(
                [ln_x, host_y + host_size[1] - 26, ln_x + ln_w, host_y + host_size[1] + 16],
                radius=14, fill=(10, 15, 28), outline=lara_border, width=2
            )
            draw.text((ln_x + 14, host_y + host_size[1] - 18), l_name, font=f_name, fill=lara_border)

            # --- TENGAH: LIVE ANIMATED AUDIO EQUALIZER WAVEFORM ---
            eq_center_x = w // 2
            eq_center_y = host_y + (host_size[1] // 2) + 10
            num_bars = 9
            bar_w = 14
            bar_gap = 12
            total_eq_w = num_bars * bar_w + (num_bars - 1) * bar_gap
            eq_start_x = eq_center_x - (total_eq_w // 2)

            # Arah pembicara di atas Equalizer (ASCII 100% aman di Linux & Windows)
            dir_txt = "<< PADUKA" if paduka_active else ("LARA >>" if lara_active else "ON AIR")
            bb_d = f_onair.getbbox(dir_txt)
            dw = bb_d[2] - bb_d[0]
            draw.rounded_rectangle(
                [eq_center_x - dw // 2 - 16, host_y + 38, eq_center_x + dw // 2 + 16, host_y + 74],
                radius=12, fill=(15, 23, 42), outline=active_color if is_speaking else color_idle, width=2
            )
            draw.text((eq_center_x - dw // 2, host_y + 45), dir_txt, font=f_onair, fill=active_color if is_speaking else (148, 163, 184))

            for b in range(num_bars):
                bx = eq_start_x + b * (bar_w + bar_gap)
                # Profil envelope lebih tinggi di tengah
                env = 1.0 - abs(b - (num_bars - 1) / 2.0) / 5.5
                if is_speaking:
                    wave = 0.5 + 0.5 * math.sin(t * (14.0 + b * 2.7) + b * 1.3)
                    bar_h = int(28 + 135 * env * wave)
                    b_col = active_color
                else:
                    bar_h = int(18 + 10 * env)
                    b_col = (71, 85, 105)
                draw.rounded_rectangle(
                    [bx, eq_center_y - bar_h // 2, bx + bar_w, eq_center_y + bar_h // 2],
                    radius=7, fill=b_col
                )

            # F. Footer CTA Engagement Bar (1825 - 1920 px)
            draw.rectangle([0, 1825, w, 1920], fill=(220, 38, 38))
            cta_text = "TIM PADUKA ATAU TIM LARA? KOMEN DI BAWAH!"
            bb_cta = f_cta.getbbox(cta_text)
            cw = bb_cta[2] - bb_cta[0]
            draw.text(((w - cw) // 2, 1854), cta_text, font=f_cta, fill=(255, 255, 255))

            frame_file = os.path.join(tmp_frames_dir, f"frame_{frame_idx:04d}.jpg")
            frame.save(frame_file, "JPEG", quality=86)

        # 5. Kompilasi Video MP4 dengan FFmpeg
        cmd = [
            ffmpeg_exe, "-y",
            "-framerate", str(fps),
            "-i", f"{tmp_frames_dir}/frame_%04d.jpg".replace("\\", "/"),
            "-i", audio_path,
            "-c:v", "libx264",
            "-preset", "veryfast",
            "-pix_fmt", "yuv420p",
            "-movflags", "+faststart",
            "-c:a", "aac",
            "-b:a", "192k",
            "-shortest",
            output_video_path
        ]
        res = subprocess.run(cmd, capture_output=True, text=True)
        if res.returncode != 0:
            raise RuntimeError(f"FFmpeg render error: {res.stderr[-300:]}")

        print(f"[+] Video Reels Podcast 2-Suara berhasil dirender: {output_video_path} ({os.path.getsize(output_video_path)} bytes)")
        return output_video_path
    finally:
        shutil.rmtree(tmp_frames_dir, ignore_errors=True)
