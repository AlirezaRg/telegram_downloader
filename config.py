import os

BOT_TOKEN = os.environ.get("BOT_TOKEN", "")
ADMIN_IDS = [int(x) for x in os.environ.get("ADMIN_IDS", "").split(",") if x.strip()]

FORCE_JOIN_CHANNEL = os.environ.get("FORCE_JOIN_CHANNEL", "")

ADS_ENABLED = os.environ.get("ADS_ENABLED", "false").lower() == "true"
ADS_TEXT = os.environ.get("ADS_TEXT", "")
ADS_PHOTO = os.environ.get("ADS_PHOTO", "")
