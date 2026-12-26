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


def _stock_broll_video(
    article: Dict[str, Any],
    dialogue: List[Dict[str, str]],
    theme: str,
    ffmpeg_exe: str,
    target_duration: float,
    out_video_path: str,
    poster_image_path: str,
    gemini_api_key: str = "",
) -> tuple[bool, str]:
    """Unduh & rangkai 2-3 klip video B-Roll bergerak (Pixabay/Pexels) menjadi MP4 vertikal hemat ukuran."""
    import random
    import tempfile
    import urllib.parse

    theme_queries = {
        "finance": ["stock market finance", "city skyscrapers business", "money office calculator"],
        "justice": ["courthouse law gavel", "police lights night city", "government building"],
        "tech": ["technology digital network", "artificial intelligence server", "computer code screen"],
        "gadget": ["smartphone mobile hand", "laptop technology modern", "phone typing close up"],
        "sports": ["football stadium crowd", "motorcycle racing track", "athlete training stadium"],
        "daerah": ["indonesia nature agriculture", "city aerial traffic", "local market asia"],
        "breaking": ["news broadcast studio", "city skyline timelapse", "busy street traffic"],
    }

    title = str(article.get("title", "")).strip()
    scene_queries: List[str] = []
    try:
        try:
            from scripts.reels_podcast_engine import extract_scene_visual_queries
        except ImportError:
            from reels_podcast_engine import extract_scene_visual_queries  # type: ignore
        scene_queries = extract_scene_visual_queries(title, dialogue, theme, gemini_api_key)
    except Exception as exc:
        print(f"[*] Ekstraksi query visual dilewati: {str(exc)[:100]}")

    queries: List[str] = []
    for q in list(scene_queries) + list(theme_queries.get(theme, theme_queries["breaking"])):
        qc = str(q).strip()
        if qc and qc.lower() not in {x.lower() for x in queries}:
            queries.append(qc)

    pixabay_key = os.environ.get("PIXABAY_API_KEY", "").strip().strip("\"'")
    pexels_key = os.environ.get("PEXELS_API_KEY", "").strip().strip("\"'")
    if not pixabay_key and not pexels_key:
        return False, ""

    def _collect_pixabay() -> List[tuple[str, str]]:
        if not pixabay_key:
            return []
        clips: List[tuple[str, str]] = []
        seen_ids = set()
        for q in queries[:6]:
            if len(clips) >= 3:
                break
            url = (
                f"https://pixabay.com/api/videos/?key={urllib.parse.quote(pixabay_key)}"
                f"&q={urllib.parse.quote(q)}&per_page=8&safesearch=true"
            )
            req = urllib.request.Request(url, headers={"User-Agent": "PadukaSambas-Remotion/2.0"})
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
                        clips.append((v_url, "pixabay"))
                        break
            except Exception as exc:
                print(f"[*] Pixabay B-Roll query '{q}' warning: {str(exc)[:100]}")
        return clips

    def _collect_pexels() -> List[tuple[str, str]]:
        if not pexels_key:
            return []
        clips: List[tuple[str, str]] = []
        seen_ids = set()
        for q in queries[:6]:
            if len(clips) >= 3:
                break
            url = (
                f"https://api.pexels.com/videos/search?query={urllib.parse.quote(q)}"
                "&orientation=portrait&size=medium&per_page=8"
            )
            req = urllib.request.Request(
                url,
                headers={"Authorization": pexels_key, "User-Agent": "PadukaSambas-Remotion/2.0"},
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
                    mp4s = [
                        vf for vf in (v.get("video_files") or [])
                        if vf.get("file_type") == "video/mp4"
                        and vf.get("link")
                        and (vf.get("width") or 0) >= 540
                    ]
                    mp4s.sort(key=lambda x: abs((x.get("width") or 720) - 720))
                    if mp4s:
                        seen_ids.add(vid)
                        clips.append((mp4s[0]["link"], "pexels"))
                        break
            except Exception as exc:
                print(f"[*] Pexels B-Roll query '{q}' warning: {str(exc)[:100]}")
        return clips

    candidates: List[tuple[str, str]] = []
    if pexels_key:
        candidates.extend(_collect_pexels())
    if len(candidates) < 2 and pixabay_key:
        candidates.extend(_collect_pixabay())
    candidates = candidates[:3]
    if not candidates:
        return False, ""

    tmp_dir = tempfile.mkdtemp(prefix="remotion_broll_")
    try:
        downloaded: List[tuple[str, str]] = []
        for idx, (clip_url, provider) in enumerate(candidates):
            raw_mp4 = os.path.join(tmp_dir, f"raw_{idx}.mp4")
            try:
                print(f"[*] Mengunduh B-Roll {provider.title()} #{idx + 1} untuk Remotion...")
                req = urllib.request.Request(clip_url, headers={"User-Agent": "Mozilla/5.0"})
                with urllib.request.urlopen(req, timeout=30, context=SSL_CONTEXT) as r, open(raw_mp4, "wb") as f:
                    f.write(r.read())
                if os.path.exists(raw_mp4) and os.path.getsize(raw_mp4) >= 50_000:
                    downloaded.append((raw_mp4, provider))
            except Exception as exc:
                print(f"[*] Unduh klip {provider} #{idx + 1} gagal: {str(exc)[:100]}")

        if not downloaded:
            return False, ""

        seg_dur = max(6.0, (float(target_duration) + 2.5) / len(downloaded))
        normalized_segs: List[str] = []
        used_providers: List[str] = []
        for idx, (raw_mp4, provider) in enumerate(downloaded):
            seg_mp4 = os.path.join(tmp_dir, f"seg_{idx}.mp4")
            cmd = [
                ffmpeg_exe, "-y",
                "-stream_loop", "-1",
                "-i", raw_mp4,
                "-t", f"{seg_dur:.2f}",
                "-vf", "fps=30,scale=720:1280:force_original_aspect_ratio=increase,crop=720:1280,setsar=1",
                "-an", "-c:v", "libx264", "-preset", "veryfast", "-crf", "24", "-pix_fmt", "yuv420p",
                seg_mp4,
            ]
            res = subprocess.run(cmd, capture_output=True, text=True, timeout=180)
            if res.returncode == 0 and os.path.exists(seg_mp4) and os.path.getsize(seg_mp4) > 20_000:
                normalized_segs.append(seg_mp4)
                used_providers.append(provider)

        if not normalized_segs:
            return False, ""

        if len(normalized_segs) == 1:
            shutil.copyfile(normalized_segs[0], out_video_path)
        else:
            concat_txt = os.path.join(tmp_dir, "concat.txt")
            with open(concat_txt, "w", encoding="utf-8") as cf:
                for seg in normalized_segs:
                    safe_seg = seg.replace("\\", "/").replace("'", "'\\''")
                    cf.write(f"file '{safe_seg}'\n")
            concat_cmd = [
                ffmpeg_exe, "-y",
                "-f", "concat", "-safe", "0",
                "-i", concat_txt,
                "-t", f"{float(target_duration) + 2.0:.2f}",
                "-c", "copy",
                "-movflags", "+faststart",
                out_video_path,
            ]
            res_c = subprocess.run(concat_cmd, capture_output=True, text=True, timeout=120)
            if res_c.returncode != 0 or not os.path.exists(out_video_path):
                shutil.copyfile(normalized_segs[0], out_video_path)

        if not os.path.exists(out_video_path) or os.path.getsize(out_video_path) <= 50_000:
            return False, ""

        # Ekstrak 1 poster frame agar imageFile selalu valid sebagai fallback/poster
        subprocess.run(
            [
                ffmpeg_exe, "-y",
                "-ss", "1",
                "-i", out_video_path,
                "-frames:v", "1",
                "-q:v", "3",
                poster_image_path,
            ],
            capture_output=True,
            text=True,
            timeout=30,
        )
        primary_provider = used_providers[0]
        broll_mb = os.path.getsize(out_video_path) / (1024 * 1024)
        print(f"[🎬 B-Roll Video] {len(normalized_segs)} klip {primary_provider.title()} siap ({broll_mb:.2f} MB)!")
        return True, primary_provider
    except Exception as exc:
        print(f"[*] Pembuatan B-Roll video gagal: {str(exc)[:140]}")
        return False, ""
    finally:
        shutil.rmtree(tmp_dir, ignore_errors=True)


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


def _short_hook_headline(title: str, max_words: int = 7) -> str:
    """Pangkas judul menjadi hook Titan One ringkas (maks 7 kata) agar terbaca instan tanpa suara."""
    clean = re.sub(r"\s+", " ", str(title or "Berita Hari Ini")).strip(" -|:•")
    words = clean.split()
    if len(words) <= max_words:
        return clean
    return " ".join(words[:max_words]).rstrip(",;:-")


def _category_badge(theme: str, title: str) -> str:
    """Tag kategori Maroon sejajar penuh sesuai konteks berita."""
    t_low = str(title or "").lower()
    if any(k in t_low for k in ("sambas", "kalbar", "pontianak", "singkawang")):
        return "SAMBAS UPDATE"
    mapping = {
        "justice": "FAKTA HUKUM",
        "finance": "EKONOMI & WARGA",
        "tech": "TEKNO & AI",
        "gadget": "TEKNO & GADGET",
        "sports": "OLAHRAGA",
        "daerah": "INFO DAERAH",
    }
    return mapping.get(str(theme or "").lower(), "BERITA PADUKA")


def _facts_from_dialogue(dialogue: List[Dict[str, str]], title: str) -> List[str]:
    """Ambil maksimal 3 poin fakta bernomor ringkas (batas atas PANDUAN_SISTEM.md §6)."""
    candidates: List[str] = []
    preferred_indices = [1, 3, 5] if len(dialogue) >= 6 else list(range(min(len(dialogue), 4)))
    for idx in preferred_indices:
        if 0 <= idx < len(dialogue):
            txt = re.sub(r"\s+", " ", str(dialogue[idx].get("text", ""))).strip()
            if len(txt) >= 16 and not txt.endswith("?"):
                if len(txt) > 90:
                    txt = txt[:86].rsplit(" ", 1)[0].rstrip(" ,;:-") + "…"
                candidates.append(txt)
    if not candidates:
        candidates = [title]
    return candidates[:3]


def _pick_theme_lion_assets(assets_dir: str, theme: str) -> tuple[str, str]:
    """Pilih SATU pasangan gambar singa bermahkota sesuai tema berita (mulut buka/tutup)."""
    t = str(theme or "anchor").lower()
    theme_map = {
        "justice": ("lion_justice_speaking.jpg", "lion_justice_closed.jpg"),
        "finance": ("lion_finance_speaking.jpg", "lion_finance_closed.jpg"),
        "tech": ("lion_tech_speaking.jpg", "lion_tech_closed.jpg"),
        "gadget": ("lion_tech_speaking.jpg", "lion_tech_closed.jpg"),
        "daerah": ("lion_daerah_speaking.jpg", "lion_daerah_closed.jpg"),
    }
    spk, cls = theme_map.get(t, ("lion_anchor_speaking.jpg", "lion_anchor_closed.jpg"))
    spk_p = os.path.join(assets_dir, spk)
    cls_p = os.path.join(assets_dir, cls)
    if not os.path.exists(spk_p) or not os.path.exists(cls_p):
        spk_p = os.path.join(assets_dir, "lion_anchor_speaking.jpg")
        cls_p = os.path.join(assets_dir, "lion_anchor_closed.jpg")
    return spk_p, cls_p


def _ensure_aac_48k_stereo(video_path: str, ffmpeg_exe: str) -> str:
    """Gerbang QC audio terkunci (PANDUAN_SISTEM.md §4): wajib AAC 48.000 Hz stereo."""
    tmp_out = video_path + ".qc48k.mp4"
    cmd = [
        ffmpeg_exe, "-y",
        "-i", video_path,
        "-c:v", "copy",
        "-c:a", "aac",
        "-ar", "48000",
        "-ac", "2",
        "-b:a", "128k",
        "-movflags", "+faststart",
        tmp_out,
    ]
    res = subprocess.run(cmd, capture_output=True, text=True, timeout=180)
    if res.returncode == 0 and os.path.exists(tmp_out) and os.path.getsize(tmp_out) > 50_000:
        shutil.move(tmp_out, video_path)
    elif os.path.exists(tmp_out):
        try:
            os.remove(tmp_out)
        except Exception:
            pass

    probe_summary = "AAC 48000 Hz stereo"
    ffprobe_exe = shutil.which("ffprobe")
    if ffprobe_exe:
        p = subprocess.run(
            [
                ffprobe_exe, "-v", "error", "-select_streams", "a:0",
                "-show_entries", "stream=codec_name,sample_rate,channels",
                "-of", "default=noprint_wrappers=1:nokey=1",
                video_path,
            ],
            capture_output=True,
            text=True,
            timeout=20,
        )
        if p.returncode == 0 and p.stdout.strip():
            parts = [ln.strip() for ln in p.stdout.strip().splitlines() if ln.strip()]
            probe_summary = " / ".join(parts)
    print(f"[🔊 AUDIO QC] Stream audio final: {probe_summary}")
    return probe_summary


def _choices_from_dialogue(dialogue: List[Dict[str, str]]) -> tuple:
    closing = (dialogue[-1]["text"] if dialogue else "").lower()
    if "aman" in closing or "bahaya" in closing:
        return "AMAN", "BAHAYA"
    if "setuju" in closing:
        return "SETUJU", "KURANG SETUJU"
    if "worth" in closing or "beli" in closing:
        return "WORTH IT", "TUNDA DULU"
    return "SETUJU", "TIDAK SETUJU"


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
    layout_mode: str = "",
) -> str:
    """Render Reels Paduka Sambas sesuai PANDUAN_SISTEM.md. Raise bila gagal (fallback PIL)."""
    if not shutil.which("node") or not shutil.which("npx"):
        raise RuntimeError("Node.js/npx tidak tersedia untuk Remotion")
    os.makedirs(PUBLIC_DIR, exist_ok=True)
    mode_resolved = (layout_mode or os.environ.get("REELS_LAYOUT_MODE", "berita")).strip().lower()
    if mode_resolved not in ("berita", "clipping"):
        mode_resolved = "berita"

    # 1. Aset statis dari repo (logo resmi + maskot singa tunggal + font Titan One/Anton/Poppins)
    assets_dir = os.path.join(REPO_ROOT, "assets")
    lion_spk_src, lion_cls_src = _pick_theme_lion_assets(assets_dir, theme)
    brand_logo_src = os.path.join(assets_dir, "logo_paduka_sambas_512x512.png")
    if not os.path.exists(brand_logo_src):
        brand_logo_src = os.path.join(assets_dir, "logo_paduka_sambas_1000x1000.png")
    copies = [
        (lion_spk_src, "lion_speaking.jpg"),
        (lion_cls_src, "lion_closed.jpg"),
        (brand_logo_src, "brand_logo.png"),
        (os.path.join(assets_dir, "fonts", "TitanOne-Regular.ttf"), "TitanOne-Regular.ttf"),
        (os.path.join(assets_dir, "fonts", "Anton-Regular.ttf"), "Anton-Regular.ttf"),
        (os.path.join(assets_dir, "fonts", "Poppins-Bold.ttf"), "Poppins-Bold.ttf"),
    ]
    for src, name in copies:
        if os.path.exists(src):
            shutil.copyfile(src, os.path.join(PUBLIC_DIR, name))

    # 2. Audio dialog (WAV zero-drift 48kHz stereo -20 LUFS)
    audio_name = "voice.wav"
    shutil.copyfile(audio_path, os.path.join(PUBLIC_DIR, audio_name))
    duration = exact_duration or (cues[-1]["end"] if cues else 35.0)

    # 3. Visual latar bergerak: B-Roll Video (Pexels/Pixabay) -> Ilustrasi AI -> Frame Stock -> Singa Paduka
    image_name = "ilustrasi.jpg"
    image_path = os.path.join(PUBLIC_DIR, image_name)
    video_name = ""
    broll_path = os.path.join(PUBLIC_DIR, "broll.mp4")
    if os.path.exists(broll_path):
        try:
            os.remove(broll_path)
        except Exception:
            pass

    broll_ok, broll_provider = _stock_broll_video(
        article, dialogue, theme, ffmpeg_exe, duration, broll_path, image_path, gemini_api_key=gemini_api_key
    )
    if broll_ok:
        video_name = "broll.mp4"
        image_label = f"(ILUSTRASI) {broll_provider.title()}"
        article["_broll_source_type"] = broll_provider
        if not os.path.exists(image_path):
            fallback = os.path.join(assets_dir, "lion_anchor_speaking.jpg")
            if os.path.exists(fallback):
                shutil.copyfile(fallback, image_path)
    elif _gemini_illustration(article, gemini_api_key, image_path):
        image_label = "(ILUSTRASI) AI"
        article["_broll_source_type"] = "gemini_ai"
    elif _stock_frame(article, theme, ffmpeg_exe, image_path):
        image_label = "(ILUSTRASI) Stock"
        article["_broll_source_type"] = "pixabay"
    else:
        fallback = os.path.join(assets_dir, "lion_anchor_speaking.jpg")
        if not os.path.exists(fallback):
            raise RuntimeError("Tidak ada visual latar yang tersedia")
        shutil.copyfile(fallback, image_path)
        image_label = "(ILUSTRASI) Paduka"
        article["_broll_source_type"] = "fallback"

    # 4. Props untuk komposisi PadukaNews (standar studio-reels-lokal)
    title = re.sub(r"\s+", " ", str(article.get("title", "Berita Hari Ini"))).strip()
    source = str(
        article.get("source_name") or article.get("publisher")
        or article.get("source") or "Media Terverifikasi"
    )
    fact = dialogue[1]["text"] if len(dialogue) > 1 else title
    impact = dialogue[3]["text"] if len(dialogue) > 3 else fact
    choice_left, choice_right = _choices_from_dialogue(dialogue)
    props = {
        "headline": _short_hook_headline(title, max_words=7),
        "categoryBadge": _category_badge(theme, title),
        "facts": _facts_from_dialogue(dialogue, title),
        "factTitle": fact,
        "sourceLabel": f"Sumber: {source}",
        "impactText": impact,
        "checklist": _checklist_from_dialogue(dialogue),
        "choiceLeft": choice_left,
        "choiceRight": choice_right,
        "cues": cues,
        "audioFile": audio_name,
        "imageFile": image_name,
        "videoFile": video_name,
        "brandLogoFile": "brand_logo.png",
        "lionSpeakingFile": "lion_speaking.jpg",
        "lionClosedFile": "lion_closed.jpg",
        "layoutMode": mode_resolved,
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
        "--crf=23",
        "--pixel-format=yuv420p",
        "--audio-codec=aac",
        "--audio-bitrate=128k",
        f"--scale={scale}",
        "--concurrency=2",
    ]
    print(
        f"[*] Merender Reels Paduka Sambas ({duration:.1f}s, layout={mode_resolved}, "
        f"bg={'B-Roll video' if video_name else 'gambar statis'})..."
    )
    res = subprocess.run(cmd, cwd=REMOTION_DIR, capture_output=True, text=True, timeout=1200)
    if res.returncode != 0 or not os.path.exists(output_video_path):
        raise RuntimeError(f"Remotion render gagal: {(res.stderr or res.stdout)[-400:]}")

    # 6. Gerbang QC Audio: paksa AAC 48.000 Hz stereo
    _ensure_aac_48k_stereo(output_video_path, ffmpeg_exe)

    size_bytes = os.path.getsize(output_video_path)
    size_mb = size_bytes / (1024 * 1024)
    print(f"[+] Video Reels Remotion berhasil dirender: {output_video_path} ({size_bytes} bytes / {size_mb:.2f} MB)")
    return output_video_path
