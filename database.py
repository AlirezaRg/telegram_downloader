import os
import sqlite3
from datetime import datetime

DB_PATH = os.environ.get("DB_PATH", "bot.db")
TURSO_DATABASE_URL = os.environ.get("TURSO_DATABASE_URL", "")
TURSO_AUTH_TOKEN = os.environ.get("TURSO_AUTH_TOKEN", "")

def get_db():
    if TURSO_DATABASE_URL:
        import libsql_experimental as libsql
        return libsql.connect(DB_PATH, sync_url=TURSO_DATABASE_URL, auth_token=TURSO_AUTH_TOKEN)
    return sqlite3.connect(DB_PATH)

def _sync(con):
    if TURSO_DATABASE_URL:
        con.sync()

def init_db():
    con = get_db()
    c = con.cursor()
    c.execute("""
        CREATE TABLE IF NOT EXISTS users (
            user_id     INTEGER PRIMARY KEY,
            username    TEXT,
            full_name   TEXT,
            joined_at   TEXT,
            is_banned   INTEGER DEFAULT 0,
            downloads   INTEGER DEFAULT 0
        )
    """)
    con.commit()
    _sync(con)
    con.close()

def add_or_update_user(user_id, username, full_name):
    con = get_db()
    c = con.cursor()
    c.execute("""
        INSERT INTO users (user_id, username, full_name, joined_at)
        VALUES (?, ?, ?, ?)
        ON CONFLICT(user_id) DO UPDATE SET username=excluded.username, full_name=excluded.full_name
    """, (user_id, username, full_name, datetime.now().strftime("%Y-%m-%d %H:%M")))
    con.commit()
    _sync(con)
    con.close()

def is_banned(user_id):
    con = get_db()
    c = con.cursor()
    c.execute("SELECT is_banned FROM users WHERE user_id=?", (user_id,))
    row = c.fetchone()
    con.close()
    return row and row[0] == 1

def ban_user(user_id):
    con = get_db()
    con.execute("UPDATE users SET is_banned=1 WHERE user_id=?", (user_id,))
    con.commit()
    _sync(con)
    con.close()

def unban_user(user_id):
    con = get_db()
    con.execute("UPDATE users SET is_banned=0 WHERE user_id=?", (user_id,))
    con.commit()
    _sync(con)
    con.close()

def increment_downloads(user_id):
    con = get_db()
    con.execute("UPDATE users SET downloads=downloads+1 WHERE user_id=?", (user_id,))
    con.commit()
    _sync(con)
    con.close()

def get_stats():
    con = get_db()
    c = con.cursor()
    c.execute("SELECT COUNT(*), SUM(downloads), SUM(is_banned) FROM users")
    row = c.fetchone()
    con.close()
    return {
        "total_users": row[0] or 0,
        "total_downloads": row[1] or 0,
        "banned_users": row[2] or 0,
    }

def get_all_user_ids():
    con = get_db()
    c = con.cursor()
    c.execute("SELECT user_id FROM users WHERE is_banned=0")
    rows = c.fetchall()
    con.close()
    return [r[0] for r in rows]

def get_user(user_id):
    con = get_db()
    c = con.cursor()
    c.execute("SELECT * FROM users WHERE user_id=?", (user_id,))
    row = c.fetchone()
    con.close()
    if row:
        return {"user_id": row[0], "username": row[1], "full_name": row[2],
                "joined_at": row[3], "is_banned": row[4], "downloads": row[5]}
    return None
