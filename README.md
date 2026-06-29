# 🤖 Telegram Downloader Bot

A fully-featured Telegram bot for downloading media from YouTube, Instagram, TikTok, SoundCloud, and Twitter/X.

## ✨ Features

**User Features:**
- Download videos and audio from 5+ platforms
- YouTube, Instagram, TikTok, SoundCloud, Twitter/X support
- Choose between video or audio (MP3) download
- Fast and reliable downloads up to 50MB

**Admin Panel (in Telegram):**
- `/stats` — User statistics & download counts
- `/ban <id>` — Ban a user
- `/unban <id>` — Unban a user
- `/userinfo <id>` — View user details
- `/broadcast <msg>` — Send message to all users
- `/setad <text>` — Set advertisement text
- `/togglead` — Enable/disable ads

**Advanced Features:**
- Force join channel before using bot
- Auto advertisement after each download
- SQLite database for user management
- Persistent user data & download history

## 🛠 Tech Stack

- **Python 3.11**
- **python-telegram-bot 20.7**
- **yt-dlp** — Custom media extraction engine
- **SQLite** — Database
- **ffmpeg** — Media processing

## 🚀 Setup

```bash
# 1. Clone the repo
git clone https://github.com/AlirezaRg/telegram-downloader-bot
cd telegram-downloader-bot

# 2. Install dependencies
pip install -r requirements.txt

# 3. Configure
# Edit config.py and set your BOT_TOKEN and ADMIN_IDS

# 4. Run
python bot.py
```

## ⚙️ Configuration

Edit `config.py`:

```python
BOT_TOKEN = "your_bot_token"
ADMIN_IDS = [your_telegram_id]
FORCE_JOIN_CHANNEL = "@yourchannel"  # optional
ADS_ENABLED = False
ADS_TEXT = ""
```

## 📱 Supported Platforms

| Platform | Video | Audio |
|----------|-------|-------|
| YouTube | ✅ | ✅ |
| Instagram | ✅ | ✅ |
| TikTok | ✅ | ✅ |
| SoundCloud | ✅ | ✅ |
| Twitter/X | ✅ | ✅ |

## 📄 License

MIT License — feel free to use and modify.
