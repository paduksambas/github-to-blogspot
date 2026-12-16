#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
PADUKA SAMBAS — REMOTION RENDERER (Gaya Sinematik)
====================================================
Merender Reels berita dengan Remotion (React) dari data pipeline:
- Visual latar: ilustrasi AI buatan sendiri (Gemini Image) berdasarkan isi
  berita, fallback frame stock Pexels/Pixabay (lisensi aman), fallback aset
  singa Paduka. TIDAK memakai foto portal berita / frame YouTube.
- Suara + karaoke: memakai WAV + cue timing kata eksak (zero-drift) dari
  reels_podcast_engine, diteruskan sebagai props ke komposisi Remotion.
- Bila render gagal, pemanggil wajib fallback ke renderer PIL V4.
"""

from __future__ import annotations

import base64
import json
import os
import re
import shutil
import ssl
import subprocess
import urllib.request
from typing import Any, Dict, List, Optional

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
REMOTION_DIR = os.path.join(REPO_ROOT, "remotion")
PUBLIC_DIR = os.path.join(REMOTION_DIR, "public")

SSL_CONTEXT = ssl.create_default_context()
SSL_CONTEXT.check_hostname = False
SSL_CONTEXT.verify_mode = ssl.CERT_NONE


def _gemini_illustration(article: Dict[str, Any], gemini_api_key: str, out_path: str) -> bool:
    """Buat ilustrasi AI vertikal dari isi berita via Gemini Image."""
    if not gemini_api_key:
        return False
    title = str(article.get("title", "berita Indonesia"))[:160]
    summary = str(article.get("summary", ""))[:300]
    prompt = (
        "Vertical 9:16 editorial illustration for an Indonesian news reel background, "
        "clearly an illustration not a photograph. Scene based on this news: "
        f"{title}. {summary} "
        "Small-town Indonesian setting, generic people with no real person's face, "
        "dramatic golden-hour light, navy blue and gold color palette, cinematic "
        "composition with darker empty space at top and bottom for text overlays, "
        "no text, no logos, no watermark."
    )
    for model in ("gemini-2.5-flash-image", "gemini-2.0-flash-preview-image-generation"):
        endpoint = (
            f"https://generativelanguage.googleapis.com/v1beta/models/{model}"
            f":generateContent?key={gemini_api_key.strip()}"
        )
        payload = {"contents": [{"parts": [{"text": prompt}]}]}
        req = urllib.request.Request(
            endpoint,
            data=json.dumps(payload).encode("utf-8"),
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        try:
            with urllib.request.urlopen(req, timeout=90, context=SSL_CONTEXT) as resp:
                data = json.loads(resp.read().decode("utf-8"))
            parts = data["candidates"][0]["content"]["parts"]
            for part in parts:
                inline = part.get("inlineData") or part.get("inline_data")
                if inline and inline.get("data"):
                    with open(out_path, "wb") as fh:
                        fh.write(base64.b64decode(inline["data"]))
                    print(f"[🎨 Ilustrasi AI] Berhasil dibuat via {model}")
                    return True
        except Exception as exc:
            print(f"[*] Ilustrasi AI via {model} gagal: {str(exc)[:120]}")
    return False


def _stock_frame(article: Dict[str, Any], theme: str, ffmpeg_exe: str, out_path: str) -> bool:
    """Fallback visual aman: 1 frame stock Pexels/Pixabay (lisensi bebas)."""
    try:
        try:
            from scripts.reels_podcast_engine import (
                fetch_pexels_broll_frames,
                fetch_pixabay_broll_frames,
            )
        except ImportError:
            from reels_podcast_engine import (  # type: ignore
                fetch_pexels_broll_frames,
                fetch_pixabay_broll_frames,
            )
        import tempfile

        tmp = tempfile.mkdtemp(prefix="remotion_stock_")
        for fetch in (fetch_pixabay_broll_frames, fetch_pexels_broll_frames):
            frames, _credit = fetch(
                article.get("title", ""), theme, tmp, ffmpeg_exe,
                fps=1, target_duration=2,
            )
            if frames:
                shutil.copyfile(frames[len(frames) // 2], out_path)
                print("[🖼️ Visual stock] Frame stock aman dipakai sebagai latar")
                return True
    except Exception as exc:
        print(f"[*] Fallback stock gagal: {str(exc)[:120]}")
    return False


def _checklist_from_dialogue(dialogue: List[Dict[str, str]]) -> List[str]:
    """Ambil giliran manfaat Paduka (sebelum CTA) -> pecah jadi checklist."""
    benefit = ""
    for item in reversed(dialogue[:-1] if len(dialogue) > 1 else dialogue):
        if item.get("speaker") == "PADUKA":
            benefit = item.get("text", "")
            break
    parts = re.split(r",| dan | serta | lalu ", benefit)
    items = []
    for part in parts:
        clean = part.strip(" .!?")
        if len(clean) >= 8:
            items.append(clean[0].upper() + clean[1:])
    return items[:4] or ["Simak fakta lengkapnya", "Cek sumber resminya", "Bagikan ke keluarga"]


def _choices_from_dialogue(dialogue: List[Dict[str, str]]) -> tuple:
    closing = (dialogue[-1]["text"] if dialogue else "").lower()
    if "aman" in closing or "bahaya" in closing:
        return "AMAN 👍", "BAHAYA ⚠️"
    if "setuju" in closing:
        return "SETUJU 👍", "TIDAK SETUJU 👎"
    if "worth" in closing or "beli" in closing:
        return "WORTH IT 👍", "SKIP DULU 👎"
    return "SETUJU 👍", "TIDAK SETUJU 👎"


def render_remotion_reels(
    article: Dict[str, Any],
    dialogue: List[Dict[str, str]],
    audio_path: str,
    cues: List[Dict[str, Any]],
    output_video_path: str,
    ffmpeg_exe: str = "ffmpeg",
    exact_duration: Optional[float] = None,
    gemini_api_key: str = "",
    theme: str = "breaking",
) -> str:
    """Render Reels sinematik via Remotion. Raise bila gagal (fallback PIL)."""
    if not shutil.which("node") or not shutil.which("npx"):
        raise RuntimeError("Node.js/npx tidak tersedia untuk Remotion")
    os.makedirs(PUBLIC_DIR, exist_ok=True)

    # 1. Aset statis dari repo (host + font) disalin ke public/
    assets_dir = os.path.join(REPO_ROOT, "assets")
    copies = [
        (os.path.join(assets_dir, "lion_anchor_speaking.jpg"), "paduka.jpg"),
        (os.path.join(assets_dir, "lioness_cohost_speaking.jpg"), "lara.jpg"),
        (os.path.join(assets_dir, "fonts", "Anton-Regular.ttf"), "Anton-Regular.ttf"),
        (os.path.join(assets_dir, "fonts", "Poppins-Bold.ttf"), "Poppins-Bold.ttf"),
    ]
    for src, name in copies:
        if os.path.exists(src):
            shutil.copyfile(src, os.path.join(PUBLIC_DIR, name))

    # 2. Audio dialog (WAV zero-drift dari pipeline)
    audio_name = "voice.wav"
    shutil.copyfile(audio_path, os.path.join(PUBLIC_DIR, audio_name))
    duration = exact_duration or (cues[-1]["end"] if cues else 35.0)

    # 3. Visual latar aman: ilustrasi AI -> stock -> aset singa
    image_name = "ilustrasi.jpg"
    image_path = os.path.join(PUBLIC_DIR, image_name)
    image_label = "Ilustrasi AI"
    if not _gemini_illustration(article, gemini_api_key, image_path):
        image_label = "Visual: stock bebas lisensi"
        if not _stock_frame(article, theme, ffmpeg_exe, image_path):
            fallback = os.path.join(assets_dir, "lion_anchor_speaking.jpg")
            if not os.path.exists(fallback):
                raise RuntimeError("Tidak ada visual latar yang tersedia")
            shutil.copyfile(fallback, image_path)
            image_label = "Paduka Sambas"

    # 4. Props untuk komposisi
    title = re.sub(r"\s+", " ", str(article.get("title", "Berita Hari Ini"))).strip()
    source = str(
        article.get("source_name") or article.get("publisher")
        or article.get("source") or "Media Terverifikasi"
    )
    fact = dialogue[1]["text"] if len(dialogue) > 1 else title
    impact = dialogue[3]["text"] if len(dialogue) > 3 else fact
    choice_left, choice_right = _choices_from_dialogue(dialogue)
    props = {
        "headline": title,
        "factTitle": fact,
        "sourceLabel": f"Sumber: {source} • Hari ini",
        "impactText": impact,
        "checklist": _checklist_from_dialogue(dialogue),
        "choiceLeft": choice_left,
        "choiceRight": choice_right,
        "cues": cues,
        "audioFile": audio_name,
        "imageFile": image_name,
        "imageLabel": image_label,
        "audioDuration": duration,
    }
    props_path = os.path.join(REMOTION_DIR, "props_runtime.json")
    with open(props_path, "w", encoding="utf-8") as fh:
        json.dump(props, fh, ensure_ascii=False)

    # 5. Install dependensi bila perlu, lalu render
    if not os.path.isdir(os.path.join(REMOTION_DIR, "node_modules")):
        print("[*] Menginstal dependensi Remotion...")
        subprocess.run(
            ["npm", "install", "--no-audit", "--no-fund"],
            cwd=REMOTION_DIR, check=True, timeout=600,
        )
    scale = os.environ.get("REMOTION_SCALE", "1")
    cmd = [
        "npx", "remotion", "render", "src/index.ts", "PadukaNews",
        os.path.abspath(output_video_path),
        f"--props={props_path}",
        "--codec=h264",
        f"--scale={scale}",
        "--concurrency=2",
    ]
    print(f"[*] Merender Reels Remotion sinematik ({duration:.1f} detik)...")
    res = subprocess.run(cmd, cwd=REMOTION_DIR, capture_output=True, text=True, timeout=1200)
    if res.returncode != 0 or not os.path.exists(output_video_path):
        raise RuntimeError(f"Remotion render gagal: {(res.stderr or res.stdout)[-400:]}")
    print(f"[+] Video Reels Remotion berhasil dirender: {output_video_path} "
          f"({os.path.getsize(output_video_path)} bytes)")
    return output_video_path
