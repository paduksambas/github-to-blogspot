#!/usr/bin/env python3
"""
AGEN 09 — OPERATIONS SENTINEL & AUTO-CLICKER (Site Reliability Specialist)
Paduka Sambas Cloud-Native Autonomous Watchdog & Rescue Engine.

Tugas Utama Agen 09:
1. Mendeteksi slot postingan yang TERLEWAT / BERWARNA MERAH di Dashboard Monitoring.
2. Memulihkan status slot merah menjadi HIJAU (LIVE) secara otomatis melalui Cloud Rescue.
3. Berpatroli otomatis di cloud GitHub tanpa membutuhkan laptop/ponsel menyala.
4. Memantau kesehatan workflow & auto-enable jika GitHub menonaktifkan workflow (inactivity warning).
5. Mendeteksi keterlambatan jadwal posting di jam sibuk GitHub Actions gratis.
6. Mengirim laporan notifikasi instan langsung ke Telegram Admin/Pimpinan Redaksi.
"""
from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
from datetime import datetime, timezone, timedelta
from typing import Any, Dict, List, Optional, Tuple, Set

WIB = timezone(timedelta(hours=7))

# Roster Workflow Kritis Paduka Sambas
MONITORED_WORKFLOWS = [
    {
        "id": "432377878",
        "file": "facebook_hourly.yml",
        "name": "Hourly Facebook Viral News Publisher",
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
        "id": "432429932",
        "file": "facebook_story_publisher.yml",
        "name": "Daily Facebook Story Publisher",
        "slots": [
            ("07:30 WIB", "07:30"),
            ("11:30 WIB", "11:30"),
            ("15:30 WIB", "15:30"),
            ("19:30 WIB", "19:30"),
            ("21:30 WIB", "21:30"),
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
        print(f"[!] Gagal mengambil daftar workflow: {err}")
        return []
    try:
        workflows = json.loads(out)
        return workflows
    except Exception as e:
        print(f"[!] JSON parse error: {e}")
        return []


def auto_enable_disabled_workflows(workflows: List[Dict[str, Any]]) -> List[str]:
    """Membypass warning inaktivitas dengan mengklik/mengaktifkan kembali workflow otomatis."""
    enabled_list = []
    for wf in workflows:
        state = wf.get("state", "").lower()
        wf_id = str(wf.get("id"))
        wf_name = wf.get("name")
        if "disabled" in state:
            print(f"[🚨 WARNING TERDETEKSI] Workflow '{wf_name}' berstatus '{state}'. Membuka blokir inaktivitas...")
            code, out, err = run_gh_command(["workflow", "enable", wf_id])
            if code == 0:
                print(f"[✅ AUTO-CLICK SUKSES] Workflow '{wf_name}' ({wf_id}) berhasil diaktifkan kembali!")
                enabled_list.append(wf_name)
                send_telegram_rescue_alert(
                    "🛡️ AGEN 09 — WARNING INAKTIVITAS DIBYPASS",
                    f"Workflow *{wf_name}* sempat dinonaktifkan oleh GitHub.\nAgen 09 telah mengaktifkannya kembali secara otomatis!"
                )
            else:
                print(f"[❌ AUTO-CLICK GAGAL] Tidak dapat mengaktifkan '{wf_name}': {err}")
    return enabled_list


def get_recent_runs_for_workflow(workflow_file: str, limit: int = 5) -> List[Dict[str, Any]]:
    """Mengambil riwayat eksekusi workflow terbaru."""
    code, out, err = run_gh_command([
        "run", "list",
        "--workflow", workflow_file,
        "--limit", str(limit),
        "--json", "databaseId,status,conclusion,createdAt,startedAt,url,event"
    ])
    if code != 0:
        return []
    try:
        return json.loads(out)
    except Exception:
        return []


def check_and_auto_rerun_failures(workflow_file: str) -> bool:
    """Mendeteksi kegagalan run sesaat dan mengklik 'Re-run failed jobs'."""
    runs = get_recent_runs_for_workflow(workflow_file, limit=3)
    if not runs:
        return False

    latest = runs[0]
    run_id = str(latest.get("databaseId"))
    status = latest.get("status")
    conclusion = latest.get("conclusion")

    if status == "completed" and conclusion in ["failure", "cancelled", "timed_out"]:
        print(f"[⚠️ RUN GAGAL TERDETEKSI] Run #{run_id} ({workflow_file}) berstatus '{conclusion}'.")
        print(f"[🖱️ AGEN KLIK BERAKSI] Mengklik 'Re-run failed jobs' pada Run #{run_id}...")
        code, out, err = run_gh_command(["run", "rerun", run_id, "--failed"])
        if code == 0:
            print(f"[✅ RE-RUN SUKSES] Run #{run_id} telah dipicu ulang otomatis!")
            send_telegram_rescue_alert(
                "🔄 AGEN 09 — AUTO RERUN KEGAGALAN",
                f"Run #{run_id} pada *{workflow_file}* sempat gagal (`{conclusion}`).\nAgen 09 telah memicu Re-run otomatis!"
            )
            return True
        else:
            print(f"[!] Re-run gagal: {err}")
    return False


def load_today_published_history() -> List[Dict[str, Any]]:
    """Membaca riwayat postingan yang berhasil terbit hari ini dari facebook_published_history.json."""
    today_str = get_wib_now().strftime("%Y-%m-%d")
    history_file = "facebook_published_history.json"
    if not os.path.exists(history_file):
        history_file = os.path.join("..", "facebook_published_history.json")
    if not os.path.exists(history_file):
        return []

    try:
        with open(history_file, "r", encoding="utf-8") as f:
            data = json.load(f)
            today_items = []
            for item in data:
                pub_time = item.get("published_at") or item.get("timestamp") or ""
                if pub_time.startswith(today_str):
                    today_items.append(item)
            return today_items
    except Exception as e:
        print(f"[!] Gagal membaca histori postingan: {e}")
        return []


def execute_direct_cloud_rescue(workflow_file: str, slot_label: str) -> bool:
    """
    Jika berjalan di runner cloud GitHub Actions dan jadwal terlewat,
    jalankan langsung skrip penerbitan tanpa terbentur loop recursion limit GitHub.
    """
    print(f"\n[⚡ CLOUD RESCUE] Mengeksekusi penyiaran darurat langsung untuk slot {slot_label} ({workflow_file})...")
    if "hourly" in workflow_file:
        try:
            from facebook_viral_publisher import run_hourly_facebook_publisher
            success = run_hourly_facebook_publisher(dry_run=False, force=False)
        except Exception:
            try:
                from scripts.facebook_viral_publisher import run_hourly_facebook_publisher
                success = run_hourly_facebook_publisher(dry_run=False, force=False)
            except Exception as e:
                print(f"[!] Eksekusi direct rescue gagal: {e}")
                return False
        if success:
            send_telegram_rescue_alert(
                "🚀 AGEN 09 — KOTAK MERAH BERHASIL DIPULIHKAN JADI HIJAU!",
                f"Slot *{slot_label}* yang sebelumnya terlewat (merah) kini berhasil diterbitkan ke Facebook!\nStatus di dashboard monitoring otomatis berubah menjadi HIJAU (LIVE)."
            )
            return True
    return False


def detect_missed_red_slots_and_rescue(dry_run: bool = False, rescue_mode: bool = False) -> List[str]:
    """
    Mendeteksi slot-slot hari ini yang jamnya SUDAH LEWAT tetapi BELUM TERBIT
    (Status MERAH di Dashboard Monitoring Paduka Sambas), lalu melakukan pemulihan otomatis.
    """
    now = get_wib_now()
    cur_hm = now.strftime("%H:%M")
    today_str = now.strftime("%Y-%m-%d")
    today_posts = load_today_published_history()
    rescued = []

    print(f"\n[🔍 AUDIT KOTAK MERAH MONITORING] Jam Sekarang: {cur_hm} WIB | Postingan Live Hari Ini: {len(today_posts)}")

    for wf in MONITORED_WORKFLOWS:
        wf_name = wf["name"]
        wf_file = wf["file"]
        slots = wf.get("slots", [])

        # Identifikasi slot hari ini yang sudah lewat jamnya
        passed_slots = [s for s in slots if s[1] <= cur_hm]
        if not passed_slots:
            continue

        # Cocokkan jumlah slot yang sudah lewat dengan jumlah postingan hari ini
        # Slot Master News Card (4:5)
        if "hourly" in wf_file:
            needed_count = len(passed_slots)
            actual_count = len(today_posts)

            print(f"[*] Evaluasi '{wf_name}': {needed_count} Slot Seharusnya Sudah Tayang, Ditemukan {actual_count} Tayang Nyata.")

            # Jika ada slot yang jamnya sudah lewat tapi belum ada postingannya (Status MERAH)
            if actual_count < needed_count:
                missing_count = needed_count - actual_count
                latest_missed_slot = passed_slots[-1][0]  # Slot terlewat paling akhir
                print(f"[🚨 KOTAK MERAH TERDETEKSI DI MONITORING!] Ada {missing_count} slot terlewat. Slot terakhir: {latest_missed_slot}")

                if rescue_mode:
                    print(f"[⚡ AGEN 09 BERAKSI] Memulihkan slot merah '{latest_missed_slot}' menjadi HIJAU...")
                    if not dry_run:
                        ok = execute_direct_cloud_rescue(wf_file, latest_missed_slot)
                        if ok:
                            rescued.append(f"{wf_name} [RESCUED: {latest_missed_slot}]")
                    else:
                        print(f"[DRY-RUN] Simulasi pemulihan kotak merah '{latest_missed_slot}' sukses.")
                        rescued.append(f"[DRY-RUN] {wf_name} [RESCUED: {latest_missed_slot}]")
                else:
                    print(f"[🖱️ AGEN KLIK DISPATCH] Memicu workflow dispatch untuk memulihkan kotak merah...")
                    if not dry_run:
                        code, out, err = run_gh_command(["workflow", "run", wf_file])
                        if code == 0:
                            rescued.append(f"{wf_name} ({latest_missed_slot})")
                    else:
                        rescued.append(f"[DRY-RUN] {wf_name} ({latest_missed_slot})")
            else:
                print(f"    [✅ SEMUA SLOT HIJAU] Seluruh {actual_count} slot yang lewat sudah terisi postingan resmi.")

    return rescued


def run_full_sentinel_patrol(dry_run: bool = False, rescue_mode: bool = False) -> Dict[str, Any]:
    """Eksekusi satu siklus patroli penuh Agen 09."""
    print("=" * 70)
    print("🏛️ PADUKA SAMBAS — AGEN 09: OPERATIONS SENTINEL & AUTO-CLICKER")
    print(f"Patroli Waktu: {get_wib_now().strftime('%Y-%m-%d %H:%M:%S')} WIB (Mode Rescue: {rescue_mode})")
    print("=" * 70)

    # 1. Cek kesehatan semua workflow & bypass warning inaktivitas
    workflows = inspect_workflow_health()
    auto_enabled = auto_enable_disabled_workflows(workflows)

    # 2. Cek apakah ada run yang gagal dan butuh auto-rerun
    rerun_count = 0
    for wf in MONITORED_WORKFLOWS:
        if check_and_auto_rerun_failures(wf["file"]):
            rerun_count += 1

    # 3. Deteksi kotak merah (slot terlewat) di dashboard monitoring dan pulihkan jadi hijau
    rescued_slots = detect_missed_red_slots_and_rescue(dry_run=dry_run, rescue_mode=rescue_mode)

    summary = {
        "timestamp_wib": get_wib_now().strftime('%Y-%m-%d %H:%M:%S'),
        "auto_enabled_workflows": auto_enabled,
        "rerun_triggered": rerun_count,
        "rescued_red_slots": rescued_slots,
        "status": "HEALTHY" if not (auto_enabled or rescued_slots) else "ACTIONS_TAKEN"
    }

    print("-" * 70)
    print(f"Laporan Sentinel: {json.dumps(summary, indent=2)}")
    print("=" * 70)
    return summary


def main():
    parser = argparse.ArgumentParser(description="Agen 09 — Operations Sentinel & Auto-Clicker Dispatcher")
    parser.add_argument("--dry-run", action="store_true", help="Simulasi patroli tanpa mengeksekusi perubahan nyata")
    parser.add_argument("--rescue", action="store_true", help="Mode Cloud Rescue: jalankan langsung penerbitan jika slot merah terlewat")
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

    run_full_sentinel_patrol(dry_run=args.dry_run, rescue_mode=args.rescue)


if __name__ == "__main__":
    main()
