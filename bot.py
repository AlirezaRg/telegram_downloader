import os
import asyncio
import uuid
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import (
    Application, CommandHandler, MessageHandler,
    CallbackQueryHandler, ContextTypes, filters
)
from telegram.error import TelegramError

import config
import database as db
from downloader import download_media, is_supported, _setup_cookies

# ذخیره موقت URLها با کد کوتاه
url_store: dict[str, str] = {}

# ─── helpers ────────────────────────────────────────────────────────────────

def is_admin(user_id: int) -> bool:
    return user_id in config.ADMIN_IDS

async def check_force_join(update: Update, context: ContextTypes.DEFAULT_TYPE) -> bool:
    if not config.FORCE_JOIN_CHANNEL:
        return True
    user_id = update.effective_user.id
    try:
        member = await context.bot.get_chat_member(config.FORCE_JOIN_CHANNEL, user_id)
        return member.status not in ["left", "kicked"]
    except Exception:
        return True

async def send_ad(context: ContextTypes.DEFAULT_TYPE, chat_id: int):
    if not config.ADS_ENABLED or not config.ADS_TEXT:
        return
    try:
        if config.ADS_PHOTO:
            await context.bot.send_photo(chat_id, config.ADS_PHOTO, caption=config.ADS_TEXT)
        else:
            await context.bot.send_message(chat_id, config.ADS_TEXT)
    except Exception:
        pass

# ─── user commands ───────────────────────────────────────────────────────────

async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user = update.effective_user
    db.add_or_update_user(user.id, user.username, user.full_name)

    if db.is_banned(user.id):
        await update.message.reply_text("❌ شما از ربات مسدود شده‌اید.")
        return

    text = (
        f"👋 سلام {user.first_name}!\n\n"
        "🤖 به ربات دانلودر خوش آمدید\n\n"
        "📥 کافیه لینک ویدیو یا موزیک رو بفرستی:\n"
        "• YouTube\n• Instagram\n• TikTok\n• SoundCloud\n• Twitter/X\n\n"
        "📌 /help — راهنما"
    )
    await update.message.reply_text(text)

async def help_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    text = (
        "📖 راهنمای ربات:\n\n"
        "1️⃣ لینک ویدیو یا موزیک رو بفرست\n"
        "2️⃣ نوع دانلود رو انتخاب کن (ویدیو / صدا)\n"
        "3️⃣ صبر کن تا دانلود بشه!\n\n"
        "⚠️ حداکثر حجم: 50MB\n\n"
        "🌐 پشتیبانی از:\n"
        "YouTube • Instagram • TikTok • SoundCloud • Twitter"
    )
    await update.message.reply_text(text)

async def handle_url(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user = update.effective_user
    db.add_or_update_user(user.id, user.username, user.full_name)

    if db.is_banned(user.id):
        await update.message.reply_text("❌ شما از ربات مسدود شده‌اید.")
        return

    if not await check_force_join(update, context):
        btn = InlineKeyboardButton("📢 عضویت در کانال", url=f"https://t.me/{config.FORCE_JOIN_CHANNEL.lstrip('@')}")
        await update.message.reply_text(
            "⚠️ برای استفاده از ربات ابتدا در کانال ما عضو شو:",
            reply_markup=InlineKeyboardMarkup([[btn]])
        )
        return

    url = update.message.text.strip()
    if not is_supported(url):
        await update.message.reply_text("❌ این لینک پشتیبانی نمی‌شه.\n\nلینک‌های YouTube، Instagram، TikTok، SoundCloud و Twitter رو بفرست.")
        return

    uid = uuid.uuid4().hex[:12]
    url_store[uid] = url

    keyboard = [
        [
            InlineKeyboardButton("🎬 ویدیو", callback_data=f"dl_video|{uid}"),
            InlineKeyboardButton("🎵 صدا (MP3)", callback_data=f"dl_audio|{uid}"),
        ]
    ]
    await update.message.reply_text(
        "📥 نوع دانلود رو انتخاب کن:",
        reply_markup=InlineKeyboardMarkup(keyboard)
    )

async def download_callback(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()

    data = query.data
    if not data.startswith("dl_"):
        return

    parts = data.split("|", 1)
    if len(parts) != 2:
        return

    mode, uid = parts
    url = url_store.get(uid)
    if not url:
        await query.edit_message_text("❌ لینک منقضی شده. دوباره بفرست.")
        return
    url_store.pop(uid, None)
    audio_only = mode == "dl_audio"
    chat_id = query.message.chat_id
    user_id = query.from_user.id

    await query.edit_message_text("⏳ در حال دانلود... لطفاً صبر کنید")

    result = await asyncio.get_event_loop().run_in_executor(
        None, download_media, url, audio_only
    )

    if not result["success"]:
        await query.edit_message_text(f"❌ {result['error']}")
        return

    file_path = result["file_path"]
    title = result["title"]

    try:
        await query.edit_message_text("📤 در حال ارسال فایل...")

        caption = f"🎬 {title}" if not audio_only else f"🎵 {title}"

        with open(file_path, "rb") as f:
            if audio_only:
                await context.bot.send_audio(chat_id, f, title=title, caption=caption)
            else:
                await context.bot.send_video(chat_id, f, caption=caption, supports_streaming=True)

        db.increment_downloads(user_id)
        await query.delete_message()
        await send_ad(context, chat_id)

    except TelegramError as e:
        await query.edit_message_text(f"❌ خطا در ارسال: {str(e)[:100]}")
    finally:
        try:
            os.remove(file_path)
        except Exception:
            pass

# ─── admin commands ──────────────────────────────────────────────────────────

async def admin_stats(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not is_admin(update.effective_user.id):
        return
    stats = db.get_stats()
    text = (
        "📊 آمار ربات:\n\n"
        f"👥 کل کاربران: {stats['total_users']}\n"
        f"📥 کل دانلودها: {stats['total_downloads']}\n"
        f"🚫 کاربران بن‌شده: {stats['banned_users']}"
    )
    await update.message.reply_text(text)

async def admin_ban(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not is_admin(update.effective_user.id):
        return
    if not context.args:
        await update.message.reply_text("استفاده: /ban <user_id>")
        return
    try:
        uid = int(context.args[0])
        db.ban_user(uid)
        await update.message.reply_text(f"✅ کاربر {uid} بن شد.")
    except ValueError:
        await update.message.reply_text("❌ آیدی نامعتبر")

async def admin_unban(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not is_admin(update.effective_user.id):
        return
    if not context.args:
        await update.message.reply_text("استفاده: /unban <user_id>")
        return
    try:
        uid = int(context.args[0])
        db.unban_user(uid)
        await update.message.reply_text(f"✅ کاربر {uid} آن‌بن شد.")
    except ValueError:
        await update.message.reply_text("❌ آیدی نامعتبر")

async def admin_broadcast(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not is_admin(update.effective_user.id):
        return
    if not context.args:
        await update.message.reply_text("استفاده: /broadcast <پیام>")
        return
    msg = " ".join(context.args)
    user_ids = db.get_all_user_ids()
    sent, failed = 0, 0
    for uid in user_ids:
        try:
            await context.bot.send_message(uid, msg)
            sent += 1
        except Exception:
            failed += 1
    await update.message.reply_text(f"✅ ارسال شد: {sent}\n❌ ناموفق: {failed}")

async def admin_user_info(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not is_admin(update.effective_user.id):
        return
    if not context.args:
        await update.message.reply_text("استفاده: /userinfo <user_id>")
        return
    try:
        uid = int(context.args[0])
        user = db.get_user(uid)
        if not user:
            await update.message.reply_text("کاربر پیدا نشد")
            return
        status = "🚫 بن" if user["is_banned"] else "✅ فعال"
        text = (
            f"👤 اطلاعات کاربر:\n\n"
            f"🆔 آیدی: {user['user_id']}\n"
            f"👤 نام: {user['full_name']}\n"
            f"📛 یوزرنیم: @{user['username'] or 'ندارد'}\n"
            f"📅 تاریخ عضویت: {user['joined_at']}\n"
            f"📥 دانلودها: {user['downloads']}\n"
            f"وضعیت: {status}"
        )
        await update.message.reply_text(text)
    except ValueError:
        await update.message.reply_text("❌ آیدی نامعتبر")

async def set_ad(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not is_admin(update.effective_user.id):
        return
    if not context.args:
        await update.message.reply_text("استفاده: /setad <متن تبلیغ>")
        return
    config.ADS_TEXT = " ".join(context.args)
    config.ADS_ENABLED = True
    await update.message.reply_text("✅ تبلیغ ثبت و فعال شد.")

async def toggle_ad(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not is_admin(update.effective_user.id):
        return
    config.ADS_ENABLED = not config.ADS_ENABLED
    state = "✅ فعال" if config.ADS_ENABLED else "❌ غیرفعال"
    await update.message.reply_text(f"تبلیغات: {state}")

# ─── main ────────────────────────────────────────────────────────────────────

class _PingHandler(BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path == "/debug":
            import subprocess
            out = []
            for cmd in (["deno", "--version"], ["python", "-m", "yt_dlp", "--version"], ["which", "deno"]):
                try:
                    r = subprocess.run(cmd, capture_output=True, text=True, timeout=10)
                    out.append(f"$ {' '.join(cmd)}\n{r.stdout}{r.stderr}")
                except Exception as e:
                    out.append(f"$ {' '.join(cmd)}\nERROR: {e}")
            body = "\n\n".join(out).encode()
            self.send_response(200)
            self.end_headers()
            self.wfile.write(body)
            return
        if self.path.startswith("/debug_dl"):
            import subprocess
            from urllib.parse import urlparse, parse_qs
            qs = parse_qs(urlparse(self.path).query)
            client = qs.get("client", [None])[0]
            use_cookies = qs.get("cookies", ["1"])[0] != "0"
            cmd = ["python", "-m", "yt_dlp", "-v", "--skip-download",
                   "https://www.youtube.com/watch?v=jNQXAC9IVRw"]
            if client:
                cmd += ["--extractor-args", f"youtube:player_client={client}"]
            cookie_file = _setup_cookies() if use_cookies else None
            if cookie_file:
                cmd += ["--cookies", cookie_file]
            try:
                r = subprocess.run(cmd, capture_output=True, text=True, timeout=60)
                body = (r.stdout + r.stderr).encode()
            except Exception as e:
                body = f"ERROR: {e}".encode()
            self.send_response(200)
            self.end_headers()
            self.wfile.write(body)
            return
        self.send_response(200)
        self.end_headers()
        self.wfile.write(b"ok")

    def log_message(self, *args):
        pass

def _run_ping_server():
    port = int(os.environ.get("PORT", "10000"))
    HTTPServer(("0.0.0.0", port), _PingHandler).serve_forever()

def main():
    threading.Thread(target=_run_ping_server, daemon=True).start()
    db.init_db()
    app = Application.builder().token(config.BOT_TOKEN).build()

    app.add_handler(CommandHandler("start", start))
    app.add_handler(CommandHandler("help", help_cmd))

    # admin
    app.add_handler(CommandHandler("stats", admin_stats))
    app.add_handler(CommandHandler("ban", admin_ban))
    app.add_handler(CommandHandler("unban", admin_unban))
    app.add_handler(CommandHandler("broadcast", admin_broadcast))
    app.add_handler(CommandHandler("userinfo", admin_user_info))
    app.add_handler(CommandHandler("setad", set_ad))
    app.add_handler(CommandHandler("togglead", toggle_ad))

    app.add_handler(CallbackQueryHandler(download_callback, pattern="^dl_"))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, handle_url))

    print("Bot started...")
    app.run_polling()

if __name__ == "__main__":
    main()
