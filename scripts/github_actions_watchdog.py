#!/usr/bin/env python3
"""
AGEN 09 — OPERATIONS SENTINEL & AUTO-CLICKER (Site Reliability Specialist)
Paduka Sambas 5-Pillar Cloud-Native Autonomous Watchdog & Rescue Engine.

Mendeteksi dan Memulihkan Kotak Merah di Dashboard Monitoring:
1. Master News Card (4:5)     -> facebook_hourly.yml
2. Facebook Story (9:16)       -> facebook_daily_story.yml
3. Teks Diskusi Warga          -> facebook_daily_text.yml
4. Reels Singa Subtitle        -> facebook_daily_reels.yml
5. Blog Paduka Sambas          -> scheduled_publisher.yml

Strategi Aksi Cerdas:
- Menggunakan SEQUENTIAL SAFE PACING (jeda 90 detik antar-eksekusi).
- Mencegah spam atau pemblokiran limit API Meta Facebook & Blogger.
"""
from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
import time
from datetime import datetime, timezone, timedelta
from typing import Any, Dict, List, Optional, Tuple, Set

# Pastikan direktori scripts dan root repo masuk ke sys.path
_current_dir = os.path.dirname(os.path.abspath(__file__))
_parent_dir = os.path.dirname(_current_dir)
for _p in [_current_dir, _parent_dir]:
    if _p not in sys.path:
        sys.path.insert(0, _p)

WIB = timezone(timedelta(hours=7))

# 5 Pilar Resmi Sesuai Dashboard Monitoring docs/index.html
PILLARS_ROSTER = [
    {
        "id": "photo",
        "name": "Master News Card (4:5)",
        "workflow_file": "facebook_hourly.yml",
        "history_file": "facebook_published_history.json",
        "is_blogger": False,
        "slots": [
            ("06:17 WIB", "06:17"),
            ("08:17 WIB", "08:17"),
            ("10:17 WIB", "10:17"),
            ("12:17 WIB", "12:17"),
            ("14:17 WIB", "14:17"),
            ("16:17 WIB", "16:17"),
            ("18:17 WIB", "18:17"),
            ("20:17 WIB", "20:17"),
            ("22:17 WIB", "22:17"),
        ]
    },
    {
        "id": "story",
        "name": "Facebook Story (9:16)",
        "workflow_file": "facebook_daily_story.yml",
        "history_file": "facebook_story_history.json",
        "is_blogger": False,
        "slots": [
            ("08:12 WIB", "08:12"),
            ("21:12 WIB", "21:12"),
        ]
    },
    {
        "id": "text",
        "name": "Teks Diskusi Warga",
        "workflow_file": "facebook_daily_text.yml",
        "history_file": "facebook_text_history.json",
        "is_blogger": False,
        "slots": [
            ("12:30 WIB", "12:30"),
        ]
    },
    {
        "id": "reels",
        "name": "Reels Singa + Subtitle",
        "workflow_file": "facebook_daily_reels.yml",
        "history_file": "facebook_reels_history.json",
        "is_blogger": False,
        "slots": [
            ("18:30 WIB", "18:30"),
        ]
    },
    {
        "id": "blogger",
        "name": "Blog Paduka Sambas",
        "workflow_file": "scheduled_publisher.yml",
        "history_file": "published_history.json",
        "is_blogger": True,
        "slots": [
            ("07:30 WIB", "07:30"),
            ("12:30 WIB", "12:30"),
            ("17:30 WIB", "17:30"),
            ("20:30 WIB", "20:30"),
        ]
    }
]


def get_wib_now() -> datetime:
    return datetime.now(WIB)


def send_telegram_rescue_alert(title: str, message: str) -> None:
    """Mengirim notifikasi instan ke Telegram Admin jika Agen 09 mengambil tindakan."""
    try:
        from telegram_notifier import send_telegram_alert
        send_telegram_alert(title, message)
    except Exception:
        try:
            from scripts.telegram_notifier import send_telegram_alert
            send_telegram_alert(title, message)
        except Exception as e:
            print(f"[!] Gagal impor telegram_notifier: {e}")


def run_gh_command(args: List[str]) -> Tuple[int, str, str]:
    """Menjalankan perintah GitHub CLI dengan penanganan error."""
    cmd = ["gh"] + args
    try:
        proc = subprocess.run(
            cmd,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            timeout=30,
            check=False
        )
        return proc.returncode, proc.stdout.strip(), proc.stderr.strip()
    except Exception as e:
        return -1, "", str(e)


def inspect_workflow_health() -> List[Dict[str, Any]]:
    """Mengecek apakah ada workflow yang dinonaktifkan (inactivity warning)."""
    code, out, err = run_gh_command(["workflow", "list", "--json", "id,name,state,path"])
    if code != 0:
        return []
    try:
        return json.loads(out)
    except Exception:
        return []


def auto_enable_disabled_workflows(workflows: List[Dict[str, Any]]) -> List[str]:
    """Membypass warning inaktivitas dengan mengaktifkan kembali workflow otomatis."""
    enabled_list = []
    for wf in workflows:
        state = wf.get("state", "").lower()
        wf_id = str(wf.get("id"))
        wf_name = wf.get("name")
        if "disabled" in state:
            print(f"[🚨 WARNING INAKTIVITAS] Workflow '{wf_name}' dinonaktifkan GitHub. Mengaktifkan kembali...")
            code, out, err = run_gh_command(["workflow", "enable", wf_id])
            if code == 0:
                print(f"[✅ AUTO-CLICK SUKSES] Workflow '{wf_name}' berhasil diaktifkan kembali!")
                enabled_list.append(wf_name)
                send_telegram_rescue_alert(
                    "🛡️ AGEN 09 — WARNING INAKTIVITAS DIBYPASS",
                    f"Workflow *{wf_name}* sempat dinonaktifkan oleh GitHub.\nAgen 09 telah mengaktifkannya kembali secara otomatis!"
                )
    return enabled_list


def load_pillar_today_posts(history_file: str, is_blogger: bool = False) -> List[Dict[str, Any]]:
    """Membaca riwayat postingan yang berhasil terbit hari ini untuk pilar tertentu."""
    today_str = get_wib_now().strftime("%Y-%m-%d")
    filepath = history_file
    if not os.path.exists(filepath):
        filepath = os.path.join("..", history_file)
    if not os.path.exists(filepath):
        return []

    try:
        with open(filepath, "r", encoding="utf-8") as f:
            data = json.load(f)
            today_items = []
            if is_blogger and isinstance(data, dict):
                for k, v in data.items():
                    if isinstance(v, dict):
                        pub_time = v.get("published_at") or v.get("date") or ""
                        is_live = bool(v.get("blogger_url") or v.get("published_title"))
                        if is_live and pub_time.startswith(today_str):
                            today_items.append(v)
                    elif isinstance(v, list):
                        for sub_v in v:
                            if isinstance(sub_v, dict):
                                pub_time = sub_v.get("published_at") or sub_v.get("date") or ""
                                if pub_time.startswith(today_str):
                                    today_items.append(sub_v)
            elif isinstance(data, list):
                for item in data:
                    if isinstance(item, dict):
                        pub_time = item.get("published_at") or item.get("timestamp") or ""
                        if pub_time.startswith(today_str):
                            today_items.append(item)
            return today_items
    except Exception as e:
        print(f"[!] Gagal membaca {history_file}: {e}")
        return []


def execute_direct_cloud_rescue_for_pillar(pillar: Dict[str, Any], slot_label: str) -> bool:
    """
    Mengeksekusi langsung penerbitan pilar di cloud runner dengan penanganan modul masing-masing.
    """
    pid = pillar["id"]
    wf_file = pillar["workflow_file"]
    print(f"\n[⚡ CLOUD RESCUE] Menerbitkan kartu darurat untuk '{pillar['name']}' ({slot_label})...")

    if pid == "photo":
        try:
            from facebook_viral_publisher import run_hourly_facebook_publisher
            return run_hourly_facebook_publisher(dry_run=False, force=False)
        except Exception:
            try:
                from scripts.facebook_viral_publisher import run_hourly_facebook_publisher
                return run_hourly_facebook_publisher(dry_run=False, force=False)
            except Exception as e:
                print(f"[!] Error photo rescue: {e}")
                return False

    elif pid == "story":
        try:
            from facebook_story_publisher import run_story_publisher
            return run_story_publisher(dry_run=False)
        except Exception:
            try:
                from scripts.facebook_story_publisher import run_story_publisher
                return run_story_publisher(dry_run=False)
            except Exception as e:
                print(f"[!] Error story rescue: {e}")
                return False

    elif pid == "text":
        try:
            from daily_text_discussion import run_daily_text_publisher
            return run_daily_text_publisher(dry_run=False, force=False)
        except Exception:
            try:
                from scripts.daily_text_discussion import run_daily_text_publisher
                return run_daily_text_publisher(dry_run=False, force=False)
            except Exception as e:
                print(f"[!] Error text rescue: {e}")
                return False

    elif pid == "blogger":
        try:
            from schedule_publisher import run_scheduled_publishing
            return run_scheduled_publishing(limit=1, skip_fb=False, dry_run=False)
        except Exception:
            try:
                from scripts.schedule_publisher import run_scheduled_publishing
                return run_scheduled_publishing(limit=1, skip_fb=False, dry_run=False)
            except Exception as e:
                print(f"[!] Error blogger rescue: {e}")
                return False

    elif pid == "reels":
        # Fallback via workflow dispatch
        code, out, err = run_gh_command(["workflow", "run", wf_file])
        return code == 0

    return False


def scan_all_5_pillars_and_rescue_with_pacing(
    dry_run: bool = False,
    rescue_mode: bool = False,
    safe_delay_seconds: int = 90
) -> List[Dict[str, Any]]:
    """
    Memindai seluruh 5 pilar (Master News Card, Story, Diskusi, Reels, Blogger).
    Jika ditemukan kartu merah (terlewat):
    - Melakukan pemulihan secara BERURUTAN (SEQUENTIAL).
    - Menerapkan JEDA AMAN (SAFE PACING: 90 detik) antar-kartu untuk mencegah spam & ban API.
    """
    now = get_wib_now()
    cur_hm = now.strftime("%H:%M")
    actions_taken = []

    print(f"\n" + "=" * 75)
    print(f"🏛️ PADUKA SAMBAS — AUDIT MONITORING 5 PILAR KONTEN")
    print(f"Jam Server: {cur_hm} WIB (Waktu Indonesia Barat) | Mode Rescue: {rescue_mode}")
    print("=" * 75)

    red_cards_detected = []

    # Tahap 1: Deteksi Semua Kartu Merah di ke-5 Pilar
    for pillar in PILLARS_ROSTER:
        p_name = pillar["name"]
        p_file = pillar["workflow_file"]
        slots = pillar["slots"]

        # Slot yang jamnya sudah lewat dari jam sekarang
        passed_slots = [s for s in slots if s[1] <= cur_hm]
        if not passed_slots:
            print(f"[ ] {p_name:<26} : Belum ada slot yang lewat. Status: JADWAL BERIKUTNYA")
            continue

        today_posts = load_pillar_today_posts(pillar["history_file"], is_blogger=pillar["is_blogger"])
        needed_count = len(passed_slots)
        actual_count = len(today_posts)

        if actual_count < needed_count:
            missing_count = needed_count - actual_count
            latest_missed_slot = passed_slots[-1][0]
            print(f"[🔴 MERAH] {p_name:<20} : Seharusnya {needed_count} tayang, baru {actual_count}. (Terlewat: {latest_missed_slot})")
            red_cards_detected.append({
                "pillar": pillar,
                "slot_label": latest_missed_slot,
                "missing_count": missing_count
            })
        else:
            print(f"[🟢 HIJAU] {p_name:<20} : Lengkap ({actual_count}/{needed_count} slot tayang sesuai jadwal).")

    print("-" * 75)

    if not red_cards_detected:
        print("[🎉 SEMPURNA] Semua kartu di Dashboard Monitoring berstatus HIJAU!")
        return []

    print(f"[🚨 PERHATIAN] Terdeteksi {len(red_cards_detected)} kartu berstatus MERAH di Dashboard!")
    print(f"[🛡️ STRATEGI AKSI CERDAS] Menerapkan SEQUENTIAL PACING (Jeda {safe_delay_seconds} detik antar kartu) agar akun aman dari spam.")
    print("-" * 75)

    # Tahap 2: Eksekusi Pemulihan Bergantian dengan Jeda Aman
    for idx, item in enumerate(red_cards_detected, 1):
        p = item["pillar"]
        slot = item["slot_label"]
        print(f"\n[{idx}/{len(red_cards_detected)}] Memproses Pemulihan Kartu Merah: '{p['name']}' ({slot})...")

        if rescue_mode:
            if not dry_run:
                success = execute_direct_cloud_rescue_for_pillar(p, slot)
                if success:
                    actions_taken.append({"pillar": p["name"], "slot": slot, "status": "RESCUED_SUCCESS"})
                    print(f"[✅ PULIH JADI HIJAU] Kartu '{p['name']}' berhasil diterbitkan!")
                    send_telegram_rescue_alert(
                        f"🎉 KARTU {p['name'].upper()} PULIH JADI HIJAU!",
                        f"Slot *{slot}* yang sebelumnya merah kini berhasil terbit di Facebook/Blogspot!\nAgen 09 telah memulihkan statusnya menjadi HIJAU."
                    )
                else:
                    actions_taken.append({"pillar": p["name"], "slot": slot, "status": "RESCUE_FAILED"})
            else:
                print(f"[DRY-RUN] Simulasi pemulihan '{p['name']}' ({slot}) sukses.")
                actions_taken.append({"pillar": p["name"], "slot": slot, "status": "DRY_RUN_SIMULATED"})
        else:
            # Mode trigger workflow dispatch
            if not dry_run:
                code, out, err = run_gh_command(["workflow", "run", p["workflow_file"]])
                if code == 0:
                    actions_taken.append({"pillar": p["name"], "slot": slot, "status": "DISPATCHED"})
                    print(f"[✅ DISPATCH TERKIRIM] Workflow '{p['workflow_file']}' dipicu instan.")
                else:
                    print(f"[❌ GAGAL DISPATCH] {err}")
            else:
                actions_taken.append({"pillar": p["name"], "slot": slot, "status": "DRY_RUN_DISPATCHED"})

        # Berikan jeda waktu aman jika masih ada kartu merah berikutnya yang harus diproses
        if idx < len(red_cards_detected) and not dry_run and rescue_mode:
            print(f"\n[⏳ JEDA AMAN (PACING)] Menunggu {safe_delay_seconds} detik sebelum kartu berikutnya demi keamanan Facebook API...")
            time.sleep(safe_delay_seconds)

    return actions_taken


def main():
    parser = argparse.ArgumentParser(description="Agen 09 — 5-Pillar Cloud Operations Sentinel & Watchdog")
    parser.add_argument("--dry-run", action="store_true", help="Simulasi patroli tanpa mengeksekusi perubahan nyata")
    parser.add_argument("--rescue", action="store_true", help="Mode Cloud Rescue: pulihkan langsung slot merah yang terlewat")
    parser.add_argument("--delay", type=int, default=90, help="Jeda aman antar-pemulihan kartu dalam detik (default: 90)")
    parser.add_argument("--click-now", type=str, help="Klik paksa workflow tertentu (contoh: facebook_hourly.yml)")
    parser.add_argument("--enable-all", action="store_true", help="Paksa aktifkan semua workflow yang terblokir inaktivitas")
    args = parser.parse_args()

    if args.click_now:
        print(f"[🖱️ MANUAL CLICK] Memicu workflow '{args.click_now}' secara instan...")
        code, out, err = run_gh_command(["workflow", "run", args.click_now])
        if code == 0:
            print(f"[✅ SUKSES] Workflow '{args.click_now}' berhasil dijalankan!")
        else:
            print(f"[❌ GAGAL] {err}")
        sys.exit(code)

    if args.enable_all:
        wfs = inspect_workflow_health()
        enabled = auto_enable_disabled_workflows(wfs)
        print(f"Hasil aktivasi: {enabled}")
        sys.exit(0)

    # 1. Bypass warning inaktivitas repository jika ada
    workflows = inspect_workflow_health()
    auto_enable_disabled_workflows(workflows)

    # 2. Pindai ke-5 pilar kartu dan lakukan pemulihan dengan jeda aman
    actions = scan_all_5_pillars_and_rescue_with_pacing(
        dry_run=args.dry_run,
        rescue_mode=args.rescue,
        safe_delay_seconds=args.delay
    )

    print(f"\nRingkasan Tindakan Sentinel: {json.dumps(actions, indent=2)}")


if __name__ == "__main__":
    main()
