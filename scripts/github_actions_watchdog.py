#!/usr/bin/env python3
"""
AGEN 09 — OPERATIONS SENTINEL & AUTO-CLICKER (Site Reliability Specialist)
Paduka Sambas Cloud-Native Autonomous Watchdog & Rescue Engine.

Tugas Utama Agen 09:
1. Berpatroli otomatis di cloud GitHub tanpa membutuhkan laptop/ponsel menyala.
2. Memantau kesehatan workflow & auto-enable jika GitHub menonaktifkan workflow (inactivity warning).
3. Mendeteksi keterlambatan jadwal posting di jam sibuk GitHub Actions gratis.
4. Melakukan klik paksa (Instant Workflow Dispatch) atau Autonomous Rescue Execution langsung di cloud runner.
5. Mengirim laporan notifikasi instan langsung ke Telegram Admin/Pimpinan Redaksi.
"""
from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
from datetime import datetime, timezone, timedelta
from typing import Any, Dict, List, Optional, Tuple

WIB = timezone(timedelta(hours=7))

# Roster Workflow Kritis Paduka Sambas
MONITORED_WORKFLOWS = [
    {
        "id": "432377878",
        "file": "facebook_hourly.yml",
        "name": "Hourly Facebook Viral News Publisher",
        "slots": [
            ("06:17 WIB", "06:17", "07:15"),
            ("08:17 WIB", "08:17", "09:15"),
            ("10:17 WIB", "10:17", "11:15"),
            ("12:17 WIB", "12:17", "13:15"),
            ("14:17 WIB", "14:17", "15:15"),
            ("16:17 WIB", "16:17", "17:15"),
            ("18:17 WIB", "18:17", "19:15"),
            ("20:17 WIB", "20:17", "21:15"),
            ("22:17 WIB", "22:17", "23:45"),
        ]
    },
    {
        "id": "432429932",
        "file": "facebook_story_publisher.yml",
        "name": "Daily Facebook Story Publisher",
        "slots": [
            ("07:30 WIB", "07:30", "08:15"),
            ("11:30 WIB", "11:30", "12:15"),
            ("15:30 WIB", "15:30", "16:15"),
            ("19:30 WIB", "19:30", "20:15"),
            ("21:30 WIB", "21:30", "22:15"),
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
                "🚀 AGEN 09 — CLOUD RESCUE SUKSES!",
                f"Postingan slot *{slot_label}* sempat terlambat karena jam sibuk GitHub.\nAgen 09 berhasil menyelamatkan dan menerbitkannya ke Facebook!"
            )
            return True
    return False


def check_schedule_and_bypass_jam_sibuk(dry_run: bool = False, rescue_mode: bool = False) -> List[str]:
    """
    Mengecek apakah jadwal tayang saat ini sudah terlambat lebih dari 5 menit
    karena antrean jam sibuk GitHub, lalu memicu klik paksa atau direct cloud rescue.
    """
    now = get_wib_now()
    cur_hm = now.strftime("%H:%M")
    today_str = now.strftime("%Y-%m-%d")
    triggered = []

    print(f"\n[🕒 PATROLI JADWAL] Waktu Server Saat Ini: {cur_hm} WIB (Tanggal: {today_str})")

    for wf in MONITORED_WORKFLOWS:
        wf_name = wf["name"]
        wf_file = wf["file"]
        slots = wf.get("slots", [])

        if not slots:
            continue

        for slot_label, start_hm, end_hm in slots:
            if start_hm <= cur_hm <= end_hm:
                print(f"[*] Slot Aktif Terdeteksi: {slot_label} pada '{wf_name}' (Jendela: {start_hm} - {end_hm})")

                recent_runs = get_recent_runs_for_workflow(wf_file, limit=5)
                has_run_today = False

                for r in recent_runs:
                    created_at_utc = r.get("createdAt")
                    if created_at_utc:
                        try:
                            dt_utc = datetime.fromisoformat(created_at_utc.replace("Z", "+00:00"))
                            dt_wib = dt_utc.astimezone(WIB)
                            r_date = dt_wib.strftime("%Y-%m-%d")
                            r_hm = dt_wib.strftime("%H:%M")
                            if r_date == today_str and (start_hm <= r_hm <= end_hm):
                                status = r.get("status")
                                conclusion = r.get("conclusion")
                                if status in ["in_progress", "queued"]:
                                    print(f"    [INFO] Run #{r.get('databaseId')} sedang berjalan ({status}). Menunggu...")
                                    has_run_today = True
                                    break
                                elif status == "completed" and conclusion == "success":
                                    print(f"    [INFO] Slot {slot_label} telah berhasil diposting oleh Run #{r.get('databaseId')} pada {r_hm} WIB.")
                                    has_run_today = True
                                    break
                        except Exception:
                            pass

                if not has_run_today:
                    start_dt = datetime.strptime(f"{today_str} {start_hm}", "%Y-%m-%d %H:%M").replace(tzinfo=WIB)
                    delay_minutes = (now - start_dt).total_seconds() / 60.0

                    print(f"[🚨 ANTREAN MACET] Jadwal {slot_label} telah lewat {delay_minutes:.1f} menit, tapi belum ada postingan yang jalan!")

                    if rescue_mode:
                        print(f"[⚡ AGEN KLIK CLOUD RESCUE] Menjalankan publisher mandiri di cloud runner...")
                        if not dry_run:
                            ok = execute_direct_cloud_rescue(wf_file, slot_label)
                            if ok:
                                triggered.append(f"{wf_name} [RESCUED: {slot_label}]")
                    else:
                        print(f"[🖱️ AGEN KLIK BERAKSI] Memicu INSTANT WORKFLOW DISPATCH...")
                        if not dry_run:
                            code, out, err = run_gh_command(["workflow", "run", wf_file])
                            if code == 0:
                                print(f"[✅ DISPATCH SUKSES] Workflow '{wf_name}' berhasil dipicu instan!")
                                triggered.append(f"{wf_name} ({slot_label})")
                                send_telegram_rescue_alert(
                                    "⚡ AGEN 09 — DISPATCH ANTREAN MACET",
                                    f"Slot *{slot_label}* terlambat {delay_minutes:.0f} menit.\nAgen 09 telah memicu Instant Workflow Dispatch!"
                                )
                            else:
                                print(f"[❌ DISPATCH GAGAL] Error: {err}")
                        else:
                            print(f"[DRY-RUN] Sinyal dispatch '{wf_file}' disimulasikan sukses.")
                            triggered.append(f"[DRY-RUN] {wf_name} ({slot_label})")
                break

    return triggered


def run_full_sentinel_patrol(dry_run: bool = False, rescue_mode: bool = False) -> Dict[str, Any]:
    """Eksekusi satu siklus patroli penuh Agen 09."""
    print("=" * 70)
    print("🏛️ PADUKA SAMBAS — AGEN 09: OPERATIONS SENTINEL & AUTO-CLICKER")
    print(f"Patroli Waktu: {get_wib_now().strftime('%Y-%m-%d %H:%M:%S')} WIB (Mode Rescue: {rescue_mode})")
    print("=" * 70)

    workflows = inspect_workflow_health()
    auto_enabled = auto_enable_disabled_workflows(workflows)

    rerun_count = 0
    for wf in MONITORED_WORKFLOWS:
        if check_and_auto_rerun_failures(wf["file"]):
            rerun_count += 1

    triggered_dispatches = check_schedule_and_bypass_jam_sibuk(dry_run=dry_run, rescue_mode=rescue_mode)

    summary = {
        "timestamp_wib": get_wib_now().strftime('%Y-%m-%d %H:%M:%S'),
        "auto_enabled_workflows": auto_enabled,
        "rerun_triggered": rerun_count,
        "dispatches_triggered": triggered_dispatches,
        "status": "HEALTHY" if not (auto_enabled or triggered_dispatches) else "ACTIONS_TAKEN"
    }

    print("-" * 70)
    print(f"Laporan Sentinel: {json.dumps(summary, indent=2)}")
    print("=" * 70)
    return summary


def main():
    parser = argparse.ArgumentParser(description="Agen 09 — Operations Sentinel & Auto-Clicker Dispatcher")
    parser.add_argument("--dry-run", action="store_true", help="Simulasi patroli tanpa mengeksekusi perubahan nyata")
    parser.add_argument("--rescue", action="store_true", help="Mode Cloud Rescue: jalankan langsung penerbitan jika cron tertahan")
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
