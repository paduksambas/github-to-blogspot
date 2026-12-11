#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
PADUKA SAMBAS — DUAL-HOST AI PODCAST REELS ENGINE V2 (ZERO-DRIFT SYNC + REAL VIDEO B-ROLL)
==========================================================================================
Studio Video Pendek Vertikal 9:16 (1080 x 1920 px @ 15fps) dengan:
1. Naskah Dialog 2 Presenter AI (Pria 'PADUKA' & Wanita 'LARA') bertempo cepat & memicu debat.
2. Zero-Drift WAV PCM Audio Assembly + Exact WordBoundary Sync (presisi milidetik 0ms drift).
3. Active Word Highlight Subtitle (CapCut-style) + Perpindahan Spotlight & Lip-Sync Eksak.
4. Real Moving Video Background: Prioritas Video YouTube Berita Asli + Auto-Search YouTube B-Roll
   (Fair Use), dengan fallback Multi-Cut Dynamic Motion Camera.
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
import wave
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
SAMPLE_RATE = 44100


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

    detail_sentence = ""
    if summary and len(summary) > 25:
        first_sent = re.split(r"(?<=[.!?])\s+", summary)[0]
        if len(first_sent) > 125:
            first_sent = first_sent[:120].rsplit(" ", 1)[0]
            first_sent = re.sub(
                r"\b(dan|yang|di|ke|dari|untuk|dengan|pada|atau|serta|agar|karena)\s*$",
                "", first_sent, flags=re.IGNORECASE
            ).strip(" ,;:-")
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
    Target: 5 giliran cepat, total 65-85 kata (~24-32 detik), hook eksplosif + debat netizen.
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
    if audio_path.lower().endswith(".wav") and os.path.exists(audio_path):
        try:
            with wave.open(audio_path, "rb") as wf:
                return wf.getnframes() / float(wf.getframerate())
        except Exception:
            pass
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


async def _synthesize_turn_with_word_boundaries(
    text: str,
    voice: str,
    out_mp3_path: str,
    rate: str = PODCAST_RATE
) -> List[Dict[str, Any]]:
    """
    Menghasilkan audio MP3 segmen sekaligus menangkap timestamp WordBoundary eksak tiap kata.
    """
    import edge_tts
    comm = edge_tts.Communicate(text, voice, rate=rate, boundary="WordBoundary")
    word_events: List[Dict[str, Any]] = []
    with open(out_mp3_path, "wb") as f:
        async for chunk in comm.stream():
            ctype = chunk.get("type")
            if ctype == "audio":
                f.write(chunk["data"])
            elif ctype == "WordBoundary":
                st = chunk["offset"] / 10000000.0
                dur = chunk["duration"] / 10000000.0
                wtxt = str(chunk.get("text", "")).strip()
                if wtxt:
                    word_events.append({
                        "start": st,
                        "end": st + dur,
                        "text": wtxt
                    })
    return word_events


def _group_words_into_cues(
    speaker: str,
    word_events: List[Dict[str, Any]],
    time_offset: float,
    turn_end_global: float,
    max_words_per_cue: int = 5
) -> List[Dict[str, Any]]:
    """
    Mengelompokkan WordBoundary menjadi potongan subtitle pendek (4-5 kata) dengan
    timestamp kata-per-kata eksak untuk Active Word Highlighting.
    """
    if not word_events:
        return []

    groups: List[List[Dict[str, Any]]] = []
    cur: List[Dict[str, Any]] = []
    for i, w in enumerate(word_events):
        cur.append(w)
        # Putus alami bila ada jeda > 0.32s ke kata berikutnya, atau panjang sudah pas
        next_gap = (word_events[i + 1]["start"] - w["end"]) if (i + 1 < len(word_events)) else 0.0
        if len(cur) >= max_words_per_cue or (len(cur) >= 3 and next_gap >= 0.30):
            groups.append(cur)
            cur = []
    if cur:
        if len(cur) <= 2 and groups:
            groups[-1].extend(cur)
        else:
            groups.append(cur)

    cues: List[Dict[str, Any]] = []
    for g_idx, grp in enumerate(groups):
        g_start = time_offset + grp[0]["start"]
        if g_idx + 1 < len(groups):
            g_end = time_offset + groups[g_idx + 1][0]["start"]
        else:
            g_end = max(time_offset + grp[-1]["end"] + 0.08, turn_end_global)
        cues.append({
            "speaker": speaker,
            "start": round(g_start, 4),
            "end": round(g_end, 4),
            "text": " ".join(x["text"] for x in grp),
            "words": [
                {
                    "start": round(time_offset + x["start"], 4),
                    "end": round(time_offset + x["end"], 4),
                    "text": x["text"]
                }
                for x in grp
            ]
        })
    return cues


def _mix_studio_news_bgm(
    voice_wav: str,
    duration_sec: float,
    ffmpeg_exe: str,
    mixed_wav: str,
    bgm_volume_db: float = -23.0,
) -> bool:
    """
    Mencampur musik latar (BGM) studio berita/podcast tipis (-23 dB) di bawah suara host
    tanpa menggeser sinkronisasi audio (0.000ms drift, 100% bebas klaim hak cipta):
      - Jika assets/news_bgm.mp3 ada, pakai file tersebut secara loop halus.
      - Jika tidak ada, sintesis ambient broadcast pad hangat (D-minor studio pulse) via FFmpeg lavfi.
    """
    fade_out_start = max(0.5, duration_sec - 1.4)
    custom_bgm = os.path.join(REPO_ROOT, "assets", "news_bgm.mp3")

    if os.path.exists(custom_bgm):
        filter_complex = (
            f"[1:a]aloop=loop=-1:size=2e+09,atrim=0:{duration_sec:.3f},"
            f"lowpass=f=2200,volume={bgm_volume_db}dB,"
            f"afade=t=in:st=0:d=1.0,afade=t=out:st={fade_out_start:.3f}:d=1.4[bgm];"
            f"[0:a][bgm]amix=inputs=2:duration=first:dropout_transition=0:normalize=0[out]"
        )
        cmd = [
            ffmpeg_exe, "-y",
            "-i", voice_wav,
            "-i", custom_bgm,
            "-filter_complex", filter_complex,
            "-map", "[out]",
            "-ar", str(SAMPLE_RATE), "-ac", "1", "-c:a", "pcm_s16le",
            mixed_wav,
        ]
    else:
        # Warm studio news/podcast ambient chord bed (D3 + A3 + D4 + E4) + subtle broadcast pulse
        synth_expr = (
            "aevalsrc="
            "'0.34*sin(2*PI*146.83*t)*(0.82+0.18*sin(2*PI*1.5*t))"
            "+0.26*sin(2*PI*220.00*t)*(0.85+0.15*sin(2*PI*0.75*t))"
            "+0.22*sin(2*PI*293.66*t)*(0.88+0.12*sin(2*PI*0.5*t))"
            "+0.18*sin(2*PI*329.63*t)*(0.80+0.20*sin(2*PI*2.0*t))'"
            f":s={SAMPLE_RATE}:d={duration_sec:.3f}"
        )
        filter_complex = (
            f"[1:a]lowpass=f=680,volume={bgm_volume_db}dB,"
            f"afade=t=in:st=0:d=1.0,afade=t=out:st={fade_out_start:.3f}:d=1.4[bgm];"
            f"[0:a][bgm]amix=inputs=2:duration=first:dropout_transition=0:normalize=0[out]"
        )
        cmd = [
            ffmpeg_exe, "-y",
            "-i", voice_wav,
            "-f", "lavfi", "-i", synth_expr,
            "-filter_complex", filter_complex,
            "-map", "[out]",
            "-ar", str(SAMPLE_RATE), "-ac", "1", "-c:a", "pcm_s16le",
            mixed_wav,
        ]

    try:
        res = subprocess.run(cmd, capture_output=True, text=True, timeout=30)
        if res.returncode == 0 and os.path.exists(mixed_wav) and os.path.getsize(mixed_wav) > 1000:
            return True
    except Exception:
        pass
    return False


async def create_dual_host_podcast_audio_and_cues(
    dialogue: List[Dict[str, str]],
    output_audio_path: str,
    ffmpeg_exe: str,
    pause_between_turns: float = 0.14,
    mix_bgm: bool = True,
) -> Tuple[List[Dict[str, Any]], float]:
    """
    ZERO-DRIFT AUDIO ENGINE:
    1. Synthesize setiap giliran dengan WordBoundary eksak (tanpa menyentuh awal audio!).
    2. Dekode setiap giliran ke WAV PCM 44100Hz 16-bit mono dan pangkas HANYA ekor hening di akhir.
    3. Gabungkan semua segmen WAV secara sampel-eksak di Python (0.000ms drift!).
    4. Simpan final audio (WAV/MP3) dengan timestamp subtitle + perpindahan pembicara 100% sinkron.
    """
    tmp_audio_dir = tempfile.mkdtemp(prefix="podcast_wav_sync_")
    cues: List[Dict[str, Any]] = []
    all_pcm_chunks: List[bytes] = []
    total_samples_written = 0
    silence_samples = int(round(pause_between_turns * SAMPLE_RATE))
    silence_pcm = b"\x00\x00" * silence_samples  # 16-bit mono PCM silence eksak

    try:
        for idx, turn in enumerate(dialogue):
            speaker = turn["speaker"]
            text = _clean_tts_text(turn["text"])
            if not text:
                continue

            voice = VOICE_PADUKA if speaker == "PADUKA" else VOICE_LARA
            raw_mp3 = os.path.join(tmp_audio_dir, f"turn_{idx:02d}.mp3")
            seg_wav = os.path.join(tmp_audio_dir, f"turn_{idx:02d}.wav")

            word_events = await _synthesize_turn_with_word_boundaries(text, voice, raw_mp3, rate=PODCAST_RATE)

            # Decode MP3 -> WAV PCM 44100Hz 16-bit mono TANPA menggeser awal audio (t=0 tetap eksak!)
            # Hanya pangkas ekor hening berlebih setelah kata terakhir (+0.12s) agar transisi rapat
            dec_cmd = [ffmpeg_exe, "-y", "-i", raw_mp3]
            if word_events:
                trim_end = word_events[-1]["end"] + 0.12
                dec_cmd.extend(["-t", f"{trim_end:.3f}"])
            dec_cmd.extend(["-ar", str(SAMPLE_RATE), "-ac", "1", "-c:a", "pcm_s16le", seg_wav])

            res_dec = subprocess.run(dec_cmd, capture_output=True, text=True)
            if res_dec.returncode != 0 or not os.path.exists(seg_wav):
                raise RuntimeError(f"FFmpeg decode WAV gagal pada turn {idx}: {res_dec.stderr[-200:]}")

            with wave.open(seg_wav, "rb") as wf:
                nframes = wf.getnframes()
                pcm_bytes = wf.readframes(nframes)

            turn_start_global = total_samples_written / float(SAMPLE_RATE)
            turn_dur_exact = nframes / float(SAMPLE_RATE)
            turn_end_global = turn_start_global + turn_dur_exact

            if word_events:
                turn_cues = _group_words_into_cues(
                    speaker=speaker,
                    word_events=word_events,
                    time_offset=turn_start_global,
                    turn_end_global=turn_end_global,
                    max_words_per_cue=5
                )
                for tc in turn_cues:
                    tc["turn_idx"] = idx
                cues.extend(turn_cues)
            else:
                # Fallback jika WordBoundary kosong
                cues.append({
                    "speaker": speaker,
                    "turn_idx": idx,
                    "start": round(turn_start_global, 4),
                    "end": round(turn_end_global, 4),
                    "text": text,
                    "words": []
                })

            all_pcm_chunks.append(pcm_bytes)
            total_samples_written += nframes

            # Tambahkan micro-pause presisi antar pergantian pembicara
            if idx < len(dialogue) - 1:
                all_pcm_chunks.append(silence_pcm)
                total_samples_written += silence_samples

        if not all_pcm_chunks:
            raise RuntimeError("Tidak ada segmen audio podcast yang berhasil dibuat.")

        # Tulis Master WAV Zero-Drift
        master_wav = os.path.join(tmp_audio_dir, "master_podcast.wav")
        with wave.open(master_wav, "wb") as out_wf:
            out_wf.setnchannels(1)
            out_wf.setsampwidth(2)
            out_wf.setframerate(SAMPLE_RATE)
            for chunk in all_pcm_chunks:
                out_wf.writeframes(chunk)

        exact_total_dur = total_samples_written / float(SAMPLE_RATE)

        # Campurkan BGM studio berita/podcast tipis (-23 dB, bebas klaim hak cipta, 0ms drift) bila mix_bgm=True
        mixed_wav = os.path.join(tmp_audio_dir, "master_podcast_bgm.wav")
        source_wav = master_wav
        if mix_bgm and _mix_studio_news_bgm(master_wav, exact_total_dur, ffmpeg_exe, mixed_wav):
            source_wav = mixed_wav
            print("[🎵 STUDIO BGM AKTIF] Musik latar berita/podcast tipis (-23 dB) berhasil dicampur mulus!")

        # Jika output diminta .wav langsung copy; jika .mp3/.m4a encode 1x dari source_wav
        if output_audio_path.lower().endswith(".wav"):
            shutil.copyfile(source_wav, output_audio_path)
        else:
            enc_cmd = [
                ffmpeg_exe, "-y",
                "-i", source_wav,
                "-ar", str(SAMPLE_RATE),
                "-ac", "2",
                "-c:a", "libmp3lame",
                "-b:a", "192k",
                output_audio_path
            ]
            res_enc = subprocess.run(enc_cmd, capture_output=True, text=True)
            if res_enc.returncode != 0:
                raise RuntimeError(f"FFmpeg encode master audio gagal: {res_enc.stderr[-200:]}")

        print(f"[+] Audio Podcast 2-Suara ZERO-DRIFT sukses dibuat: {output_audio_path} ({exact_total_dur:.2f} detik eksak, {len(cues)} cues)")
        return cues, exact_total_dur
    finally:
        shutil.rmtree(tmp_audio_dir, ignore_errors=True)


def search_youtube_broll_url(article_title: str) -> Tuple[Optional[str], Optional[str]]:
    """
    Mencari video YouTube berita/ulasan yang relevan (non-live, durasi 45s-2400s)
    sebagai latar belakang video bergerak (Fair Use) untuk berita dari portal teks.
    """
    try:
        import yt_dlp
    except ImportError:
        return None, None

    # Bersihkan judul jadi kueri pencarian bersih (maks 8 kata kunci terkuat)
    q = re.sub(r"[^\w\s-]", " ", str(article_title))
    q_words = [w for w in q.split() if len(w) > 2][:8]
    if not q_words:
        return None, None
    query = " ".join(q_words)

    print(f"[*] Mencari video latar bergerak YouTube (B-Roll) untuk: '{query}'...")
    opts = {
        "quiet": True,
        "no_warnings": True,
        "extract_flat": True,
        "skip_download": True,
    }
    try:
        with yt_dlp.YoutubeDL(opts) as ydl:
            info = ydl.extract_info(f"ytsearch5:{query}", download=False)
            for entry in (info.get("entries") or []):
                vid = entry.get("id")
                dur = entry.get("duration") or 0
                vtitle = str(entry.get("title", ""))
                uploader = str(entry.get("channel") or entry.get("uploader") or "YouTube")
                if not vid:
                    continue
                if entry.get("live_status") == "is_live" or "LIVE" in vtitle.upper():
                    continue
                if 45 <= float(dur) <= 2400:
                    yt_url = f"https://www.youtube.com/watch?v={vid}"
                    print(f"[+] B-Roll YouTube ditemukan: '{vtitle[:55]}' ({int(dur)}s) oleh {uploader}")
                    return yt_url, uploader
    except Exception as e:
        print(f"[!] Pencarian B-Roll YouTube gagal (non-fatal): {e}")
    return None, None


def extract_scene_visual_queries(
    article_title: str,
    dialogue: List[Dict[str, str]],
    theme: str,
    gemini_api_key: Optional[str] = None,
) -> List[str]:
    """
    Menghasilkan 1 query visual spesifik (bahasa Inggris, 3-5 kata) per giliran dialog
    agar klip video B-Roll / gambar adegan 100% sinkron dengan topik yang sedang dibicarakan.
    """
    num_scenes = max(3, min(len(dialogue) if dialogue else 4, 6))
    turns_preview = "\n".join(
        f"{i+1}. [{d.get('speaker','HOST')}]: {d.get('text','')}"
        for i, d in enumerate((dialogue or [])[:num_scenes])
    )
    api_key = (gemini_api_key or os.environ.get("GEMINI_API_KEY", "")).strip().strip("\"'")

    if api_key and turns_preview:
        prompt = f"""Buat tepat {num_scenes} query pencarian video/foto B-Roll (bahasa Inggris, 2-4 kata per query) yang BERBEDA-BEDA dan 100% sesuai dengan isi tiap giliran percakapan berita berikut.

Judul Berita: {article_title}
Percakapan:
{turns_preview}

Aturan:
- Setiap query HARUS berbeda satu sama lain dan menggambarkan objek/suasana nyata yang sedang dibahas pada giliran tersebut (misal: "president podium speech", "government budget chart", "diplomat meeting conference", "public crowd protest").
- Kembalikan HANYA JSON array string tanpa markdown, contoh: ["query 1", "query 2", "query 3", "query 4"]"""
        for model in ("gemini-2.5-flash", "gemini-2.0-flash", "gemini-3.1-flash-lite"):
            endpoint = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent?key={api_key}"
            payload = {"contents": [{"parts": [{"text": prompt}]}], "generationConfig": {"temperature": 0.3}}
            req = urllib.request.Request(
                endpoint,
                data=json.dumps(payload).encode("utf-8"),
                headers={"Content-Type": "application/json"},
                method="POST",
            )
            try:
                with urllib.request.urlopen(req, timeout=15, context=SSL_CONTEXT) as resp:
                    rj = json.loads(resp.read().decode("utf-8"))
                    txt = rj["candidates"][0]["content"]["parts"][0]["text"].strip()
                    m = re.search(r"\[.*\]", txt, re.DOTALL)
                    if m:
                        arr = [str(x).strip() for x in json.loads(m.group(0)) if str(x).strip()]
                        if len(arr) >= 3:
                            print(f"[+] Scene Visual Queries ({len(arr)} adegan sinkron dialog): {arr}")
                            return arr[:num_scenes]
            except Exception:
                continue

    # Deterministic per-turn keyword fallback (tetap beragam antar adegan)
    keyword_map = [
        (["prabowo", "presiden", "istana", "menteri", "pemerintah", "negara"], "indonesia government podium speech"),
        (["elon", "musk", "doge", "teknologi", "ai", "digital", "server"], "modern technology digital analytics"),
        (["ekonomi", "rupiah", "saham", "bank", "anggaran", "investasi", "uang"], "finance economy chart office"),
        (["polisi", "kpk", "korupsi", "sidang", "hukum", "pengadilan", "tersangka"], "courthouse justice gavel law"),
        (["bola", "timnas", "liga", "gol", "sepakbola", "stadion"], "football stadium match crowd"),
        (["hp", "samsung", "iphone", "xiaomi", "smartphone", "gadget", "android"], "smartphone mobile technology hand"),
        (["cuaca", "banjir", "bencana", "bmkg", "hujan", "angin"], "storm weather rain clouds city"),
        (["sambas", "kalimantan", "daerah", "desa", "petani", "pertanian"], "indonesia tropical city road"),
    ]
    base_pool = [
        "news studio broadcast desk",
        "city skyline aerial timelapse",
        "people discussion meeting office",
        "public press conference microphone",
    ]
    queries: List[str] = []
    seen = set()
    for d in (dialogue or [])[:num_scenes]:
        blob = f"{d.get('text', '')} {article_title}".lower()
        picked = ""
        for keys, q in keyword_map:
            if any(k in blob for k in keys) and q not in seen:
                picked = q
                break
        if not picked:
            for bq in base_pool:
                if bq not in seen:
                    picked = bq
                    break
        if picked:
            seen.add(picked)
            queries.append(picked)
    while len(queries) < 3:
        queries.append(base_pool[len(queries) % len(base_pool)])
    return queries


def _extract_yt_video_id(url: str) -> str:
    if not url:
        return ""
    m = re.search(r"(?:v=|youtu\.be/|shorts/|embed/)([A-Za-z0-9_-]{11})", url)
    return m.group(1) if m else ""


def fetch_dialogue_synced_scene_images(
    article: Dict[str, Any],
    scene_queries: List[str],
    target_size: Tuple[int, int],
    primary_img: Optional[Image.Image] = None,
    extra_yt_url: str = "",
) -> List[Image.Image]:
    """
    Fallback visual multi-adegan sinkron dialog (100% gratis, bebas blokir cloud):
    Mengumpulkan gambar berbeda per adegan dari:
    1) Frame storyboard asli YouTube (1.jpg, 2.jpg, 3.jpg — momen berbeda dari video berita asli!)
    2) Wikimedia Commons API berdasarkan scene_queries spesifik tiap giliran dialog!
    """
    import urllib.parse
    scenes: List[Image.Image] = []
    seen_hashes = set()

    def _add_img_bytes(raw_bytes: bytes) -> bool:
        try:
            im = Image.open(io.BytesIO(raw_bytes)).convert("RGB")
            if im.width < 240 or im.height < 180:
                return False
            # Deduplikasi sederhana berdasarkan thumbnail 8x8
            sig = tuple(im.resize((8, 8)).getdata())
            if sig in seen_hashes:
                return False
            seen_hashes.add(sig)
            scenes.append(ImageOps.fit(im, target_size, method=Image.Resampling.LANCZOS))
            return True
        except Exception:
            return False

    if primary_img is not None:
        sig = tuple(primary_img.resize((8, 8)).getdata())
        seen_hashes.add(sig)
        scenes.append(primary_img)

    # 1. Ambil frame storyboard asli dari video YouTube (momen berbeda di awal, tengah, akhir video!)
    yt_id = _extract_yt_video_id(article.get("url") or article.get("link") or "") or _extract_yt_video_id(extra_yt_url)
    if yt_id:
        for thumb_name in ("hqdefault.jpg", "1.jpg", "2.jpg", "3.jpg"):
            if len(scenes) >= max(4, len(scene_queries)):
                break
            t_url = f"https://i.ytimg.com/vi/{yt_id}/{thumb_name}"
            try:
                req = urllib.request.Request(t_url, headers={"User-Agent": "Mozilla/5.0"})
                with urllib.request.urlopen(req, timeout=8, context=SSL_CONTEXT) as resp:
                    _add_img_bytes(resp.read())
            except Exception:
                continue

    # 2. Lengkapi dengan foto relevan per scene_query dari Wikimedia Commons (gratis, tanpa API key)
    for q in scene_queries:
        if len(scenes) >= max(4, len(scene_queries)):
            break
        wiki_url = (
            "https://commons.wikimedia.org/w/api.php?action=query&format=json"
            "&generator=search&gsrnamespace=6&gsrlimit=4"
            f"&gsrsearch={urllib.parse.quote(q)}"
            "&prop=imageinfo&iiprop=url|mime&iiurlwidth=1080"
        )
        try:
            req = urllib.request.Request(wiki_url, headers={"User-Agent": "PadukaSambasReels/2.0 (https://padukasambas.com)"})
            with urllib.request.urlopen(req, timeout=10, context=SSL_CONTEXT) as resp:
                data = json.loads(resp.read().decode("utf-8"))
                pages = (data.get("query") or {}).get("pages") or {}
                for p in pages.values():
                    info = (p.get("imageinfo") or [{}])[0]
                    mime = str(info.get("mime") or "")
                    if not mime.startswith("image/jpeg") and not mime.startswith("image/png"):
                        continue
                    img_u = info.get("thumburl") or info.get("url")
                    if img_u:
                        ireq = urllib.request.Request(img_u, headers={"User-Agent": "PadukaSambasReels/2.0"})
                        with urllib.request.urlopen(ireq, timeout=10, context=SSL_CONTEXT) as ir:
                            if _add_img_bytes(ir.read()):
                                break
        except Exception:
            continue

    print(f"[+] Multi-Scene Visual Fallback siap: {len(scenes)} adegan berbeda (sinkron dialog).")
    return scenes


def fetch_pexels_broll_frames(
    article_title: str,
    theme: str,
    target_dir: str,
    ffmpeg_exe: str,
    fps: int = 15,
    target_duration: int = 38,
    scene_queries: Optional[List[str]] = None,
) -> Tuple[List[str], Optional[str]]:
    """
    Lapis 2 Anti-Blokir Cloud (100% Resmi, Gratis, & Kebal Bot-Check Datacenter):
    Mengunduh 2 klip video vertikal HD 9:16 dari Pexels Official Video API sesuai tema/topik berita
    dan mengekstraknya menjadi frame bergerak 1080x1920 @ fps.
    """
    api_key = os.environ.get("PEXELS_API_KEY", "").strip().strip("\"'")
    if not api_key:
        return [], None

    # Pemetaan kata kunci visual sinematik per tema berita
    theme_queries = {
        "finance": ["stock market trading chart", "modern financial district city"],
        "justice": ["courthouse justice law", "police car lights city night"],
        "tech": ["futuristic technology server", "artificial intelligence digital screen"],
        "gadget": ["smartphone mobile hand", "modern gadget technology desk"],
        "sports": ["stadium football crowd", "racing motorsport track"],
        "daerah": ["tropical agriculture nature indonesia", "city traffic aerial road"],
        "breaking": ["breaking news broadcast studio", "city skyline aerial timelapse"],
    }

    # Cek kata kunci spesifik di judul untuk query lebih relevan
    t_low = str(article_title).lower()
    queries = list(scene_queries or []) + list(theme_queries.get(theme, theme_queries["breaking"]))
    if not scene_queries:
        if any(k in t_low for k in ["hp", "samsung", "iphone", "xiaomi", "smartphone", "gadget", "android"]):
            queries.insert(0, "smartphone technology hands")
        elif any(k in t_low for k in ["bola", "timnas", "liga", "gol", "fifa", "sepakbola"]):
            queries.insert(0, "soccer stadium match")
        elif any(k in t_low for k in ["motogp", "balap", "marquez", "f1", "sirkuit"]):
            queries.insert(0, "motorcycle racing track")
        elif any(k in t_low for k in ["rupiah", "emas", "saham", "ekonomi", "bank", "danantara", "investasi"]):
            queries.insert(0, "business finance office city")
        elif any(k in t_low for k in ["polisi", "kpk", "korupsi", "sidang", "hukum", "tersangka"]):
            queries.insert(0, "court law government building")

    import random
    import urllib.parse

    chosen_clips: List[Tuple[str, str]] = []
    seen_ids = set()
    max_clips = min(4, max(2, len(scene_queries or [])))

    for q in queries[:6]:
        if len(chosen_clips) >= max_clips:
            break
        url = f"https://api.pexels.com/videos/search?query={urllib.parse.quote(q)}&orientation=portrait&size=medium&per_page=8"
        req = urllib.request.Request(
            url,
            headers={
                "Authorization": api_key,
                "User-Agent": "PadukaSambas-PodcastReels/2.0"
            }
        )
        try:
            with urllib.request.urlopen(req, timeout=15, context=SSL_CONTEXT) as resp:
                data = json.loads(resp.read().decode("utf-8"))
                videos = data.get("videos") or []
                random.shuffle(videos)
                for v in videos:
                    vid = v.get("id")
                    if vid in seen_ids:
                        continue
                    vfiles = v.get("video_files") or []
                    # Pilih file MP4 HD/SD yang cepat diunduh (lebar 540..1080)
                    mp4s = [
                        vf for vf in vfiles
                        if vf.get("file_type") == "video/mp4" and vf.get("link") and (vf.get("width") or 0) >= 540
                    ]
                    mp4s.sort(key=lambda x: abs((x.get("width") or 720) - 720))
                    if mp4s:
                        seen_ids.add(vid)
                        author = (v.get("user") or {}).get("name") or "Pexels"
                        chosen_clips.append((mp4s[0]["link"], author))
                        break
        except Exception as e:
            print(f"[!] Pexels API query '{q}' warning: {e}")

    if not chosen_clips:
        return [], None

    frames_dir = os.path.join(target_dir, "pexels_broll_frames")
    os.makedirs(frames_dir, exist_ok=True)
    all_frames: List[str] = []
    authors: List[str] = []
    sec_per_clip = max(12, int(target_duration / len(chosen_clips)) + 2)

    for c_idx, (clip_url, author) in enumerate(chosen_clips):
        clip_mp4 = os.path.join(target_dir, f"pexels_clip_{c_idx}.mp4")
        try:
            print(f"[*] Mengunduh video B-Roll HD Pexels #{c_idx+1} ({author})...")
            req = urllib.request.Request(clip_url, headers={"User-Agent": "Mozilla/5.0"})
            with urllib.request.urlopen(req, timeout=30, context=SSL_CONTEXT) as r, open(clip_mp4, "wb") as f:
                f.write(r.read())
            if os.path.getsize(clip_mp4) < 50000:
                continue

            sub_dir = os.path.join(frames_dir, f"clip_{c_idx}")
            os.makedirs(sub_dir, exist_ok=True)
            cmd = [
                ffmpeg_exe, "-y",
                "-i", clip_mp4,
                "-t", str(sec_per_clip),
                "-vf", f"fps={fps},scale=1080:1920:force_original_aspect_ratio=increase,crop=1080:1920",
                os.path.join(sub_dir, "frame_%04d.jpg").replace("\\", "/")
            ]
            res = subprocess.run(cmd, capture_output=True, text=True)
            if res.returncode == 0:
                extracted = sorted([os.path.join(sub_dir, fn) for fn in os.listdir(sub_dir) if fn.endswith(".jpg")])
                all_frames.extend(extracted)
                authors.append(author)
        except Exception as e:
            print(f"[!] Gagal unduh klip Pexels #{c_idx+1}: {e}")

    if all_frames:
        credit = f"Pexels ({authors[0]})"
        print(f"[+] B-Roll Video Bergerak Pexels HD sukses: {len(all_frames)} frame @ {fps}fps ({credit})!")
        return all_frames, credit
    return [], None


def fetch_pixabay_broll_frames(
    article_title: str,
    theme: str,
    target_dir: str,
    ffmpeg_exe: str,
    fps: int = 15,
    target_duration: int = 38,
    scene_queries: Optional[List[str]] = None,
) -> Tuple[List[str], Optional[str]]:
    """
    Lapis 2B Anti-Blokir Cloud (Pixabay Official Video API — 100% Gratis, Instan, & Bebas Blokir Datacenter):
    Mengunduh 2 klip video HD bergerak dari Pixabay sesuai tema/topik berita
    dan mengekstraknya menjadi frame vertikal 1080x1920 @ fps.
    """
    api_key = os.environ.get("PIXABAY_API_KEY", "").strip().strip("\"'")
    if not api_key:
        return [], None

    theme_queries = {
        "finance": ["stock market finance", "city skyscrapers business"],
        "justice": ["courthouse law gavel", "police lights night city"],
        "tech": ["technology digital network", "artificial intelligence server"],
        "gadget": ["smartphone mobile hand", "laptop technology modern"],
        "sports": ["football stadium crowd", "motorcycle racing track"],
        "daerah": ["indonesia nature agriculture", "city aerial traffic"],
        "breaking": ["news broadcast studio", "city skyline timelapse"],
    }

    t_low = str(article_title).lower()
    queries = list(scene_queries or []) + list(theme_queries.get(theme, theme_queries["breaking"]))
    if not scene_queries:
        if any(k in t_low for k in ["hp", "samsung", "iphone", "xiaomi", "smartphone", "gadget", "android"]):
            queries.insert(0, "smartphone mobile")
        elif any(k in t_low for k in ["bola", "timnas", "liga", "gol", "fifa", "sepakbola"]):
            queries.insert(0, "soccer football stadium")
        elif any(k in t_low for k in ["motogp", "balap", "marquez", "f1", "sirkuit"]):
            queries.insert(0, "racing motorcycle")
        elif any(k in t_low for k in ["rupiah", "emas", "saham", "ekonomi", "bank", "danantara", "investasi"]):
            queries.insert(0, "business finance city")
        elif any(k in t_low for k in ["polisi", "kpk", "korupsi", "sidang", "hukum", "tersangka"]):
            queries.insert(0, "law court building")

    import random
    import urllib.parse

    chosen_clips: List[Tuple[str, str]] = []
    seen_ids = set()
    max_clips = min(4, max(2, len(scene_queries or [])))

    for q in queries[:6]:
        if len(chosen_clips) >= max_clips:
            break
        url = f"https://pixabay.com/api/videos/?key={urllib.parse.quote(api_key)}&q={urllib.parse.quote(q)}&per_page=10&safesearch=true"
        req = urllib.request.Request(url, headers={"User-Agent": "PadukaSambas-PodcastReels/2.0"})
        try:
            with urllib.request.urlopen(req, timeout=15, context=SSL_CONTEXT) as resp:
                data = json.loads(resp.read().decode("utf-8"))
                hits = data.get("hits") or []
                random.shuffle(hits)
                for h in hits:
                    vid = h.get("id")
                    if vid in seen_ids:
                        continue
                    vids = h.get("videos") or {}
                    chosen_v = vids.get("medium") or vids.get("small") or vids.get("large") or {}
                    v_url = chosen_v.get("url")
                    if v_url:
                        seen_ids.add(vid)
                        author = h.get("user") or "Pixabay"
                        chosen_clips.append((v_url, author))
                        break
        except Exception as e:
            print(f"[!] Pixabay API query '{q}' warning: {e}")

    if not chosen_clips:
        return [], None

    frames_dir = os.path.join(target_dir, "pixabay_broll_frames")
    os.makedirs(frames_dir, exist_ok=True)
    all_frames: List[str] = []
    authors: List[str] = []
    sec_per_clip = max(12, int(target_duration / len(chosen_clips)) + 2)

    for c_idx, (clip_url, author) in enumerate(chosen_clips):
        clip_mp4 = os.path.join(target_dir, f"pixabay_clip_{c_idx}.mp4")
        try:
            print(f"[*] Mengunduh video B-Roll HD Pixabay #{c_idx+1} ({author})...")
            req = urllib.request.Request(clip_url, headers={"User-Agent": "Mozilla/5.0"})
            with urllib.request.urlopen(req, timeout=30, context=SSL_CONTEXT) as r, open(clip_mp4, "wb") as f:
                f.write(r.read())
            if os.path.getsize(clip_mp4) < 50000:
                continue

            sub_dir = os.path.join(frames_dir, f"clip_{c_idx}")
            os.makedirs(sub_dir, exist_ok=True)
            cmd = [
                ffmpeg_exe, "-y",
                "-i", clip_mp4,
                "-t", str(sec_per_clip),
                "-vf", f"fps={fps},scale=1080:1920:force_original_aspect_ratio=increase,crop=1080:1920",
                os.path.join(sub_dir, "frame_%04d.jpg").replace("\\", "/")
            ]
            res = subprocess.run(cmd, capture_output=True, text=True)
            if res.returncode == 0:
                extracted = sorted([os.path.join(sub_dir, fn) for fn in os.listdir(sub_dir) if fn.endswith(".jpg")])
                all_frames.extend(extracted)
                authors.append(author)
        except Exception as e:
            print(f"[!] Gagal unduh klip Pixabay #{c_idx+1}: {e}")

    if all_frames:
        credit = f"Pixabay ({authors[0]})"
        print(f"[+] B-Roll Video Bergerak Pixabay HD sukses: {len(all_frames)} frame @ {fps}fps ({credit})!")
        return all_frames, credit
    return [], None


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

    img_dim = ImageEnhance.Brightness(img_closed).enhance(0.60)
    return img_open, img_closed, img_dim


def _draw_active_word_subtitle_box(
    frame: Image.Image,
    draw: ImageDraw.ImageDraw,
    cue: Dict[str, Any],
    t: float,
    w: int,
    active_color: Tuple[int, int, int],
    f_speaker_tag,
    f_sub
) -> None:
    """
    Menggambar kotak subtitle fleksibel bergaya CapCut:
    - Badge pembicara aktif di kiri (PADUKA) atau kanan (LARA).
    - Kata yang SEDANG DIUCAPKAN tepat di detik `t` menyala terang dengan highlight box!
    """
    active_speaker = cue["speaker"]
    words = cue.get("words") or []
    raw_text = cue.get("text", "")

    # Susun baris kata (maks lebar 920px agar muat rapi dalam kotak 1000px)
    max_line_w = w - 160
    space_w = f_sub.getbbox(" ")[2] - f_sub.getbbox(" ")[0]
    if space_w < 8:
        space_w = 12

    word_tokens: List[Dict[str, Any]] = []
    if words:
        for witem in words:
            word_tokens.append({
                "text": witem["text"],
                "active": (witem["start"] <= t <= witem["end"] + 0.04)
            })
    else:
        for tok in raw_text.split():
            word_tokens.append({"text": tok, "active": False})

    # Bungkus token ke baris-baris
    lines: List[List[Dict[str, Any]]] = []
    cur_line: List[Dict[str, Any]] = []
    cur_w = 0
    for tk in word_tokens:
        bb = f_sub.getbbox(tk["text"])
        tw = bb[2] - bb[0]
        tk["w"] = tw
        add_w = tw if not cur_line else (space_w + tw)
        if cur_line and (cur_w + add_w > max_line_w):
            lines.append(cur_line)
            cur_line = [tk]
            cur_w = tw
        else:
            cur_line.append(tk)
            cur_w += add_w
    if cur_line:
        lines.append(cur_line)

    line_h = 58
    box_h = line_h * len(lines) + 38
    box_y = 1148 - (box_h // 2)

    sub_overlay = Image.new("RGBA", (w - 80, box_h), (6, 10, 20, 236))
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

    # Gambar setiap baris dengan Active Word Highlight
    text_y = box_y + 22
    for line_tokens in lines:
        total_lw = sum(tk["w"] for tk in line_tokens) + space_w * max(len(line_tokens) - 1, 0)
        cx = (w - total_lw) // 2
        for tk in line_tokens:
            if tk["active"]:
                # Pill highlight terang di belakang kata yang sedang diucapkan
                draw.rounded_rectangle(
                    [cx - 8, text_y - 3, cx + tk["w"] + 8, text_y + 46],
                    radius=10, fill=active_color
                )
                draw.text((cx, text_y), tk["text"], font=f_sub, fill=(10, 15, 28))
            else:
                for dx, dy in [(-2, 0), (2, 0), (0, -2), (0, 2), (2, 2)]:
                    draw.text((cx + dx, text_y + dy), tk["text"], font=f_sub, fill=(0, 0, 0))
                draw.text((cx, text_y), tk["text"], font=f_sub, fill=(248, 250, 252))
            cx += tk["w"] + space_w
        text_y += line_h


def render_dual_host_podcast_video(
    article: Dict[str, Any],
    dialogue: List[Dict[str, str]],
    audio_path: str,
    cues: List[Dict[str, Any]],
    output_video_path: str,
    ffmpeg_exe: str,
    extract_yt_fn=None,
    exact_duration: Optional[float] = None,
    gemini_api_key: Optional[str] = None,
) -> str:
    """
    Merender Video Facebook Reels Podcast 2-Suara V2 (1080 x 1920 px @ 15fps):
    - Real Moving Video Background (YouTube Berita Asli atau Auto-Search YouTube B-Roll)
    - Fallback Dynamic Multi-Cut Motion Camera (pan/zoom sinematik berganti tiap giliran host)
    - Zero-Drift WordBoundary Active Word Highlight Subtitle & Lip-Sync Eksak
    - Dual-Host Studio Deck: PADUKA (Kiri) vs LARA (Kanan) + Live Animated Equalizer
    """
    w, h = 1080, 1920
    fps = 15

    duration = (exact_duration if exact_duration else get_audio_duration_ffmpeg(audio_path, ffmpeg_exe)) + 0.35
    total_frames = int(round(duration * fps))
    theme = detect_card_theme(article.get("title", ""), article.get("category", ""))

    print(f"[*] Merender {total_frames} frame Video Reels Podcast 2-Suara V2 ({duration:.2f} detik @ {fps}fps)...")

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
    color_idle = (71, 85, 105)       # Slate abu saat menyimak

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

    if os.path.exists(os.path.join(assets_dir, "lioness_cohost_closed.jpg")):
        l_closed_f, l_open_f = "lioness_cohost_closed.jpg", "lioness_cohost_speaking.jpg"
    else:
        l_closed_f, l_open_f = "lion_daerah_closed.jpg", "lion_daerah_speaking.jpg"

    lara_open, lara_closed, lara_dim = _load_host_images(
        assets_dir, l_closed_f, l_open_f, host_size, (59, 30, 50)
    )

    host_mask = Image.new("L", host_size, 0)
    ImageDraw.Draw(host_mask).rounded_rectangle([0, 0, host_size[0], host_size[1]], radius=44, fill=255)

    # 2. Foto HD Fallback (diperbesar 1.25x agar bisa pan/zoom bebas tanpa kotak hitam)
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
        p_img_raw = Image.new("RGB", (int(w * 1.25), int(h * 1.25)), (15, 23, 42))
    else:
        p_img_raw = ImageOps.fit(p_img_raw, (int(w * 1.25), int(h * 1.25)), method=Image.Resampling.LANCZOS)

    # 3. Video Bergerak 3-Lapis Anti-Blokir + Sinkronisasi Visual Per Adegan Dialog:
    #    Lapis 1: Video YouTube Berita Asli / Auto-Search YouTube B-Roll
    #    Lapis 2: Pexels / Pixabay HD Video B-Roll (1 klip berbeda per adegan dialog)
    #    Lapis 3: Multi-Scene Storyboard & Wikimedia Commons (1 gambar berbeda per adegan dialog)
    tmp_frames_dir = tempfile.mkdtemp(prefix="podcast_reels_v2_")
    yt_frames: List[str] = []
    broll_uploader: Optional[str] = None
    broll_source_type: str = "photo"
    found_broll_yt_url: str = ""

    scene_queries = extract_scene_visual_queries(
        article.get("title", ""), dialogue, theme, gemini_api_key=gemini_api_key
    )

    if extract_yt_fn:
        yt_url = article.get("url") or article.get("link", "")
        if yt_url and ("youtube.com" in yt_url or "youtu.be" in yt_url):
            yt_frames = extract_yt_fn(yt_url, tmp_frames_dir, fps=fps, target_duration=int(duration) + 2)
            if yt_frames:
                broll_source_type = "youtube"
        if not yt_frames:
            broll_url, broll_uploader = search_youtube_broll_url(article.get("title", ""))
            if broll_url:
                found_broll_yt_url = broll_url
                yt_frames = extract_yt_fn(broll_url, tmp_frames_dir, fps=fps, target_duration=int(duration) + 2)
                if yt_frames:
                    broll_source_type = "youtube"
                else:
                    broll_uploader = None

    if not yt_frames:
        pexels_frames, pexels_credit = fetch_pexels_broll_frames(
            article.get("title", ""), theme, tmp_frames_dir, ffmpeg_exe,
            fps=fps, target_duration=int(duration) + 2, scene_queries=scene_queries
        )
        if pexels_frames:
            yt_frames = pexels_frames
            broll_uploader = pexels_credit
            broll_source_type = "pexels"

    if not yt_frames:
        pixabay_frames, pixabay_credit = fetch_pixabay_broll_frames(
            article.get("title", ""), theme, tmp_frames_dir, ffmpeg_exe,
            fps=fps, target_duration=int(duration) + 2, scene_queries=scene_queries
        )
        if pixabay_frames:
            yt_frames = pixabay_frames
            broll_uploader = pixabay_credit
            broll_source_type = "pixabay"

    scene_images: List[Image.Image] = [p_img_raw]
    if not yt_frames:
        fetched_scenes = fetch_dialogue_synced_scene_images(
            article=article,
            scene_queries=scene_queries,
            target_size=(int(w * 1.25), int(h * 1.25)),
            primary_img=p_img_raw if photo_url else None,
            extra_yt_url=found_broll_yt_url,
        )
        if fetched_scenes:
            scene_images = fetched_scenes
            if len(scene_images) > 1:
                broll_source_type = "multi_scene_photo"

    total_yt_frames = len(yt_frames)
    article["_broll_source_type"] = broll_source_type
    if total_yt_frames > 0:
        print(f"[🎬 VIDEO BERGERAK AKTIF ({broll_source_type.upper()})] Menggunakan {total_yt_frames} frame video bergerak @ {fps}fps!")
    else:
        print(f"[🎥 MULTI-SCENE MOTION CAMERA AKTIF] Menggunakan {len(scene_images)} adegan berbeda (berganti otomatis mengikuti percakapan)!")

    # 4. Fonts & Static Overlays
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
    if broll_uploader:
        src_label = f"SUMBER: {src_name.upper()} • VIDEO: {broll_uploader.upper()} (FAIR USE)"
    elif total_yt_frames > 0 or "youtube" in str(src_name).lower():
        src_label = f"SUMBER: {src_name.upper()} • YOUTUBE (FAIR USE)"
    else:
        src_label = f"DOKUMENTASI: {src_name.upper()}"
    if len(src_label) > 64:
        src_label = src_label[:61] + "..."

    paduka_x, host_y = 40, 1415
    lara_x = w - 40 - host_size[0]
    pw_big, ph_big = p_img_raw.size

    try:
        for frame_idx in range(total_frames):
            t = frame_idx / float(fps)
            frame = Image.new("RGB", (w, h), (10, 14, 24))
            draw = ImageDraw.Draw(frame)

            # Deteksi cue & kata aktif secara eksak pada waktu t
            active_cue: Optional[Dict[str, Any]] = None
            active_cue_idx = -1
            for c_i, cue in enumerate(cues):
                if cue["start"] <= t <= cue["end"]:
                    active_cue = cue
                    active_cue_idx = c_i
                    break

            active_speaker = active_cue["speaker"] if active_cue else None
            is_speaking = active_speaker is not None

            # Cek apakah tepat pada detik `t` ada kata yang sedang terucap (untuk lip-sync super presisi!)
            word_is_sounding = False
            if active_cue:
                c_words = active_cue.get("words") or []
                if c_words:
                    for witem in c_words:
                        if witem["start"] <= t <= witem["end"] + 0.03:
                            word_is_sounding = True
                            break
                else:
                    word_is_sounding = True

            active_color = color_paduka if active_speaker == "PADUKA" else (color_lara if active_speaker == "LARA" else accent)

            # A. Background Video Bergerak 9:16 (YouTube Footage atau Multi-Cut Motion Camera)
            if total_yt_frames > 0:
                # Loop mulus jika audio sedikit lebih panjang dari potongan video YouTube
                yt_f = yt_frames[frame_idx % total_yt_frames]
                try:
                    yt_img = Image.open(yt_f).convert("RGB")
                    if yt_img.size != (w, h):
                        yt_img = ImageOps.fit(yt_img, (w, h), method=Image.Resampling.BILINEAR)
                    frame.paste(yt_img, (0, 0))
                except Exception:
                    frame.paste(p_img_raw.crop((0, 0, w, h)), (0, 0))
            else:
                # Dynamic Multi-Scene Motion Camera: berganti adegan foto berbeda mengikuti progres percakapan!
                prog = t / max(duration, 1.0)
                scene_idx = min(len(scene_images) - 1, int(prog * len(scene_images)))
                cur_scene_img = scene_images[scene_idx]
                sw_big, sh_big = cur_scene_img.size
                if active_speaker == "PADUKA":
                    zoom = 1.08 + 0.14 * ((t * 0.25) % 1.0)
                    pan_x_ratio = 0.2 + 0.6 * (0.5 + 0.5 * math.sin(t * 0.55))
                else:
                    zoom = 1.22 - 0.14 * ((t * 0.25) % 1.0)
                    pan_x_ratio = 0.8 - 0.6 * (0.5 + 0.5 * math.sin(t * 0.55))
                cw_z = min(sw_big, int(w / (zoom / 1.25)))
                ch_z = min(sh_big, int(h / (zoom / 1.25)))
                cx_z = int((sw_big - cw_z) * pan_x_ratio)
                cy_z = int((sh_big - ch_z) * (0.35 + 0.25 * math.cos(prog * math.pi)))
                p_crop = cur_scene_img.crop((cx_z, cy_z, cx_z + cw_z, cy_z + ch_z)).resize((w, h), Image.Resampling.BILINEAR)
                frame.paste(p_crop, (0, 0))

            # B. Overlay Atas & Bawah + Progress Bar Berjalan di Paling Atas (0-6 px)
            frame.paste(top_overlay, (0, 0), top_overlay)
            prog_w = int(w * min(t / max(duration, 0.1), 1.0))
            draw.rectangle([0, 0, w, 7], fill=(30, 41, 59))
            draw.rectangle([0, 0, prog_w, 7], fill=active_color)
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

            # C. Subtitle Fleksibel Active-Word Highlight (Tengah)
            if active_cue:
                _draw_active_word_subtitle_box(
                    frame, draw, active_cue, t, w, active_color, f_speaker_tag, f_sub
                )

            # D. Dual-Host Studio Deck (PADUKA Kiri & LARA Kanan) + Lip-Sync Eksak Mengikuti WordBoundary
            mouth_open = word_is_sounding and (int(t * 9) % 2 == 1)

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
                env = 1.0 - abs(b - (num_bars - 1) / 2.0) / 5.5
                if word_is_sounding:
                    wave_v = 0.5 + 0.5 * math.sin(t * (16.0 + b * 2.9) + b * 1.4)
                    bar_h = int(32 + 142 * env * wave_v)
                    b_col = active_color
                elif is_speaking:
                    bar_h = int(22 + 22 * env)
                    b_col = active_color
                else:
                    bar_h = int(16 + 10 * env)
                    b_col = (71, 85, 105)
                draw.rounded_rectangle(
                    [bx, eq_center_y - bar_h // 2, bx + bar_w, eq_center_y + bar_h // 2],
                    radius=7, fill=b_col
                )

            # E. Footer CTA Engagement Bar (1825 - 1920 px)
            draw.rectangle([0, 1825, w, 1920], fill=(220, 38, 38))
            cta_text = "TIM PADUKA ATAU TIM LARA? KOMEN DI BAWAH!"
            bb_cta = f_cta.getbbox(cta_text)
            cw = bb_cta[2] - bb_cta[0]
            draw.text(((w - cw) // 2, 1854), cta_text, font=f_cta, fill=(255, 255, 255))

            frame_file = os.path.join(tmp_frames_dir, f"frame_{frame_idx:04d}.jpg")
            frame.save(frame_file, "JPEG", quality=86)

        # 5. Kompilasi Video MP4 dengan FFmpeg (audio + video persis 15fps zero-drift)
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

        print(f"[+] Video Reels Podcast 2-Suara V2 berhasil dirender: {output_video_path} ({os.path.getsize(output_video_path)} bytes)")
        return output_video_path
    finally:
        shutil.rmtree(tmp_frames_dir, ignore_errors=True)
