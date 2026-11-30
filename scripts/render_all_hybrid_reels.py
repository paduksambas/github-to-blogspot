"""
Render All 6 Reels Themes into the Modern Hybrid Cinematic Anchor Standard:
1. 100% Full-bleed background footage (1080 x 1920 px) with Ken Burns slow zoom
2. Floating news anchor PiP in bottom-left corner with theme costume, rounded neon border & lip-sync
3. Kinetic dopamine karaoke subtitles in the center
4. Top broadcast alert headline bar
5. Footer debate trigger question & comment call-to-action
"""
import os
import sys
import shutil
import subprocess
from PIL import Image, ImageDraw, ImageOps
import imageio_ffmpeg

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, REPO_ROOT)

from scripts.facebook_reels_publisher import get_system_font

FFMPEG_EXE = imageio_ffmpeg.get_ffmpeg_exe()
W, H = 1080, 1920
FPS = 10
DURATION = 8.0
TOTAL_FRAMES = int(DURATION * FPS)

DOCS_DIR = os.path.join(REPO_ROOT, "docs")
ASSETS_DIR = os.path.join(REPO_ROOT, "assets")
IMAGES_DIR = os.path.join(REPO_ROOT, "posts", "images")

THEMES_SPEC = [
    {
        "key": "breaking",
        "badge_top": "🔴 LIVE REPORT • SAMBAS",
        "badge_bg": (220, 38, 38),
        "accent": (255, 215, 0),
        "headline": "ESKALASI GEOPOLITIK GLOBAL MEMANAS",
        "sub_badge": "LIPUTAN KHUSUS SIARAN DARURAT & VIRAL",
        "sub1": "PERTEMUAN DARURAT DIGELAR",
        "sub2": "KESEPAKATAN DAMAI DINANTI!",
        "lion_closed": "lion_anchor_closed.jpg",
        "lion_speaking": "lion_anchor_speaking.jpg",
        "anchor_badge": "🎙️ ANCHOR BREAKING NEWS",
        "q1": "Bagaimana menurut Anda?",
        "q2": "Apakah perdamaian tercapai?",
        "bg_img": "raw_2026-11-28-dinamika-diplomatik-perang-ukraina-ketegasan-intel.jpg",
        "audio": "preview_voice_breaking.mp3"
    },
    {
        "key": "finance",
        "badge_top": "📈 EKONOMI & PASAR • KALBAR",
        "badge_bg": (16, 185, 129),
        "accent": (0, 220, 255),
        "headline": "LONJAKAN INVESTASI & PASAR MODAL",
        "sub_badge": "ANALISIS PASAR, FINANSIAL & PELUANG CUAN",
        "sub1": "PELUANG CUAN SEKTOR RIIL",
        "sub2": "CATAT ANGKA & TREN AKHIR TAHUN!",
        "lion_closed": "lion_finance_closed.jpg",
        "lion_speaking": "lion_finance_speaking.jpg",
        "anchor_badge": "📈 ANCHOR ANALIS PASAR",
        "q1": "Bagaimana menurut Anda?",
        "q2": "Siap ambil peluang investasi ini?",
        "bg_img": "clean_skyscrapers.jpg",
        "audio": "preview_voice_finance.mp3"
    },
    {
        "key": "justice",
        "badge_top": "⚖️ HUKUM & KRIMINAL • SAMBAS",
        "badge_bg": (220, 38, 38),
        "accent": (245, 158, 11),
        "headline": "SIDANG TIPIDKOR KETUK VONIS TEGAS",
        "sub_badge": "INVESTIGASI HUKUM, KPK & PENEGAKAN KEADILAN",
        "sub1": "TAK ADA RUANG KOMPROMI",
        "sub2": "KAWAL TUNTAS PENEGAKAN HUKUM!",
        "lion_closed": "lion_justice_closed.jpg",
        "lion_speaking": "lion_justice_speaking.jpg",
        "anchor_badge": "⚖️ REPORTER INVESTIGASI",
        "q1": "Bagaimana menurut Anda?",
        "q2": "Setujukah vonis diperberat?",
        "bg_img": "clean_2026-11-26-bupati-kupang-yosef-lede-resmi-ditahan-usai-jadi-t.jpg",
        "audio": "preview_voice_justice.mp3"
    },
    {
        "key": "daerah",
        "badge_top": "🌴 BUDAYA & DAERAH • SAMBAS",
        "badge_bg": (16, 185, 129),
        "accent": (250, 204, 21),
        "headline": "POTENSI HILIRISASI SENTRA JERUK SAMBAS",
        "sub_badge": "KHAZANAH KABAR SAMBAS & KEARIFAN LOKAL",
        "sub1": "SENTRA JERUK TEMBUS PASAR",
        "sub2": "BANGGA HASIL BUMI SAMBAS!",
        "lion_closed": "lion_daerah_closed.jpg",
        "lion_speaking": "lion_daerah_speaking.jpg",
        "anchor_badge": "🌴 DUTA KABAR SAMBAS",
        "q1": "Ape kabar Urang Sambas?",
        "q2": "Bangga dengan kemajuan daerah?",
        "bg_img": "2026-11-29-peluang-hilirisasi-pertanian-dan-sentra-jeruk-sambas-menuju-pasar.jpg",
        "audio": "preview_voice_daerah.mp3"
    },
    {
        "key": "tech",
        "badge_top": "🤖 SAINS & TEKNO • MASA DEPAN",
        "badge_bg": (139, 92, 246),
        "accent": (6, 182, 212),
        "headline": "TEROBOSAN CERDAS KECERDASAN BUATAN",
        "sub_badge": "TRANSFORMASI DIGITAL & RISET MASA DEPAN",
        "sub1": "DIGITALISASI ERA MODERN",
        "sub2": "SAMBUT TEKNOLOGI MASA DEPAN!",
        "lion_closed": "lion_tech_closed.jpg",
        "lion_speaking": "lion_tech_speaking.jpg",
        "anchor_badge": "🤖 PRESENTER SAINS & AI",
        "q1": "Bagaimana menurut Anda?",
        "q2": "Apakah AI mempermudah hidup Anda?",
        "bg_img": "sample_banner_16_9_test.jpg",
        "audio": "preview_voice_tech.mp3"
    },
    {
        "key": "countryball",
        "badge_top": "🇮🇩 KABAR NUSANTARA • INDONESIA",
        "badge_bg": (220, 38, 38),
        "accent": (255, 255, 255),
        "headline": "KARYA INOVASI ANAK BANGSA MENDUNIA",
        "sub_badge": "SOROTAN SPESIAL EDUKASI NUSANTARA 3D",
        "sub1": "TRANSFORMASI KARYA BANGSA",
        "sub2": "INDONESIA MAJU & BERDAULAT!",
        "lion_closed": "countryball_indo_closed.jpg",
        "lion_speaking": "countryball_indo_speaking.jpg",
        "anchor_badge": "🇮🇩 COUNTRYBALL 3D INDONESIA",
        "q1": "Bagaimana menurut kamu?",
        "q2": "Bangga dengan karya anak bangsa?",
        "bg_img": "2026-11-26-kepanikan-penumpang-saat-lrt-jabodebek-mogok-di-ja.jpg",
        "audio": "preview_voice_countryball.mp3"
    }
]


def render_single_hybrid_theme(spec):
    key = spec["key"]
    print(f"\n[+] Merender Hybrid Cinematic Reels: {key.upper()}...")

    # Load Background Image
    bg_file = os.path.join(IMAGES_DIR, spec["bg_img"])
    if os.path.exists(bg_file):
        bg_raw = Image.open(bg_file).convert("RGB")
    else:
        bg_raw = Image.new("RGB", (W, H), (15, 23, 42))
    p_base = ImageOps.fit(bg_raw, (W, H), method=Image.Resampling.LANCZOS)

    # Load Presenter Assets
    lion_size = (360, 360)
    lion_pos_x = 45
    lion_pos_y = 1420

    speak_path = os.path.join(ASSETS_DIR, spec["lion_speaking"])
    close_path = os.path.join(ASSETS_DIR, spec["lion_closed"])

    lion_speaking = Image.open(speak_path).convert("RGB").resize(lion_size, Image.Resampling.LANCZOS) if os.path.exists(speak_path) else Image.new("RGB", lion_size, (35, 45, 65))
    lion_closed = Image.open(close_path).convert("RGB").resize(lion_size, Image.Resampling.LANCZOS) if os.path.exists(close_path) else lion_speaking

    lion_mask = Image.new("L", lion_size, 0)
    mask_draw = ImageDraw.Draw(lion_mask)
    mask_draw.rounded_rectangle([0, 0, lion_size[0], lion_size[1]], radius=45, fill=255)

    tmp_dir = os.path.join(REPO_ROOT, f"temp_frames_{key}")
    if os.path.exists(tmp_dir):
        shutil.rmtree(tmp_dir)
    os.makedirs(tmp_dir, exist_ok=True)

    f_impact_l = get_system_font("impact", 38)
    f_sub = get_system_font("impact", 50)
    f_src = get_system_font("bold", 18)
    f_q = get_system_font("bold", 28)
    f_call = get_system_font("bold", 22)
    f_cta = get_system_font("impact", 32)
    f_b = get_system_font("bold", 15)

    accent = spec["accent"]
    badge_bg = spec["badge_bg"]

    for i in range(TOTAL_FRAMES):
        t = i / float(FPS)
        # Ken Burns Zoom (1.0 -> 1.05)
        zoom = 1.0 + (t / DURATION) * 0.05
        cw, ch = int(W / zoom), int(H / zoom)
        cx, cy = (W - cw) // 2, (H - ch) // 2
        frame = p_base.crop((cx, cy, cx + cw, cy + ch)).resize((W, H), Image.Resampling.BILINEAR)
        draw = ImageDraw.Draw(frame)

        # 1. Vignettes (Top 240px & Bottom 560px)
        top_overlay = Image.new("RGBA", (W, 240), (8, 12, 22, 220))
        frame.paste(top_overlay, (0, 0), top_overlay)
        draw.line([(0, 240), (W, 240)], fill=accent, width=4)

        bottom_overlay = Image.new("RGBA", (W, 560), (6, 10, 18, 210))
        frame.paste(bottom_overlay, (0, 1360), bottom_overlay)

        # 2. Top Header Pills
        draw.rounded_rectangle([35, 25, 360, 68], radius=22, fill=badge_bg, outline=(255, 255, 255), width=2)
        draw.text((55, 32), spec["badge_top"], font=get_system_font("bold", 20), fill=(255, 255, 255))

        draw.rounded_rectangle([W - 300, 25, W - 35, 68], radius=22, fill=(15, 23, 42), outline=accent, width=2)
        draw.text((W - 280, 33), "PADUKA SAMBAS", font=get_system_font("bold", 20), fill=accent)

        # Mega Headline
        tl = spec["headline"]
        tw = f_impact_l.getbbox(tl)[2] - f_impact_l.getbbox(tl)[0]
        draw.text(((W - tw)//2 + 2, 92), tl, font=f_impact_l, fill=(0, 0, 0))
        draw.text(((W - tw)//2, 90), tl, font=f_impact_l, fill=(255, 255, 255))

        # Sub-badge Pill
        src_label = spec["sub_badge"]
        sw = f_src.getbbox(src_label)[2] - f_src.getbbox(src_label)[0]
        sx = (W - sw - 28) // 2
        draw.rounded_rectangle([sx, 165, sx + sw + 28, 210], radius=12, fill=(15, 23, 42), outline=accent, width=2)
        draw.text((sx + 14, 174), src_label, font=f_src, fill=accent)

        # 3. Dynamic Dopamine Subtitles
        s1 = spec["sub1"]
        s2 = spec["sub2"]
        for text, y_pos in [(s1, 980), (s2, 1055)]:
            sub_w = f_sub.getbbox(text)[2] - f_sub.getbbox(text)[0]
            sub_x = (W - sub_w) // 2
            draw.rounded_rectangle([sub_x - 18, y_pos - 6, sub_x + sub_w + 18, y_pos + 60], radius=14, fill=(0, 0, 0, 185))
            draw.text((sub_x + 3, y_pos + 3), text, font=f_sub, fill=(0, 0, 0))
            draw.text((sub_x, y_pos), text, font=f_sub, fill=(255, 240, 0))

        # 4. Floating News Anchor PiP (Bottom-Left)
        lion_current = lion_speaking if (i % 4 < 2) else lion_closed
        draw.rounded_rectangle([lion_pos_x - 5, lion_pos_y - 5, lion_pos_x + lion_size[0] + 5, lion_pos_y + lion_size[1] + 5], radius=50, outline=accent, width=5)
        frame.paste(lion_current, (lion_pos_x, lion_pos_y), lion_mask)

        # Anchor Badge at Chest
        bx = lion_pos_x + (lion_size[0] - 270) // 2
        by = lion_pos_y + lion_size[1] - 42
        draw.rounded_rectangle([bx, by, bx + 270, by + 34], radius=10, fill=(15, 23, 42), outline=accent, width=2)
        draw.text((bx + 12, by + 8), spec["anchor_badge"], font=f_b, fill=(255, 255, 255))

        # 5. Debate Trigger Footer (Right of Presenter)
        draw.text((435, 1480), spec["q1"], font=f_q, fill=(255, 255, 255))
        draw.text((435, 1525), spec["q2"], font=f_q, fill=accent)
        draw.text((435, 1585), "💬 Bagikan pendapat Anda di komentar!", font=f_call, fill=(203, 213, 225))

        # Bottom Interaction Callout
        draw.rectangle([0, 1820, W, 1920], fill=(220, 38, 38))
        draw.line([(0, 1820), (W, 1820)], fill=accent, width=3)
        cta_text = "TULIS PENDAPAT ANDA DI KOLOM KOMENTAR!"
        cw = f_cta.getbbox(cta_text)[2] - f_cta.getbbox(cta_text)[0]
        draw.text(((W - cw) // 2, 1845), cta_text, font=f_cta, fill=(255, 255, 255))

        # Save Frame
        frame.save(f"{tmp_dir}/f_{i:04d}.jpg", "JPEG", quality=85)

        # Save First Frame as High-Res Poster
        if i == 0:
            poster_path = os.path.join(DOCS_DIR, f"preview_reels_{key}.jpg")
            frame.save(poster_path, "JPEG", quality=95)
            print(f"  [OK] Poster saved: {poster_path}")

    # Encode with FFmpeg
    audio_path = os.path.join(DOCS_DIR, spec["audio"])
    out_mp4 = os.path.join(DOCS_DIR, f"preview_reels_{key}.mp4")

    cmd = [
        FFMPEG_EXE, "-y",
        "-framerate", str(FPS),
        "-i", f"{tmp_dir}/f_%04d.jpg",
        "-i", audio_path,
        "-c:v", "libx264", "-crf", "26", "-preset", "veryfast",
        "-pix_fmt", "yuv420p",
        "-c:a", "aac", "-b:a", "64k",
        "-shortest",
        out_mp4
    ]
    subprocess.run(cmd, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    shutil.rmtree(tmp_dir)
    print(f"  [OK] Video created: {out_mp4} ({os.path.getsize(out_mp4)} bytes)")


def main():
    print("=== UNIFYING ALL 6 REELS THEMES TO HYBRID CINEMATIC STANDARD ===")
    for spec in THEMES_SPEC:
        render_single_hybrid_theme(spec)

    # Also keep preview_hybrid_cinematic_reels.jpg & mp4 as default alias to breaking
    shutil.copyfile(os.path.join(DOCS_DIR, "preview_reels_breaking.jpg"), os.path.join(DOCS_DIR, "preview_hybrid_cinematic_reels.jpg"))
    shutil.copyfile(os.path.join(DOCS_DIR, "preview_reels_breaking.mp4"), os.path.join(DOCS_DIR, "preview_hybrid_cinematic_reels.mp4"))
    print("\n[SUCCESS] All 6 Themes rendered into 100% Hybrid Cinematic standard!")


if __name__ == "__main__":
    main()
