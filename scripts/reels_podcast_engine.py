#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
PADUKA SAMBAS — DUAL-HOST AI PODCAST REELS ENGINE V4 (ENGAGEMENT + MANFAAT) (ZERO-DRIFT SYNC + REAL VIDEO B-ROLL)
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
SAMPLE_RATE = 48000


def _clean_tts_text(text: str) -> str:
    """Membersihkan karakter non-verbal agar dibaca mulus oleh edge-tts."""
    t = re.sub(r"\[.*?\]|\(.*?\)", "", str(text))
    t = re.sub(r"[*_~`#\"“”]", "", t)
    t = re.sub(r"\s+", " ", t).strip()
    return t


def _strip_visual_emojis(text: str) -> str:
    """Hapus karakter emoji/simbol non-font agar PIL tidak pernah merender kotak silang [x]."""
    t = re.sub(r"[\U00010000-\U0010ffff\u2600-\u27bf\ufe0f]", "", str(text or ""))
    return re.sub(r"\s+", " ", t).strip()


def _clean_headline_for_video(title: str) -> str:
    """Bersihkan tag siaran mentah seperti [FULL], tanggal (11/12/2026), | tvOne dari judul layar."""
    t = _strip_visual_emojis(title)
    t = re.sub(r"^\s*\[[^\]]+\]\s*", "", t)
    t = re.sub(r"\(\s*\d{1,2}[/-]\d{1,2}[/-]\d{2,4}\s*\)", "", t)
    t = re.sub(r"\s*\|\s*(?:tvone|kompas(?:\.com)?|detik(?:\w+)?|cnn\s*indonesia|tribun\w*|metro\s*tv)\s*$", "", t, flags=re.I)
    return re.sub(r"\s+", " ", t).strip(" -|:") or _strip_visual_emojis(title)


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
            {"speaker": "LARA", "text": "Jadi manfaatnya buat suporter apa nih?"},
            {"speaker": "PADUKA", "text": "Kita jadi tahu arah tim lebih awal, jadi tidak cuma ikut heboh tanpa paham dampaknya."},
            {"speaker": "LARA", "text": "Kalau menurut kalian gimana? Keputusan ini sudah tepat atau justru bikin kecewa? Komen di bawah ya!"}
        ]
    elif theme in ("gadget", "tech"):
        return [
            {"speaker": "LARA", "text": f"Tunggu dulu, pecinta teknologi wajib tahu kabar ini! {title}!"},
            {"speaker": "PADUKA", "text": f"Benar banget! {detail_sentence}"},
            {"speaker": "LARA", "text": "Wah menarik nih, tapi kira-kira sepadan nggak sama ekspektasi pengguna di Indonesia?"},
            {"speaker": "PADUKA", "text": "Itu yang bikin ramai dibahas netizen, karena persaingannya sekarang makin ketat soal fitur dan harga."},
            {"speaker": "LARA", "text": "Jadi yang harus dilakukan pengguna sekarang apa?"},
            {"speaker": "PADUKA", "text": "Jangan buru-buru beli. Bandingkan kebutuhan, harga, dan garansinya dulu supaya tidak menyesal."},
            {"speaker": "LARA", "text": "Menurut kalian gimana? Worth it ditunggu atau mending pakai yang lama dulu? Tulis di kolom komentar!"}
        ]
    else:
        return [
            {"speaker": "LARA", "text": f"Eh, sudah dengar kabar mengejutkan barusan? {title}!"},
            {"speaker": "PADUKA", "text": f"Betul, isu ini langsung jadi sorotan besar. {detail_sentence}"},
            {"speaker": "LARA", "text": "Serius bisa sampai begitu? Lalu dampaknya ke masyarakat luas kira-kira gimana?"},
            {"speaker": "PADUKA", "text": "Ini yang sekarang jadi perhatian utama banyak pihak, apalagi publik menanti langkah tegas dan transparansi."},
            {"speaker": "LARA", "text": "Jadi manfaatnya buat warga apa, Paduka?"},
            {"speaker": "PADUKA", "text": "Warga jadi tahu dampaknya lebih awal dan bisa bersiap, bukan cuma kaget saat sudah terjadi."},
            {"speaker": "LARA", "text": "Kalau pandangan kalian gimana nih? Setuju atau punya pendapat berbeda? Tulis di kolom komentar ya!"}
        ]


def generate_podcast_dialogue_with_gemini(
    article: Dict[str, Any],
    gemini_api_key: Optional[str] = None
) -> List[Dict[str, str]]:
    """
    Menyusun naskah dialog Podcast Kilat 2-Suara (PADUKA & LARA) dalam format JSON array.
    Target: 7 giliran cepat, total 95-120 kata (~35-45 detik), struktur Apa-Kenapa-Dampak-Manfaat.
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
- LARA (Wanita): Suara penonton awam. Ekspresif, skeptis, selalu bertanya "artinya buat kita apa?".
- PADUKA (Pria): Tegas, cerdas, lugas menyampaikan fakta, angka, dan manfaat praktisnya.

ATURAN STRUKTUR WAJIB (7 GILIRAN, RUMUS APA-KENAPA-DAMPAK-MANFAAT):
1. LARA (Hook 0-2 detik): TANPA SALAM! Langsung konflik, angka, atau dampaknya (maksimal 12 kata). Bikin orang berhenti scroll.
2. PADUKA (Fakta inti): Apa yang terjadi, di mana, kapan. Singkat dan tajam (13-17 kata).
3. LARA (Kenapa penting): Tanya seperti penonton, misalnya "Artinya buat warga apa?" (8-12 kata).
4. PADUKA (Dampak nyata): Dampak ke harga, keselamatan, jalan, layanan, atau kantong warga. Bila relevan, tarik ke Sambas/Kalbar tanpa mengarang fakta (15-19 kata).
5. LARA (Mini-hook): Pancing rasa penasaran lagi, misalnya "Terus yang harus dilakukan sekarang apa?" (8-12 kata).
6. PADUKA (Manfaat praktis): Tips, jadwal, syarat, harga, lokasi, atau cara mengeceknya. Ini bagian yang membuat penonton menyimpan dan membagikan video (15-19 kata).
7. LARA (CTA spesifik): Pertanyaan dua pilihan yang dekat dengan pengalaman penonton, bukan pertanyaan umum (11-15 kata).

ATURAN KEJUJURAN:
- Hook tidak boleh menjanjikan lebih dari isi berita. Dilarang clickbait berlebihan.
- Bedakan fakta dan pendapat. Sebut lokasi/sumber bila ada di ringkasan.
- Jangan mengarang angka, nama, atau dampak lokal yang tidak ada di ringkasan.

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

                if 4 <= len(cleaned_dialogue) <= 8:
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
    max_words_per_cue: int = 3
) -> List[Dict[str, Any]]:
    """
    Mengelompokkan WordBoundary menjadi potongan subtitle pendek (2-3 kata) dengan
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
        if len(cur) == 1 and groups and len(groups[-1]) < max_words_per_cue:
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
    bgm_volume_db: float = -21.0,
) -> bool:
    """
    Mencampur musik latar (BGM) identitas Paduka Sambas (-21 dB) penuh awal-akhir
    tanpa menggeser sinkronisasi audio (0ms drift, 48.000 Hz stereo, ~-20 LUFS):
      - Jika assets/news_bgm.mp3 ada, pakai file tersebut secara loop halus.
      - Jika tidak ada, sintesis ambient broadcast pad hangat (D-minor studio pulse) via FFmpeg lavfi.
    """
    fade_out_start = max(0.5, duration_sec - 1.4)
    custom_bgm = os.path.join(REPO_ROOT, "assets", "news_bgm.mp3")

    if os.path.exists(custom_bgm):
        filter_complex = (
            f"[1:a]aloop=loop=-1:size=2e+09,atrim=0:{duration_sec:.3f},"
            f"lowpass=f=2400,volume={bgm_volume_db}dB,"
            f"afade=t=in:st=0:d=0.8,afade=t=out:st={fade_out_start:.3f}:d=1.4[bgm];"
            f"[0:a][bgm]amix=inputs=2:duration=first:dropout_transition=0:normalize=0,"
            f"loudnorm=I=-20:TP=-1.5:LRA=9[out]"
        )
        cmd = [
            ffmpeg_exe, "-y",
            "-i", voice_wav,
            "-i", custom_bgm,
            "-filter_complex", filter_complex,
            "-map", "[out]",
            "-ar", str(SAMPLE_RATE), "-ac", "2", "-c:a", "pcm_s16le",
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
            f"afade=t=in:st=0:d=0.8,afade=t=out:st={fade_out_start:.3f}:d=1.4[bgm];"
            f"[0:a][bgm]amix=inputs=2:duration=first:dropout_transition=0:normalize=0,"
            f"loudnorm=I=-20:TP=-1.5:LRA=9[out]"
        )
        cmd = [
            ffmpeg_exe, "-y",
            "-i", voice_wav,
            "-f", "lavfi", "-i", synth_expr,
            "-filter_complex", filter_complex,
            "-map", "[out]",
            "-ar", str(SAMPLE_RATE), "-ac", "2", "-c:a", "pcm_s16le",
            mixed_wav,
        ]

    try:
        res = subprocess.run(cmd, capture_output=True, text=True, timeout=45)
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
                    max_words_per_cue=3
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

        # Campurkan BGM identitas Paduka Sambas (-21 dB, 48kHz stereo, ~-20 LUFS)
        mixed_wav = os.path.join(tmp_audio_dir, "master_podcast_bgm.wav")
        source_wav = master_wav
        if mix_bgm and _mix_studio_news_bgm(master_wav, exact_total_dur, ffmpeg_exe, mixed_wav):
            source_wav = mixed_wav
            print("[🎵 STUDIO BGM AKTIF] Musik identitas (-21 dB) + 48kHz stereo (-20 LUFS) siap!")
        else:
            norm_wav = os.path.join(tmp_audio_dir, "master_podcast_48k_stereo.wav")
            norm_cmd = [
                ffmpeg_exe, "-y",
                "-i", master_wav,
                "-af", "loudnorm=I=-20:TP=-1.5:LRA=9",
                "-ar", str(SAMPLE_RATE), "-ac", "2", "-c:a", "pcm_s16le",
                norm_wav,
            ]
            res_norm = subprocess.run(norm_cmd, capture_output=True, text=True, timeout=45)
            if res_norm.returncode == 0 and os.path.exists(norm_wav) and os.path.getsize(norm_wav) > 1000:
                source_wav = norm_wav
                print("[🔊 AUDIO QC] Master dinormalisasi ke 48.000 Hz stereo (-20 LUFS)!")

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

    # 2. Lengkapi dengan Foto Editorial Pexels/Pixabay dulu (jauh lebih bersih & relevan daripada banner acak Wikimedia)
    pexels_key = os.environ.get("PEXELS_API_KEY", "").strip()
    pixabay_key = os.environ.get("PIXABAY_API_KEY", "").strip()
    target_scenes = max(4, len(scene_queries))

    if pexels_key and len(scenes) < target_scenes:
        for q in scene_queries:
            if len(scenes) >= target_scenes:
                break
            try:
                px_url = f"https://api.pexels.com/v1/search?query={urllib.parse.quote(q)}&orientation=portrait&per_page=3"
                req = urllib.request.Request(px_url, headers={"Authorization": pexels_key, "User-Agent": "PadukaSambasReels/3.0"})
                with urllib.request.urlopen(req, timeout=10, context=SSL_CONTEXT) as resp:
                    photos = (json.loads(resp.read().decode("utf-8"))).get("photos") or []
                    for ph in photos:
                        src = (ph.get("src") or {}).get("large2x") or (ph.get("src") or {}).get("large")
                        if src:
                            ireq = urllib.request.Request(src, headers={"User-Agent": "Mozilla/5.0"})
                            with urllib.request.urlopen(ireq, timeout=10, context=SSL_CONTEXT) as ir:
                                if _add_img_bytes(ir.read()):
                                    break
            except Exception:
                continue

    if pixabay_key and len(scenes) < target_scenes:
        for q in scene_queries:
            if len(scenes) >= target_scenes:
                break
            try:
                pb_url = f"https://pixabay.com/api/?key={pixabay_key}&q={urllib.parse.quote(q)}&image_type=photo&safesearch=true&per_page=3"
                req = urllib.request.Request(pb_url, headers={"User-Agent": "PadukaSambasReels/3.0"})
                with urllib.request.urlopen(req, timeout=10, context=SSL_CONTEXT) as resp:
                    hits = (json.loads(resp.read().decode("utf-8"))).get("hits") or []
                    for hit in hits:
                        src = hit.get("largeImageURL") or hit.get("webformatURL")
                        if src:
                            ireq = urllib.request.Request(src, headers={"User-Agent": "Mozilla/5.0"})
                            with urllib.request.urlopen(ireq, timeout=10, context=SSL_CONTEXT) as ir:
                                if _add_img_bytes(ir.read()):
                                    break
            except Exception:
                continue

    # 3. Jika belum cukup (tidak ada API key atau video YouTube/Pexels/Pixabay kosong),
    #    gunakan variasi multi-crop foto utama artikel (lebih relevan daripada gambar acak internet)
    if len(scenes) < 2 and primary_img is not None:
        scenes.append(primary_img)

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
    box_h = line_h * len(lines) + 34
    # Safe-Zone Facebook Reels: taruh subtitle di tengah (y ~ 940) agar bebas UI bawah & tombol kanan
    box_y = 950 - (box_h // 2)

    sub_overlay = Image.new("RGBA", (w - 110, box_h), (6, 10, 20, 222))
    ImageDraw.Draw(sub_overlay).rounded_rectangle(
        [0, 0, w - 110, box_h], radius=22, outline=active_color, width=4
    )
    frame.paste(sub_overlay, (55, box_y), sub_overlay)

    # Pill Nama Pembicara di atas Kotak Subtitle (Kiri jika PADUKA, Kanan jika LARA)
    sp_label = "PADUKA BICARA" if active_speaker == "PADUKA" else "LARA BICARA"
    bb_sp = f_speaker_tag.getbbox(sp_label)
    sp_w = (bb_sp[2] - bb_sp[0]) + 34
    sp_x = 76 if active_speaker == "PADUKA" else (w - 76 - sp_w)
    draw.rounded_rectangle(
        [sp_x, box_y - 24, sp_x + sp_w, box_y + 14],
        radius=14, fill=active_color, outline=(10, 15, 28), width=2
    )
    draw.text((sp_x + 17, box_y - 19), sp_label, font=f_speaker_tag, fill=(10, 15, 28))

    # Gambar setiap baris dengan Active Word Highlight (teks dibersihkan dari emoji kotak)
    text_y = box_y + 20
    for line_tokens in lines:
        clean_tokens = [{**tk, "text": _strip_visual_emojis(tk["text"])} for tk in line_tokens]
        total_lw = sum(tk["w"] for tk in clean_tokens) + space_w * max(len(clean_tokens) - 1, 0)
        cx = (w - total_lw) // 2
        for tk in clean_tokens:
            if not tk["text"]:
                continue
            if tk["active"]:
                draw.rounded_rectangle(
                    [cx - 9, text_y - 3, cx + tk["w"] + 9, text_y + 54],
                    radius=11, fill=active_color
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
    Merender Video Facebook Reels Podcast 2-Suara V4 (1080 x 1920 px @ 24fps):
    - Intro Pattern-Interrupt 0-2.0 detik, hook headline besar + kata kunci emas layar penuh (zoom foto berita nyata + hook headline)
    - Hybrid B-Roll: memadukan foto berita asli + multi-scene dengan video B-Roll agar selalu relevan
    - Active-Speaker Zoom & Glow + Zero-Drift Active Word Subtitle (CapCut-style)
    - Facebook Reels Safe-Zone: Deck host di y=1140-1435 & margin kanan aman dari tombol UI FB
    """
    w, h = 1080, 1920
    fps = 24

    duration = (exact_duration if exact_duration else get_audio_duration_ffmpeg(audio_path, ffmpeg_exe)) + 0.35
    total_frames = int(round(duration * fps))
    theme = detect_card_theme(article.get("title", ""), article.get("category", ""))

    print(f"[*] Merender {total_frames} frame Video Reels Podcast 2-Suara V4 ({duration:.2f} detik @ {fps}fps)...")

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

    host_size = (280, 280)
    host_size_zoom = (312, 312)
    paduka_open, paduka_closed, paduka_dim = _load_host_images(
        assets_dir, p_closed_f, p_open_f, host_size_zoom, (30, 41, 59)
    )

    if os.path.exists(os.path.join(assets_dir, "lioness_cohost_closed.jpg")):
        l_closed_f, l_open_f = "lioness_cohost_closed.jpg", "lioness_cohost_speaking.jpg"
    else:
        l_closed_f, l_open_f = "lion_daerah_closed.jpg", "lion_daerah_speaking.jpg"

    lara_open, lara_closed, lara_dim = _load_host_images(
        assets_dir, l_closed_f, l_open_f, host_size_zoom, (59, 30, 50)
    )

    # V4: host berbentuk lingkaran (lebih bersih, fokus ke wajah)
    host_mask_sm = Image.new("L", host_size, 0)
    ImageDraw.Draw(host_mask_sm).ellipse([0, 0, host_size[0], host_size[1]], fill=255)
    host_mask_lg = Image.new("L", host_size_zoom, 0)
    ImageDraw.Draw(host_mask_lg).ellipse([0, 0, host_size_zoom[0], host_size_zoom[1]], fill=255)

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
    # V3: Selalu kumpulkan foto adegan berita asli jika sumber B-Roll bukan YouTube berita langsung
    if (not yt_frames) or (broll_source_type in ("pexels", "pixabay")):
        fetched_scenes = fetch_dialogue_synced_scene_images(
            article=article,
            scene_queries=scene_queries,
            target_size=(int(w * 1.25), int(h * 1.25)),
            primary_img=p_img_raw if photo_url else None,
            extra_yt_url=found_broll_yt_url,
        )
        if fetched_scenes:
            scene_images = fetched_scenes

    total_yt_frames = len(yt_frames)
    article["_broll_source_type"] = broll_source_type
    if total_yt_frames > 0:
        print(f"[🎬 VIDEO BERGERAK V4 ({broll_source_type.upper()})] {total_yt_frames} frame @ {fps}fps + {len(scene_images)} foto berita!")
    else:
        print(f"[🎥 MULTI-SCENE MOTION CAMERA V4] {len(scene_images)} adegan berita @ {fps}fps!")

    # 4. Fonts & Static Overlays (V4 Facebook Reels Safe-Zone, tipografi lebih besar)
    f_hook_big = get_system_font("impact", 74)
    f_impact_l = get_system_font("impact", 42)
    f_pill = get_system_font("bold", 20)
    f_src = get_system_font("bold", 16)
    f_speaker_tag = get_system_font("bold", 21)
    f_sub = get_system_font("bold", 46)
    f_name = get_system_font("bold", 18)
    f_onair = get_system_font("bold", 17)
    f_cta = get_system_font("impact", 26)

    top_overlay = Image.new("RGBA", (w, 248), (8, 12, 22, 208))
    bottom_overlay = Image.new("RGBA", (w, 840), (6, 10, 20, 212))
    hook_top_grad = Image.new("RGBA", (w, 640), (6, 10, 20, 200))

    clean_title = _clean_headline_for_video(article.get("title", ""))
    title_lines = textwrap.wrap(clean_title, width=28)[:2]
    hook_lines = textwrap.wrap(clean_title.upper(), width=17)[:3]
    src_name = _strip_visual_emojis(article.get("source") or article.get("source_name") or article.get("publisher") or "Portal Berita Terverifikasi")
    if broll_uploader:
        src_label = f"SUMBER: {src_name.upper()} | VISUAL: {broll_uploader.upper()}"
    elif total_yt_frames > 0 or "youtube" in str(src_name).lower():
        src_label = f"SUMBER: {src_name.upper()} | YOUTUBE"
    else:
        src_label = f"DOKUMENTASI: {src_name.upper()}"
    if len(src_label) > 62:
        src_label = src_label[:59] + "..."

    # Safe-Zone X/Y: LARA berhenti di x=972 (sisakan 108px kanan bebas dari tombol Like/Share FB!)
    # & seluruh host/CTA selesai di y <= 1525 (sisakan 395px bawah bebas dari caption native FB Reels!)
    paduka_x, host_y = 48, 1142
    lara_x = w - 108 - host_size[0]
    pw_big, ph_big = p_img_raw.size
    intro_dur = 2.00

    try:
        for frame_idx in range(total_frames):
            t = frame_idx / float(fps)
            frame = Image.new("RGB", (w, h), (10, 14, 24))
            draw = ImageDraw.Draw(frame)

            # Deteksi cue & kata aktif secara eksak pada waktu t
            active_cue: Optional[Dict[str, Any]] = None
            for cue in cues:
                if cue["start"] <= t <= cue["end"]:
                    active_cue = cue
                    break

            active_speaker = active_cue["speaker"] if active_cue else None
            is_speaking = active_speaker is not None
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

            # A. Background:
            #    - 0.0s .. 2.4s: Intro Hook pakai Foto Berita Asli Zoom Cepat (agar 100% relevan dengan judul!)
            #    - >= 2.4s: YouTube footage penuh, atau selang-seling Foto Berita Asli & Stock B-Roll tiap 4 detik
            use_news_photo_bg = (t < intro_dur) or (total_yt_frames == 0) or (
                broll_source_type in ("pexels", "pixabay") and (int((t - intro_dur) // 2.5) % 2 == 1) and len(scene_images) >= 1
            )
            if not use_news_photo_bg and total_yt_frames > 0:
                yt_f = yt_frames[frame_idx % total_yt_frames]
                try:
                    yt_img = Image.open(yt_f).convert("RGB")
                    if yt_img.size != (w, h):
                        yt_img = ImageOps.fit(yt_img, (w, h), method=Image.Resampling.BILINEAR)
                    frame.paste(yt_img, (0, 0))
                except Exception:
                    frame.paste(p_img_raw.crop((0, 0, w, h)), (0, 0))
            else:
                prog = t / max(duration, 1.0)
                if t < intro_dur:
                    cur_scene_img = p_img_raw if (photo_url and photo_url.startswith("http")) else scene_images[0]
                    zoom = 1.02 + 0.14 * (t / intro_dur)
                    pan_x_ratio = 0.5
                else:
                    scene_idx = min(len(scene_images) - 1, int(prog * len(scene_images)))
                    cur_scene_img = scene_images[scene_idx]
                    if active_speaker == "PADUKA":
                        zoom = 1.06 + 0.12 * ((t * 0.25) % 1.0)
                        pan_x_ratio = 0.25 + 0.5 * (0.5 + 0.5 * math.sin(t * 0.55))
                    else:
                        zoom = 1.18 - 0.12 * ((t * 0.25) % 1.0)
                        pan_x_ratio = 0.75 - 0.5 * (0.5 + 0.5 * math.sin(t * 0.55))
                sw_big, sh_big = cur_scene_img.size
                cw_z = min(sw_big, int(w / (zoom / 1.25)))
                ch_z = min(sh_big, int(h / (zoom / 1.25)))
                cx_z = max(0, min(sw_big - cw_z, int((sw_big - cw_z) * pan_x_ratio)))
                cy_z = max(0, min(sh_big - ch_z, int((sh_big - ch_z) * (0.35 + 0.20 * math.cos(prog * math.pi)))))
                p_crop = cur_scene_img.crop((cx_z, cy_z, cx_z + cw_z, cy_z + ch_z)).resize((w, h), Image.Resampling.BILINEAR)
                frame.paste(p_crop, (0, 0))

            # Progress Bar Paling Atas (selalu tampil)
            prog_w = int(w * min(t / max(duration, 0.1), 1.0))
            draw.rectangle([0, 0, w, 10], fill=(30, 41, 59))
            draw.rectangle([0, 0, prog_w, 10], fill=active_color)

            # MODE 1: INTRO HOOK PATTERN-INTERRUPT (0.0s .. 2.4s)
            if t < intro_dur:
                frame.paste(hook_top_grad, (0, 7), hook_top_grad)
                draw.line([(0, 647), (w, 647)], fill=accent, width=4)

                blink_on = int(t * 4) % 2 == 0
                draw.rounded_rectangle([46, 36, 405, 84], radius=24, fill=(220, 38, 38), outline=(255, 255, 255), width=2)
                draw.ellipse([66, 51, 84, 69], fill=(255, 255, 255) if blink_on else (252, 165, 165))
                draw.text((96, 46), "BREAKING • PADUKA SAMBAS", font=f_pill, fill=(255, 255, 255))

                hy = 122
                for hl_idx, hl in enumerate(hook_lines):
                    bb = f_hook_big.getbbox(hl)
                    hw = bb[2] - bb[0]
                    hx = max(46, (w - hw) // 2)
                    hook_fill = (250, 204, 21) if hl_idx == len(hook_lines) - 1 else (255, 255, 255)
                    draw.text((hx + 3, hy + 3), hl, font=f_hook_big, fill=(0, 0, 0))
                    draw.text((hx, hy), hl, font=f_hook_big, fill=hook_fill)
                    hy += 88

                bb_s = f_src.getbbox(src_label)
                sw = bb_s[2] - bb_s[0]
                sx = (w - sw - 28) // 2
                draw.rounded_rectangle([sx, 568, sx + sw + 28, 608], radius=12, fill=(10, 15, 28), outline=accent, width=2)
                draw.text((sx + 14, 577), src_label, font=f_src, fill=accent)

                # Subtitle tetap tampil jelas di tengah bawah saat intro!
                if active_cue:
                    _draw_active_word_subtitle_box(frame, draw, active_cue, t, w, active_color, f_speaker_tag, f_sub)

                # Mini badge preview host masuk di t=2.2s (flash transisi halus)
                if t >= intro_dur - 0.14:
                    flash = Image.new("RGBA", (w, h), (255, 255, 255, 70))
                    frame.paste(flash, (0, 0), flash)

                frame_file = os.path.join(tmp_frames_dir, f"frame_{frame_idx:04d}.jpg")
                frame.save(frame_file, "JPEG", quality=88)
                continue

            # MODE 2: STUDIO PODCAST 2-HOST SAFE-ZONE (>= 2.4s)
            frame.paste(top_overlay, (0, 10), top_overlay)
            draw.line([(0, 258), (w, 258)], fill=accent, width=3)

            frame.paste(bottom_overlay, (0, 1080), bottom_overlay)
            draw.line([(0, 1080), (w, 1080)], fill=(51, 65, 85), width=2)

            # Pill ON AIR Berkedip (Kiri Atas) & Brand (Kanan Atas)
            blink_on = int(t * 2) % 2 == 0
            draw.rounded_rectangle([40, 24, 370, 66], radius=21, fill=(220, 38, 38), outline=(255, 255, 255), width=2)
            dot_col = (255, 255, 255) if blink_on else (252, 165, 165)
            draw.ellipse([58, 37, 74, 53], fill=dot_col)
            draw.text((84, 33), "60 DETIK PADUKA", font=f_pill, fill=(255, 255, 255))

            draw.rounded_rectangle([w - 285, 24, w - 40, 66], radius=21, fill=(15, 23, 42), outline=accent, width=2)
            brand_txt = "PADUKA SAMBAS"
            bb_br = f_pill.getbbox(brand_txt)
            br_w = bb_br[2] - bb_br[0]
            draw.text((w - 285 + (245 - br_w) // 2, 33), brand_txt, font=f_pill, fill=accent)

            # Mega Headline 2 Baris
            ty = 80
            for tl in title_lines:
                bb = f_impact_l.getbbox(tl)
                tw = bb[2] - bb[0]
                tx = max(40, (w - tw) // 2)
                draw.text((tx + 2, ty + 2), tl, font=f_impact_l, fill=(0, 0, 0))
                draw.text((tx, ty), tl, font=f_impact_l, fill=(255, 255, 255))
                ty += 52

            # Atribusi Sumber
            bb_s = f_src.getbbox(src_label)
            sw = bb_s[2] - bb_s[0]
            sx = (w - sw - 24) // 2
            draw.rounded_rectangle([sx, 196, sx + sw + 24, 230], radius=10, fill=(10, 15, 28), outline=accent, width=1)
            draw.text((sx + 12, 203), src_label, font=f_src, fill=(241, 245, 249))

            # C. Subtitle Fleksibel Active-Word Highlight (Safe-Zone y=950)
            if active_cue:
                _draw_active_word_subtitle_box(
                    frame, draw, active_cue, t, w, active_color, f_speaker_tag, f_sub
                )

            # D. Dual-Host Studio Deck (y=1142..1422, Safe-Zone di atas caption Facebook!)
            mouth_open = word_is_sounding and (int(t * 9) % 2 == 1)

            # --- HOST KIRI: PADUKA (Active Speaker Zoom) ---
            paduka_active = (active_speaker == "PADUKA")
            paduka_border = color_paduka if paduka_active else color_idle
            p_sprite = (paduka_open if mouth_open else paduka_closed) if paduka_active else paduka_dim
            if paduka_active:
                p_box = host_size_zoom
                bob = int(5 * math.sin(t * 5.6)) if word_is_sounding else 0
                p_pos = (paduka_x - (p_box[0] - host_size[0]) // 2, host_y - (p_box[1] - host_size[1]) // 2 + bob)
                p_mask = host_mask_lg
                p_pad = 9
            else:
                p_sprite = p_sprite.resize(host_size, Image.Resampling.BILINEAR)
                p_box = host_size
                p_pos = (paduka_x, host_y)
                p_mask = host_mask_sm
                p_pad = 3
            draw.ellipse(
                [p_pos[0] - p_pad, p_pos[1] - p_pad, p_pos[0] + p_box[0] + p_pad, p_pos[1] + p_box[1] + p_pad],
                fill=paduka_border
            )
            frame.paste(p_sprite, p_pos, p_mask)

            p_name = "PADUKA • ANCHOR"
            bb_pn = f_name.getbbox(p_name)
            pn_w = (bb_pn[2] - bb_pn[0]) + 24
            pn_x = p_pos[0] + (p_box[0] - pn_w) // 2
            draw.rounded_rectangle(
                [pn_x, p_pos[1] + p_box[1] - 20, pn_x + pn_w, p_pos[1] + p_box[1] + 18],
                radius=12, fill=(10, 15, 28), outline=paduka_border, width=2
            )
            draw.text((pn_x + 12, p_pos[1] + p_box[1] - 13), p_name, font=f_name, fill=paduka_border)

            # --- HOST KANAN: LARA (Active Speaker Zoom, bebas margin kanan 108px) ---
            lara_active = (active_speaker == "LARA")
            lara_border = color_lara if lara_active else color_idle
            l_sprite = (lara_open if mouth_open else lara_closed) if lara_active else lara_dim
            if lara_active:
                l_box = host_size_zoom
                bob = int(5 * math.sin(t * 5.6 + 1.2)) if word_is_sounding else 0
                l_pos = (lara_x - (l_box[0] - host_size[0]) // 2, host_y - (l_box[1] - host_size[1]) // 2 + bob)
                l_mask = host_mask_lg
                l_pad = 9
            else:
                l_sprite = l_sprite.resize(host_size, Image.Resampling.BILINEAR)
                l_box = host_size
                l_pos = (lara_x, host_y)
                l_mask = host_mask_sm
                l_pad = 3
            draw.ellipse(
                [l_pos[0] - l_pad, l_pos[1] - l_pad, l_pos[0] + l_box[0] + l_pad, l_pos[1] + l_box[1] + l_pad],
                fill=lara_border
            )
            frame.paste(l_sprite, l_pos, l_mask)

            l_name = "LARA • CO-HOST"
            bb_ln = f_name.getbbox(l_name)
            ln_w = (bb_ln[2] - bb_ln[0]) + 24
            ln_x = l_pos[0] + (l_box[0] - ln_w) // 2
            draw.rounded_rectangle(
                [ln_x, l_pos[1] + l_box[1] - 20, ln_x + ln_w, l_pos[1] + l_box[1] + 18],
                radius=12, fill=(10, 15, 28), outline=lara_border, width=2
            )
            draw.text((ln_x + 12, l_pos[1] + l_box[1] - 13), l_name, font=f_name, fill=lara_border)

            # --- TENGAH: LIVE ANIMATED AUDIO EQUALIZER WAVEFORM ---
            eq_center_x = (paduka_x + host_size[0] + lara_x) // 2
            eq_center_y = host_y + (host_size[1] // 2) + 12
            num_bars = 8
            bar_w = 13
            bar_gap = 10
            total_eq_w = num_bars * bar_w + (num_bars - 1) * bar_gap
            eq_start_x = eq_center_x - (total_eq_w // 2)

            dir_txt = "<< PADUKA" if paduka_active else ("LARA >>" if lara_active else "ON AIR")
            bb_d = f_onair.getbbox(dir_txt)
            dw = bb_d[2] - bb_d[0]
            draw.rounded_rectangle(
                [eq_center_x - dw // 2 - 14, host_y + 28, eq_center_x + dw // 2 + 14, host_y + 62],
                radius=11, fill=(15, 23, 42), outline=active_color if is_speaking else color_idle, width=2
            )
            draw.text((eq_center_x - dw // 2, host_y + 35), dir_txt, font=f_onair, fill=active_color if is_speaking else (148, 163, 184))

            for b in range(num_bars):
                bx = eq_start_x + b * (bar_w + bar_gap)
                env = 1.0 - abs(b - (num_bars - 1) / 2.0) / 5.0
                if word_is_sounding:
                    wave_v = 0.5 + 0.5 * math.sin(t * (16.0 + b * 2.9) + b * 1.4)
                    bar_h = int(28 + 124 * env * wave_v)
                    b_col = active_color
                elif is_speaking:
                    bar_h = int(20 + 20 * env)
                    b_col = active_color
                else:
                    bar_h = int(14 + 8 * env)
                    b_col = (71, 85, 105)
                draw.rounded_rectangle(
                    [bx, eq_center_y - bar_h // 2, bx + bar_w, eq_center_y + bar_h // 2],
                    radius=6, fill=b_col
                )

            # E. CTA bertahap (y=1468..1522): tengah video ajak simpan/bagikan,
            # akhir video baru ajak komentar dengan pertanyaan spesifik dialog.
            if t >= duration - 9.0:
                cta_text = "MENURUTMU GIMANA? KOMEN DI BAWAH!"
            elif t >= duration * 0.55:
                cta_text = "SIMPAN & BAGIKAN KE KELUARGA"
            else:
                cta_text = "60 DETIK PADUKA • UPDATE TIAP HARI"
            bb_cta = f_cta.getbbox(cta_text)
            cw = bb_cta[2] - bb_cta[0]
            cx_cta = (w - cw - 48) // 2
            draw.rounded_rectangle([cx_cta, 1468, cx_cta + cw + 48, 1522], radius=16, fill=(220, 38, 38), outline=(255, 255, 255), width=2)
            draw.text((cx_cta + 24, 1480), cta_text, font=f_cta, fill=(255, 255, 255))

            frame_file = os.path.join(tmp_frames_dir, f"frame_{frame_idx:04d}.jpg")
            frame.save(frame_file, "JPEG", quality=88)

        # 5. Kompilasi Video MP4 dengan FFmpeg (24fps smooth zero-drift)
        cmd = [
            ffmpeg_exe, "-y",
            "-framerate", str(fps),
            "-i", f"{tmp_frames_dir}/frame_%04d.jpg".replace("\\", "/"),
            "-i", audio_path,
            "-c:v", "libx264",
            "-preset", "veryfast",
            "-crf", "22",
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

        print(f"[+] Video Reels Podcast 2-Suara V4 berhasil dirender: {output_video_path} ({os.path.getsize(output_video_path)} bytes)")
        return output_video_path
    finally:
        shutil.rmtree(tmp_frames_dir, ignore_errors=True)
