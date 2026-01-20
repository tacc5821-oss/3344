import sqlite3
import json
import threading
import uuid
from datetime import datetime
from config import DATABASE_PATH

# Database Thread-safety အတွက် Lock ကို အသုံးပြုခြင်း
_lock = threading.Lock()

def get_conn():
    """SQLite Connection ကို Row Factory နှင့်တကွ ရယူရန်"""
    conn = sqlite3.connect(DATABASE_PATH, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    return conn

def init_db():
    """Bot စတက်ချိန်တွင် Table များအားလုံးကို တည်ဆောက်ခြင်း"""
    with _lock:
        conn = get_conn()
        cur = conn.cursor()

        # 1. movies table: ဇာတ်ကားဒေတာများနှင့် Token များသိမ်းရန်
        cur.execute("""
        CREATE TABLE IF NOT EXISTS movies (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            title TEXT NOT NULL,
            caption TEXT,
            poster_chat_id INTEGER,
            poster_message_id INTEGER,
            message_ids TEXT,
            token TEXT UNIQUE,
            created_at TEXT
        )
        """)

        # 2. users table: User စာရင်းနှင့် ခွင့်ပြုချက်အခြေအနေသိမ်းရန်
        cur.execute("""
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY,
            is_vip INTEGER DEFAULT 0,
            banned INTEGER DEFAULT 0,
            approved INTEGER DEFAULT 0,
            created_at TEXT
        )
        """)

        # Table ရှိပြီးသားဖြစ်ပါက approved column ပါမပါ စစ်ဆေးပြီး ထည့်သွင်းခြင်း
        try:
            cur.execute("PRAGMA table_info(users)")
            columns = [column[1] for column in cur.fetchall()]
            if "approved" not in columns:
                cur.execute("ALTER TABLE users ADD COLUMN approved INTEGER DEFAULT 0")
        except Exception: 
            pass

        # 3. force_channels table: Join ခိုင်းမည့် Channel များသိမ်းရန်
        cur.execute("""
        CREATE TABLE IF NOT EXISTS force_channels (
            chat_id INTEGER PRIMARY KEY,
            name TEXT,
            invite_link TEXT
        )
        """)

        # 4. waiting_ads table: ဗီဒီယိုမပို့ခင်ပြမည့် ကြော်ငြာများသိမ်းရန်
        cur.execute("""
        CREATE TABLE IF NOT EXISTS waiting_ads (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            media_chat_id INTEGER,
            media_message_id INTEGER,
            url TEXT,
            text TEXT,
            created_at TEXT
        )
        """)

        # 5. settings table: Bot Configuration များသိမ်းရန်
        cur.execute("""
        CREATE TABLE IF NOT EXISTS settings (
            key TEXT PRIMARY KEY,
            value TEXT
        )
        """)

        # Default Settings များထည့်သွင်းခြင်း
        cur.execute("INSERT OR IGNORE INTO settings (key, value) VALUES ('force_join', 'on')")
        cur.execute("INSERT OR IGNORE INTO settings (key, value) VALUES ('series_link', 'https://t.me/seatvmm')")
        cur.execute("INSERT OR IGNORE INTO settings (key, value) VALUES ('movie_link', 'https://t.me/movieland1123')")

        conn.commit()
        conn.close()

# --- SETTINGS FUNCTIONS ---

def get_setting(key, default=None):
    conn = get_conn()
    c = conn.cursor()
    c.execute("SELECT value FROM settings WHERE key=?", (key,))
    row = c.fetchone()
    conn.close()
    return row["value"] if row else default

def set_setting(key, value):
    with _lock:
        conn = get_conn()
        c = conn.cursor()
        c.execute("INSERT OR REPLACE INTO settings (key, value) VALUES (?,?)", (key, str(value)))
        conn.commit()
        conn.close()

# --- MOVIE FUNCTIONS ---

def add_movie(title, caption, message_ids, poster_chat_id=None, poster_message_id=None, token=None):
    with _lock:
        conn = get_conn()
        cur = conn.cursor()
        now = datetime.utcnow().isoformat()
        if not token:
            token = str(uuid.uuid4())[:8]
        cur.execute("""
        INSERT INTO movies (title, caption, poster_chat_id, poster_message_id, message_ids, token, created_at)
        VALUES (?,?,?,?,?,?,?)
        """, (title, caption, poster_chat_id, poster_message_id, json.dumps(message_ids), token, now))
        mid = cur.lastrowid
        conn.commit()
        conn.close()
        return mid

def set_movie_poster(movie_id, chat_id, message_id):
    """ဇာတ်ကားအတွက် Poster သတ်မှတ်ရန်"""
    with _lock:
        conn = get_conn()
        cur = conn.cursor()
        cur.execute("UPDATE movies SET poster_chat_id=?, poster_message_id=? WHERE id=?", (chat_id, message_id, movie_id))
        conn.commit()
        conn.close()

def set_movie_token(movie_id, token):
    """ဇာတ်ကားအတွက် Link Token ပြောင်းရန်"""
    with _lock:
        conn = get_conn()
        cur = conn.cursor()
        cur.execute("UPDATE movies SET token=? WHERE id=?", (token, movie_id))
        conn.commit()
        conn.close()

def get_movie_by_id(movie_id):
    conn = get_conn()
    c = conn.cursor()
    c.execute("SELECT * FROM movies WHERE id = ?", (movie_id,))
    row = c.fetchone()
    conn.close()
    return dict(row) if row else None

def get_movie_by_token(token):
    conn = get_conn()
    c = conn.cursor()
    c.execute("SELECT * FROM movies WHERE token = ?", (token,))
    row = c.fetchone()
    conn.close()
    return dict(row) if row else None

def list_movies():
    conn = get_conn()
    c = conn.cursor()
    c.execute("SELECT * FROM movies ORDER BY id DESC")
    rows = c.fetchall()
    conn.close()
    return [dict(r) for r in rows]

# --- USER FUNCTIONS ---

def add_user_if_missing(user_id):
    with _lock:
        conn = get_conn()
        c = conn.cursor()
        c.execute("SELECT id FROM users WHERE id=?", (user_id,))
        if not c.fetchone():
            now = datetime.utcnow().isoformat()
            c.execute("INSERT INTO users (id, created_at, approved) VALUES (?,?,0)", (user_id, now))
            conn.commit()
        conn.close()

def set_approved(user_id, approved_val: bool):
    """User ကို အသုံးပြုခွင့်ပေးရန်/ပိတ်ရန်"""
    add_user_if_missing(user_id)
    with _lock:
        conn = get_conn()
        c = conn.cursor()
        c.execute("UPDATE users SET approved=? WHERE id=?", (1 if approved_val else 0, user_id))
        conn.commit()
        conn.close()

def is_approved(user_id):
    conn = get_conn()
    c = conn.cursor()
    try:
        c.execute("SELECT approved FROM users WHERE id=?", (user_id,))
        row = c.fetchone()
        conn.close()
        return bool(row["approved"]) if row else False
    except Exception:
        conn.close()
        return False

def set_vip(user_id, is_vip_val: bool):
    """User ကို VIP သတ်မှတ်ရန်"""
    add_user_if_missing(user_id)
    with _lock:
        conn = get_conn()
        c = conn.cursor()
        c.execute("UPDATE users SET is_vip=? WHERE id=?", (1 if is_vip_val else 0, user_id))
        conn.commit()
        conn.close()

def is_vip(user_id):
    conn = get_conn()
    c = conn.cursor()
    c.execute("SELECT is_vip FROM users WHERE id=?", (user_id,))
    row = c.fetchone()
    conn.close()
    return bool(row["is_vip"]) if row else False

# --- FORCE CHANNEL FUNCTIONS ---

def add_force_channel(chat_id, name=None, invite_link=None):
    with _lock:
        conn = get_conn()
        c = conn.cursor()
        c.execute("INSERT OR REPLACE INTO force_channels (chat_id, name, invite_link) VALUES (?,?,?)", (chat_id, name, invite_link))
        conn.commit()
        conn.close()

def list_force_channels():
    conn = get_conn()
    c = conn.cursor()
    c.execute("SELECT * FROM force_channels")
    rows = c.fetchall()
    conn.close()
    return [dict(r) for r in rows]

def delete_force_channel(chat_id):
    with _lock:
        conn = get_conn()
        c = conn.cursor()
        c.execute("DELETE FROM force_channels WHERE chat_id=?", (chat_id,))
        conn.commit()
        conn.close()

# --- ADS FUNCTIONS ---

def get_latest_waiting_ad():
    conn = get_conn()
    c = conn.cursor()
    c.execute("SELECT * FROM waiting_ads ORDER BY id DESC LIMIT 1")
    row = c.fetchone()
    conn.close()
    return dict(row) if row else None
