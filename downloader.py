import yt_dlp
import os
import base64
import tempfile

def _setup_cookies() -> str | None:
    b64 = os.environ.get("YOUTUBE_COOKIES_B64")
    if not b64:
        return None
    tmp = tempfile.NamedTemporaryFile(mode="wb", suffix=".txt", delete=False)
    tmp.write(base64.b64decode(b64))
    tmp.close()
    return tmp.name

SUPPORTED_DOMAINS = [
    "youtube.com", "youtu.be",
    "instagram.com",
    "tiktok.com",
    "soundcloud.com",
    "twitter.com", "x.com",
]

def is_supported(url: str) -> bool:
    return any(d in url for d in SUPPORTED_DOMAINS)

def download_media(url: str, audio_only=False) -> dict:
    tmp_dir = tempfile.mkdtemp()
    out_template = os.path.join(tmp_dir, "%(title).50s.%(ext)s")

    ydl_opts = {
        "outtmpl": out_template,
        "quiet": True,
        "no_warnings": True,
        "noplaylist": True,
        "max_filesize": 50 * 1024 * 1024,
        "extractor_args": {"youtube": {"player_client": ["tv", "android_vr", "web_safari", "ios"]}},
    }

    cookie_file = _setup_cookies()
    if cookie_file:
        ydl_opts["cookiefile"] = cookie_file

    if audio_only:
        ydl_opts["format"] = "bestaudio[ext=m4a]/bestaudio"
    else:
        ydl_opts["format"] = "best[ext=mp4][filesize<50M]/18/best[ext=mp4]/best"

    try:
        with yt_dlp.YoutubeDL(ydl_opts) as ydl:
            info = ydl.extract_info(url, download=True)
            title = info.get("title", "دانلود")
            duration = info.get("duration", 0)
            thumbnail = info.get("thumbnail", "")

        files = [os.path.join(tmp_dir, f) for f in os.listdir(tmp_dir)]
        if not files:
            return {"success": False, "error": "فایلی دانلود نشد"}

        file_path = files[0]
        file_size = os.path.getsize(file_path)

        if file_size > 50 * 1024 * 1024:
            os.remove(file_path)
            return {"success": False, "error": "حجم فایل بیشتر از 50MB هست و تلگرام قبول نمی‌کنه"}

        return {
            "success": True,
            "file_path": file_path,
            "title": title,
            "duration": duration,
            "thumbnail": thumbnail,
            "is_audio": audio_only,
        }

    except yt_dlp.utils.DownloadError as e:
        err = str(e)
        return {"success": False, "error": f"yt-dlp: {err[:200]}"}
    except Exception as e:
        return {"success": False, "error": f"خطا: {str(e)[:200]}"}
    finally:
        if cookie_file:
            os.remove(cookie_file)
