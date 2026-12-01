#!/usr/bin/env python3
"""
Official TikTok OAuth 2.0 & Content Posting API v2 Publisher
Paduka Sambas Media Portal (https://paduksambas.github.io/github-to-blogspot/)

Supports:
  - Login Kit (user.info.basic): OAuth code exchange, refresh token, user profile
  - Content Posting API (video.upload): Upload video to TikTok Inbox as Draft
  - Content Posting API (video.publish): Direct Post video to TikTok Profile
  - Creator Info Query (/v2/post/publish/creator_info/query/)
  - Publish Status Polling (/v2/post/publish/status/fetch/)
"""

import argparse
import json
import math
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path
from typing import Any, Dict, Optional

import requests

TIKTOK_API_BASE = "https://open.tiktokapis.com"
DEFAULT_REDIRECT_URI = "https://paduksambas.github.io/github-to-blogspot/tiktok-callback.html"
DEFAULT_SANDBOX_CLIENT_KEY = "sbaw1gi46pp1bjj673"

MIN_CHUNK_SIZE = 5 * 1024 * 1024   # 5 MB
MAX_CHUNK_SIZE = 64 * 1024 * 1024  # 64 MB


def load_local_env_tiktok(env_path: Optional[Path] = None) -> Dict[str, str]:
    """Load key=value pairs from untracked local .env.tiktok if present."""
    result: Dict[str, str] = {}
    path = env_path or (Path(__file__).resolve().parent.parent / ".env.tiktok")
    if not path.exists():
        return result
    for raw_line in path.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        k, v = line.split("=", 1)
        result[k.strip()] = v.strip().strip('"').strip("'")
    return result


class TikTokPublisher:
    def __init__(
        self,
        client_key: Optional[str] = None,
        client_secret: Optional[str] = None,
        redirect_uri: str = DEFAULT_REDIRECT_URI,
    ):
        local_env = load_local_env_tiktok()
        self.client_key = (
            client_key
            or os.environ.get("TIKTOK_CLIENT_KEY")
            or local_env.get("TIKTOK_CLIENT_KEY")
            or DEFAULT_SANDBOX_CLIENT_KEY
        )
        self.client_secret = (
            client_secret
            or os.environ.get("TIKTOK_CLIENT_SECRET")
            or local_env.get("TIKTOK_CLIENT_SECRET")
            or ""
        )
        self.redirect_uri = redirect_uri

    # ------------------------------------------------------------------
    # OAuth 2.0
    # ------------------------------------------------------------------
    def exchange_code(self, code: str, redirect_uri: Optional[str] = None) -> Dict[str, Any]:
        if not self.client_key or not self.client_secret:
            raise ValueError("TIKTOK_CLIENT_KEY dan TIKTOK_CLIENT_SECRET wajib diisi.")
        resp = requests.post(
            f"{TIKTOK_API_BASE}/v2/oauth/token/",
            headers={"Content-Type": "application/x-www-form-urlencoded", "Cache-Control": "no-cache"},
            data={
                "client_key": self.client_key,
                "client_secret": self.client_secret,
                "code": code,
                "grant_type": "authorization_code",
                "redirect_uri": redirect_uri or self.redirect_uri,
            },
            timeout=30,
        )
        data = resp.json()
        if resp.status_code != 200 or "access_token" not in data:
            raise RuntimeError(f"TikTok OAuth exchange gagal ({resp.status_code}): {data}")
        return data

    def refresh_access_token(self, refresh_token: str) -> Dict[str, Any]:
        if not self.client_key or not self.client_secret:
            raise ValueError("TIKTOK_CLIENT_KEY dan TIKTOK_CLIENT_SECRET wajib diisi.")
        resp = requests.post(
            f"{TIKTOK_API_BASE}/v2/oauth/token/",
            headers={"Content-Type": "application/x-www-form-urlencoded", "Cache-Control": "no-cache"},
            data={
                "client_key": self.client_key,
                "client_secret": self.client_secret,
                "grant_type": "refresh_token",
                "refresh_token": refresh_token,
            },
            timeout=30,
        )
        data = resp.json()
        if resp.status_code != 200 or "access_token" not in data:
            raise RuntimeError(f"TikTok token refresh gagal ({resp.status_code}): {data}")
        return data

    # ------------------------------------------------------------------
    # User & Creator Info
    # ------------------------------------------------------------------
    def get_user_info(self, access_token: str) -> Dict[str, Any]:
        resp = requests.get(
            f"{TIKTOK_API_BASE}/v2/user/info/",
            params={"fields": "open_id,union_id,avatar_url,display_name"},
            headers={"Authorization": f"Bearer {access_token}"},
            timeout=20,
        )
        data = resp.json()
        err = data.get("error", {})
        if resp.status_code != 200 or (err and err.get("code") not in (None, "ok")):
            raise RuntimeError(f"Gagal ambil user info ({resp.status_code}): {data}")
        return data.get("data", {}).get("user", {})

    def query_creator_info(self, access_token: str) -> Dict[str, Any]:
        resp = requests.post(
            f"{TIKTOK_API_BASE}/v2/post/publish/creator_info/query/",
            headers={
                "Authorization": f"Bearer {access_token}",
                "Content-Type": "application/json; charset=UTF-8",
            },
            json={},
            timeout=20,
        )
        data = resp.json()
        err = data.get("error", {})
        if resp.status_code != 200 or (err and err.get("code") not in (None, "ok")):
            raise RuntimeError(f"Gagal query creator_info ({resp.status_code}): {data}")
        return data.get("data", {})

    # ------------------------------------------------------------------
    # Chunk Calculation & Binary Upload
    # ------------------------------------------------------------------
    @staticmethod
    def _compute_chunks(video_size: int) -> tuple[int, int]:
        if video_size <= MAX_CHUNK_SIZE:
            return video_size, 1
        chunk_size = 10 * 1024 * 1024  # 10 MB standard chunk
        total_chunk_count = max(1, video_size // chunk_size)
        return chunk_size, total_chunk_count

    def _upload_file_chunks(self, upload_url: str, video_path: Path, video_size: int, chunk_size: int, total_chunks: int) -> None:
        with open(video_path, "rb") as f:
            for idx in range(total_chunks):
                start = idx * chunk_size
                # TikTok merges remainder bytes into the last chunk
                if idx == total_chunks - 1:
                    chunk = f.read()
                else:
                    chunk = f.read(chunk_size)
                end = start + len(chunk) - 1
                headers = {
                    "Content-Type": "video/mp4",
                    "Content-Length": str(len(chunk)),
                    "Content-Range": f"bytes {start}-{end}/{video_size}",
                }
                put_resp = requests.put(upload_url, headers=headers, data=chunk, timeout=180)
                if put_resp.status_code not in (200, 201, 206):
                    raise RuntimeError(
                        f"Upload chunk {idx + 1}/{total_chunks} gagal ({put_resp.status_code}): {put_resp.text[:300]}"
                    )

    # ------------------------------------------------------------------
    # TikTok Compatibility Normalizer (30 FPS / H.264 / yuv420p / AAC)
    # ------------------------------------------------------------------
    @staticmethod
    def _find_ffmpeg() -> Optional[str]:
        exe = shutil.which("ffmpeg")
        if exe:
            return exe
        try:
            import imageio_ffmpeg  # type: ignore
            return imageio_ffmpeg.get_ffmpeg_exe()
        except Exception:
            return None

    @classmethod
    def ensure_tiktok_compatible_video(cls, video_path: Path) -> tuple[Path, bool]:
        """
        TikTok Content Posting API strictly requires 23-60 FPS (frame_rate_check)
        and H.264 yuv420p + AAC. Automatically normalizes to 30 FPS if FPS < 24.
        Returns (path_to_upload, is_temp_file).
        """
        ff = cls._find_ffmpeg()
        if not ff:
            return video_path, False

        # Probe FPS quickly via ffmpeg stderr output
        probe = subprocess.run([ff, "-i", str(video_path)], capture_output=True, text=True)
        m = re.search(r"(\d+(?:\.\d+)?)\s*fps", probe.stderr or "")
        fps = float(m.group(1)) if m else 0.0
        if 24.0 <= fps <= 60.0:
            return video_path, False

        print(f"[*] Normalisasi video ke 30 FPS untuk syarat TikTok API (asal: {fps or '?'} fps)...")
        fd, tmp_name = tempfile.mkstemp(prefix="tiktok_30fps_", suffix=".mp4")
        os.close(fd)
        tmp_path = Path(tmp_name)
        cmd = [
            ff, "-y",
            "-i", str(video_path),
            "-r", "30",
            "-c:v", "libx264",
            "-pix_fmt", "yuv420p",
            "-preset", "fast",
            "-crf", "23",
            "-c:a", "aac",
            "-ar", "44100",
            "-b:a", "128k",
            "-movflags", "+faststart",
            str(tmp_path),
        ]
        subprocess.run(cmd, check=True, capture_output=True)
        return tmp_path, True

    # ------------------------------------------------------------------
    # Content Posting API: Inbox Draft (video.upload) & Direct Post (video.publish)
    # ------------------------------------------------------------------
    def upload_video_inbox_draft(self, access_token: str, video_path: Path, poll: bool = True) -> Dict[str, Any]:
        video_path = Path(video_path)
        if not video_path.exists():
            raise FileNotFoundError(f"Video tidak ditemukan: {video_path}")
        upload_path, is_tmp = self.ensure_tiktok_compatible_video(video_path)
        try:
            video_size = upload_path.stat().st_size
            chunk_size, total_chunks = self._compute_chunks(video_size)

            payload = {
                "source_info": {
                    "source": "FILE_UPLOAD",
                    "video_size": video_size,
                    "chunk_size": chunk_size,
                    "total_chunk_count": total_chunks,
                }
            }
            init_resp = requests.post(
                f"{TIKTOK_API_BASE}/v2/post/publish/inbox/video/init/",
                headers={
                    "Authorization": f"Bearer {access_token}",
                    "Content-Type": "application/json; charset=UTF-8",
                },
                json=payload,
                timeout=30,
            )
            init_data = init_resp.json()
            err = init_data.get("error", {})
            if init_resp.status_code != 200 or (err and err.get("code") not in (None, "ok")):
                raise RuntimeError(f"Inbox video init gagal ({init_resp.status_code}): {init_data}")

            publish_id = init_data["data"]["publish_id"]
            upload_url = init_data["data"]["upload_url"]
            self._upload_file_chunks(upload_url, upload_path, video_size, chunk_size, total_chunks)

            result = {"mode": "inbox", "publish_id": publish_id, "status": "UPLOADED"}
            if poll:
                result["poll"] = self.poll_publish_status(access_token, publish_id)
                result["status"] = result["poll"].get("status", "UPLOADED")
            return result
        finally:
            if is_tmp and upload_path.exists():
                upload_path.unlink(missing_ok=True)

    def upload_video_direct_post(
        self,
        access_token: str,
        video_path: Path,
        title: str,
        privacy_level: str,
        disable_comment: bool = True,
        disable_duet: bool = True,
        disable_stitch: bool = True,
        brand_content_toggle: bool = False,
        brand_organic_toggle: bool = False,
        poll: bool = True,
    ) -> Dict[str, Any]:
        video_path = Path(video_path)
        if not video_path.exists():
            raise FileNotFoundError(f"Video tidak ditemukan: {video_path}")
        upload_path, is_tmp = self.ensure_tiktok_compatible_video(video_path)
        try:
            video_size = upload_path.stat().st_size
            chunk_size, total_chunks = self._compute_chunks(video_size)

            post_info: Dict[str, Any] = {
                "title": (title or "").strip()[:2200],
                "privacy_level": privacy_level,
                "disable_comment": bool(disable_comment),
                "disable_duet": bool(disable_duet),
                "disable_stitch": bool(disable_stitch),
                "video_cover_timestamp_ms": 1000,
            }
            if brand_content_toggle:
                post_info["brand_content_toggle"] = True
            if brand_organic_toggle:
                post_info["brand_organic_toggle"] = True

            payload = {
                "post_info": post_info,
                "source_info": {
                    "source": "FILE_UPLOAD",
                    "video_size": video_size,
                    "chunk_size": chunk_size,
                    "total_chunk_count": total_chunks,
                },
            }
            init_resp = requests.post(
                f"{TIKTOK_API_BASE}/v2/post/publish/video/init/",
                headers={
                    "Authorization": f"Bearer {access_token}",
                    "Content-Type": "application/json; charset=UTF-8",
                },
                json=payload,
                timeout=30,
            )
            init_data = init_resp.json()
            err = init_data.get("error", {})
            if init_resp.status_code != 200 or (err and err.get("code") not in (None, "ok")):
                raise RuntimeError(f"Direct Post video init gagal ({init_resp.status_code}): {init_data}")

            publish_id = init_data["data"]["publish_id"]
            upload_url = init_data["data"]["upload_url"]
            self._upload_file_chunks(upload_url, upload_path, video_size, chunk_size, total_chunks)

            result = {"mode": "direct", "publish_id": publish_id, "status": "UPLOADED"}
            if poll:
                result["poll"] = self.poll_publish_status(access_token, publish_id)
                result["status"] = result["poll"].get("status", "UPLOADED")
            return result
        finally:
            if is_tmp and upload_path.exists():
                upload_path.unlink(missing_ok=True)

    def poll_publish_status(self, access_token: str, publish_id: str, max_wait: int = 45) -> Dict[str, Any]:
        deadline = time.time() + max_wait
        last_data: Dict[str, Any] = {}
        while time.time() < deadline:
            resp = requests.post(
                f"{TIKTOK_API_BASE}/v2/post/publish/status/fetch/",
                headers={
                    "Authorization": f"Bearer {access_token}",
                    "Content-Type": "application/json; charset=UTF-8",
                },
                json={"publish_id": publish_id},
                timeout=20,
            )
            data = resp.json()
            last_data = data.get("data", data)
            status = last_data.get("status", "")
            if status in ("PUBLISH_COMPLETE", "SEND_TO_USER_INBOX", "FAILED"):
                return last_data
            time.sleep(3)
        return last_data


def publish_from_env_cloud(video_path: str, title: str, mode: str = "direct", privacy: str = "PUBLIC_TO_EVERYONE") -> Optional[Dict[str, Any]]:
    """
    Helper for GitHub Actions / Cloud Autopilot.
    Silently returns None if TIKTOK_CLIENT_SECRET or TIKTOK_REFRESH_TOKEN is not configured yet.
    """
    client_key = os.environ.get("TIKTOK_CLIENT_KEY", "").strip()
    client_secret = os.environ.get("TIKTOK_CLIENT_SECRET", "").strip()
    refresh_token = os.environ.get("TIKTOK_REFRESH_TOKEN", "").strip()
    if not (client_key and client_secret and refresh_token):
        print("[*] TikTok API Secrets belum lengkap (TIKTOK_CLIENT_KEY / TIKTOK_CLIENT_SECRET / TIKTOK_REFRESH_TOKEN). Melewati auto-post TikTok.")
        return None

    pub = TikTokPublisher(client_key=client_key, client_secret=client_secret)
    print("[*] Memperbarui TikTok Access Token dari Refresh Token...")
    tok = pub.refresh_access_token(refresh_token)
    access_token = tok["access_token"]

    creator = pub.query_creator_info(access_token)
    allowed_privacy = creator.get("privacy_level_options", ["SELF_ONLY"])
    chosen_privacy = privacy if privacy in allowed_privacy else allowed_privacy[0]
    print(f"[*] TikTok Creator terhubung: {creator.get('creator_nickname', 'Unknown')} | Privacy dipakai: {chosen_privacy}")

    if mode == "inbox":
        res = pub.upload_video_inbox_draft(access_token, Path(video_path))
    else:
        res = pub.upload_video_direct_post(
            access_token=access_token,
            video_path=Path(video_path),
            title=title,
            privacy_level=chosen_privacy,
            disable_comment=bool(creator.get("comment_disabled", False)),
            disable_duet=bool(creator.get("duet_disabled", False)),
            disable_stitch=bool(creator.get("stitch_disabled", False)),
        )
    print(f"[+] TikTok Upload selesai! Mode={res['mode']} Status={res['status']} PublishID={res['publish_id']}")
    return res


def main() -> int:
    parser = argparse.ArgumentParser(description="Official TikTok Content Posting API v2 CLI")
    parser.add_argument("--video", help="Path ke file video .mp4")
    parser.add_argument("--title", default="Update Berita Paduka Sambas #padukasambas #berita", help="Caption / Title video")
    parser.add_argument("--mode", choices=["direct", "inbox"], default="direct", help="direct (video.publish) atau inbox (video.upload)")
    parser.add_argument("--privacy", default="SELF_ONLY", help="SELF_ONLY | PUBLIC_TO_EVERYONE | MUTUAL_FOLLOW_FRIENDS | FOLLOWER_OF_CREATOR")
    args = parser.parse_args()

    if not args.video:
        parser.print_help()
        return 1

    res = publish_from_env_cloud(args.video, args.title, mode=args.mode, privacy=args.privacy)
    if res:
        print(json.dumps(res, indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
