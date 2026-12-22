#!/usr/bin/env python3
"""
AGEN 09 — OPERATIONS SENTINEL & AUTO-CLICKER (Site Reliability Specialist)
Paduka Sambas 5-Pillar Cloud-Native Autonomous Watchdog & Rescue Engine.

Radar Digital Presisi 100% Identik dengan Dashboard Monitoring docs/index.html:
1. Master News Card (4:5)     -> facebook_hourly.yml
2. Facebook Story (9:16)       -> facebook_daily_story.yml
3. Teks Diskusi Warga          -> facebook_daily_text.yml
4. Reels Singa Subtitle        -> facebook_daily_reels.yml
5. Blog Paduka Sambas          -> scheduled_publisher.yml

Aturan Evaluasi Warna:
- HIJAU   (LIVE)     : Postingan berhasil terbit dalam toleransi jadwal (+/- 75 menit).
- KUNING  (ANTREAN)  : Terlambat 0-9 menit dari jadwal (menunggu antrean cron).
- BIRU    (SWEEPER)  : Terlambat 10-19 menit dari jadwal (sweeper cadangan aktif).
- MERAH   (MISSED)   : Terlambat >= 20 menit dari jadwal -> TARGET PENYELAMATAN AGEN 09!
- PENDING (SCHEDULED): Jam jadwal masih di masa depan.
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
            (7, 17), (11, 17), (15, 17), (19, 17), (21, 17)
        ]
    },
    {
        "id": "story",
        "name": "Facebook Story (9:16)",
        "workflow_file": "facebook_daily_story.yml",
        "history_file": "facebook_story_history.json",
        "is_blogger": False,
        "slots": [
            (8, 12), (13, 12), (21, 12)
        ]
    },
    {
        "id": "text",
        "name": "Teks Diskusi Warga",
        "workflow_file": "facebook_daily_text.yml",
        "history_file": "facebook_text_history.json",
        "is_blogger": False,
        "slots": [
            (12, 30), (20, 0)
        ]
    },
    {
        "id": "reels",
        "name": "Reels Singa + Subtitle",
        "workflow_file": "facebook_daily_reels.yml",
        "history_file": "facebook_reels_history.json",
        "is_blogger": False,
        "slots": [
            (11, 45), (19, 45)
        ]
    },
    {
        "id": "blogger",
        "name": "Blog Paduka Sambas",
        "workflow_file": "scheduled_publisher.yml",
        "history_file": "published_history.json",
        "is_blogger": True,
        "slots": [
            (7, 30), (12, 30), (17, 30), (20, 30)
        ]
    }
]


def get_wib_now() -> datetime:
    return datetime.now(WIB)


def parse_datetime_to_wib(dt_str: str) -> Optional[datetime]:
    """Mengurai string waktu publikasi menjadi objek datetime WIB."""
    if not dt_str or dt_str == "-":
        return None
    cleaned = dt_str.replace(" WIB", "").strip()
    # Format ISO 2026-11-29T12:23:00
    for fmt in [
        "%Y-%m-%d %H:%M:%S",
        "%Y-%m-%dT%H:%M:%S",
        "%Y-%m-%dT%H:%M:%S.%f",
        "%Y-%m-%d %H:%M",
        "%Y-%m-%d"
    ]:
        try:
            dt = datetime.strptime(cleaned, fmt)
            return dt.replace(tzinfo=WIB)
        except Exception:
            pass
    return None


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


def is_workflow_currently_running(wf_file: str) -> bool:
    """Memeriksa apakah workflow tertentu sedang berjalan (in_progress/queued) agar tidak terjadi double-posting."""
    code, out, err = run_gh_command([
        "run", "list", "--workflow", wf_file, "--limit", "3", "--json", "status"
    ])
    if code != 0 or not out:
        return False
    try:
        runs = json.loads(out)
        for r in runs:
            st = str(r.get("status", "")).lower()
            if st in ("in_progress", "queued", "waiting", "pending", "requested"):
                return True
    except Exception:
        pass
    return False


def inspect_workflow_health() -> List[Dict[str, Any]]:
    """Mengecek apakah ada workflow yang dinonaktifkan (inactivity warning)."""
    code, out, err = run_gh_command(["workflow", "list", "--json", "id,name,state,path"])
    if code != 0:
        return []
    try:
        return json.loads(out)
    except Exception:
        return []


INTENTIONALLY_PAUSED_WORKFLOWS = {
    "tiktok_daily_studio.yml",
    "tiktok_product_research.yml",
}


def auto_enable_disabled_workflows(workflows: List[Dict[str, Any]]) -> List[str]:
    """Membypass warning inaktivitas dengan mengaktifkan kembali workflow otomatis (kecuali yang sengaja dijeda manual)."""
    enabled_list = []
    for wf in workflows:
        state = str(wf.get("state", "")).lower()
        wf_id = str(wf.get("id"))
        wf_name = wf.get("name")
        wf_path = str(wf.get("path", "")).lower()
        wf_basename = os.path.basename(wf_path)

        if wf_basename in INTENTIONALLY_PAUSED_WORKFLOWS:
            print(f"[⏸️ DIJEDA MANUAL] Melewati '{wf_name}' ({wf_basename}) karena sengaja dinonaktifkan.")
            continue

        if state == "disabled_inactivity":
            print(f"[🚨 WARNING INAKTIVITAS] Workflow '{wf_name}' dinonaktifkan GitHub karena inaktivitas. Mengaktifkan kembali...")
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
                seen_urls = set()
                for k, v in data.items():
                    if not isinstance(v, dict):
                        continue
                    pub_time = v.get("published_at") or ""
                    # Di Blogger, hanya postingan yang memiliki blogger_url unik yang sah berstatus live
                    live_url = (v.get("blogger_url") or "").strip().lower()
                    if not live_url or live_url in seen_urls:
                        continue
                    dt = parse_datetime_to_wib(pub_time)
                    if dt and dt.strftime("%Y-%m-%d") == today_str:
                        seen_urls.add(live_url)
                        v["_date_obj"] = dt
                        today_items.append(v)
            elif isinstance(data, list):
                for item in data:
                    if isinstance(item, dict):
                        pub_time = item.get("published_at") or item.get("timestamp") or ""
                        dt = parse_datetime_to_wib(pub_time)
                        if dt and dt.strftime("%Y-%m-%d") == today_str:
                            item["_date_obj"] = dt
                            today_items.append(item)
            today_items.sort(key=lambda x: x["_date_obj"])
            return today_items
    except Exception as e:
        print(f"[!] Gagal membaca {history_file}: {e}")
        return []


def evaluate_pillar_slots_dashboard_standard(pillar: Dict[str, Any]) -> Dict[str, Any]:
    """
    Menilai status setiap slot pada pilar menggunakan algoritma 3-tahap
    yang 100% PERSIS DAN IDENTIK dengan Dashboard docs/index.html:
    - live: Hijau
    - sweeper_queue: Kuning
    - sweeper_retry: Biru
    - missed: Merah (Target Rescue)
    - scheduled: Abu-abu (Belum Waktunya)
    """
    now = get_wib_now()
    today_str = now.strftime("%Y-%m-%d")
    today_posts = load_pillar_today_posts(pillar["history_file"], is_blogger=pillar["is_blogger"])

    evaluated_slots = []
    for h, m in pillar["slots"]:
        slot_dt = datetime.strptime(f"{today_str} {h:02d}:{m:02d}", "%Y-%m-%d %H:%M").replace(tzinfo=WIB)
        evaluated_slots.append({
            "hour": h,
            "minute": m,
            "time_str": f"{h:02d}:{m:02d} WIB",
            "slot_dt": slot_dt,
            "status": "pending",
            "post": None
        })

    matched_posts: Set[int] = set()
    matched_slots: Set[int] = set()

    # Tahap 1: Cocokkan postingan yang terbit dekat dengan waktu slot (+/- 75 menit)
    for s_idx, s in enumerate(evaluated_slots):
        for p_idx, p in enumerate(today_posts):
            if p_idx in matched_posts or s_idx in matched_slots:
                continue
            diff_minutes = abs((p["_date_obj"] - s["slot_dt"]).total_seconds()) / 60.0
            if diff_minutes <= 75:
                s["status"] = "live"
                s["post"] = p
                matched_slots.add(s_idx)
                matched_posts.add(p_idx)

    # Tahap 2: Untuk postingan sisa (misal eksekusi bypass susulan), pasangkan ke slot masa lalu yang masih kosong
    for s_idx, s in enumerate(evaluated_slots):
        if s_idx in matched_slots:
            continue
        if s["slot_dt"] <= now:
            for p_idx, p in enumerate(today_posts):
                if p_idx in matched_posts or s_idx in matched_slots:
                    continue
                s["status"] = "live"
                s["post"] = p
                matched_slots.add(s_idx)
                matched_posts.add(p_idx)

    # Tahap 3: Tentukan status slot yang tersisa (scheduled, sweeper, atau missed)
    for s_idx, s in enumerate(evaluated_slots):
        if s_idx in matched_slots:
            continue
        if s["slot_dt"] > now:
            s["status"] = "scheduled"
        else:
            minutes_passed = (now - s["slot_dt"]).total_seconds() / 60.0
            if minutes_passed < 10:
                s["status"] = "sweeper_queue"  # Kuning (Antrean :27)
            elif minutes_passed < 20:
                s["status"] = "sweeper_retry"  # Biru (Sweeper :27/:37)
            else:
                s["status"] = "missed"         # MERAH (Terlewat >= 20 menit)

    live_slots = [s for s in evaluated_slots if s["status"] == "live"]
    missed_slots = [s for s in evaluated_slots if s["status"] == "missed"]
    pending_slots = [s for s in evaluated_slots if s["status"] == "scheduled"]
    sweeper_slots = [s for s in evaluated_slots if s["status"] in ["sweeper_queue", "sweeper_retry"]]
    proactive_slots = [
        s for s in evaluated_slots
        if s["status"] == "sweeper_retry" and (now - s["slot_dt"]).total_seconds() / 60.0 >= 12
    ]

    return {
        "pillar": pillar,
        "all_slots": evaluated_slots,
        "live_count": len(live_slots),
        "missed_slots": missed_slots,
        "proactive_slots": proactive_slots,
        "pending_count": len(pending_slots),
        "sweeper_count": len(sweeper_slots),
        "total_slots": len(evaluated_slots),
        "is_all_healthy": len(missed_slots) == 0
    }


def execute_direct_cloud_rescue_for_pillar(pillar: Dict[str, Any], slot_label: str) -> bool:
    """Mengeksekusi langsung penerbitan kartu darurat di cloud runner."""
    pid = pillar["id"]
    wf_file = pillar["workflow_file"]

    if is_workflow_currently_running(wf_file):
        print(f"[⏳ SEDANG JALAN] Workflow '{wf_file}' sudah aktif/antre di GitHub Actions. Melewati duplikasi rescue.")
        return True

    print(f"\n[⚡ CLOUD RESCUE] Menerbitkan kartu darurat untuk '{pillar['name']}' ({slot_label})...")

    if pid == "photo":
        try:
            from facebook_viral_publisher import run_hourly_facebook_publisher
            return run_hourly_facebook_publisher(dry_run=False, force=True)
        except Exception:
            try:
                from scripts.facebook_viral_publisher import run_hourly_facebook_publisher
                return run_hourly_facebook_publisher(dry_run=False, force=True)
            except Exception as e:
                print(f"[!] Error photo rescue: {e}")
                return False

    elif pid == "story":
        try:
            from facebook_story_publisher import run_story_publisher
            return run_story_publisher(dry_run=False, force=True)
        except Exception:
            try:
                from scripts.facebook_story_publisher import run_story_publisher
                return run_story_publisher(dry_run=False, force=True)
            except Exception as e:
                print(f"[!] Error story rescue: {e}")
                return False

    elif pid == "text":
        try:
            from daily_text_discussion import run_daily_text_publisher
            return run_daily_text_publisher(dry_run=False, force=True)
        except Exception:
            try:
                from scripts.daily_text_discussion import run_daily_text_publisher
                return run_daily_text_publisher(dry_run=False, force=True)
            except Exception as e:
                print(f"[!] Error text rescue: {e}")
                return False

    elif pid == "blogger":
        try:
            from schedule_publisher import run_scheduled_publishing
            return run_scheduled_publishing(limit=1, skip_fb=True, dry_run=False, force=True)
        except Exception:
            try:
                from scripts.schedule_publisher import run_scheduled_publishing
                return run_scheduled_publishing(limit=1, skip_fb=True, dry_run=False, force=True)
            except Exception as e:
                print(f"[!] Error blogger rescue: {e}")
                return False

    elif pid == "reels":
        # Guard 1: Cek cooldown riwayat publikasi Reels terakhir (minimal 5 jam / 300 menit)
        history_path = pillar["history_file"]
        if not os.path.exists(history_path):
            history_path = os.path.join("..", history_path)
        if os.path.exists(history_path):
            try:
                with open(history_path, "r", encoding="utf-8") as hf:
                    reels_hist = json.load(hf)
                if isinstance(reels_hist, list) and reels_hist:
                    latest_dt = None
                    for entry in reels_hist:
                        if isinstance(entry, dict):
                            dt_cand = parse_datetime_to_wib(entry.get("published_at") or entry.get("timestamp") or "")
                            if dt_cand and (latest_dt is None or dt_cand > latest_dt):
                                latest_dt = dt_cand
                    if latest_dt is not None:
                        mins_since = (get_wib_now() - latest_dt).total_seconds() / 60.0
                        if 0 <= mins_since < 300:
                            print(f"[🛡️ COOLDOWN REELS] Reel terakhir terbit {mins_since:.0f} menit lalu (< 300 mnt). Melewati dispatch rescue.")
                            return True
            except Exception as ce:
                print(f"[!] Peringatan cek cooldown riwayat Reels: {ce}")

        # Guard 2: Cek apakah workflow Reels baru saja berjalan < 60 menit lalu
        r_code, r_out, _ = run_gh_command([
            "run", "list", "--workflow", wf_file, "--limit", "1", "--json", "createdAt,status"
        ])
        if r_code == 0 and r_out:
            try:
                recent_runs = json.loads(r_out)
                if recent_runs:
                    created_raw = str(recent_runs[0].get("createdAt", "")).strip()
                    if created_raw:
                        created_dt = datetime.fromisoformat(created_raw.replace("Z", "+00:00"))
                        mins_since_run = (datetime.now(timezone.utc) - created_dt).total_seconds() / 60.0
                        if 0 <= mins_since_run < 60:
                            print(f"[🛡️ COOLDOWN RUNNER REELS] Workflow '{wf_file}' baru dipicu {mins_since_run:.0f} menit lalu (< 60 mnt). Melewati duplikasi rescue.")
                            return True
            except Exception as re_exc:
                print(f"[!] Peringatan cek cooldown runner Reels: {re_exc}")

        code, out, err = run_gh_command(["workflow", "run", wf_file])
        if code == 0:
            print(f"[✅ REELS DISPATCH SUKSES] Workflow '{wf_file}' dipicu di Cloud Runner! {out}")
            return True
        else:
            print(f"[❌ REELS DISPATCH GAGAL] code={code} err={err} out={out}")
            return False

    return False


def scan_all_5_pillars_and_rescue_with_pacing(
    dry_run: bool = False,
    rescue_mode: bool = False,
    safe_delay_seconds: int = 90
) -> List[Dict[str, Any]]:
    """
    Mendeteksi kartu-kartu merah menggunakan Radar Digital Presisi Dashboard.
    Menghilangkan tebak-tebakan: Agen 09 melihat warna kartu persis seperti yang Anda lihat di layar.
    """
    now = get_wib_now()
    cur_hm = now.strftime("%H:%M")
    actions_taken = []

    print(f"\n" + "=" * 78)
    print(f"🏛️ PADUKA SAMBAS — RADAR PRESISI 5 PILAR KONTEN (MATA DIGITAL AGEN 09)")
    print(f"Jam Server: {cur_hm} WIB | Standar Evaluasi: Dashboard Monitoring 100% Identik")
    print("=" * 78)

    red_cards_detected = []

    for pillar in PILLARS_ROSTER:
        res = evaluate_pillar_slots_dashboard_standard(pillar)
        p_name = pillar["name"]
        live_c = res["live_count"]
        tot_c = res["total_slots"]
        missed = res["missed_slots"]
        proactive = res.get("proactive_slots", [])

        if missed:
            missed_labels = ", ".join([m["time_str"] for m in missed])
            print(f"[🔴 MERAH] {p_name:<24} : Ada {len(missed)} slot TERLEWAT ({missed_labels})! [Live: {live_c}/{tot_c}]")
            for m in missed:
                red_cards_detected.append({
                    "pillar": pillar,
                    "slot_label": m["time_str"],
                    "reason": "MISSED"
                })
        elif proactive:
            pro_labels = ", ".join([m["time_str"] for m in proactive])
            if is_workflow_currently_running(pillar["workflow_file"]):
                print(f"[🔵 AKTIF] {p_name:<24} : Slot ({pro_labels}) sedang diproses runner ({live_c}/{tot_c} live).")
            else:
                print(f"[🟠 PROAKTIF] {p_name:<21} : Slot ({pro_labels}) tertunda >= 12 mnt & runner sepi -> Cegah Merah! [Live: {live_c}/{tot_c}]")
                for m in proactive:
                    red_cards_detected.append({
                        "pillar": pillar,
                        "slot_label": m["time_str"],
                        "reason": "PROACTIVE_PREVENT_RED"
                    })
        else:
            print(f"[🟢 HIJAU] {p_name:<24} : Semua slot aman & sesuai jadwal ({live_c}/{tot_c} live).")

    print("-" * 78)

    if not red_cards_detected:
        print("[🎉 STATUS SEMPURNA] Tidak ada kartu merah! Seluruh pilar berstatus HIJAU normal.")
        return []

    print(f"[🚨 TINDAKAN PENYELAMATAN] Ditemukan {len(red_cards_detected)} slot merah yang harus dipulihkan!")
    print(f"[🛡️ SEQUENTIAL SAFE PACING] Menerapkan jeda aman {safe_delay_seconds} detik antar kartu.")
    print("-" * 78)

    for idx, item in enumerate(red_cards_detected, 1):
        p = item["pillar"]
        slot = item["slot_label"]
        print(f"\n[{idx}/{len(red_cards_detected)}] Memproses Pemulihan Kotak Merah: '{p['name']}' ({slot})...")

        if rescue_mode:
            if not dry_run:
                success = execute_direct_cloud_rescue_for_pillar(p, slot)
                if success:
                    actions_taken.append({"pillar": p["name"], "slot": slot, "status": "RESCUED_SUCCESS"})
                    print(f"[✅ PULIH JADI HIJAU] '{p['name']}' ({slot}) berhasil diterbitkan!")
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
            if not dry_run:
                code, out, err = run_gh_command(["workflow", "run", p["workflow_file"]])
                if code == 0:
                    actions_taken.append({"pillar": p["name"], "slot": slot, "status": "DISPATCHED"})
                    print(f"[✅ DISPATCH TERKIRIM] Workflow '{p['workflow_file']}' dipicu instan.")
                else:
                    print(f"[❌ GAGAL DISPATCH] {err}")
            else:
                actions_taken.append({"pillar": p["name"], "slot": slot, "status": "DRY_RUN_DISPATCHED"})

        if idx < len(red_cards_detected) and not dry_run and rescue_mode:
            print(f"\n[⏳ JEDA AMAN] Menunggu {safe_delay_seconds} detik sebelum kartu berikutnya...")
            time.sleep(safe_delay_seconds)

    return actions_taken


def main():
    parser = argparse.ArgumentParser(description="Agen 09 — 5-Pillar Cloud Operations Sentinel & Watchdog")
    parser.add_argument("--dry-run", action="store_true", help="Simulasi patroli tanpa mengeksekusi perubahan nyata")
    parser.add_argument("--rescue", action="store_true", help="Mode Cloud Rescue: pulihkan langsung slot merah yang terlewat")
    parser.add_argument("--delay", type=int, default=90, help="Jeda aman antar-pemulihan kartu dalam detik (default: 90)")
    parser.add_argument("--click-now", type=str, help="Klik paksa workflow tertentu (contoh: facebook_hourly.yml)")
    parser.add_argument("--enable-all", action="store_true", help="Paksa aktifkan semua workflow yang terblokir inaktivitas")
    parser.add_argument("--check-and-wake", action="store_true", help="Mode alarm ringan: cek apakah ada slot merah/terlambat dan bangunkan Agen 09 via workflow_dispatch")
    args = parser.parse_args()

    if args.check_and_wake:
        print("\n[🔔 BACKUP ALARM] Memeriksa 5 pilar konten untuk membangunkan Agen 09 bila ada slot tertunda...")
        needs_wake = []
        for pillar in PILLARS_ROSTER:
            res = evaluate_pillar_slots_dashboard_standard(pillar)
            if res["missed_slots"] or res.get("proactive_slots"):
                needs_wake.append(pillar["name"])
        if needs_wake:
            print(f"[🚨 TERDETEKSI TUNGGAKAN] Pilar perlu diselamatkan: {', '.join(needs_wake)}")
            if is_workflow_currently_running("sentinel_watchdog.yml"):
                print("[⏳] Agen 09 sudah sedang berjalan/antre di Cloud Runner.")
            else:
                print("[⚡ MEMBANGUNKAN AGEN 09] Mengirim perintah wake-up ke sentinel_watchdog.yml...")
                code, out, err = run_gh_command(["workflow", "run", "sentinel_watchdog.yml"])
                if code == 0:
                    print("[✅ SUKSES] Agen 09 berhasil dibangunkan untuk eksekusi penyelamatan!")
                else:
                    print(f"[❌ GAGAL WAKE-UP] code={code} err={err}")
        else:
            print("[🟢 AMAN] Seluruh 5 pilar hijau sesuai jadwal. Agen 09 tidak perlu dibangunkan darurat.")
        sys.exit(0)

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

    # 2. Pindai ke-5 pilar kartu dengan Radar Digital Presisi
    actions = scan_all_5_pillars_and_rescue_with_pacing(
        dry_run=args.dry_run,
        rescue_mode=args.rescue,
        safe_delay_seconds=args.delay
    )

    print(f"\nRingkasan Tindakan Sentinel: {json.dumps(actions, indent=2)}")


if __name__ == "__main__":
    main()
