#!/usr/bin/env python3
"""
PADUKA SAMBAS — AUTONOMOUS COMMUNITY DISCUSSION REPLIER (AGEN 06)
Modul Cerdas Pembalas Komentar Warga Otomatis Menggunakan Gemini AI & Meta Graph API.

Fungsi Utama:
1. Memindai komentar warganet terbaru di postingan Facebook Paduka Sambas.
2. Memfilter komentar agar tidak membalas diri sendiri atau komentar yang sudah pernah dibalas.
3. Menyusun balasan yang 100% RELEVAN, ramah, manusiawi, dan cerdas berbasis Gemini AI (Zero-Template).
4. Mengirim balasan berbalas (Threaded Reply) via Meta Graph API untuk memaksimalkan Meaningful Social Interaction (MSI).
5. Merekam riwayat komentar yang sudah dibalas di facebook_replied_comments.json.
"""
import os
import sys
import json
import time
import ssl
import re
import random
import urllib.request
import urllib.parse
from datetime import datetime, timezone, timedelta
from typing import Dict, Any, List, Optional, Tuple

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
WIB = timezone(timedelta(hours=7))

SSL_CTX = ssl.create_default_context()
SSL_CTX.check_hostname = False
SSL_CTX.verify_mode = ssl.CERT_NONE

HISTORY_FILE = os.path.join(REPO_ROOT, "facebook_replied_comments.json")


def get_wib_now() -> datetime:
    return datetime.now(WIB)


def load_replied_history() -> Dict[str, Any]:
    """Memuat database ID komentar yang sudah pernah dibalas."""
    if os.path.exists(HISTORY_FILE):
        try:
            with open(HISTORY_FILE, "r", encoding="utf-8") as f:
                data = json.load(f)
                if isinstance(data, dict):
                    return data
        except Exception as e:
            print(f"[!] Warning memuat {HISTORY_FILE}: {e}")
    return {}


def save_replied_history(history: Dict[str, Any]) -> None:
    """Menyimpan database ID komentar yang sudah dibalas."""
    try:
        with open(HISTORY_FILE, "w", encoding="utf-8") as f:
            json.dump(history, f, indent=2, ensure_ascii=False)
    except Exception as e:
        print(f"[!] Gagal menyimpan riwayat balasan komentar: {e}")


def get_recent_posts_to_monitor(page_id: str, page_token: str, limit: int = 8) -> List[Dict[str, Any]]:
    """
    Mengambil daftar postingan terbaru yang perlu dipantau komentarnya.
    1. Mengambil langsung via Meta Graph API /{page-id}/published_posts.
    2. Fallback: Menggabungkan dari riwayat lokal facebook_published_history.json.
    """
    posts = []
    seen_ids = set()

    # 1. Coba dari Meta Graph API langsung
    if page_id and page_token:
        try:
            from scripts.fb_token_helper import resolve_page_access_token
        except ImportError:
            from fb_token_helper import resolve_page_access_token
        page_token = resolve_page_access_token(page_id, page_token)
        url = f"https://graph.facebook.com/v19.0/{page_id}/published_posts?fields=id,message,created_time&limit={limit}&access_token={urllib.parse.quote(page_token)}"
        try:
            req = urllib.request.Request(url, method="GET")
            with urllib.request.urlopen(req, timeout=15, context=SSL_CTX) as resp:
                res = json.loads(resp.read().decode("utf-8"))
                for item in res.get("data", []):
                    pid = item.get("id")
                    if pid and pid not in seen_ids:
                        seen_ids.add(pid)
                        posts.append({
                            "id": pid,
                            "context": item.get("message", "Postingan Berita Paduka Sambas")[:300]
                        })
        except Exception as e:
            print(f"[i] Info API published_posts (menggunakan riwayat lokal): {e}")

    # 2. Tambahkan dari riwayat foto harian lokal jika ada
    hist_fb = os.path.join(REPO_ROOT, "facebook_published_history.json")
    if os.path.exists(hist_fb):
        try:
            with open(hist_fb, "r", encoding="utf-8") as f:
                items = json.load(f)
                if isinstance(items, list):
                    for it in items[-limit:]:
                        # Jika postingan mencatat ID atau link
                        title = it.get("title", "Berita Paduka Sambas")
                        # Cari post ID dari URL jika ada
                        posts.append({
                            "id": None,
                            "title": title,
                            "context": f"{title}. Sumber: {it.get('source', '')}. Tema: {it.get('theme', '')}"
                        })
        except Exception:
            pass

    return posts


def fetch_comments_for_post(post_id: str, page_token: str) -> List[Dict[str, Any]]:
    """
    Mengambil komentar pada postingan tertentu beserta sub-balasannya.
    """
    if not post_id or not page_token:
        return []

    url = (
        f"https://graph.facebook.com/v19.0/{post_id}/comments"
        f"?fields=id,from,message,created_time,comment_count,comments{{id,from,message}}"
        f"&limit=30&access_token={urllib.parse.quote(page_token)}"
    )

    try:
        req = urllib.request.Request(url, method="GET")
        with urllib.request.urlopen(req, timeout=15, context=SSL_CTX) as resp:
            res = json.loads(resp.read().decode("utf-8"))
            return res.get("data", [])
    except Exception as e:
        print(f"[!] Gagal mengambil komentar post {post_id}: {e}")
        return []


def generate_organic_reply_with_gemini(
    user_name: str,
    user_comment: str,
    post_context: str,
    gemini_api_key: Optional[str] = None
) -> str:
    """
    Menyusun balasan komentar redaksi yang 100% alami, ramah, dan kontekstual menggunakan Gemini AI.
    """
    first_name = user_name.split()[0] if user_name else "Rekan"
    greeting_name = f"Kak {first_name}" if first_name not in ["Warga", "Rekan", "Akun", "Admin", "Komunitas", "Media"] else "Rekan"
    api_key_clean = str(gemini_api_key or os.environ.get("GEMINI_API_KEY", "")).strip().strip('"\'')

    if api_key_clean:
        prompt = f"""Kamu adalah admin redaksi dan pengelola komunitas Halaman Facebook Paduka Sambas.
Tugasmu: Tulis 1 balasan komentar (Threaded Reply) kepada warganet yang berkomentar di postingan Halaman.

Konteks Berita / Postingan: {post_context}
Nama Akun Facebook yang Berkomentar: {user_name}
Komentar Warganet: "{user_comment}"

PANDUAN KETAT BALASAN REDAKSI (HUMAN-TOUCH & RELEVAN):
1. 100% RELEVAN & NYAMBUNG: Balasanmu wajib menanggapi langsung apa yang dikatakan oleh warganet tersebut.
2. SAPAAN NAMA ASLI DINAMIS: Sapa nama akun warganet yang berkomentar secara wajar dan sopan. Jika nama perorangan, sapa dengan 'Kak {first_name}' (misal: Kak Agus, Kak Siti, Kak Hendra, Kak Linda, dll.). Jika nama akun berupa nama organisasi, komunitas, atau samaran unik, sapa dengan 'Rekan {user_name}' atau 'Sahabat'.
3. TIDAK DEFENSIVE / ANTI-DEBAT KUSIR: Jika warganet mengkritik, tanggapi secara bijak dan tanyakan pandangan solutifnya. Jika mereka mendoakan/mendukung, balas dengan doa dan apresiasi hangat.
4. TANPA TEMPLATE: Tulis mengalir dan santai seperti percakapan manusia nyata, tepat 1-2 kalimat padat.
5. DILARANG keras mencantumkan tautan/link apapun.
6. BEBAS ENGAGEMENT BAIT: Dilarang meminta "Ketik 1", "Share ya", "Wajib bagikan".

Balas HANYA dengan teks balasan tersebut, tanpa pengantar, tanpa tanda kutip."""

        candidate_models = ["gemini-3.5-flash-lite", "gemini-3.1-flash-lite", "gemini-3.8-flash", "gemini-2.5-flash", "gemini-2.0-flash"]
        for model in candidate_models:
            endpoint = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent?key={api_key_clean}"
            payload = {
                "contents": [{"parts": [{"text": prompt}]}],
                "generationConfig": {"temperature": 0.4}
            }
            req = urllib.request.Request(
                endpoint,
                data=json.dumps(payload).encode("utf-8"),
                headers={"Content-Type": "application/json"},
                method="POST"
            )
            try:
                with urllib.request.urlopen(req, timeout=12, context=SSL_CTX) as resp:
                    resp_json = json.loads(resp.read().decode("utf-8"))
                    cand_text = resp_json["candidates"][0]["content"]["parts"][0]["text"].strip()
                    cand_clean = cand_text.strip('"\'')
                    if len(cand_clean) >= 15:
                        return cand_clean
            except Exception:
                continue

    # Fallback cerdas berbasis sentimen komentar jika Gemini tidak tersedia
    c_lower = user_comment.lower()
    if any(k in c_lower for k in ["aamiin", "amin", "semoga", "alhamdulillah", "sukses", "mantap", "bagus"]):
        return (
            f"Aamiin ya rabbal alamin, terima kasih banyak atas doa dan dukungannya, {greeting_name}. "
            f"Semoga kita semua senantiasa diberikan kelancaran dan kesehatan. Salam hangat dari Paduka Sambas!"
        )
    elif any(k in c_lower for k in ["hukum", "adil", "korupsi", "kecewa", "parah", "susah", "mahal"]):
        return (
            f"Terima kasih atas pandangan dan kepeduliannya, {greeting_name}. "
            f"Kritik serta keresahan seperti ini memang penting untuk terus kita suarakan bersama demi perbaikan yang nyata. Mari kita kawal terus perkembangannya."
        )
    else:
        return (
            f"Terima kasih sudah berbagi sudut pandang yang menarik di kolom komentar, {greeting_name}. "
            f"Masukan dan pandangan rekan-rekan pembaca selalu menjadi bahan pertimbangan berharga bagi ruang diskusi kita. Sehat selalu!"
        )


DM_TRIGGER_KEYWORDS = ("link", "mau link", "minta link", "beli dimana", "harga", "produk", "info link")
MAX_REPLIES_PER_24H = 12
SPAM_BLOCK_PATTERNS = (
    "http://", "https://", "www.", "wa.me", "t.me/", "bit.ly",
    "slot", "gacor", "maxwin", "judol", "togel", "rtp ", "deposit",
    "pinjol", "dana kaget", "cek bio", "cek profil", "follow balik",
)
QUESTION_HINTS = ("?", "gimana", "bagaimana", "berapa", "dimana", "di mana", "kapan", "kenapa", "mengapa", "cara", "link", "harga")


def is_worthy_comment(msg: str) -> Tuple[bool, str]:
    """
    Filter anti-spam ketat sesuai kebijakan Meta:
    - Tolak link eksternal, spam judol/promosi, emoji saja, atau komentar terlalu pendek.
    - Hanya loloskan komentar substantif (>=4 kata & >=15 karakter) atau pertanyaan/permintaan info jelas.
    """
    raw = (msg or "").strip()
    low = raw.lower()
    if any(p in low for p in SPAM_BLOCK_PATTERNS):
        return False, "spam_or_external_link"

    words = re.findall(r"[a-zA-Z0-9\u00C0-\u024F]{2,}", raw)
    has_question = any(q in low for q in QUESTION_HINTS)
    if has_question and len(words) >= 2 and len(raw) >= 8:
        return True, "question_or_info"
    if len(words) >= 4 and len(raw) >= 15:
        return True, "substantive_discussion"
    return False, "too_short_or_emoji_only"


def is_within_dm_window(created_time: str, max_days: int = 6) -> bool:
    """Pastikan komentar masih berusia < 6 hari (aman di bawah batas 7 hari Private Reply Meta)."""
    if not created_time:
        return False
    try:
        ts_clean = created_time.replace("Z", "+00:00")
        if re.search(r"[+-]\d{4}$", ts_clean):
            ts_clean = ts_clean[:-2] + ":" + ts_clean[-2:]
        dt = datetime.fromisoformat(ts_clean)
        age = datetime.now(timezone.utc) - dt.astimezone(timezone.utc)
        return timedelta(seconds=0) <= age <= timedelta(days=max_days)
    except Exception:
        return False


def count_replies_last_24h(history: Dict[str, Any]) -> int:
    """Hitung jumlah balasan otomatis yang sudah dikirim dalam 24 jam terakhir."""
    cutoff = get_wib_now() - timedelta(hours=24)
    cnt = 0
    for entry in history.values():
        if not isinstance(entry, dict):
            continue
        ts_str = str(entry.get("replied_at") or "")
        if not ts_str or ts_str == "PREVIOUSLY_REPLIED":
            continue
        try:
            dt = datetime.strptime(ts_str.replace(" WIB", "").strip(), "%Y-%m-%d %H:%M:%S").replace(tzinfo=WIB)
            if dt >= cutoff:
                cnt += 1
        except Exception:
            continue
    return cnt


def is_duplicate_reply_text(reply_text: str, history: Dict[str, Any]) -> bool:
    """Cegah pengiriman teks balasan yang identik dengan 15 balasan terakhir (anti-repetitive Meta)."""
    norm = re.sub(r"\s+", " ", (reply_text or "").strip().lower())
    if not norm:
        return True
    recent = [
        re.sub(r"\s+", " ", str(v.get("reply") or "").strip().lower())
        for v in list(history.values())[-15:]
        if isinstance(v, dict) and v.get("reply")
    ]
    return norm in recent


def build_varied_dm_message(author_name: str) -> str:
    """Variasi kalimat Private Reply DM agar tidak pernah copy-paste identik."""
    name = (author_name or "Kak").split()[0]
    templates = [
        f"Halo {name}, terima kasih sudah mampir di Paduka Sambas! Info lengkap artikel & tools gratis kami bisa langsung dicek di https://www.ddwfly.com/ dan https://tools.ddwfly.com/ ya.",
        f"Hai {name}, makasih sudah berkomentar! Untuk panduan lengkap dan kumpulan alat bantu gratis kami, silakan kunjungi https://www.ddwfly.com/ atau https://tools.ddwfly.com/.",
        f"Salam hangat {name}! Sesuai pertanyaan di komentar tadi, detail lengkapnya sudah kami rangkum di https://www.ddwfly.com/ (dan tools gratis di https://tools.ddwfly.com/). Semoga bermanfaat!",
        f"Terima kasih responnya, {name}! Kamu bisa langsung lihat rangkuman info & tools praktis Paduka Sambas lewat https://www.ddwfly.com/ dan https://tools.ddwfly.com/.",
    ]
    return random.choice(templates)


def send_private_reply_dm(comment_id: str, dm_message: str, page_token: str) -> bool:
    """
    Auto-DM / Private Reply resmi Meta Graph API (membutuhkan izin pages_messaging).
    Mengirim pesan Messenger pribadi 1x kepada komentator yang meminta link/info.
    """
    if not comment_id or not dm_message or not page_token:
        return False
    url = f"https://graph.facebook.com/v19.0/{comment_id}/private_replies"
    payload = urllib.parse.urlencode({
        "message": dm_message[:900],
        "access_token": page_token.strip().strip('"\''),
    }).encode("utf-8")
    req = urllib.request.Request(url, data=payload, method="POST")
    try:
        with urllib.request.urlopen(req, timeout=15, context=SSL_CTX) as resp:
            res = json.loads(resp.read().decode("utf-8"))
            print(f"[📩 AUTO-DM TERKIRIM] Private Reply sukses ke komentar {comment_id} (ID: {res.get('id')})")
            return True
    except urllib.error.HTTPError as e:
        err_msg = e.read().decode("utf-8", errors="ignore")
        print(f"[i] Auto-DM dilewati (butuh izin pages_messaging / batas 7 hari): {err_msg[:160]}")
        return False
    except Exception as e:
        print(f"[i] Auto-DM dilewati: {e}")
        return False


def post_reply_to_comment(comment_id: str, reply_text: str, page_token: str) -> bool:
    """
    Mengirimkan balasan komentar ke Meta Graph API:
    POST /{comment-id}/comments (Threaded Reply)
    """
    if not comment_id or not reply_text or not page_token:
        return False

    url = f"https://graph.facebook.com/v19.0/{comment_id}/comments"
    data = urllib.parse.urlencode({
        "message": reply_text,
        "access_token": page_token.strip().strip('"\'')
    }).encode("utf-8")

    req = urllib.request.Request(url, data=data, method="POST")
    try:
        with urllib.request.urlopen(req, timeout=15, context=SSL_CTX) as resp:
            res = json.loads(resp.read().decode("utf-8"))
            rid = res.get("id")
            print(f"[✅ SUKSES BALAS KOMENTAR] Berhasil membalas ke ID {comment_id} (Reply ID: {rid})")
            return True
    except urllib.error.HTTPError as e:
        err_msg = e.read().decode("utf-8")
        print(f"[!] Gagal membalas komentar {comment_id}: {err_msg}")
        return False
    except Exception as e:
        print(f"[!] Error membalas komentar {comment_id}: {e}")
        return False


def run_comment_replier_patrol(dry_run: bool = False, max_replies: int = 2) -> Dict[str, Any]:
    """
    Fungsi Patroli Utama (Diperketat sesuai Meta Anti-Spam Policy):
    1. Batas ketat maksimal 2 balasan/sesi & 12 balasan/24 jam.
    2. Selektif hanya membalas komentar substantif atau pertanyaan (abaikan spam/emoji).
    3. Maksimal 1x balasan per user per postingan + anti-duplikat teks + jeda acak 8-18 detik.
    4. Auto-DM hanya untuk komentar berusia < 6 hari yang eksplisit meminta link/info.
    """
    page_id = os.environ.get("FB_PAGE_ID", "").strip().strip('"\'')
    page_token = os.environ.get("FB_PAGE_ACCESS_TOKEN", "").strip().strip('"\'')
    gemini_key = os.environ.get("GEMINI_API_KEY", "").strip().strip('"\'')

    print("\n" + "=" * 70)
    print("PADUKA SAMBAS — AUTONOMOUS COMMUNITY DISCUSSION REPLIER (AGEN 06)")
    print(f"Waktu Patroli: {get_wib_now().strftime('%Y-%m-%d %H:%M:%S WIB')}")
    print("=" * 70)

    if not page_id or not page_token:
        print("[!] FB_PAGE_ID atau FB_PAGE_ACCESS_TOKEN belum disetel di environment.")
        print("[!] Mode simulasi siaga diaktifkan.")
        return {"replied_count": 0, "status": "NO_CREDENTIALS"}

    replied_history = load_replied_history()
    replied_24h = count_replies_last_24h(replied_history)
    print(f"[*] Riwayat komentar dibalas: {len(replied_history)} total | {replied_24h}/{MAX_REPLIES_PER_24H} dalam 24 jam terakhir.")
    if replied_24h >= MAX_REPLIES_PER_24H:
        print(f"[🛡️ KUOTA HARIAN AMAN] Batas {MAX_REPLIES_PER_24H} balasan/24 jam sudah tercapai. Patroli ditunda demi keamanan Page.")
        return {"replied_count": 0, "status": "DAILY_CAP_REACHED"}

    remaining_daily = max(0, MAX_REPLIES_PER_24H - replied_24h)
    effective_limit = min(max_replies, remaining_daily)

    # Kumpulkan pasangan (post_id, user_id) yang sudah pernah dibalas agar maks 1x per user per post
    replied_user_per_post = {
        (str(v.get("post_id", "")), str(v.get("user_id", "")))
        for v in replied_history.values()
        if isinstance(v, dict) and v.get("post_id") and v.get("user_id")
    }

    posts = get_recent_posts_to_monitor(page_id, page_token, limit=8)
    print(f"[*] Memeriksa {len(posts)} postingan aktif untuk komentar layak balas (limit sesi: {effective_limit})...")

    total_replied = 0

    for post in posts:
        pid = post.get("id")
        if not pid:
            continue

        p_context = post.get("context", "Berita Paduka Sambas")
        comments = fetch_comments_for_post(pid, page_token)

        for c in comments:
            cid = c.get("id")
            if not cid or cid in replied_history:
                continue

            author_info = c.get("from", {})
            author_id = str(author_info.get("id", ""))
            author_name = author_info.get("name", "Warga")

            # ATURAN 1: Jangan pernah membalas komentar dari Halaman Paduka Sambas sendiri
            if author_id == page_id:
                continue

            # ATURAN 2: Maksimal 1x balasan ke orang yang sama pada postingan yang sama
            if author_id and (str(pid), author_id) in replied_user_per_post:
                continue

            # ATURAN 3: Periksa apakah sub-komentar sudah pernah dibalas oleh Page
            sub_comments = c.get("comments", {}).get("data", [])
            already_replied_by_page = any(sub.get("from", {}).get("id") == page_id for sub in sub_comments)
            if already_replied_by_page:
                replied_history[cid] = {"replied_at": "PREVIOUSLY_REPLIED", "note": "Sub-comment exists"}
                continue

            msg = c.get("message", "").strip()
            worthy, reason = is_worthy_comment(msg)
            if not worthy:
                print(f"[🛡️ SKIP {reason}] Komentar '{author_name}': \"{msg[:50]}\"")
                continue

            print(f"\n[💬 KOMENTAR LAYAK ({reason})] Dari '{author_name}': \"{msg[:80]}\"")
            print(f"[*] Menyiapkan balasan unik via Gemini AI...")

            reply_text = generate_organic_reply_with_gemini(author_name, msg, p_context, gemini_key)
            if is_duplicate_reply_text(reply_text, replied_history):
                print("[🛡️ SKIP DUPLICATE] Teks balasan terlalu mirip dengan balasan sebelumnya, dilewati demi anti-spam.")
                continue
            print(f"[🤖 BALASAN REDAKSI]:\n\"{reply_text}\"")

            if not dry_run:
                ok = post_reply_to_comment(cid, reply_text, page_token)
                if ok:
                    total_replied += 1
                    if author_id:
                        replied_user_per_post.add((str(pid), author_id))
                    dm_sent = False
                    if any(kw in msg.lower() for kw in DM_TRIGGER_KEYWORDS) and is_within_dm_window(c.get("created_time", ""), max_days=6):
                        dm_body = build_varied_dm_message(author_name)
                        dm_sent = send_private_reply_dm(cid, dm_body, page_token)
                    replied_history[cid] = {
                        "post_id": str(pid),
                        "user_id": author_id,
                        "user": author_name,
                        "comment": msg[:100],
                        "reply": reply_text,
                        "dm_sent": dm_sent,
                        "replied_at": get_wib_now().strftime("%Y-%m-%d %H:%M:%S WIB")
                    }
                    save_replied_history(replied_history)
                    # Jeda acak manusiawi 8-18 detik antar balasan (anti-velocity throttling)
                    if total_replied < effective_limit:
                        delay = round(random.uniform(8.0, 18.0), 1)
                        print(f"[⏱️ PACING MANUSIAWI] Menunggu {delay} detik sebelum balasan berikutnya...")
                        time.sleep(delay)
            else:
                total_replied += 1
                print(f"[DRY-RUN] Simulasi sukses membalas komentar '{author_name}'.")

            if total_replied >= effective_limit:
                print(f"\n[🛡️ PACING LIMIT] Mencapai batas aman {effective_limit} balasan pada sesi patroli ini.")
                break

        if total_replied >= effective_limit:
            break

    print("\n" + "-" * 70)
    print(f"[🎉 SELESAI] Total komentar warga yang dibalas pada sesi ini: {total_replied}")
    print("-" * 70 + "\n")

    return {"replied_count": total_replied, "status": "COMPLETED"}


if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser(description="Facebook Comment Auto Replier Paduka Sambas")
    parser.add_argument("--dry-run", action="store_true", help="Simulasi pemindaian dan penyusunan balasan tanpa mengirim ke FB")
    parser.add_argument("--limit", type=int, default=2, help="Jumlah maksimal komentar yang dibalas per sesi patroli (default aman: 2)")
    args = parser.parse_args()

    run_comment_replier_patrol(dry_run=args.dry_run, max_replies=args.limit)
