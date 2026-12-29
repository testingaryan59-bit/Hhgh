"""
╔══════════════════════════════════════════════════════════════╗
║   ARYAN SMS TOWER BOT v8.1 — FULL FIXED EDITION              ║
║   ReplyKeyboard + Slash Commands + Inline Help Buttons       ║
║   Owner/Admin separate menu · TG Broadcast · Ban/Unban       ║
╚══════════════════════════════════════════════════════════════╝

pip install aiogram==3.17.0 aiohttp>=3.10.0 aiosqlite uvloop
pip install playwright && playwright install chromium
"""
from __future__ import annotations

import asyncio
import csv
import html
import io
import json
import logging
import os
import random
import re
import time
from datetime import datetime, timedelta
from typing import Any, Optional
from zoneinfo import ZoneInfo

import aiohttp
import aiosqlite
from aiogram import Bot, Dispatcher, F, Router
from aiogram.exceptions import TelegramBadRequest
from aiogram.filters import Command
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.fsm.storage.memory import MemoryStorage
from aiogram.types import (
    KeyboardButton,
    Message,
    ReplyKeyboardMarkup,
    InlineKeyboardMarkup,
    InlineKeyboardButton,
    CallbackQuery,
    FSInputFile,
)

try:
    from aiohttp import web
    HAS_WEB = True
except ImportError:
    HAS_WEB = False

try:
    from playwright.async_api import async_playwright
    HAS_PLAYWRIGHT = True
except ImportError:
    HAS_PLAYWRIGHT = False

# ══════════════════════════════════════════════════════════════
# CONFIG
# ══════════════════════════════════════════════════════════════
BOT_TOKEN      = os.getenv("BOT_TOKEN", "9247575878:AAEVvs0LGgJ2PpKJay8xfMPsZimbUWMXJ3M")
OWNER_ID       = int(os.getenv("OWNER_ID", "7949539794"))
ADMIN_ID       = int(os.getenv("ADMIN_ID", "8897775081"))
OWNER_USERNAME = os.getenv("OWNER_USERNAME", "@Aryan_babu99")
FB_LOG_CH      = int(os.getenv("FB_LOG_CH", "-1004379319158"))
FORCE_CH_ID    = int(os.getenv("FORCE_CH_ID", "-1003223668976"))
FORCE_CH_LINK  = os.getenv("FORCE_CH_LINK", "https://t.me/CIPHER889988")
DB_PATH        = os.getenv("DB_PATH", "/data/sms_tower.db")
PORT           = int(os.getenv("PORT", "8080"))

WA_HEADLESS         = os.getenv("WA_HEADLESS", "1") == "1"
WA_MAX_CONTEXTS     = int(os.getenv("WA_MAX_CONTEXTS", "3"))
WA_IDLE_TIMEOUT     = int(os.getenv("WA_IDLE_TIMEOUT", "300"))
WA_SESSION_DIR      = os.getenv("WA_SESSION_DIR", "/data/wa_sessions")
WA_APK_DIR          = os.getenv("WA_APK_DIR", "/data/wa_apk")
WA_QR_TIMEOUT       = int(os.getenv("WA_QR_TIMEOUT", "120"))
WA_MESSAGE_DELAY    = float(os.getenv("WA_MESSAGE_DELAY", "10"))
WA_MAX_RETRIES      = int(os.getenv("WA_MAX_RETRIES", "3"))
WA_CREDITS_PER_SEND = int(os.getenv("WA_CREDITS_PER_SEND", "2"))
WA_INITIAL_CREDITS  = int(os.getenv("WA_INITIAL_CREDITS", "10"))
RC_API_URL = os.getenv(
    "RC_API_URL",
    "https://rc-info-1api.onrender.com/api/vehicle-info?rc=rc_number")

IST = ZoneInfo("Asia/Kolkata")
HARD_ADMINS = {OWNER_ID, ADMIN_ID}
CAPACITY_PER_DEVICE = 100
SCAN_CONCURRENCY = 40
SEND_CONCURRENCY = 30
PROGRESS_INTERVAL = 1.5

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s — %(message)s",
    datefmt="%H:%M:%S")
log = logging.getLogger("SmsTower")

# ══════════════════════════════════════════════════════════════
# PREMIUM EMOJI
# ══════════════════════════════════════════════════════════════
_EMOJI = {
    "fire":   ("6235628846855492222", "🔥"),
    "rocket": ("6235572922086331108", "🚀"),
    "bolt":   ("6235582469798630291", "⚡"),
    "bell":   ("6235717714023814969", "🔔"),
    "gear":   ("6238042150324409739", "⚙️"),
    "clock":  ("6111493206690499107", "🕐"),
    "chart":  ("6147565374289220368", "📊"),
    "heart":  ("6147617184479711380", "❤️"),
    "money":  ("6235628846855492222", "💰"),
    "phone":  ("6235572922086331108", "📱"),
    "tv":     ("6147617184479711380", "📺"),
    "check":  ("6111493206690499107", "✅"),
    "cross":  ("6147565374289220368", "❌"),
    "wa":     ("6235628846855492222", "📲"),
    "box":    ("6235717714023814969", "📦"),
    "star":   ("6111493206690499107", "⭐"),
    "gem":    ("6235628846855492222", "💎"),
}


def em(k: str) -> str:
    eid, fb = _EMOJI.get(k, (None, "▪️"))
    return f'<tg-emoji emoji-id="{eid}">{fb}</tg-emoji>' if eid else fb


def strip_html(text: str) -> str:
    text = re.sub(r'<tg-emoji[^>]*>([^<]*)</tg-emoji>', r'\1', text or "")
    text = re.sub(r'<[^>]+>', '', text)
    return (text.replace("&lt;", "<").replace("&gt;", ">")
                .replace("&amp;", "&").strip())


def box(t: str) -> str:
    return f"┌─── <b>{t}</b> ───┐"


def endbox() -> str:
    return "└───────────────────────┘"


def ist_now() -> str:
    return datetime.now(IST).strftime("%d/%m/%Y %H:%M:%S")


def fmt_ist(ts: int) -> str:
    return datetime.fromtimestamp(ts, IST).strftime("%d %b, %H:%M IST")


# ══════════════════════════════════════════════════════════════
# PARSERS
# ══════════════════════════════════════════════════════════════
NUM_RE = re.compile(r'\+?\d[\d\s\-]{8,}\d')
URL_RE = re.compile(r'https?://[\w\-\.]+')


def norm_phone(raw: str) -> Optional[str]:
    d = re.sub(r'\D', '', raw or '')
    if len(d) == 10 and d[0] in '6789':
        return '+91' + d
    if len(d) == 11 and d[0] == '0' and d[1] in '6789':
        return '+91' + d[1:]
    if len(d) == 12 and d.startswith('91') and d[2] in '6789':
        return '+' + d
    if len(d) == 13 and d.startswith('091') and d[3] in '6789':
        return '+91' + d[3:]
    return None


def extract_numbers(text: str) -> list[str]:
    seen, out = set(), []
    for r in NUM_RE.findall(text or ""):
        n = norm_phone(r)
        if n and n not in seen:
            seen.add(n)
            out.append(n)
    return out


def extract_urls(text: str) -> list[str]:
    seen, out = set(), []
    for u in URL_RE.findall(text or ""):
        u = u.rstrip("/.,;:").strip()
        if u and u not in seen:
            seen.add(u)
            out.append(u)
    return out


def parse_mp_pairs(text: str) -> tuple[list[dict], list[str]]:
    rows, skips, seen = [], [], set()
    lines = [l.strip() for l in text.splitlines() if l.strip()]
    for i, line in enumerate(lines, 1):
        if i == 1 and any(h in line.upper() for h in ("VEHICLE", "PHONE")) \
           and not any(ch.isdigit() for ch in line):
            continue
        parts = re.split(r'\s*[|,;\t]\s*|\s{2,}', line, maxsplit=1)
        if len(parts) < 2:
            skips.append(f"L{i}: no sep")
            continue
        veh = parts[0].strip().upper()
        ph = norm_phone(parts[1].strip())
        if not veh or not ph:
            skips.append(f"L{i}: bad")
            continue
        if ph in seen:
            skips.append(f"L{i}: dup")
            continue
        seen.add(ph)
        rows.append({
            "VEHICLE": veh, "vehicle": veh,
            "number": ph, "phone": ph, "NUMBER": ph, "PHONE": ph,
        })
    return rows, skips


def parse_upload(filename: str, content: str) -> tuple[list[str], list[dict], list[str]]:
    lines = [l for l in content.splitlines() if l.strip()]
    if not lines:
        return [], [], ["Empty"]
    if filename.lower().endswith((".csv", ".tsv")) or (
            len(lines) > 1 and ("," in lines[0] or "\t" in lines[0])):
        try:
            dialect = csv.Sniffer().sniff("\n".join(lines[:20]), delimiters=",\t;|")
            reader = csv.DictReader(io.StringIO(content), dialect=dialect)
            if reader.fieldnames:
                columns = [c.strip() for c in reader.fieldnames if c]
                rows, skips, seen = [], [], set()
                for i, row in enumerate(reader, 2):
                    clean = {
                        (k.strip() if isinstance(k, str) else str(k)): (v or "").strip()
                        for k, v in row.items() if k is not None}
                    if not any(clean.values()):
                        continue
                    phone = None
                    for v in clean.values():
                        n = norm_phone(v)
                        if n:
                            phone = n
                            break
                    if not phone:
                        skips.append(f"R{i}: no phone")
                        continue
                    if phone in seen:
                        skips.append(f"R{i}: dup")
                        continue
                    seen.add(phone)
                    clean["number"] = phone
                    clean["phone"] = phone
                    clean.setdefault("NUMBER", phone)
                    clean.setdefault("PHONE", phone)
                    rows.append(clean)
                if rows:
                    return columns, rows, skips
        except Exception:
            pass
    rows = [{"number": n, "phone": n, "NUMBER": n, "PHONE": n}
            for n in extract_numbers(content)]
    return ["number"], rows, [] if rows else ["No valid numbers"]


def render_template(body: str, row: dict) -> str:
    def repl(m):
        k = m.group(1).strip()
        low = {kk.lower(): vv for kk, vv in row.items()}
        if k in row:
            return str(row[k])
        if k.lower() in low:
            return str(low[k.lower()])
        if k.upper() in ("NUMBER", "PHONE", "MOBILE", "TO"):
            return row.get("number", row.get("phone", ""))
        if k.upper() == "VEHICLE":
            return row.get("VEHICLE", row.get("vehicle", ""))
        return ""
    return re.sub(r'\{([^{}]+)\}', repl, body or "")


def parse_ist_hhmm(text: str) -> Optional[int]:
    s = text.strip().replace(".", ":")
    m = re.match(r'^(\d{1,2}):(\d{2})$', s)
    if not m:
        return None
    hh, mm = int(m.group(1)), int(m.group(2))
    if hh > 23 or mm > 59:
        return None
    now = datetime.now(IST)
    target = now.replace(hour=hh, minute=mm, second=0, microsecond=0)
    if target <= now + timedelta(seconds=30):
        target += timedelta(days=1)
    return int(target.timestamp())


def gen_rc_range(start_rc: str, count: int) -> list[str]:
    start = re.sub(r'[\s\-]', '', start_rc).upper()
    m = re.match(r'^([A-Z]{2})(\d{2})([A-Z]{1,2})(\d+)$', start)
    if not m:
        raise ValueError("Invalid RC format")
    state, dist, series, num = m.groups()
    start_num = int(num)
    num_len = max(4, len(num))
    prefix = state + dist + series
    return [f"{prefix}{str(start_num + i).zfill(num_len)}"
            for i in range(count)]


# ══════════════════════════════════════════════════════════════
# DATABASE
# ══════════════════════════════════════════════════════════════
class Store:
    def __init__(self, path: str):
        self.path = path
        self._c: Optional[aiosqlite.Connection] = None
        self._lock = asyncio.Lock()

    async def connect(self):
        os.makedirs(os.path.dirname(self.path) or ".", exist_ok=True)
        self._c = await aiosqlite.connect(self.path)
        self._c.row_factory = aiosqlite.Row
        await self._c.execute("PRAGMA journal_mode = WAL")
        await self._c.executescript("""
            CREATE TABLE IF NOT EXISTS users (
                uid INTEGER PRIMARY KEY,
                username TEXT NOT NULL DEFAULT '',
                banned INTEGER NOT NULL DEFAULT 0,
                created_at INTEGER NOT NULL DEFAULT 0,
                wa_authenticated INTEGER NOT NULL DEFAULT 0,
                wa_session_path TEXT NOT NULL DEFAULT '',
                wa_last_auth INTEGER NOT NULL DEFAULT 0,
                wa_credits INTEGER NOT NULL DEFAULT 10,
                wa_apk_file_id TEXT NOT NULL DEFAULT '',
                wa_custom_message TEXT NOT NULL DEFAULT '',
                wa_total_sent INTEGER NOT NULL DEFAULT 0,
                wa_total_failed INTEGER NOT NULL DEFAULT 0,
                wa_total_tasks INTEGER NOT NULL DEFAULT 0
            );
            CREATE TABLE IF NOT EXISTS admins (uid INTEGER PRIMARY KEY);
            CREATE TABLE IF NOT EXISTS firebases (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                uid INTEGER NOT NULL,
                url TEXT NOT NULL,
                added_at INTEGER NOT NULL DEFAULT 0,
                UNIQUE(uid, url)
            );
            CREATE TABLE IF NOT EXISTS uploaded_data (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                uid INTEGER NOT NULL,
                filename TEXT NOT NULL,
                columns TEXT NOT NULL,
                rows_json TEXT NOT NULL,
                row_count INTEGER NOT NULL DEFAULT 0,
                created_at INTEGER NOT NULL
            );
            CREATE TABLE IF NOT EXISTS templates (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                uid INTEGER NOT NULL,
                name TEXT NOT NULL,
                body TEXT NOT NULL,
                created_at INTEGER NOT NULL
            );
            CREATE TABLE IF NOT EXISTS prefs (
                uid INTEGER PRIMARY KEY,
                active_template_id INTEGER,
                active_data_id INTEGER
            );
            CREATE TABLE IF NOT EXISTS schedules (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                uid INTEGER NOT NULL,
                filename TEXT DEFAULT '',
                template_name TEXT DEFAULT '',
                template_body TEXT DEFAULT '',
                rows_json TEXT NOT NULL,
                firebase_urls TEXT NOT NULL,
                sms_per_number INTEGER DEFAULT 1,
                schedule_at INTEGER NOT NULL,
                status TEXT DEFAULT 'pending',
                total INTEGER DEFAULT 0,
                sent INTEGER DEFAULT 0,
                failed INTEGER DEFAULT 0,
                started_at INTEGER DEFAULT 0,
                ended_at INTEGER DEFAULT 0,
                created_at INTEGER DEFAULT 0
            );
            CREATE TABLE IF NOT EXISTS settings (key TEXT PRIMARY KEY, value TEXT);
            CREATE TABLE IF NOT EXISTS fb_log (url TEXT PRIMARY KEY, first_seen INTEGER);
            CREATE TABLE IF NOT EXISTS wa_tasks (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                task_id TEXT UNIQUE,
                uid INTEGER NOT NULL,
                rc_start TEXT NOT NULL,
                count INTEGER NOT NULL,
                status TEXT DEFAULT 'pending',
                targets_found INTEGER DEFAULT 0,
                sent INTEGER DEFAULT 0,
                failed INTEGER DEFAULT 0,
                credits_used INTEGER DEFAULT 0,
                created_at INTEGER NOT NULL,
                started_at INTEGER DEFAULT 0,
                completed_at INTEGER DEFAULT 0,
                error_message TEXT DEFAULT ''
            );
        """)
        await self._c.commit()
        for a in HARD_ADMINS:
            await self.add_admin(a)
        await self.set_setting("bot_on", "1")

    async def set_setting(self, k, v):
        async with self._lock:
            await self._c.execute(
                "INSERT INTO settings(key,value) VALUES(?,?) "
                "ON CONFLICT(key) DO UPDATE SET value=excluded.value", (k, v))
            await self._c.commit()

    async def get_setting(self, k, d=""):
        async with self._c.execute("SELECT value FROM settings WHERE key=?", (k,)) as cur:
            r = await cur.fetchone()
            return r["value"] if r else d

    async def ensure_user(self, uid, username=""):
        async with self._lock:
            await self._c.execute(
                "INSERT OR IGNORE INTO users(uid,username,created_at,wa_credits) "
                "VALUES(?,?,?,?)",
                (uid, username or "", int(time.time()), WA_INITIAL_CREDITS))
            if username:
                await self._c.execute(
                    "UPDATE users SET username=? WHERE uid=? AND username=''",
                    (username, uid))
            await self._c.execute("INSERT OR IGNORE INTO prefs(uid) VALUES(?)", (uid,))
            await self._c.commit()

    async def get_user(self, uid):
        async with self._c.execute("SELECT * FROM users WHERE uid=?", (uid,)) as cur:
            r = await cur.fetchone()
            return dict(r) if r else {
                "uid": uid, "username": "", "banned": 0,
                "wa_authenticated": 0, "wa_credits": WA_INITIAL_CREDITS,
                "wa_apk_file_id": "", "wa_custom_message": "",
                "wa_total_sent": 0, "wa_total_failed": 0, "wa_total_tasks": 0,
            }

    async def get_all_users(self):
        async with self._c.execute("SELECT * FROM users ORDER BY created_at DESC") as cur:
            return [dict(r) for r in await cur.fetchall()]

    async def update_user(self, uid, **fields):
        if not fields:
            return
        cols = ",".join(f"{k}=?" for k in fields)
        async with self._lock:
            await self._c.execute(
                f"UPDATE users SET {cols} WHERE uid=?",
                list(fields.values()) + [uid])
            await self._c.commit()

    async def is_admin(self, uid):
        if uid in HARD_ADMINS:
            return True
        async with self._c.execute("SELECT 1 FROM admins WHERE uid=?", (uid,)) as cur:
            return await cur.fetchone() is not None

    async def add_admin(self, uid):
        async with self._lock:
            cur = await self._c.execute(
                "INSERT OR IGNORE INTO admins(uid) VALUES(?)", (uid,))
            await self._c.commit()
            return cur.rowcount > 0

    async def remove_admin(self, uid):
        if uid in HARD_ADMINS:
            return False
        async with self._lock:
            cur = await self._c.execute(
                "DELETE FROM admins WHERE uid=?", (uid,))
            await self._c.commit()
            return cur.rowcount > 0

    async def get_prefs(self, uid):
        async with self._c.execute("SELECT * FROM prefs WHERE uid=?", (uid,)) as cur:
            r = await cur.fetchone()
            return dict(r) if r else {"uid": uid, "active_template_id": None, "active_data_id": None}

    async def set_pref(self, uid, **fields):
        await self.ensure_user(uid)
        if not fields:
            return
        cols = ",".join(f"{k}=?" for k in fields)
        async with self._lock:
            await self._c.execute(
                f"UPDATE prefs SET {cols} WHERE uid=?",
                list(fields.values()) + [uid])
            await self._c.commit()

    async def add_firebase(self, uid, url):
        async with self._lock:
            cur = await self._c.execute(
                "INSERT OR IGNORE INTO firebases(uid,url,added_at) VALUES(?,?,?)",
                (uid, url, int(time.time())))
            await self._c.commit()
            return cur.rowcount > 0

    async def get_user_firebases(self, uid):
        async with self._c.execute(
            "SELECT * FROM firebases WHERE uid=? ORDER BY id", (uid,)) as cur:
            return [dict(r) for r in await cur.fetchall()]

    async def get_all_firebases(self):
        async with self._c.execute("SELECT * FROM firebases ORDER BY id") as cur:
            return [dict(r) for r in await cur.fetchall()]

    async def get_unique_all_urls(self):
        async with self._c.execute("SELECT DISTINCT url FROM firebases") as cur:
            return [r["url"] for r in await cur.fetchall()]

    async def remove_firebase(self, uid, fb_id):
        async with self._lock:
            cur = await self._c.execute(
                "DELETE FROM firebases WHERE uid=? AND id=?", (uid, fb_id))
            await self._c.commit()
            return cur.rowcount > 0

    async def fb_log_mark(self, url):
        async with self._lock:
            cur = await self._c.execute(
                "INSERT OR IGNORE INTO fb_log(url,first_seen) VALUES(?,?)",
                (url, int(time.time())))
            await self._c.commit()
            return cur.rowcount > 0

    async def save_data(self, uid, filename, columns, rows):
        async with self._lock:
            cur = await self._c.execute(
                "INSERT INTO uploaded_data(uid,filename,columns,rows_json,row_count,created_at) "
                "VALUES(?,?,?,?,?,?)",
                (uid, filename, json.dumps(columns), json.dumps(rows),
                 len(rows), int(time.time())))
            did = cur.lastrowid
            await self._c.execute(
                "INSERT INTO prefs(uid,active_data_id) VALUES(?,?) "
                "ON CONFLICT(uid) DO UPDATE SET active_data_id=excluded.active_data_id",
                (uid, did))
            await self._c.commit()
            return did

    async def get_data(self, did):
        if not did:
            return None
        async with self._c.execute("SELECT * FROM uploaded_data WHERE id=?", (did,)) as cur:
            r = await cur.fetchone()
            if not r:
                return None
            d = dict(r)
            d["columns"] = json.loads(d["columns"] or "[]")
            d["rows"] = json.loads(d["rows_json"] or "[]")
            return d

    async def get_active_data(self, uid):
        p = await self.get_prefs(uid)
        if p["active_data_id"]:
            d = await self.get_data(p["active_data_id"])
            if d:
                return d
        async with self._c.execute(
            "SELECT id FROM uploaded_data WHERE uid=? ORDER BY id DESC LIMIT 1",
            (uid,)) as cur:
            r = await cur.fetchone()
            if r:
                return await self.get_data(r["id"])
        return None

    async def save_template(self, uid, name, body):
        async with self._lock:
            cur = await self._c.execute(
                "INSERT INTO templates(uid,name,body,created_at) VALUES(?,?,?,?)",
                (uid, name, body, int(time.time())))
            tid = cur.lastrowid
            await self._c.execute(
                "INSERT INTO prefs(uid,active_template_id) VALUES(?,?) "
                "ON CONFLICT(uid) DO UPDATE SET active_template_id=excluded.active_template_id",
                (uid, tid))
            await self._c.commit()
            return tid

    async def list_templates(self, uid):
        async with self._c.execute(
            "SELECT * FROM templates WHERE uid=? ORDER BY id DESC", (uid,)) as cur:
            return [dict(r) for r in await cur.fetchall()]

    async def get_template(self, tid):
        if not tid:
            return None
        async with self._c.execute("SELECT * FROM templates WHERE id=?", (tid,)) as cur:
            r = await cur.fetchone()
            return dict(r) if r else None

    async def get_active_template(self, uid):
        p = await self.get_prefs(uid)
        if p["active_template_id"]:
            t = await self.get_template(p["active_template_id"])
            if t:
                return t
        async with self._c.execute(
            "SELECT * FROM templates WHERE uid=? ORDER BY id DESC LIMIT 1",
            (uid,)) as cur:
            r = await cur.fetchone()
            return dict(r) if r else None

    async def delete_template(self, uid, tid):
        async with self._lock:
            cur = await self._c.execute(
                "DELETE FROM templates WHERE uid=? AND id=?", (uid, tid))
            await self._c.execute(
                "UPDATE prefs SET active_template_id=NULL "
                "WHERE uid=? AND active_template_id=?", (uid, tid))
            await self._c.commit()
            return cur.rowcount > 0

    async def add_schedule(self, uid, filename, tpl_name, tpl_body,
                           rows, fb_urls, count, sched_at):
        async with self._lock:
            cur = await self._c.execute(
                "INSERT INTO schedules(uid,filename,template_name,template_body,"
                "rows_json,firebase_urls,sms_per_number,schedule_at,total,status,created_at) "
                "VALUES(?,?,?,?,?,?,?,?,?,'pending',?)",
                (uid, filename, tpl_name, tpl_body, json.dumps(rows),
                 json.dumps(fb_urls), count, sched_at, len(rows), int(time.time())))
            await self._c.commit()
            return cur.lastrowid

    async def get_due_schedules(self, now):
        async with self._c.execute(
            "SELECT * FROM schedules WHERE status='pending' AND schedule_at<=?",
            (now,)) as cur:
            rows = [dict(r) for r in await cur.fetchall()]
            for r in rows:
                r["rows"] = json.loads(r["rows_json"] or "[]")
                r["firebase_urls"] = json.loads(r["firebase_urls"] or "[]")
            return rows

    async def mark_schedule(self, sid, status, **fields):
        cols = "status=?" + ("".join(f",{k}=?" for k in fields) if fields else "")
        async with self._lock:
            await self._c.execute(
                f"UPDATE schedules SET {cols} WHERE id=?",
                [status] + list(fields.values()) + [sid])
            await self._c.commit()

    async def add_wa_task(self, uid, rc_start, count):
        task_id = f"wa_{uid}_{int(time.time())}_{random.randint(1000, 9999)}"
        async with self._lock:
            await self._c.execute(
                "INSERT INTO wa_tasks(task_id,uid,rc_start,count,status,created_at) "
                "VALUES(?,?,?,?,'pending',?)",
                (task_id, uid, rc_start, count, int(time.time())))
            await self._c.execute(
                "UPDATE users SET wa_total_tasks = wa_total_tasks + 1 WHERE uid=?",
                (uid,))
            await self._c.commit()
        return task_id

    async def update_wa_task(self, task_id, **fields):
        if not fields:
            return
        cols = ",".join(f"{k}=?" for k in fields)
        async with self._lock:
            await self._c.execute(
                f"UPDATE wa_tasks SET {cols} WHERE task_id=?",
                list(fields.values()) + [task_id])
            await self._c.commit()

    async def get_user_wa_tasks(self, uid, limit=10):
        async with self._c.execute(
            "SELECT * FROM wa_tasks WHERE uid=? ORDER BY id DESC LIMIT ?",
            (uid, limit)) as cur:
            return [dict(r) for r in await cur.fetchall()]

    async def get_all_wa_tasks(self, limit=50):
        async with self._c.execute(
            "SELECT * FROM wa_tasks ORDER BY id DESC LIMIT ?", (limit,)) as cur:
            return [dict(r) for r in await cur.fetchall()]

    async def add_wa_credits(self, uid, amt):
        async with self._lock:
            await self._c.execute(
                "UPDATE users SET wa_credits = wa_credits + ? WHERE uid=?",
                (amt, uid))
            await self._c.commit()

    async def deduct_wa_credits(self, uid, amt):
        async with self._lock:
            cur = await self._c.execute(
                "UPDATE users SET wa_credits = wa_credits - ? "
                "WHERE uid=? AND wa_credits >= ?",
                (amt, uid, amt))
            await self._c.commit()
            return cur.rowcount > 0

    async def close(self):
        if self._c:
            await self._c.close()


DB: Store = None

# ══════════════════════════════════════════════════════════════
# FIREBASE CLIENT
# ══════════════════════════════════════════════════════════════
class FBC:
    def __init__(self):
        self._sess: Optional[aiohttp.ClientSession] = None

    def session(self):
        if self._sess is None or self._sess.closed:
            self._sess = aiohttp.ClientSession(
                connector=aiohttp.TCPConnector(limit=0, ttl_dns_cache=300),
                timeout=aiohttp.ClientTimeout(total=12))
        return self._sess

    async def close(self):
        if self._sess and not self._sess.closed:
            await self._sess.close()

    async def get_clients(self, base):
        try:
            async with self.session().get(
                f"{base.rstrip('/')}/clients.json",
                timeout=aiohttp.ClientTimeout(total=10)) as r:
                if r.status != 200:
                    return {}
                d = await r.json(content_type=None)
                return d if isinstance(d, dict) else {}
        except Exception:
            return {}

    async def send(self, base, dev_id, slot, to, msg):
        url = f"{base.rstrip('/')}/clients/{dev_id}/webhookEvent/sendSms.json"
        payload = {
            "from": slot, "to": to.strip(), "message": msg.strip(),
            "isSended": False, "timestamp": int(time.time()),
        }
        try:
            async with self.session().put(
                url, json=payload, timeout=aiohttp.ClientTimeout(total=8)) as r:
                return 200 <= r.status < 300
        except Exception:
            return False


FB = FBC()


def dev_online(d):
    if not isinstance(d, dict):
        return False
    return bool(d.get("status") is True or d.get("isOnline") or d.get("online")
                or d.get("status") in ("online", "active"))


async def scan_firebases(urls: list[str], prog_cb=None):
    devices, scanned = [], 0
    total = len(urls)
    sem = asyncio.Semaphore(SCAN_CONCURRENCY)

    async def one(u):
        nonlocal scanned
        async with sem:
            clients = await FB.get_clients(u)
        scanned += 1
        if prog_cb:
            try:
                await prog_cb(scanned, total)
            except Exception:
                pass
        local = []
        for dev_id, dd in clients.items():
            if dev_online(dd):
                sims = dd.get("sims", []) if isinstance(dd, dict) else []
                local.append((u, dev_id, sims))
        return local

    results = await asyncio.gather(*(one(u) for u in urls), return_exceptions=True)
    for r in results:
        if isinstance(r, list):
            devices.extend(r)
    return devices, len(devices)


# ══════════════════════════════════════════════════════════════
# RC API
# ══════════════════════════════════════════════════════════════
async def fetch_rc_info(rc: str) -> Optional[dict]:
    url = RC_API_URL.replace("rc_number", rc)
    try:
        async with FB.session().get(url, timeout=aiohttp.ClientTimeout(total=10)) as r:
            if r.status == 200:
                return await r.json(content_type=None)
    except Exception as e:
        log.debug(f"RC API err {rc}: {e}")
    return None


def extract_rc_fields(info: Optional[dict]) -> tuple[str, str, str]:
    if not info or info.get("status") != "success":
        return "Vehicle Owner", "", "Unknown"
    basic = info.get("basic_info", {}) or {}
    owner = (basic.get("owner_name") or "").replace("*", "").strip()
    if not owner or owner == "Not Available":
        owner = "Vehicle Owner"
    phone = basic.get("phone") or ""
    if phone and phone not in ("Not Available", "NA"):
        phone = re.sub(r'[^0-9+]', '', phone)
        if len(phone) == 10:
            phone = "+91" + phone
        elif len(phone) == 12 and phone.startswith("91"):
            phone = "+" + phone
        elif not phone.startswith("+"):
            phone = "+" + phone
    else:
        phone = ""
    insurance = info.get("insurance", {}) or {}
    status = insurance.get("status", "")
    if not status:
        validity = info.get("validity", {}) or {}
        iu = validity.get("insurance_upto", "")
        status = f"Valid until {iu}" if iu and iu != "NA" else "Unknown"
    return owner, phone, status


# ══════════════════════════════════════════════════════════════
# WHATSAPP MANAGER
# ══════════════════════════════════════════════════════════════
class WAManager:
    def __init__(self):
        self._playwright = None
        self._contexts: dict[int, dict] = {}
        self._lock = asyncio.Lock()
        self._queue: asyncio.Queue = asyncio.Queue()
        self._worker_task: Optional[asyncio.Task] = None

    async def init(self):
        if not HAS_PLAYWRIGHT:
            log.warning("Playwright missing")
            return
        os.makedirs(WA_SESSION_DIR, exist_ok=True)
        os.makedirs(WA_APK_DIR, exist_ok=True)
        self._playwright = await async_playwright().start()
        self._worker_task = asyncio.create_task(self._worker_loop())

    async def close(self):
        if self._worker_task:
            self._worker_task.cancel()
        async with self._lock:
            for uid in list(self._contexts):
                try:
                    await self._contexts[uid]["ctx"].close()
                except Exception:
                    pass
            self._contexts.clear()
        if self._playwright:
            await self._playwright.stop()

    def active_count(self) -> int:
        return len(self._contexts)

    async def _get_or_create_context(self, uid: int):
        if uid in self._contexts:
            self._contexts[uid]["last_used"] = time.time()
            return self._contexts[uid]
        if len(self._contexts) >= WA_MAX_CONTEXTS:
            oldest = min(self._contexts.items(), key=lambda x: x[1]["last_used"])
            await self._close_context(oldest[0])
        if not self._playwright:
            raise RuntimeError("Playwright not initialized")
        sp = os.path.join(WA_SESSION_DIR, f"user_{uid}")
        os.makedirs(sp, exist_ok=True)
        ctx = await self._playwright.chromium.launch_persistent_context(
            user_data_dir=sp, headless=WA_HEADLESS,
            args=["--no-sandbox", "--disable-dev-shm-usage",
                  "--disable-blink-features=AutomationControlled"])
        page = ctx.pages[0] if ctx.pages else await ctx.new_page()
        data = {"ctx": ctx, "page": page, "last_used": time.time(), "session_path": sp}
        self._contexts[uid] = data
        return data

    async def _close_context(self, uid: int):
        data = self._contexts.pop(uid, None)
        if data:
            try:
                await data["ctx"].close()
            except Exception:
                pass

    async def generate_qr(self, uid: int) -> Optional[str]:
        if not HAS_PLAYWRIGHT:
            return None
        try:
            data = await self._get_or_create_context(uid)
            page = data["page"]
            await page.goto("https://web.whatsapp.com", timeout=60000)
            await page.wait_for_timeout(5000)
            try:
                await page.wait_for_selector('div[id="pane-side"]', timeout=10000)
                await DB.update_user(uid, wa_authenticated=1,
                                     wa_session_path=data["session_path"],
                                     wa_last_auth=int(time.time()))
                return "ALREADY_AUTH"
            except Exception:
                pass
            qr_el = None
            for _ in range(3):
                try:
                    qr_el = await page.wait_for_selector('canvas', timeout=20000)
                    if qr_el:
                        break
                except Exception:
                    await page.reload()
                    await page.wait_for_timeout(3000)
            if not qr_el:
                return None
            qr_bytes = await qr_el.screenshot()
            qr_path = os.path.join(WA_SESSION_DIR, f"qr_{uid}.png")
            with open(qr_path, "wb") as f:
                f.write(qr_bytes)
            asyncio.create_task(self._monitor_login(uid, qr_path))
            return qr_path
        except Exception as e:
            log.error(f"QR gen err {uid}: {e}")
            return None

    async def _monitor_login(self, uid: int, qr_path: str):
        try:
            data = self._contexts.get(uid)
            if not data:
                return
            page = data["page"]
            await page.wait_for_selector('div[id="pane-side"]',
                                          timeout=WA_QR_TIMEOUT * 1000)
            await DB.update_user(uid, wa_authenticated=1,
                                 wa_session_path=data["session_path"],
                                 wa_last_auth=int(time.time()))
            await self._close_context(uid)
        except Exception as e:
            log.debug(f"Login monitor fail {uid}: {e}")
            await self._close_context(uid)
        finally:
            if os.path.exists(qr_path):
                try:
                    os.remove(qr_path)
                except Exception:
                    pass

    async def send_message(self, uid: int, phone: str, message: str) -> tuple[bool, str]:
        if not HAS_PLAYWRIGHT:
            return False, "Playwright missing"
        try:
            data = await self._get_or_create_context(uid)
            page = data["page"]
            if "web.whatsapp.com" not in page.url:
                await page.goto("https://web.whatsapp.com", timeout=60000)
                await page.wait_for_timeout(5000)
                try:
                    await page.wait_for_selector('div[id="pane-side"]', timeout=10000)
                except Exception:
                    return False, "Not logged in"
            encoded = message.replace("\n", "%0A").replace("&", "%26").replace("#", "%23")
            chat_url = f"https://web.whatsapp.com/send?phone={phone}&text={encoded}"
            await page.goto(chat_url)
            await page.wait_for_timeout(4000)
            try:
                btn = await page.wait_for_selector(
                    'button[data-testid="compose-btn-send"]', timeout=10000)
                if btn:
                    await btn.click()
                    await page.wait_for_timeout(2000)
                    return True, "sent"
            except Exception:
                pass
            try:
                await page.keyboard.press("Enter")
                await page.wait_for_timeout(2000)
                return True, "sent_enter"
            except Exception as e:
                return False, str(e)[:50]
        except Exception as e:
            return False, str(e)[:50]

    async def _worker_loop(self):
        while True:
            try:
                task = await self._queue.get()
                await self._process_wa_task(task)
            except asyncio.CancelledError:
                return
            except Exception as e:
                log.error(f"WA worker err: {e}")
            await asyncio.sleep(1)

    async def _process_wa_task(self, task: dict):
        uid = task["uid"]
        task_id = task["task_id"]
        rc_start = task["rc_start"]
        count = task["count"]
        bot = task["bot"]
        status_msg = task["status_msg"]

        user = await DB.get_user(uid)
        await DB.update_wa_task(task_id, status="scanning",
                                started_at=int(time.time()))

        try:
            rcs = gen_rc_range(rc_start, count)
        except Exception as e:
            await DB.update_wa_task(task_id, status="failed", error_message=str(e))
            try:
                await status_msg.edit_text(
                    f"{em('cross')} <b>Invalid RC:</b> {e}", parse_mode="HTML")
            except Exception:
                pass
            return

        targets = []
        last_edit = [0.0]

        for i, rc in enumerate(rcs):
            info = await fetch_rc_info(rc)
            owner, phone, insurance = extract_rc_fields(info)
            targets.append({
                "rc": rc, "phone": phone,
                "owner": owner, "insurance": insurance,
            })
            if (time.time() - last_edit[0]) > PROGRESS_INTERVAL or i == len(rcs) - 1:
                last_edit[0] = time.time()
                pct = int(100 * (i + 1) / len(rcs))
                bar = "🟩" * (pct // 10) + "⬜" * (10 - pct // 10)
                pf = sum(1 for t in targets if t["phone"])
                try:
                    await status_msg.edit_text(
                        box("SCANNING VEHICLES") + "\n"
                        f"{bar} <b>{pct}%</b>\n"
                        f"🔍 Scanned: {i+1}/{len(rcs)}\n"
                        f"🎯 Phones: {pf}\n"
                        f"📊 RC-only: {len(targets) - pf}\n"
                        + endbox(), parse_mode="HTML")
                except Exception:
                    pass
            await asyncio.sleep(random.uniform(0.3, 0.8))

        await DB.update_wa_task(task_id, status="sending",
                                targets_found=len(targets))

        sendable = [t for t in targets if t["phone"]]
        if not sendable:
            await DB.update_wa_task(task_id, status="completed",
                                    completed_at=int(time.time()),
                                    error_message="no phones found")
            try:
                await status_msg.edit_text(
                    box("NO PHONES FOUND") + "\n"
                    f"Scanned {count} RC numbers\n"
                    "API returned no phones\n"
                    + endbox(), parse_mode="HTML")
            except Exception:
                pass
            return

        msg_tpl = user["wa_custom_message"] or (
            "🚨 RTO CHALLAN NOTICE 🚨\n\n"
            "Vehicle: {rc_number}\n"
            "Owner: {owner_name}\n"
            "Status: {insurance_status}\n\n"
            "Pay ₹1 to clear now: {apk_link}")

        sent = failed = 0
        for i, t in enumerate(sendable):
            try:
                msg_body = msg_tpl.format(
                    rc_number=t["rc"],
                    owner_name=t["owner"],
                    insurance_status=t["insurance"],
                    apk_link="Download APK from bot" if user["wa_apk_file_id"] else "Contact admin")
            except KeyError:
                msg_body = (f"🚨 RTO CHALLAN\nVehicle: {t['rc']}\n"
                            f"Owner: {t['owner']}\nStatus: {t['insurance']}")
            ok = False
            for _ in range(WA_MAX_RETRIES):
                ok, _ = await self.send_message(uid, t["phone"], msg_body)
                if ok:
                    break
                await asyncio.sleep(3)
            if ok:
                sent += 1
                await DB.deduct_wa_credits(uid, WA_CREDITS_PER_SEND)
            else:
                failed += 1
            await DB.update_wa_task(task_id, sent=sent, failed=failed,
                                    credits_used=sent * WA_CREDITS_PER_SEND)
            if (time.time() - last_edit[0]) > PROGRESS_INTERVAL or i == len(sendable) - 1:
                last_edit[0] = time.time()
                pct = int(100 * (i + 1) / len(sendable))
                bar = "🟩" * (pct // 10) + "⬜" * (10 - pct // 10)
                try:
                    await status_msg.edit_text(
                        box("SENDING WA MESSAGES") + "\n"
                        f"{bar} <b>{pct}%</b>\n"
                        f"✅ Sent: {sent}\n❌ Failed: {failed}\n"
                        f"📊 {i+1}/{len(sendable)}\n"
                        + endbox(), parse_mode="HTML")
                except Exception:
                    pass
            await asyncio.sleep(WA_MESSAGE_DELAY)

        await DB.update_wa_task(task_id, status="completed",
                                completed_at=int(time.time()))
        await self._close_context(uid)
        try:
            await status_msg.edit_text(
                box("WA BLAST COMPLETE") + "\n"
                f"✅ Sent: {sent}\n❌ Failed: {failed}\n"
                f"📊 Total: {len(sendable)}\n"
                f"💸 Credits used: {sent * WA_CREDITS_PER_SEND}\n"
                + endbox(), parse_mode="HTML")
        except Exception:
            pass


WA = WAManager()

# ══════════════════════════════════════════════════════════════
# GLOBAL STATE
# ══════════════════════════════════════════════════════════════
JOBS: dict[int, dict[str, Any]] = {}
PENDING_START: dict[int, dict] = {}
USER_MENU: dict[int, str] = {}


def set_menu(uid: int, menu: str):
    USER_MENU[uid] = menu


def get_menu(uid: int) -> str:
    return USER_MENU.get(uid, "main")


# ══════════════════════════════════════════════════════════════
# REPLY KEYBOARDS
# ══════════════════════════════════════════════════════════════
def kbd(rows: list[list[str]]) -> ReplyKeyboardMarkup:
    return ReplyKeyboardMarkup(
        keyboard=[[KeyboardButton(text=t) for t in r] for r in rows],
        resize_keyboard=True)


def kb_main(is_admin: bool) -> ReplyKeyboardMarkup:
    rows = [
        ["📤 Upload Data", "📝 Templates"],
        ["🔥 Firebase Hub", "📊 Analytics"],
        ["🚀 Broadcast", "⏸ Stop"],
        ["🕐 Schedule", "🚗 MParivahan"],
        ["📲 WhatsApp", "❓ Help"],
    ]
    if is_admin:
        rows.append(["👑 Admin"])
    return kbd(rows)


def kb_admin() -> ReplyKeyboardMarkup:
    return kbd([
        ["👥 Users", "⚙️ Settings"],
        ["📣 TG Broadcast", "🤖 Toggle Bot"],
        ["🔨 Ban", "🔓 Unban"],
        ["👑 Add Admin", "🚫 Del Admin"],
        ["🔀 Cross", "🗺️ State"],
        ["📲 WA Monitor", "💬 WA Bcast"],
        ["🏠 Back"],
    ])


def kb_firebase() -> ReplyKeyboardMarkup:
    return kbd([
        ["➕ Add Chat", "📁 Add File"],
        ["📋 My List", "🗑 Delete"],
        ["🏠 Back"],
    ])


def kb_templates() -> ReplyKeyboardMarkup:
    return kbd([
        ["➕ New", "♻️ Activate"],
        ["📋 List", "🗑 Delete"],
        ["🏠 Back"],
    ])


def kb_whatsapp(authenticated: bool) -> ReplyKeyboardMarkup:
    rows = [
        ["🔐 Connect" if not authenticated else "🔓 Logout",
         "📱 APK"],
        ["💬 Presets", "🔍 Scan"],
        ["📋 Tasks", "📊 Stats"],
        ["✏️ Custom", "🏠 Back"],
    ]
    return kbd(rows)


def kb_mp_source() -> ReplyKeyboardMarkup:
    return kbd([["💬 Chat", "📁 File"], ["🏠 Back"]])


def kb_mp_tpl() -> ReplyKeyboardMarkup:
    return kbd([
        ["🚔 Police", "📋 E-Challan"],
        ["✏️ Custom"],
        ["🏠 Back"],
    ])


def kb_confirm() -> ReplyKeyboardMarkup:
    return kbd([["✅ Send", "🕐 Schedule"], ["❌ Cancel"]])


def kb_cancel() -> ReplyKeyboardMarkup:
    return kbd([["❌ Cancel"]])


def kb_back() -> ReplyKeyboardMarkup:
    return kbd([["🏠 Back"]])


def kb_states() -> ReplyKeyboardMarkup:
    states = [
        ["MH Maharashtra", "DL Delhi"],
        ["UP UP", "KA Karnataka"],
        ["TN Tamil Nadu", "GJ Gujarat"],
        ["RJ Rajasthan", "WB West Bengal"],
        ["MP MP", "BR Bihar"],
        ["PB Punjab", "HR Haryana"],
        ["KL Kerala", "TS Telangana"],
        ["AP AP", "OD Odisha"],
        ["🏠 Back"],
    ]
    return kbd(states)


# ══════════════════════════════════════════════════════════════
# INLINE KEYBOARD — ALL COMMANDS
# ══════════════════════════════════════════════════════════════
def ikb_help() -> InlineKeyboardMarkup:
    cmds = [
        ("🚀 Broadcast", "cmd:broadcast"),
        ("🕐 Schedule", "cmd:schedule"),
        ("📤 Upload", "cmd:upload"),
        ("📝 Templates", "cmd:templates"),
        ("🔥 Firebase", "cmd:firebase"),
        ("📊 Analytics", "cmd:analytics"),
        ("🚗 MParivahan", "cmd:mparivahan"),
        ("📲 WhatsApp", "cmd:whatsapp"),
        ("🔐 WA Auth", "cmd:wa_auth"),
        ("🔓 WA Logout", "cmd:wa_logout"),
        ("📱 APK", "cmd:wa_apk"),
        ("💬 WA Presets", "cmd:wa_presets"),
        ("✏️ WA Custom", "cmd:wa_custom"),
        ("♻️ WA Reset", "cmd:wa_reset_msg"),
        ("🔍 WA Scan", "cmd:wa_scan"),
        ("📋 WA Tasks", "cmd:wa_tasks"),
        ("📊 WA Stats", "cmd:wa_stats"),
        ("👥 Users", "cmd:users"),
        ("⚙️ Settings", "cmd:settings"),
        ("📣 TG Broadcast", "cmd:gcast"),
        ("🔨 Ban", "cmd:ban"),
        ("🔓 Unban", "cmd:unban"),
        ("👑 Add Admin", "cmd:addadmin"),
        ("🚫 Del Admin", "cmd:deladmin"),
        ("💳 WA Credits", "cmd:wa_credits"),
        ("🔀 Cross", "cmd:cross"),
        ("🗺️ State", "cmd:state"),
        ("📲 WA Monitor", "cmd:wa_monitor"),
        ("💬 WA Bcast", "cmd:wa_bcast"),
        ("🤖 Toggle Bot", "cmd:togglebot"),
        ("❌ Cancel", "cmd:cancel"),
    ]
    rows = []
    for i in range(0, len(cmds), 2):
        pair = cmds[i:i + 2]
        rows.append([InlineKeyboardButton(text=t, callback_data=d) for t, d in pair])
    return InlineKeyboardMarkup(inline_keyboard=rows)


def ikb_admin_quick() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="📣 TG Broadcast", callback_data="cmd:gcast"),
         InlineKeyboardButton(text="👥 Users", callback_data="cmd:users")],
        [InlineKeyboardButton(text="🔨 Ban", callback_data="cmd:ban"),
         InlineKeyboardButton(text="🔓 Unban", callback_data="cmd:unban")],
        [InlineKeyboardButton(text="👑 Add Admin", callback_data="cmd:addadmin"),
         InlineKeyboardButton(text="🚫 Del Admin", callback_data="cmd:deladmin")],
        [InlineKeyboardButton(text="🔀 Cross", callback_data="cmd:cross"),
         InlineKeyboardButton(text="🗺️ State", callback_data="cmd:state")],
        [InlineKeyboardButton(text="📲 WA Monitor", callback_data="cmd:wa_monitor"),
         InlineKeyboardButton(text="💬 WA Bcast", callback_data="cmd:wa_bcast")],
        [InlineKeyboardButton(text="🤖 Toggle Bot", callback_data="cmd:togglebot")],
    ])


# ══════════════════════════════════════════════════════════════
# FSM
# ══════════════════════════════════════════════════════════════
class S(StatesGroup):
    upload_file = State()
    upload_chat = State()
    fb_chat = State()
    fb_file = State()
    fb_delete = State()
    tpl_name = State()
    tpl_body = State()
    tpl_select = State()
    tpl_delete = State()
    repeat_count = State()
    schedule_time = State()
    mp_data = State()
    mp_amount = State()
    mp_template_body = State()
    mp_link = State()
    wa_apk = State()
    wa_custom = State()
    wa_rc = State()
    wa_count = State()
    wa_bcast_msg = State()
    state_select = State()
    # admin
    admin_broadcast_msg = State()
    admin_ban_uid = State()
    admin_unban_uid = State()
    admin_add_uid = State()
    admin_del_uid = State()


# ══════════════════════════════════════════════════════════════
# ROUTER
# ══════════════════════════════════════════════════════════════
R = Router()


async def check_join(bot: Bot, uid: int) -> bool:
    if uid in HARD_ADMINS:
        return True
    try:
        m = await bot.get_chat_member(FORCE_CH_ID, uid)
        return m.status not in ("left", "kicked", "banned", "restricted")
    except Exception:
        return True


async def cc_text(uid: int, is_admin: bool) -> str:
    tpl = await DB.get_active_template(uid)
    data = await DB.get_active_data(uid)
    fbs = (await DB.get_unique_all_urls()) if is_admin else \
          [f["url"] for f in await DB.get_user_firebases(uid)]
    tpl_label = tpl["name"] if tpl else "None"
    data_label = f"{data['filename']} ({data['row_count']:,} rows)" if data else "None"
    user = await DB.get_user(uid)
    wa_status = "🟢 Connected" if user["wa_authenticated"] else "🔴 Not Connected"
    return "\n".join([
        box("CONTROL CENTER"),
        f"{em('gem')} <b>SMS TOWER — v8.1</b>",
        "━━━━━━━━━━━━━━━━━━━━━━━━━━━\n",
        f"{em('check')} <b>Template:</b> {html.escape(tpl_label)}",
        f"{em('box')} <b>Data:</b> {html.escape(data_label)}",
        f"{em('fire')} <b>Firebase:</b> {len(fbs):,} active",
        f"{em('wa')} <b>WhatsApp:</b> {wa_status}\n",
        f"{em('clock')} <b>IST:</b> {ist_now()}",
        f"{em('rocket')} <i>Tap button or use /help</i>",
        endbox(),
    ])


def admin_panel_text(users_count: int, wa_auth: int, active_ctx: int) -> str:
    return "\n".join([
        box("ADMIN PANEL"),
        f"👥 <b>Users:</b> {users_count}",
        f"📲 <b>WA Auth:</b> {wa_auth}",
        f"🟢 <b>Active Contexts:</b> {active_ctx}/{WA_MAX_CONTEXTS}\n",
        "━━━━━━━━━━━━━━━━━━━━━━━━━━━",
        "👑 <b>Owner/Admin Menu</b>",
        "Tap buttons below:",
        "• 📣 TG Broadcast — sab users ko msg",
        "• 🔨 Ban / 🔓 Unban — user manage",
        "• 👑 Add Admin / 🚫 Del Admin",
        "• 🔀 Cross / 🗺️ State / WA tools",
        endbox(),
    ])


@R.message(Command("start"))
async def cmd_start(msg: Message, state: FSMContext, bot: Bot):
    await state.clear()
    uid = msg.from_user.id
    is_admin = await DB.is_admin(uid)
    bot_on = (await DB.get_setting("bot_on", "1")) == "1"
    if not bot_on and not is_admin:
        await msg.answer(f"{em('cross')} Bot is OFF.", parse_mode="HTML")
        return
    await DB.ensure_user(uid, msg.from_user.username or "")
    user = await DB.get_user(uid)
    if user["banned"]:
        await msg.answer(f"{em('cross')} You are banned.", parse_mode="HTML")
        return
    if not await check_join(bot, uid):
        await msg.answer(
            f"{em('bell')} <b>Join first:</b>\n👉 {FORCE_CH_LINK}\n"
            "Then /start again.",
            parse_mode="HTML")
        return
    set_menu(uid, "main")
    t = await cc_text(uid, is_admin)
    await msg.answer(t, reply_markup=kb_main(is_admin), parse_mode="HTML")


@R.message(Command("menu"))
async def cmd_menu(msg: Message, state: FSMContext, bot: Bot):
    await state.clear()
    uid = msg.from_user.id
    is_admin = await DB.is_admin(uid)
    set_menu(uid, "main")
    t = await cc_text(uid, is_admin)
    await msg.answer(t, reply_markup=kb_main(is_admin), parse_mode="HTML")


@R.message(Command("cancel"))
async def cmd_cancel(msg: Message, state: FSMContext, bot: Bot):
    await state.clear()
    uid = msg.from_user.id
    is_admin = await DB.is_admin(uid)
    set_menu(uid, "main")
    await msg.answer(
        f"{em('cross')} <b>Cancelled</b>\n\n" + await cc_text(uid, is_admin),
        reply_markup=kb_main(is_admin), parse_mode="HTML")


@R.message(Command("help"))
async def cmd_help(msg: Message, state: FSMContext, bot: Bot):
    await msg.answer(
        box("HELP — COMMANDS") + "\n"
        f"{em('bolt')} <b>Core</b>\n"
        "/start /menu /cancel /help\n\n"
        f"{em('box')} <b>Data & Templates</b>\n"
        "/upload /fileupload /chatpaste\n"
        "/templates /newtemplate /listtemplates\n"
        "/usetemplate <id> /deltemplate <id>\n\n"
        f"{em('fire')} <b>Firebase</b>\n"
        "/firebase /addfb /addfbfile /listfb /delfb <id>\n\n"
        f"{em('rocket')} <b>Broadcast</b>\n"
        "/broadcast /stop /schedule /analytics\n"
        "/mparivahan\n\n"
        f"{em('wa')} <b>WhatsApp</b>\n"
        "/whatsapp /wa_auth /wa_logout /wa_apk\n"
        "/wa_presets /wa_custom /wa_reset_msg\n"
        "/wa_scan /wa_tasks /wa_stats\n\n"
        f"{em('gear')} <b>Admin</b>\n"
        "/admin /users /settings /togglebot\n"
        "/addadmin <uid> /deladmin <uid>\n"
        "/ban <uid> /unban <uid> /gcast <msg>\n"
        "/wa_credits <uid> <amt>\n"
        "/cross /state /wa_monitor /wa_bcast\n\n"
        "⬇️ <b>Tap inline button to run:</b>\n" + endbox(),
        parse_mode="HTML",
        reply_markup=ikb_help())


# ══════════════════════════════════════════════════════════════
# UPLOAD DATA
# ══════════════════════════════════════════════════════════════
@R.message(Command("upload"))
async def cmd_upload(msg: Message, state: FSMContext, bot: Bot):
    uid = msg.from_user.id
    set_menu(uid, "upload")
    await msg.answer(
        box("UPLOAD DATA") + "\n"
        f"{em('box')} <b>Two ways:</b>\n\n"
        f"{em('phone')} <b>Chat Paste</b> — /chatpaste\n"
        f"{em('rocket')} <b>File Upload</b> — /fileupload\n\n"
        "Supported: CSV / TXT / TSV / JSON\n"
        "Auto-detects 10/11/12/13-digit Indian numbers\n" + endbox(),
        reply_markup=kb_back(), parse_mode="HTML")


@R.message(Command("fileupload"))
async def cmd_fileupload(msg: Message, state: FSMContext, bot: Bot):
    await state.set_state(S.upload_file)
    await msg.answer(
        box("UPLOAD FILE") + "\n"
        "📁 Send .csv / .txt / .tsv / .json\n"
        "CSV header optional. Phone auto-detected.\n"
        "Type /cancel to abort.\n" + endbox(),
        reply_markup=kb_cancel(), parse_mode="HTML")


@R.message(Command("chatpaste"))
async def cmd_chatpaste(msg: Message, state: FSMContext, bot: Bot):
    await state.set_state(S.upload_chat)
    await msg.answer(
        box("PASTE NUMBERS") + "\n"
        "Send numbers in any format:\n"
        "• 9876543210\n• +919876543210\n• 919876543210\n\n"
        "Type /cancel to abort.\n" + endbox(),
        reply_markup=kb_cancel(), parse_mode="HTML")


# ══════════════════════════════════════════════════════════════
# TEMPLATES
# ══════════════════════════════════════════════════════════════
@R.message(Command("templates"))
async def cmd_templates(msg: Message, state: FSMContext, bot: Bot):
    await state.clear()
    uid = msg.from_user.id
    set_menu(uid, "templates")
    tpls = await DB.list_templates(uid)
    active = await DB.get_active_template(uid)
    lines = [box("TEMPLATE LIBRARY"), ""]
    if active:
        lines.append(f"{em('check')} <b>Active:</b> {html.escape(active['name'])}")
        lines.append(f"💬 {html.escape(active['body'][:150])}\n")
    lines.append(f"📦 <b>Saved:</b> {len(tpls)}\n")
    if tpls:
        for t in tpls[:10]:
            lines.append(f"<code>#{t['id']}</code> — {html.escape(t['name'])}")
    else:
        lines.append("<i>No templates yet</i>")
    lines.append(endbox())
    await msg.answer("\n".join(lines),
                     reply_markup=kb_templates(), parse_mode="HTML")


@R.message(Command("newtemplate"))
async def cmd_newtemplate(msg: Message, state: FSMContext, bot: Bot):
    await state.set_state(S.tpl_name)
    set_menu(msg.from_user.id, "templates")
    await msg.answer(
        box("NEW TEMPLATE — STEP 1/2") + "\n"
        "Send template <b>name</b>:\n"
        "Example: <code>21 DEC</code>\n"
        "Type /cancel to abort.\n" + endbox(),
        reply_markup=kb_cancel(), parse_mode="HTML")


@R.message(Command("listtemplates"))
async def cmd_listtemplates(msg: Message, state: FSMContext, bot: Bot):
    await cmd_templates(msg, state, bot)


@R.message(Command("usetemplate"))
async def cmd_usetemplate(msg: Message, state: FSMContext, bot: Bot):
    parts = msg.text.split()
    if len(parts) < 2:
        await msg.answer("Usage: /usetemplate &lt;id&gt;\nExample: /usetemplate 3",
                         parse_mode="HTML")
        return
    try:
        tid = int(parts[1])
    except ValueError:
        await msg.answer("❌ Invalid ID", parse_mode="HTML")
        return
    t = await DB.get_template(tid)
    if not t or t["uid"] != msg.from_user.id:
        await msg.answer("❌ Template not found or not yours", parse_mode="HTML")
        return
    await DB.set_pref(msg.from_user.id, active_template_id=tid)
    await msg.answer(
        f"{em('check')} <b>Active template:</b> {html.escape(t['name'])}",
        parse_mode="HTML")


@R.message(Command("deltemplate"))
async def cmd_deltemplate(msg: Message, state: FSMContext, bot: Bot):
    parts = msg.text.split()
    if len(parts) < 2:
        await msg.answer("Usage: /deltemplate &lt;id&gt;", parse_mode="HTML")
        return
    try:
        tid = int(parts[1])
    except ValueError:
        await msg.answer("❌ Invalid ID", parse_mode="HTML")
        return
    ok = await DB.delete_template(msg.from_user.id, tid)
    await msg.answer(
        f"{em('check')} Deleted template #{tid}" if ok else "❌ Not found",
        parse_mode="HTML")


# ══════════════════════════════════════════════════════════════
# FIREBASE
# ══════════════════════════════════════════════════════════════
@R.message(Command("firebase"))
async def cmd_firebase(msg: Message, state: FSMContext, bot: Bot):
    await state.clear()
    uid = msg.from_user.id
    is_admin = await DB.is_admin(uid)
    set_menu(uid, "firebase")
    if is_admin:
        all_fbs = await DB.get_all_firebases()
        seen, fbs = set(), []
        for fb in all_fbs:
            if fb["url"] not in seen:
                seen.add(fb["url"])
                fbs.append(fb)
    else:
        fbs = await DB.get_user_firebases(uid)
    lines = [box("FIREBASE HUB"),
             f"{em('fire')} <b>Active:</b> {len(fbs):,}",
             f"👤 <b>Mode:</b> {'🌐 GLOBAL' if is_admin else '🔒 Personal'}\n"]
    if fbs:
        for i, fb in enumerate(fbs[:15]):
            lines.append(f"<code>#{fb['id']}</code> — {html.escape(fb['url'][:55])}")
        if len(fbs) > 15:
            lines.append(f"... +{len(fbs)-15} more")
    else:
        lines.append("<i>No firebases yet</i>")
    lines.append("")
    lines.append("Use /addfb, /addfbfile, /listfb, /delfb &lt;id&gt;")
    lines.append(endbox())
    await msg.answer("\n".join(lines),
                     reply_markup=kb_firebase(), parse_mode="HTML")


@R.message(Command("addfb"))
async def cmd_addfb(msg: Message, state: FSMContext, bot: Bot):
    await state.set_state(S.fb_chat)
    await msg.answer(
        box("ADD FIREBASE — CHAT") + "\n"
        "Paste Firebase URLs (multiple allowed):\n\n"
        "<code>https://project1.firebaseio.com</code>\n"
        "<code>https://project2.firebaseio.com</code>\n\n"
        "Type /cancel to abort.\n" + endbox(),
        reply_markup=kb_cancel(), parse_mode="HTML")


@R.message(Command("addfbfile"))
async def cmd_addfbfile(msg: Message, state: FSMContext, bot: Bot):
    await state.set_state(S.fb_file)
    await msg.answer(
        box("ADD FIREBASE — FILE") + "\n"
        "Upload .txt / .csv / .json with URLs.\n"
        "Type /cancel to abort.\n" + endbox(),
        reply_markup=kb_cancel(), parse_mode="HTML")


@R.message(Command("listfb"))
async def cmd_listfb(msg: Message, state: FSMContext, bot: Bot):
    await cmd_firebase(msg, state, bot)


@R.message(Command("delfb"))
async def cmd_delfb(msg: Message, state: FSMContext, bot: Bot):
    parts = msg.text.split()
    if len(parts) < 2:
        await msg.answer("Usage: /delfb &lt;id&gt;", parse_mode="HTML")
        return
    try:
        fid = int(parts[1])
    except ValueError:
        await msg.answer("❌ Invalid ID", parse_mode="HTML")
        return
    ok = await DB.remove_firebase(msg.from_user.id, fid)
    await msg.answer(
        f"{em('check')} Removed firebase #{fid}" if ok
        else "❌ Not found or not yours", parse_mode="HTML")


# ══════════════════════════════════════════════════════════════
# ANALYTICS
# ══════════════════════════════════════════════════════════════
@R.message(Command("analytics"))
async def cmd_analytics(msg: Message, state: FSMContext, bot: Bot):
    uid = msg.from_user.id
    is_admin = await DB.is_admin(uid)
    fb_urls = (await DB.get_unique_all_urls()) if is_admin else \
              [f["url"] for f in await DB.get_user_firebases(uid)]
    if not fb_urls:
        await msg.answer(box("LIVE ANALYTICS") + "\n📭 No firebases.\n" + endbox(),
                         reply_markup=kb_main(is_admin), parse_mode="HTML")
        return
    wait = await msg.answer(
        box("LIVE ANALYTICS") + "\n"
        f"{em('bolt')} <b>Scanning {len(fb_urls)} hub(s)...</b>\n" + endbox(),
        parse_mode="HTML")
    last = [0.0]

    async def prog(s, t):
        now = time.time()
        if now - last[0] < PROGRESS_INTERVAL and s < t:
            return
        last[0] = now
        pct = int(100 * s / t) if t else 0
        bar = "🟩" * (pct // 10) + "⬜" * (10 - pct // 10)
        try:
            await wait.edit_text(
                box("LIVE ANALYTICS") + "\n"
                f"{bar} <b>{pct}%</b>\n"
                f"🔍 {s:,}/{t:,} hubs\n" + endbox(), parse_mode="HTML")
        except Exception:
            pass

    devices, online = await scan_firebases(fb_urls, prog)
    cap = online * CAPACITY_PER_DEVICE
    job = JOBS.get(uid)
    job_info = "⚪ Idle"
    if job and not job.get("done", False):
        job_info = f"🟢 {job.get('sent',0)}/{job.get('total',0)}"
    try:
        await wait.edit_text(
            box("LIVE ANALYTICS") + "\n"
            f"{em('fire')} <b>Firebases:</b> {len(fb_urls):,}\n"
            f"{em('phone')} <b>Online Devices:</b> {online:,}\n"
            f"{em('bolt')} <b>Capacity:</b> {cap:,} SMS\n"
            f"🎯 <b>Per Device:</b> {CAPACITY_PER_DEVICE}\n"
            f"📡 <b>Job:</b> {job_info}\n"
            f"{em('clock')} <b>IST:</b> {ist_now()}\n" + endbox(),
            parse_mode="HTML")
    except Exception:
        pass


# ══════════════════════════════════════════════════════════════
# BROADCAST
# ══════════════════════════════════════════════════════════════
@R.message(Command("broadcast"))
async def cmd_broadcast(msg: Message, state: FSMContext, bot: Bot):
    uid = msg.from_user.id
    is_admin = await DB.is_admin(uid)
    data = await DB.get_active_data(uid)
    tpl = await DB.get_active_template(uid)
    if not data:
        await msg.answer(f"{em('cross')} Upload data first (/upload)",
                         reply_markup=kb_main(is_admin), parse_mode="HTML")
        return
    if not tpl:
        await msg.answer(f"{em('cross')} Select or create template (/templates)",
                         reply_markup=kb_main(is_admin), parse_mode="HTML")
        return
    fb_urls = (await DB.get_unique_all_urls()) if is_admin else \
              [f["url"] for f in await DB.get_user_firebases(uid)]
    if not fb_urls:
        await msg.answer(f"{em('cross')} No firebase (/firebase)",
                         reply_markup=kb_main(is_admin), parse_mode="HTML")
        return
    await state.update_data(bc_data_id=data["id"], bc_tpl_id=tpl["id"],
                            bc_fb_urls=fb_urls)
    await state.set_state(S.repeat_count)
    await msg.answer(
        box("SMS REPEAT COUNT") + "\n"
        f"{em('bell')} <b>Har number ko kitne SMS bhejne hain?</b>\n\n"
        "• 1 = ek SMS per number\n"
        "• 3 = teen SMS per number\n\n"
        "Send number (1-50).\n"
        "Type /cancel to abort.\n" + endbox(),
        reply_markup=kb_cancel(), parse_mode="HTML")


@R.message(Command("stop"))
async def cmd_stop(msg: Message, state: FSMContext, bot: Bot):
    job = JOBS.get(msg.from_user.id)
    if not job or job.get("done"):
        await msg.answer(f"{em('cross')} No active broadcast.", parse_mode="HTML")
        return
    job["cancelled"] = True
    await msg.answer(f"{em('bolt')} Stop signal sent.", parse_mode="HTML")


@R.message(Command("schedule"))
async def cmd_schedule(msg: Message, state: FSMContext, bot: Bot):
    uid = msg.from_user.id
    is_admin = await DB.is_admin(uid)
    data = await DB.get_active_data(uid)
    tpl = await DB.get_active_template(uid)
    if not data or not tpl:
        await msg.answer("❌ Data + Template required",
                         reply_markup=kb_main(is_admin), parse_mode="HTML")
        return
    fb_urls = (await DB.get_unique_all_urls()) if is_admin else \
              [f["url"] for f in await DB.get_user_firebases(uid)]
    if not fb_urls:
        await msg.answer("❌ No firebase", reply_markup=kb_main(is_admin),
                         parse_mode="HTML")
        return
    await state.update_data(bc_data_id=data["id"], bc_tpl_id=tpl["id"],
                            bc_fb_urls=fb_urls)
    await state.set_state(S.repeat_count)
    await msg.answer(
        box("SCHEDULE — STEP 1/2") + "\n"
        f"📄 File: {html.escape(data['filename'])}\n"
        f"📝 Template: {html.escape(tpl['name'])}\n\n"
        "📨 Har number kitne SMS? (1-50)\n" + endbox(),
        reply_markup=kb_cancel(), parse_mode="HTML")


# ══════════════════════════════════════════════════════════════
# MPARIVAHAN
# ══════════════════════════════════════════════════════════════
@R.message(Command("mparivahan"))
async def cmd_mparivahan(msg: Message, state: FSMContext, bot: Bot):
    uid = msg.from_user.id
    set_menu(uid, "mparivahan")
    await msg.answer(
        box("MPARIVAHAN BROADCAST") + "\n"
        f"{em('bell')} <b>Vehicle → Phone personalized broadcast</b>\n\n"
        "<b>Format:</b>\n"
        "<code>UP20BW0472 | 6395325488</code>\n"
        "<code>UP20BW0463 | 8410048325</code>\n\n"
        "Chat or File se data dein.\n" + endbox(),
        reply_markup=kb_mp_source(), parse_mode="HTML")


# ══════════════════════════════════════════════════════════════
# WHATSAPP
# ══════════════════════════════════════════════════════════════
@R.message(Command("whatsapp"))
async def cmd_whatsapp(msg: Message, state: FSMContext, bot: Bot):
    await state.clear()
    uid = msg.from_user.id
    set_menu(uid, "whatsapp")
    user = await DB.get_user(uid)
    auth = bool(user["wa_authenticated"])
    status_line = "🟢 Connected" if auth else "🔴 Not Connected"
    if user["wa_last_auth"]:
        status_line += f"\n   Last: {fmt_ist(user['wa_last_auth'])}"
    total = user["wa_total_sent"] + user["wa_total_failed"]
    rate = (user["wa_total_sent"] / total * 100) if total > 0 else 0
    await msg.answer(
        box("WHATSAPP BROADCAST") + "\n"
        f"{em('gem')} <b>WhatsApp Automation</b>\n"
        "━━━━━━━━━━━━━━━━━━━━━━━━━━━\n\n"
        f"👤 @{html.escape(user['username'] or 'user')}\n"
        f"🆔 <code>{uid}</code>\n\n"
        f"📱 <b>Status:</b> {status_line}\n\n"
        f"{em('money')} <b>WA Credits:</b> {user['wa_credits']}\n"
        f"📤 <b>Sent:</b> {user['wa_total_sent']}\n"
        f"❌ <b>Failed:</b> {user['wa_total_failed']}\n"
        f"📈 <b>Rate:</b> {rate:.1f}%\n"
        f"📋 <b>Tasks:</b> {user['wa_total_tasks']}\n"
        + endbox(),
        reply_markup=kb_whatsapp(auth), parse_mode="HTML")


@R.message(Command("wa_auth"))
async def cmd_wa_auth(msg: Message, state: FSMContext, bot: Bot):
    uid = msg.from_user.id
    user = await DB.get_user(uid)
    if user["wa_authenticated"]:
        await msg.answer("✅ Already connected",
                         reply_markup=kb_whatsapp(True), parse_mode="HTML")
        return
    if not HAS_PLAYWRIGHT:
        await msg.answer(
            "❌ Playwright not installed.\n"
            "Run: <code>pip install playwright</code> and "
            "<code>playwright install chromium</code>",
            reply_markup=kb_whatsapp(False), parse_mode="HTML")
        return
    wait = await msg.answer(
        box("WHATSAPP LOGIN") + "\n"
        "⏳ Starting browser...\n"
        "🔄 Loading WhatsApp Web...\n"
        "📸 Generating QR...\n\n"
        "<i>10-15 seconds...</i>\n" + endbox(), parse_mode="HTML")
    qr_path = await WA.generate_qr(uid)
    if qr_path == "ALREADY_AUTH":
        try:
            await wait.edit_text(
                box("ALREADY CONNECTED") + "\n"
                "✅ WhatsApp session active.\n" + endbox(),
                reply_markup=kb_whatsapp(True), parse_mode="HTML")
        except Exception:
            pass
        return
    if qr_path and os.path.exists(qr_path):
        try:
            try:
                await wait.delete()
            except Exception:
                pass
            await bot.send_photo(uid, FSInputFile(qr_path),
                caption=(
                    f"{em('wa')} <b>SCAN QR CODE</b>\n"
                    "━━━━━━━━━━━━━━━━━━━━━━━━━━━\n\n"
                    "<b>Steps:</b>\n"
                    "1️⃣ Open WhatsApp\n"
                    "2️⃣ Menu → Linked Devices\n"
                    "3️⃣ Link a Device\n"
                    "4️⃣ Scan QR\n\n"
                    f"⏳ Waiting {WA_QR_TIMEOUT}s..."),
                parse_mode="HTML")
        except Exception as e:
            log.error(f"QR send fail: {e}")
            await msg.answer(f"❌ QR send failed: {e}", parse_mode="HTML")
    else:
        try:
            await wait.edit_text(
                box("QR FAILED") + "\n"
                "Try again /wa_auth\n" + endbox(), parse_mode="HTML")
        except Exception:
            pass


@R.message(Command("wa_logout"))
async def cmd_wa_logout(msg: Message, state: FSMContext, bot: Bot):
    await DB.update_user(msg.from_user.id, wa_authenticated=0, wa_session_path="")
    await WA._close_context(msg.from_user.id)
    await msg.answer(
        box("LOGGED OUT") + "\n"
        "WhatsApp session cleared.\n" + endbox(),
        reply_markup=kb_whatsapp(False), parse_mode="HTML")


@R.message(Command("wa_apk"))
async def cmd_wa_apk(msg: Message, state: FSMContext, bot: Bot):
    await state.set_state(S.wa_apk)
    await msg.answer(
        box("UPLOAD APK") + "\n"
        "Send .apk file (max 50 MB).\n"
        "Type /cancel to abort.\n" + endbox(),
        reply_markup=kb_cancel(), parse_mode="HTML")


@R.message(Command("wa_presets"))
async def cmd_wa_presets(msg: Message, state: FSMContext, bot: Bot):
    uid = msg.from_user.id
    user = await DB.get_user(uid)
    cur = user["wa_custom_message"] or "Default preset"
    await msg.answer(
        box("WHATSAPP PRESETS") + "\n"
        "━━━━━━━━━━━━━━━━━━━━━━━━━━━\n\n"
        f"📝 <b>Current:</b>\n<code>{html.escape(cur[:300])}</code>\n\n"
        "<b>Placeholders:</b>\n"
        "• <code>{rc_number}</code> — vehicle\n"
        "• <code>{owner_name}</code> — owner\n"
        "• <code>{insurance_status}</code> — insurance\n"
        "• <code>{apk_link}</code> — APK info\n\n"
        "Use /wa_custom to set custom,\n"
        "/wa_reset_msg to reset.\n" + endbox(),
        reply_markup=kb_whatsapp(bool(user["wa_authenticated"])),
        parse_mode="HTML")


@R.message(Command("wa_custom"))
async def cmd_wa_custom(msg: Message, state: FSMContext, bot: Bot):
    await state.set_state(S.wa_custom)
    await msg.answer(
        box("CUSTOM MESSAGE") + "\n"
        "Send your custom message.\n\n"
        "Placeholders: {rc_number}, {owner_name}, "
        "{insurance_status}, {apk_link}\n"
        "Type /cancel to abort.\n" + endbox(),
        reply_markup=kb_cancel(), parse_mode="HTML")


@R.message(Command("wa_reset_msg"))
async def cmd_wa_reset_msg(msg: Message, state: FSMContext, bot: Bot):
    await DB.update_user(msg.from_user.id, wa_custom_message="")
    await msg.answer(f"{em('check')} Reset to default preset.", parse_mode="HTML")


@R.message(Command("wa_scan"))
async def cmd_wa_scan(msg: Message, state: FSMContext, bot: Bot):
    uid = msg.from_user.id
    user = await DB.get_user(uid)
    if not user["wa_authenticated"]:
        await msg.answer(f"{em('cross')} Connect WhatsApp first: /wa_auth",
                         reply_markup=kb_whatsapp(False), parse_mode="HTML")
        return
    if user["wa_credits"] < WA_CREDITS_PER_SEND:
        await msg.answer(f"{em('cross')} Not enough WA credits.",
                         reply_markup=kb_whatsapp(True), parse_mode="HTML")
        return
    await state.set_state(S.wa_rc)
    await msg.answer(
        box("RC SCAN START") + "\n"
        "Enter starting RC number:\n\n"
        "<b>Format:</b> <code>MH12AB1234</code>\n"
        "<b>Example:</b> <code>MH12DE1433</code>\n\n"
        "Type /cancel to abort.\n" + endbox(),
        reply_markup=kb_cancel(), parse_mode="HTML")


@R.message(Command("wa_tasks"))
async def cmd_wa_tasks(msg: Message, state: FSMContext, bot: Bot):
    uid = msg.from_user.id
    tasks = await DB.get_user_wa_tasks(uid, 10)
    if not tasks:
        await msg.answer(
            box("MY WA TASKS") + "\n📭 No tasks yet.\n" + endbox(),
            reply_markup=kb_whatsapp(False), parse_mode="HTML")
        return
    emoji_map = {"pending": "⏳", "scanning": "🔍", "sending": "📤",
                 "completed": "✅", "failed": "❌"}
    lines = [box("MY WA TASKS"), ""]
    for t in tasks:
        ic = emoji_map.get(t["status"], "❓")
        lines.append(
            f"{ic} <code>{t['task_id'][:20]}</code>\n"
            f"   📍 {t['rc_start']} (+{t['count']})\n"
            f"   📤 {t['sent']} | ❌ {t['failed']}")
    lines.append("")
    lines.append(endbox())
    await msg.answer("\n".join(lines),
                     reply_markup=kb_whatsapp(False), parse_mode="HTML")


@R.message(Command("wa_stats"))
async def cmd_wa_stats(msg: Message, state: FSMContext, bot: Bot):
    uid = msg.from_user.id
    user = await DB.get_user(uid)
    total = user["wa_total_sent"] + user["wa_total_failed"]
    rate = (user["wa_total_sent"] / total * 100) if total > 0 else 0
    await msg.answer(
        box("WA STATS") + "\n"
        f"👤 @{html.escape(user['username'] or 'user')}\n"
        f"📲 Auth: {'✅' if user['wa_authenticated'] else '🔴'}\n"
        f"💰 WA Credits: {user['wa_credits']}\n"
        f"📤 Sent: {user['wa_total_sent']}\n"
        f"❌ Failed: {user['wa_total_failed']}\n"
        f"📈 Rate: {rate:.1f}%\n"
        f"📋 Tasks: {user['wa_total_tasks']}\n" + endbox(),
        reply_markup=kb_whatsapp(bool(user["wa_authenticated"])),
        parse_mode="HTML")


# ══════════════════════════════════════════════════════════════
# ADMIN COMMANDS
# ══════════════════════════════════════════════════════════════
@R.message(Command("admin"))
async def cmd_admin(msg: Message, state: FSMContext, bot: Bot):
    if not await DB.is_admin(msg.from_user.id):
        return
    await state.clear()
    set_menu(msg.from_user.id, "admin")
    users = await DB.get_all_users()
    wa_auth = sum(1 for u in users if u["wa_authenticated"])
    await msg.answer(
        admin_panel_text(len(users), wa_auth, WA.active_count()),
        reply_markup=kb_admin(), parse_mode="HTML")


@R.message(Command("users"))
async def cmd_users(msg: Message, state: FSMContext, bot: Bot):
    if not await DB.is_admin(msg.from_user.id):
        return
    users = await DB.get_all_users()
    lines = [box("ALL USERS"), f"👥 <b>Total:</b> {len(users):,}\n"]
    for u in users[:30]:
        s = "🚫" if u["banned"] else "✅"
        lines.append(
            f"{s} <code>{u['uid']}</code> @{html.escape(u['username'] or '?')}")
    if len(users) > 30:
        lines.append(f"... +{len(users)-30} more")
    lines.append(endbox())
    await msg.answer("\n".join(lines),
                     reply_markup=kb_admin(), parse_mode="HTML")


@R.message(Command("settings"))
async def cmd_settings(msg: Message, state: FSMContext, bot: Bot):
    if not await DB.is_admin(msg.from_user.id):
        return
    on = (await DB.get_setting("bot_on", "1")) == "1"
    await msg.answer(
        box("ADMIN SETTINGS") + "\n"
        f"🤖 Bot: {'🟢 ON' if on else '🔴 OFF'}\n\n"
        "/togglebot — toggle bot\n" + endbox(),
        reply_markup=kb_admin(), parse_mode="HTML")


@R.message(Command("togglebot"))
async def cmd_togglebot(msg: Message, state: FSMContext, bot: Bot):
    if not await DB.is_admin(msg.from_user.id):
        return
    cur = (await DB.get_setting("bot_on", "1")) == "1"
    await DB.set_setting("bot_on", "0" if cur else "1")
    await msg.answer(f"🤖 Bot {'🟢 ON' if not cur else '🔴 OFF'}", parse_mode="HTML")


@R.message(Command("addadmin"))
async def cmd_addadmin(msg: Message, state: FSMContext, bot: Bot):
    if msg.from_user.id != OWNER_ID:
        return
    parts = msg.text.split()
    if len(parts) < 2:
        await msg.answer("Usage: /addadmin &lt;uid&gt;", parse_mode="HTML")
        return
    try:
        nid = int(parts[1])
    except ValueError:
        await msg.answer("❌ Invalid ID", parse_mode="HTML")
        return
    ok = await DB.add_admin(nid)
    await msg.answer(f"✅ Admin added: {nid}" if ok else "⚠️ Already admin",
                     parse_mode="HTML")


@R.message(Command("deladmin"))
async def cmd_deladmin(msg: Message, state: FSMContext, bot: Bot):
    if msg.from_user.id != OWNER_ID:
        return
    parts = msg.text.split()
    if len(parts) < 2:
        await msg.answer("Usage: /deladmin &lt;uid&gt;", parse_mode="HTML")
        return
    try:
        nid = int(parts[1])
    except ValueError:
        await msg.answer("❌ Invalid ID", parse_mode="HTML")
        return
    ok = await DB.remove_admin(nid)
    await msg.answer(f"✅ Admin removed: {nid}" if ok else "⚠️ Cannot remove",
                     parse_mode="HTML")


@R.message(Command("ban"))
async def cmd_ban(msg: Message, state: FSMContext, bot: Bot):
    if not await DB.is_admin(msg.from_user.id):
        return
    parts = msg.text.split()
    if len(parts) < 2:
        await msg.answer("Usage: /ban &lt;uid&gt;", parse_mode="HTML")
        return
    try:
        bid = int(parts[1])
    except ValueError:
        await msg.answer("❌ Invalid ID", parse_mode="HTML")
        return
    if bid in HARD_ADMINS:
        await msg.answer("❌ Cannot ban admin", parse_mode="HTML")
        return
    await DB.ensure_user(bid)
    await DB.update_user(bid, banned=1)
    await msg.answer(f"🚫 Banned: {bid}", parse_mode="HTML")


@R.message(Command("unban"))
async def cmd_unban(msg: Message, state: FSMContext, bot: Bot):
    if not await DB.is_admin(msg.from_user.id):
        return
    parts = msg.text.split()
    if len(parts) < 2:
        await msg.answer("Usage: /unban &lt;uid&gt;", parse_mode="HTML")
        return
    try:
        bid = int(parts[1])
    except ValueError:
        await msg.answer("❌ Invalid ID", parse_mode="HTML")
        return
    await DB.update_user(bid, banned=0)
    await msg.answer(f"✅ Unbanned: {bid}", parse_mode="HTML")


@R.message(Command("gcast"))
@R.message(Command("tg_broadcast"))
async def cmd_gcast(msg: Message, state: FSMContext, bot: Bot):
    if not await DB.is_admin(msg.from_user.id):
        return
    g = msg.text.split(maxsplit=1)
    if len(g) < 2:
        await state.set_state(S.admin_broadcast_msg)
        await msg.answer(
            box("TG BROADCAST") + "\n"
            "📣 Sab users ko bhejne ke liye message bhejo:\n"
            "Type /cancel to abort.\n" + endbox(),
            reply_markup=kb_cancel(), parse_mode="HTML")
        return
    body = g[1].strip()
    users = await DB.get_all_users()
    ok = fail = 0
    wait = await msg.answer(f"{em('bolt')} Sending to {len(users)} users...",
                            parse_mode="HTML")
    for u in users:
        try:
            await bot.send_message(u["uid"],
                f"{em('bell')} <b>GLOBAL BROADCAST</b>\n\n{body}",
                parse_mode="HTML")
            ok += 1
        except Exception:
            fail += 1
        await asyncio.sleep(0.05)
    try:
        await wait.edit_text(f"✅ {ok} | ❌ {fail}", parse_mode="HTML")
    except Exception:
        pass


@R.message(Command("wa_credits"))
async def cmd_wa_credits(msg: Message, state: FSMContext, bot: Bot):
    if not await DB.is_admin(msg.from_user.id):
        return
    parts = msg.text.split()
    if len(parts) < 3:
        await msg.answer("Usage: /wa_credits &lt;uid&gt; &lt;amt&gt;",
                         parse_mode="HTML")
        return
    try:
        t_uid = int(parts[1])
        amt = int(parts[2])
    except ValueError:
        await msg.answer("❌ Invalid", parse_mode="HTML")
        return
    await DB.ensure_user(t_uid)
    await DB.add_wa_credits(t_uid, amt)
    await msg.answer(f"✅ Added {amt} WA credits to {t_uid}", parse_mode="HTML")
    try:
        await bot.send_message(t_uid,
            f"{em('money')} <b>WA Credits Added</b>\n+{amt} credits",
            parse_mode="HTML")
    except Exception:
        pass


@R.message(Command("cross"))
async def cmd_cross(msg: Message, state: FSMContext, bot: Bot):
    if not await DB.is_admin(msg.from_user.id):
        return
    await state.update_data(
        bc_data_id=None, bc_tpl_id=None,
        bc_fb_urls=await DB.get_unique_all_urls(), bc_is_cross=True)
    await state.set_state(S.repeat_count)
    await msg.answer(
        box("CROSS BROADCAST") + "\n"
        "🔀 All firebases se device numbers collect honge.\n\n"
        "📨 Har number kitne SMS? (1-50)\n" + endbox(),
        reply_markup=kb_cancel(), parse_mode="HTML")


@R.message(Command("state"))
async def cmd_state(msg: Message, state: FSMContext, bot: Bot):
    if not await DB.is_admin(msg.from_user.id):
        return
    set_menu(msg.from_user.id, "state")
    await msg.answer(
        box("STATE BROADCAST") + "\n"
        "🗺️ State select karein:\n" + endbox(),
        reply_markup=kb_states(), parse_mode="HTML")


@R.message(Command("wa_monitor"))
async def cmd_wa_monitor(msg: Message, state: FSMContext, bot: Bot):
    if not await DB.is_admin(msg.from_user.id):
        return
    users = await DB.get_all_users()
    auth_count = sum(1 for u in users if u["wa_authenticated"])
    active_ctx = WA.active_count()
    tasks = await DB.get_all_wa_tasks(5)
    total_sent = sum(u["wa_total_sent"] for u in users)
    total_failed = sum(u["wa_total_failed"] for u in users)
    lines = [
        box("WA MONITOR"),
        f"{em('gem')} <b>Global WhatsApp Overview</b>",
        "━━━━━━━━━━━━━━━━━━━━━━━━━━━\n",
        f"👥 Users: {len(users):,}",
        f"📱 Auth: {auth_count:,}",
        f"🟢 Contexts: {active_ctx}/{WA_MAX_CONTEXTS}",
        f"📤 Sent: {total_sent:,}",
        f"❌ Failed: {total_failed:,}\n",
        "━━━━━━━━━━━━━━━━━━━━━━━━━━━",
        "📋 <b>Recent Tasks:</b>",
    ]
    for t in tasks[:5]:
        lines.append(f"• <code>{t['task_id'][:18]}</code> — {t['sent']}/{t['failed']}")
    if not tasks:
        lines.append("<i>No tasks</i>")
    lines.append(endbox())
    await msg.answer("\n".join(lines),
                     reply_markup=kb_admin(), parse_mode="HTML")


@R.message(Command("wa_bcast"))
async def cmd_wa_bcast(msg: Message, state: FSMContext, bot: Bot):
    if not await DB.is_admin(msg.from_user.id):
        return
    users = await DB.get_all_users()
    auth_count = sum(1 for u in users if u["wa_authenticated"])
    await state.set_state(S.wa_bcast_msg)
    await msg.answer(
        box("WA BROADCAST-ALL") + "\n"
        f"📱 Authenticated users: {auth_count}\n\n"
        "Send message. All auth users ko TG pe forward karega.\n"
        "Type /cancel to abort.\n" + endbox(),
        reply_markup=kb_cancel(), parse_mode="HTML")


# ══════════════════════════════════════════════════════════════
# CALLBACK PROXY + INLINE COMMAND HANDLER
# ══════════════════════════════════════════════════════════════
class _MsgProxy:
    def __init__(self, bot: Bot, chat_id: int, from_user):
        self.bot = bot
        self.chat_id = chat_id
        self.from_user = from_user

    async def answer(self, text: str, **kwargs):
        return await self.bot.send_message(self.chat_id, text, **kwargs)


@R.callback_query(F.data.startswith("cmd:"))
async def cb_cmd(callback: CallbackQuery, state: FSMContext, bot: Bot):
    await callback.answer()
    name = callback.data.split(":", 1)[1]
    uid = callback.from_user.id
    is_admin = await DB.is_admin(uid)
    chat_id = callback.message.chat.id if callback.message else uid
    proxy = _MsgProxy(bot, chat_id, callback.from_user)

    if name == "cancel":
        await state.clear()
        set_menu(uid, "main")
        await proxy.answer(await cc_text(uid, is_admin),
                           reply_markup=kb_main(is_admin), parse_mode="HTML")
        return

    if name in ("ban", "unban", "addadmin", "deladmin", "gcast", "wa_credits"):
        if not is_admin:
            await proxy.answer("❌ Admin only", parse_mode="HTML")
            return
        if name == "gcast":
            await state.set_state(S.admin_broadcast_msg)
            await proxy.answer(
                box("TG BROADCAST") + "\n"
                "📣 Message bhejo sab users ko:\n"
                "Type /cancel to abort.\n" + endbox(),
                reply_markup=kb_cancel(), parse_mode="HTML")
            return
        if name == "ban":
            await state.set_state(S.admin_ban_uid)
            await proxy.answer("🔨 Banned user ka UID bhejo:\nExample: 123456789",
                               reply_markup=kb_cancel(), parse_mode="HTML")
            return
        if name == "unban":
            await state.set_state(S.admin_unban_uid)
            await proxy.answer("🔓 Unban UID bhejo:\nExample: 123456789",
                               reply_markup=kb_cancel(), parse_mode="HTML")
            return
        if name == "addadmin":
            if uid != OWNER_ID:
                await proxy.answer("❌ Owner only", parse_mode="HTML")
                return
            await state.set_state(S.admin_add_uid)
            await proxy.answer("👑 New admin UID bhejo:",
                               reply_markup=kb_cancel(), parse_mode="HTML")
            return
        if name == "deladmin":
            if uid != OWNER_ID:
                await proxy.answer("❌ Owner only", parse_mode="HTML")
                return
            await state.set_state(S.admin_del_uid)
            await proxy.answer("🚫 Remove admin UID bhejo:",
                               reply_markup=kb_cancel(), parse_mode="HTML")
            return
        if name == "wa_credits":
            await proxy.answer(
                "Usage: /wa_credits &lt;uid&gt; &lt;amt&gt;\n"
                "Example: /wa_credits 123456 50",
                parse_mode="HTML")
            return

    handlers = {
        "broadcast": cmd_broadcast,
        "schedule": cmd_schedule,
        "upload": cmd_upload,
        "templates": cmd_templates,
        "firebase": cmd_firebase,
        "analytics": cmd_analytics,
        "mparivahan": cmd_mparivahan,
        "whatsapp": cmd_whatsapp,
        "wa_auth": cmd_wa_auth,
        "wa_logout": cmd_wa_logout,
        "wa_apk": cmd_wa_apk,
        "wa_presets": cmd_wa_presets,
        "wa_custom": cmd_wa_custom,
        "wa_reset_msg": cmd_wa_reset_msg,
        "wa_scan": cmd_wa_scan,
        "wa_tasks": cmd_wa_tasks,
        "wa_stats": cmd_wa_stats,
        "admin": cmd_admin,
        "users": cmd_users,
        "settings": cmd_settings,
        "togglebot": cmd_togglebot,
        "cross": cmd_cross,
        "state": cmd_state,
        "wa_monitor": cmd_wa_monitor,
        "wa_bcast": cmd_wa_bcast,
        "start": cmd_start,
        "menu": cmd_menu,
        "help": cmd_help,
    }
    fn = handlers.get(name)
    if fn:
        try:
            await fn(proxy, state, bot)
        except Exception as e:
            log.error(f"callback cmd:{name} err: {e}")
            await proxy.answer(f"❌ Error: {e}", parse_mode="HTML")
    else:
        await proxy.answer("Unknown command", parse_mode="HTML")


# ══════════════════════════════════════════════════════════════
# MAIN TEXT HANDLER
# ══════════════════════════════════════════════════════════════
@R.message(F.text)
async def handle_text(msg: Message, state: FSMContext, bot: Bot):
    uid = msg.from_user.id
    text = msg.text.strip()
    st = await state.get_state()
    is_admin = await DB.is_admin(uid)
    menu = get_menu(uid)

    if not (await DB.get_setting("bot_on", "1")) == "1" and not is_admin:
        await msg.answer(f"{em('cross')} Bot OFF.", parse_mode="HTML")
        return
    await DB.ensure_user(uid, msg.from_user.username or "")
    user = await DB.get_user(uid)
    if user["banned"]:
        await msg.answer(f"{em('cross')} Banned.", parse_mode="HTML")
        return
    if not is_admin and not await check_join(bot, uid):
        await msg.answer(f"{em('bell')} Join: {FORCE_CH_LINK}", parse_mode="HTML")
        return

    # Cancel / Back
    if text in ("❌ Cancel", "/cancel"):
        await state.clear()
        set_menu(uid, "main")
        await msg.answer(
            f"{em('cross')} <b>Cancelled</b>\n\n" + await cc_text(uid, is_admin),
            reply_markup=kb_main(is_admin), parse_mode="HTML")
        return
    if text == "🏠 Back":
        await state.clear()
        set_menu(uid, "main")
        await msg.answer(await cc_text(uid, is_admin),
                         reply_markup=kb_main(is_admin), parse_mode="HTML")
        return

    # Admin entry — only admin
    if text == "👑 Admin" and is_admin:
        await state.clear()
        set_menu(uid, "admin")
        users = await DB.get_all_users()
        wa_auth = sum(1 for u in users if u["wa_authenticated"])
        await msg.answer(
            admin_panel_text(len(users), wa_auth, WA.active_count()),
            reply_markup=kb_admin(), parse_mode="HTML")
        return

    # Confirm buttons FIRST (fix Schedule conflict)
    if text == "✅ Send" and (uid in PENDING_START or menu == "broadcast"):
        await _handle_bc_send(msg, state, bot, uid, is_admin)
        return
    if text == "🕐 Schedule" and menu == "broadcast":
        await _handle_bc_schedule(msg, state, bot, uid, is_admin)
        return

    # ── FSM INPUTS ──────────────────────────────────────
    if st == S.repeat_count:
        try:
            c = int(text)
            if not (1 <= c <= 50):
                raise ValueError
        except ValueError:
            await msg.answer("❌ Send number 1-50.", parse_mode="HTML")
            return
        data = await state.get_data()
        await state.clear()
        await _after_repeat_count(bot, msg, uid, is_admin, c, data)
        return

    if st == S.admin_broadcast_msg:
        if not is_admin:
            await state.clear()
            return
        await state.clear()
        users = await DB.get_all_users()
        wait = await msg.answer(f"{em('bolt')} Sending to {len(users)} users...",
                                parse_mode="HTML")
        ok = fail = 0
        for u in users:
            try:
                await bot.send_message(u["uid"],
                    f"{em('bell')} <b>GLOBAL BROADCAST</b>\n\n{text}",
                    parse_mode="HTML")
                ok += 1
            except Exception:
                fail += 1
            await asyncio.sleep(0.05)
        try:
            await wait.edit_text(
                box("TG BROADCAST DONE") + "\n"
                f"✅ Sent: {ok}\n❌ Failed: {fail}\n" + endbox(),
                parse_mode="HTML")
        except Exception:
            pass
        set_menu(uid, "admin")
        await msg.answer("👑 Admin menu", reply_markup=kb_admin(),
                         parse_mode="HTML")
        return

    if st == S.admin_ban_uid:
        if not is_admin:
            await state.clear()
            return
        await state.clear()
        try:
            target = int(text)
        except ValueError:
            await msg.answer("❌ Invalid UID", parse_mode="HTML")
            return
        if target in HARD_ADMINS:
            await msg.answer("❌ Cannot ban admin", parse_mode="HTML")
            return
        await DB.ensure_user(target)
        await DB.update_user(target, banned=1)
        await msg.answer(f"🚫 Banned: {target}", reply_markup=kb_admin(),
                         parse_mode="HTML")
        set_menu(uid, "admin")
        return

    if st == S.admin_unban_uid:
        if not is_admin:
            await state.clear()
            return
        await state.clear()
        try:
            target = int(text)
        except ValueError:
            await msg.answer("❌ Invalid UID", parse_mode="HTML")
            return
        await DB.update_user(target, banned=0)
        await msg.answer(f"✅ Unbanned: {target}", reply_markup=kb_admin(),
                         parse_mode="HTML")
        set_menu(uid, "admin")
        return

    if st == S.admin_add_uid:
        if uid != OWNER_ID:
            await state.clear()
            return
        await state.clear()
        try:
            target = int(text)
        except ValueError:
            await msg.answer("❌ Invalid UID", parse_mode="HTML")
            return
        ok = await DB.add_admin(target)
        await msg.answer(
            f"✅ Admin added: {target}" if ok else "⚠️ Already admin",
            reply_markup=kb_admin(), parse_mode="HTML")
        set_menu(uid, "admin")
        return

    if st == S.admin_del_uid:
        if uid != OWNER_ID:
            await state.clear()
            return
        await state.clear()
        try:
            target = int(text)
        except ValueError:
            await msg.answer("❌ Invalid UID", parse_mode="HTML")
            return
        ok = await DB.remove_admin(target)
        await msg.answer(
            f"✅ Admin removed: {target}" if ok else "⚠️ Cannot remove",
            reply_markup=kb_admin(), parse_mode="HTML")
        set_menu(uid, "admin")
        return

    if st == S.upload_chat:
        await state.clear()
        nums = extract_numbers(text)
        if not nums:
            await msg.answer("❌ No valid numbers", parse_mode="HTML")
            return
        rows = [{"number": n, "phone": n, "NUMBER": n, "PHONE": n} for n in nums]
        did = await DB.save_data(uid, "chat_paste.txt", ["number"], rows)
        await msg.answer(
            box("DATA SAVED") + "\n"
            f"{em('check')} <b>Extracted:</b> {len(nums):,}\n"
            f"📄 chat_paste.txt\n🆔 #{did}\n" + endbox(),
            reply_markup=kb_main(is_admin), parse_mode="HTML")
        return

    if st == S.fb_chat:
        await state.clear()
        urls = extract_urls(text)
        if not urls:
            await msg.answer("❌ No URL found", parse_mode="HTML")
            return
        await _process_fb_urls(msg, bot, uid, urls, is_admin)
        return

    if st == S.fb_delete:
        await state.clear()
        try:
            fid = int(text)
        except ValueError:
            await msg.answer("❌ Invalid ID", parse_mode="HTML")
            return
        ok = await DB.remove_firebase(uid, fid)
        await msg.answer(
            f"{em('check')} Removed #{fid}" if ok else "❌ Not found",
            reply_markup=kb_firebase(), parse_mode="HTML")
        return

    if st == S.tpl_name:
        await state.update_data(tpl_name=text)
        await state.set_state(S.tpl_body)
        await msg.answer(
            box("NEW TEMPLATE — STEP 2/2") + "\n"
            f"📝 <b>{html.escape(text)}</b>\n\n"
            "Placeholders: <code>{VEHICLE}</code>, "
            "<code>{AMOUNT}</code>, <code>{NUMBER}</code>\n"
            "Type /cancel to abort.\n" + endbox(),
            reply_markup=kb_cancel(), parse_mode="HTML")
        return

    if st == S.tpl_body:
        data = await state.get_data()
        name = data.get("tpl_name", "unnamed")
        tid = await DB.save_template(uid, name, text)
        await state.clear()
        await msg.answer(
            box("TEMPLATE SAVED") + "\n"
            f"{em('check')} <b>{html.escape(name)}</b>\n"
            f"🆔 #{tid}\n"
            f"{em('check')} <b>Active</b>\n" + endbox(),
            reply_markup=kb_main(is_admin), parse_mode="HTML")
        return

    if st == S.tpl_select:
        await state.clear()
        try:
            tid = int(text)
        except ValueError:
            await msg.answer("❌ Invalid ID", parse_mode="HTML")
            return
        t = await DB.get_template(tid)
        if not t or t["uid"] != uid:
            await msg.answer("❌ Not found or not yours", parse_mode="HTML")
            return
        await DB.set_pref(uid, active_template_id=tid)
        await msg.answer(
            f"{em('check')} <b>Active:</b> {html.escape(t['name'])}",
            reply_markup=kb_templates(), parse_mode="HTML")
        return

    if st == S.tpl_delete:
        await state.clear()
        try:
            tid = int(text)
        except ValueError:
            await msg.answer("❌ Invalid ID", parse_mode="HTML")
            return
        ok = await DB.delete_template(uid, tid)
        await msg.answer(
            f"{em('check')} Deleted #{tid}" if ok else "❌ Not found",
            reply_markup=kb_templates(), parse_mode="HTML")
        return

    if st == S.mp_data:
        await state.clear()
        rows, skips = parse_mp_pairs(text)
        if not rows:
            await msg.answer(
                "❌ Format: <code>VEHICLE | PHONE</code>",
                reply_markup=kb_main(is_admin), parse_mode="HTML")
            return
        await state.update_data(mp_rows=rows)
        sample = "\n".join(
            f"{i+1}. {r['VEHICLE']} → {r['number']}"
            for i, r in enumerate(rows[:5]))
        skip_text = ""
        if skips:
            skip_text = "\n\n❌ <b>Skipped:</b>\n" + "\n".join(
                f"• {s}" for s in skips[:5])
        await msg.answer(
            box("MPARIVAHAN PARSED") + "\n"
            f"{em('check')} <b>Valid:</b> {len(rows)}\n"
            f"❌ <b>Skipped:</b> {len(skips)}\n\n"
            f"📋 <b>Sample:</b>\n{sample}{skip_text}\n\n"
            "Template select karein:\n" + endbox(),
            reply_markup=kb_mp_tpl(), parse_mode="HTML")
        return

    if st == S.mp_amount:
        try:
            amt = int(text)
            if amt <= 0:
                raise ValueError
        except ValueError:
            await msg.answer("❌ Valid amount send karo", parse_mode="HTML")
            return
        await state.update_data(mp_amount=amt)
        await state.set_state(S.mp_link)
        await msg.answer(
            box("LINK INPUT") + "\n"
            f"💰 <b>Amount:</b> {amt}\n\n"
            "🔗 Link provide karein (https://...):\n"
            "Type /cancel to abort.\n" + endbox(),
            reply_markup=kb_cancel(), parse_mode="HTML")
        return

    if st == S.mp_template_body:
        await state.update_data(mp_tpl_name="Custom", mp_tpl_body=text)
        if "{LINK}" in text:
            await state.set_state(S.mp_link)
            await msg.answer(
                box("LINK INPUT") + "\n"
                "🔗 Link (https://...):\n" + endbox(),
                reply_markup=kb_cancel(), parse_mode="HTML")
        else:
            await state.update_data(mp_link="")
            await state.set_state(S.repeat_count)
            await msg.answer(
                box("SMS REPEAT COUNT") + "\n"
                "📨 Har number kitne SMS? (1-50)\n" + endbox(),
                reply_markup=kb_cancel(), parse_mode="HTML")
        return

    if st == S.mp_link:
        if not (text.startswith("http://") or text.startswith("https://")):
            await msg.answer("❌ Link http:// or https:// se start ho",
                             parse_mode="HTML")
            return
        await state.update_data(mp_link=text)
        await state.set_state(S.repeat_count)
        await msg.answer(
            box("SMS REPEAT COUNT") + "\n"
            "📨 Har number kitne SMS? (1-50)\n" + endbox(),
            reply_markup=kb_cancel(), parse_mode="HTML")
        return

    if st == S.schedule_time:
        if text.lower() == "cancel":
            await state.clear()
            await msg.answer("Cancelled.", reply_markup=kb_main(is_admin),
                             parse_mode="HTML")
            return
        ts = parse_ist_hhmm(text)
        if not ts:
            await msg.answer("❌ Format: 8:30 or 20:30", parse_mode="HTML")
            return
        data = await state.get_data()
        await state.clear()
        sid = await DB.add_schedule(
            uid, data.get("sched_filename", ""),
            data.get("sched_tpl_name", ""), data.get("sched_tpl_body", ""),
            data.get("sched_rows", []), data.get("sched_fb_urls", []),
            data.get("sched_count", 1), ts)
        await msg.answer(
            box("SCHEDULE SAVED") + "\n"
            f"🆔 #{sid}\n"
            f"⏰ {fmt_ist(ts)}\n"
            f"📊 {len(data.get('sched_rows', [])):,} × "
            f"{data.get('sched_count', 1)}\n" + endbox(),
            reply_markup=kb_main(is_admin), parse_mode="HTML")
        return

    if st == S.wa_custom:
        await DB.update_user(uid, wa_custom_message=text)
        await state.clear()
        await msg.answer(
            box("CUSTOM SAVED") + "\n"
            f"📝 {html.escape(text[:200])}\n" + endbox(),
            reply_markup=kb_whatsapp(bool(user["wa_authenticated"])),
            parse_mode="HTML")
        return

    if st == S.wa_rc:
        rc = re.sub(r'[\s\-]', '', text).upper()
        if not re.match(r'^[A-Z]{2}\d{2}[A-Z]{1,2}\d{4,}$', rc):
            await msg.answer("❌ Format: <code>MH12AB1234</code>",
                             parse_mode="HTML")
            return
        await state.update_data(wa_rc_start=rc)
        await state.set_state(S.wa_count)
        await msg.answer(
            box("VEHICLE COUNT") + "\n"
            f"📍 Start: <code>{rc}</code>\n"
            "Enter number (1-500):\n" + endbox(),
            reply_markup=kb_cancel(), parse_mode="HTML")
        return

    if st == S.wa_count:
        try:
            cnt = int(text)
            if not (1 <= cnt <= 500):
                raise ValueError
        except ValueError:
            await msg.answer("❌ Number 1-500", parse_mode="HTML")
            return
        data = await state.get_data()
        rc_start = data.get("wa_rc_start")
        await state.clear()
        user = await DB.get_user(uid)
        if not user["wa_authenticated"]:
            await msg.answer("❌ Connect WhatsApp first", parse_mode="HTML")
            return
        if user["wa_credits"] < 1 * WA_CREDITS_PER_SEND:
            await msg.answer(
                f"❌ Need at least {WA_CREDITS_PER_SEND} WA credits. "
                f"Balance: {user['wa_credits']}", parse_mode="HTML")
            return
        task_id = await DB.add_wa_task(uid, rc_start, cnt)
        status_msg = await msg.answer(
            box("TASK CREATED") + "\n"
            f"🆔 <code>{task_id}</code>\n"
            f"📍 {rc_start} → +{cnt}\n"
            "⏳ Starting scan...\n" + endbox(),
            reply_markup=kb_whatsapp(True), parse_mode="HTML")
        await WA._queue.put({
            "uid": uid, "task_id": task_id,
            "rc_start": rc_start, "count": cnt,
            "bot": bot, "status_msg": status_msg,
        })
        return

    if st == S.wa_bcast_msg:
        if not is_admin:
            await state.clear()
            return
        await state.clear()
        users = await DB.get_all_users()
        auth_users = [u for u in users if u["wa_authenticated"]]
        if not auth_users:
            await msg.answer("❌ No authenticated users", parse_mode="HTML")
            return
        wait = await msg.answer(
            box("WA BROADCAST-ALL") + "\n"
            f"📱 {len(auth_users)} users\n"
            "📤 Sending...\n" + endbox(), parse_mode="HTML")
        sent = failed = 0
        for u in auth_users:
            try:
                await bot.send_message(u["uid"],
                    f"{em('bell')} <b>Admin WA Broadcast</b>\n\n{text}",
                    parse_mode="HTML")
                sent += 1
            except Exception:
                failed += 1
            await asyncio.sleep(0.1)
        try:
            await wait.edit_text(
                box("BCAST DONE") + "\n"
                f"✅ {sent} | ❌ {failed}\n" + endbox(), parse_mode="HTML")
        except Exception:
            pass
        return

    # ── REPLY KEYBOARD BUTTONS ─────────────────────────

    # Admin buttons
    if is_admin:
        if text == "👥 Users":
            await cmd_users(msg, state, bot)
            return
        if text == "⚙️ Settings":
            await cmd_settings(msg, state, bot)
            return
        if text == "📣 TG Broadcast":
            await state.set_state(S.admin_broadcast_msg)
            await msg.answer(
                box("TG BROADCAST") + "\n"
                "📣 Sab users ko message bhejo:\n"
                "Type /cancel to abort.\n" + endbox(),
                reply_markup=kb_cancel(), parse_mode="HTML")
            return
        if text == "🤖 Toggle Bot":
            await cmd_togglebot(msg, state, bot)
            return
        if text == "🔨 Ban":
            await state.set_state(S.admin_ban_uid)
            await msg.answer(
                box("BAN USER") + "\n"
                "🔨 Ban karne ke liye UID bhejo:\n"
                "Example: <code>123456789</code>\n"
                "Type /cancel to abort.\n" + endbox(),
                reply_markup=kb_cancel(), parse_mode="HTML")
            return
        if text == "🔓 Unban":
            await state.set_state(S.admin_unban_uid)
            await msg.answer(
                box("UNBAN USER") + "\n"
                "🔓 Unban UID bhejo:\n"
                "Example: <code>123456789</code>\n"
                "Type /cancel to abort.\n" + endbox(),
                reply_markup=kb_cancel(), parse_mode="HTML")
            return
        if text == "👑 Add Admin":
            if uid != OWNER_ID:
                await msg.answer("❌ Owner only", parse_mode="HTML")
                return
            await state.set_state(S.admin_add_uid)
            await msg.answer(
                box("ADD ADMIN") + "\n"
                "👑 New admin UID bhejo:\n"
                "Type /cancel to abort.\n" + endbox(),
                reply_markup=kb_cancel(), parse_mode="HTML")
            return
        if text == "🚫 Del Admin":
            if uid != OWNER_ID:
                await msg.answer("❌ Owner only", parse_mode="HTML")
                return
            await state.set_state(S.admin_del_uid)
            await msg.answer(
                box("DEL ADMIN") + "\n"
                "🚫 Remove admin UID bhejo:\n"
                "Type /cancel to abort.\n" + endbox(),
                reply_markup=kb_cancel(), parse_mode="HTML")
            return
        if text == "🔀 Cross":
            await cmd_cross(msg, state, bot)
            return
        if text == "🗺️ State":
            await cmd_state(msg, state, bot)
            return
        if text == "📲 WA Monitor":
            await cmd_wa_monitor(msg, state, bot)
            return
        if text == "💬 WA Bcast":
            await cmd_wa_bcast(msg, state, bot)
            return

    # Main menu buttons
    if text == "📤 Upload Data":
        await cmd_upload(msg, state, bot)
        return
    if text == "📝 Templates":
        await cmd_templates(msg, state, bot)
        return
    if text == "🔥 Firebase Hub":
        await cmd_firebase(msg, state, bot)
        return
    if text == "📊 Analytics":
        await cmd_analytics(msg, state, bot)
        return
    if text == "🚀 Broadcast":
        await cmd_broadcast(msg, state, bot)
        return
    if text == "⏸ Stop":
        await cmd_stop(msg, state, bot)
        return
    if text == "🕐 Schedule":
        await cmd_schedule(msg, state, bot)
        return
    if text == "🚗 MParivahan":
        await cmd_mparivahan(msg, state, bot)
        return
    if text == "📲 WhatsApp":
        await cmd_whatsapp(msg, state, bot)
        return
    if text == "❓ Help":
        await cmd_help(msg, state, bot)
        return

    # Firebase menu
    if text == "➕ Add Chat":
        await cmd_addfb(msg, state, bot)
        return
    if text == "📁 Add File":
        await cmd_addfbfile(msg, state, bot)
        return
    if text == "📋 My List":
        await cmd_firebase(msg, state, bot)
        return
    if text == "🗑 Delete":
        if menu == "firebase":
            await state.set_state(S.fb_delete)
            await msg.answer(
                box("DELETE FIREBASE") + "\n"
                "Send firebase ID to delete.\n"
                "Type /cancel to abort.\n" + endbox(),
                reply_markup=kb_cancel(), parse_mode="HTML")
        elif menu == "templates":
            await state.set_state(S.tpl_delete)
            await msg.answer(
                box("DELETE TEMPLATE") + "\n"
                "Send template ID to delete.\n"
                "Type /cancel to abort.\n" + endbox(),
                reply_markup=kb_cancel(), parse_mode="HTML")
        else:
            await msg.answer("❌ Koi delete context nahi. Pehle menu open karo.",
                             parse_mode="HTML")
        return

    # Templates menu
    if text == "➕ New":
        await cmd_newtemplate(msg, state, bot)
        return
    if text == "♻️ Activate":
        await state.set_state(S.tpl_select)
        await msg.answer(
            box("ACTIVATE TEMPLATE") + "\n"
            "Send template ID to activate.\n"
            "Type /cancel to abort.\n" + endbox(),
            reply_markup=kb_cancel(), parse_mode="HTML")
        return
    if text == "📋 List":
        await cmd_listtemplates(msg, state, bot)
        return

    # WhatsApp menu
    if text == "🔐 Connect":
        await cmd_wa_auth(msg, state, bot)
        return
    if text == "🔓 Logout":
        await cmd_wa_logout(msg, state, bot)
        return
    if text == "📱 APK":
        await cmd_wa_apk(msg, state, bot)
        return
    if text == "💬 Presets":
        await cmd_wa_presets(msg, state, bot)
        return
    if text == "🔍 Scan":
        await cmd_wa_scan(msg, state, bot)
        return
    if text == "📋 Tasks":
        await cmd_wa_tasks(msg, state, bot)
        return
    if text == "📊 Stats":
        await cmd_wa_stats(msg, state, bot)
        return
    if text == "✏️ Custom":
        await cmd_wa_custom(msg, state, bot)
        return

    # MParivahan
    if text == "💬 Chat":
        await state.set_state(S.mp_data)
        await msg.answer(
            box("MPARIVAHAN — CHAT") + "\n"
            "📋 Har line: <code>VEHICLE | PHONE</code>\n\n"
            "<code>UP20BW0472 | 6395325488</code>\n"
            "Type /cancel to abort.\n" + endbox(),
            reply_markup=kb_cancel(), parse_mode="HTML")
        return
    if text == "📁 File":
        await state.set_state(S.mp_data)
        await msg.answer(
            box("MPARIVAHAN — FILE") + "\n"
            "Send .txt / .csv / .tsv file\n"
            "Format: <code>VEHICLE | PHONE</code>\n"
            "Type /cancel to abort.\n" + endbox(),
            reply_markup=kb_cancel(), parse_mode="HTML")
        return

    if text == "🚔 Police":
        await state.update_data(
            mp_tpl_name="Traffic Police Violation",
            mp_tpl_body=("Traffic Police: Violation of INR {AMOUNT} generated "
                         "for vehicle {VEHICLE}.\nCheck status: {LINK}"),
            mp_amount=2500)
        await state.set_state(S.mp_amount)
        await msg.answer(
            box("TRAFFIC POLICE TEMPLATE") + "\n"
            "📝 Preview:\n"
            "Traffic Police: Violation of INR {AMOUNT} for vehicle {VEHICLE}.\n"
            "Check status: {LINK}\n\n"
            "💰 Amount (INR)? Send number (default <b>2500</b>):\n"
            + endbox(), reply_markup=kb_cancel(), parse_mode="HTML")
        return
    if text == "📋 E-Challan":
        await state.update_data(
            mp_tpl_name="E-Challan Alert",
            mp_tpl_body=("Alert E-ChaIIan INR.{AMOUNT} Generated: "
                         "Vehicle no. {VEHICLE}\nChallan no.{CHALLAN} "
                         "paynow: {LINK} RTO.MoRTH"),
            mp_amount=1000)
        await state.set_state(S.mp_amount)
        await msg.answer(
            box("E-CHALLAN TEMPLATE") + "\n"
            "📝 Preview:\n"
            "Alert E-ChaIIan INR.{AMOUNT} Generated: Vehicle no. {VEHICLE}\n"
            "Challan no.{CHALLAN} paynow: {LINK} RTO.MoRTH\n\n"
            "💰 Amount (INR)? Send number (default <b>1000</b>):\n"
            + endbox(), reply_markup=kb_cancel(), parse_mode="HTML")
        return

    if text == "✏️ Custom":
        if menu == "mparivahan":
            await state.set_state(S.mp_template_body)
            await msg.answer(
                box("CUSTOM TEMPLATE") + "\n"
                "Apna template likho. Placeholders:\n"
                "• <code>{VEHICLE}</code>\n"
                "• <code>{LINK}</code>\n"
                "• <code>{NUMBER}</code>\n"
                "• <code>{CHALLAN}</code>\n"
                "• <code>{AMOUNT}</code>\n\n"
                "Example: <code>Hi, {VEHICLE} ka challan hai. "
                "Pay: {LINK}</code>\n"
                "Type /cancel to abort.\n" + endbox(),
                reply_markup=kb_cancel(), parse_mode="HTML")
        else:
            await cmd_wa_custom(msg, state, bot)
        return

    # State buttons
    if menu == "state" and any(s[0] in text for s in [
        ["MH Maharashtra", "DL Delhi"], ["UP UP", "KA Karnataka"],
        ["TN Tamil Nadu", "GJ Gujarat"], ["RJ Rajasthan", "WB West Bengal"],
        ["MP MP", "BR Bihar"], ["PB Punjab", "HR Haryana"],
        ["KL Kerala", "TS Telangana"], ["AP AP", "OD Odisha"]]):
        parts = text.split(" ", 1)
        if len(parts) >= 2:
            state_name = parts[1]
            await state.update_data(state_target=state_name)
            await state.set_state(S.repeat_count)
            await msg.answer(
                box("STATE BROADCAST") + "\n"
                f"🗺️ State: <b>{state_name}</b>\n\n"
                "📨 Har number kitne SMS? (1-50)\n" + endbox(),
                reply_markup=kb_cancel(), parse_mode="HTML")
            set_menu(uid, "state_bc")
            return

    await msg.answer(
        f"{em('cross')} Samajh nahi aaya\n"
        "Use buttons or /help",
        reply_markup=kb_main(is_admin), parse_mode="HTML")


# ══════════════════════════════════════════════════════════════
# BROADCAST CONFIRM HELPERS
# ══════════════════════════════════════════════════════════════
async def _handle_bc_send(msg: Message, state: FSMContext, bot: Bot,
                          uid: int, is_admin: bool):
    p = PENDING_START.pop(uid, None)
    if not p:
        await msg.answer("⚠️ Data missing, restart", reply_markup=kb_main(is_admin),
                         parse_mode="HTML")
        return
    rows = p.get("pre_rows")
    tpl = p.get("pre_tpl")
    if not rows or not tpl:
        if p["data_id"] and p["tpl_id"]:
            data = await DB.get_data(p["data_id"])
            tpl_db = await DB.get_template(p["tpl_id"])
            if data and tpl_db:
                rows = data["rows"]
                tpl = tpl_db
    if not rows or not tpl:
        await msg.answer("❌ Data/template missing",
                         reply_markup=kb_main(is_admin), parse_mode="HTML")
        return
    await state.clear()
    asyncio.create_task(run_broadcast(
        bot, uid, rows, tpl, p["devices"], p["count"],
        msg, is_admin))


async def _handle_bc_schedule(msg: Message, state: FSMContext, bot: Bot,
                              uid: int, is_admin: bool):
    p = PENDING_START.pop(uid, None)
    if not p:
        await msg.answer("⚠️ Restart needed", reply_markup=kb_main(is_admin),
                         parse_mode="HTML")
        return
    rows = p.get("pre_rows") or []
    tpl = p.get("pre_tpl") or {}
    filename = "state_or_cross"
    if p["data_id"]:
        d = await DB.get_data(p["data_id"])
        if d:
            rows = d["rows"]
            filename = d["filename"]
    if p["tpl_id"]:
        t = await DB.get_template(p["tpl_id"])
        if t:
            tpl = t
    await state.update_data(
        sched_rows=rows, sched_filename=filename,
        sched_tpl_name=tpl.get("name", "template"),
        sched_tpl_body=tpl.get("body", "{NUMBER}"),
        sched_fb_urls=p["fb_urls"], sched_count=p["count"])
    await state.set_state(S.schedule_time)
    await msg.answer(
        box("SCHEDULE") + "\n"
        f"📄 {html.escape(filename)}\n"
        f"📊 {len(rows)} × {p['count']}\n\n"
        "🕐 <b>Time (24h IST):</b>\n"
        "• 8:30 → morning\n• 20:30 → evening\n\n"
        "<i>Cancel: /cancel</i>\n" + endbox(),
        reply_markup=kb_cancel(), parse_mode="HTML")


# ══════════════════════════════════════════════════════════════
# AFTER REPEAT COUNT → PRE-FLIGHT
# ══════════════════════════════════════════════════════════════
async def _after_repeat_count(bot: Bot, msg: Message, uid: int,
                               is_admin: bool, count: int,
                               state_data: dict):
    if state_data.get("state_target"):
        st_name = state_data["state_target"]
        all_rows = []
        async with DB._c.execute("SELECT rows_json FROM uploaded_data") as cur:
            for r in await cur.fetchall():
                for row in json.loads(r["rows_json"] or "[]"):
                    if any(st_name.lower() in str(v).lower() for v in row.values()):
                        all_rows.append(row)
        if not all_rows:
            await msg.answer(f"❌ {st_name} ke liye data nahi mila",
                             parse_mode="HTML")
            return
        random.shuffle(all_rows)
        rows = all_rows[:1000]
        tpl = await DB.get_active_template(uid) or {"name": "State",
                                                      "body": "{NUMBER}"}
        fb_urls = await DB.get_unique_all_urls()
        devices, online = await scan_firebases(fb_urls)
        PENDING_START[uid] = {
            "data_id": None, "tpl_id": None, "fb_urls": fb_urls,
            "count": count, "devices": devices, "is_admin": True,
            "pre_rows": rows, "pre_tpl": tpl,
        }
        set_menu(uid, "broadcast")
        await msg.answer(
            box("STATE BROADCAST") + "\n"
            f"🗺️ State: <b>{st_name}</b>\n"
            f"📊 Selected: {len(rows)}\n"
            f"📨 SMS/Number: {count}\n"
            f"📌 Total: {len(rows)*count:,}\n"
            f"📱 Devices: {online:,}\n"
            "━━━━━━━━━━━━━━━━━━━━\n"
            "Tap ✅ Send or 🕐 Schedule\n" + endbox(),
            reply_markup=kb_confirm(), parse_mode="HTML")
        return

    if state_data.get("bc_is_cross"):
        devices_all = []
        for url in state_data.get("bc_fb_urls", []):
            clients = await FB.get_clients(url)
            for dev_id, dd in clients.items():
                if dev_online(dd):
                    sims = dd.get("sims", []) if isinstance(dd, dict) else []
                    devices_all.append((url, dev_id, sims))
        phones = []
        for _, _, sims in devices_all:
            for s in sims:
                ph = norm_phone(s.get("phoneNumber", ""))
                if ph:
                    phones.append(ph)
        phones = list(set(phones))
        tpl = await DB.get_active_template(uid) or {"name": "Cross",
                                                      "body": "{NUMBER}"}
        PENDING_START[uid] = {
            "data_id": None, "tpl_id": None, "fb_urls": state_data["bc_fb_urls"],
            "count": count, "devices": devices_all, "is_admin": True,
            "pre_rows": [{"number": p, "phone": p} for p in phones],
            "pre_tpl": tpl,
        }
        set_menu(uid, "broadcast")
        await msg.answer(
            box("CROSS BROADCAST") + "\n"
            f"📱 Devices: {len(devices_all)}\n"
            f"📊 Numbers: {len(phones)}\n"
            f"📨 SMS/Number: {count}\n"
            f"📌 Total: {len(phones)*count:,}\n"
            "━━━━━━━━━━━━━━━━━━━━\n"
            "Tap ✅ Send or 🕐 Schedule\n" + endbox(),
            reply_markup=kb_confirm(), parse_mode="HTML")
        return

    data_id = state_data.get("bc_data_id")
    tpl_id = state_data.get("bc_tpl_id")
    data = await DB.get_data(data_id)
    tpl = await DB.get_template(tpl_id)
    fb_urls = state_data.get("bc_fb_urls", [])
    if not data or not tpl:
        await msg.answer("❌ Data/template missing", parse_mode="HTML")
        return
    if not fb_urls:
        await msg.answer("❌ No firebase", parse_mode="HTML")
        return
    wait = await msg.answer(
        box("PRE-FLIGHT") + "\n📡 Scanning hubs...\n" + endbox(),
        parse_mode="HTML")
    last = [0.0]

    async def prog(s, t):
        now = time.time()
        if now - last[0] < PROGRESS_INTERVAL and s < t:
            return
        last[0] = now
        pct = int(100 * s / t) if t else 0
        try:
            await wait.edit_text(
                box("PRE-FLIGHT") + "\n"
                f"📡 {pct}% · {s:,}/{t:,} hubs\n" + endbox(), parse_mode="HTML")
        except Exception:
            pass

    devices, online = await scan_firebases(fb_urls, prog)
    try:
        await wait.delete()
    except Exception:
        pass
    capacity = online * CAPACITY_PER_DEVICE
    total_required = data["row_count"] * count
    verified = capacity >= total_required
    processable_rows = min(data["row_count"], capacity // count) if count > 0 else 0
    processable_sms = processable_rows * count
    remaining = max(0, capacity - processable_sms)

    if capacity == 0:
        await msg.answer(
            box("PRE-FLIGHT FAILED") + "\n❌ No online devices\n" + endbox(),
            reply_markup=kb_main(is_admin), parse_mode="HTML")
        return

    check = (f"{em('check')} <b>CAPACITY VERIFIED</b>"
             if verified else
             f"⚠️ <b>CAPACITY LIMITED</b>")
    summary = (
        box("PRE-FLIGHT SUMMARY") + "\n"
        f"📄 <b>File:</b> {html.escape(data['filename'])}\n"
        f"📝 <b>Template:</b> {html.escape(tpl['name'])}\n"
        f"🔢 <b>Rows:</b> {data['row_count']:,}\n"
        f"📨 <b>SMS/Number:</b> {count}\n"
        f"📌 <b>Total SMS:</b> {total_required:,}\n\n"
        "<b>System</b>\n"
        f"🔥 <b>Firebases:</b> {len(fb_urls):,}\n"
        f"📱 <b>Devices:</b> {online:,}\n"
        f"⚡ <b>Capacity:</b> {capacity:,}\n\n"
        "━━━━━━━━━━━━━━━━━━━━━━\n"
        f"{check}\n\n"
        f"{em('check')} <b>Processable:</b> {processable_rows:,} × {count} = {processable_sms:,}\n"
        f"🟢 <b>Remaining:</b> {remaining:,}\n\n"
        "Tap ✅ Send or 🕐 Schedule\n" + endbox())
    PENDING_START[uid] = {
        "data_id": data["id"], "tpl_id": tpl["id"], "fb_urls": fb_urls,
        "count": count, "devices": devices, "is_admin": is_admin,
    }
    set_menu(uid, "broadcast")
    await msg.answer(summary, parse_mode="HTML", reply_markup=kb_confirm())


# ══════════════════════════════════════════════════════════════
# BROADCAST ENGINE
# ══════════════════════════════════════════════════════════════
async def run_broadcast(bot: Bot, uid: int, rows: list[dict], tpl: dict,
                         devices: list, count: int, status_msg: Message,
                         is_admin: bool, schedule_id: Optional[int] = None):
    total_numbers = len(rows)
    total_sms = total_numbers * count
    job = {"cancelled": False, "sent": 0, "failed": 0, "total": total_sms,
           "started": time.time(), "done": False}
    JOBS[uid] = job

    if schedule_id:
        await DB.mark_schedule(schedule_id, "running",
                               started_at=int(time.time()))

    capacity = len(devices) * CAPACITY_PER_DEVICE
    if capacity < total_sms:
        max_rows = capacity // count if count > 0 else 0
        rows = rows[:max_rows]
        total_numbers = len(rows)
        total_sms = total_numbers * count
        job["total"] = total_sms

    sem = asyncio.Semaphore(SEND_CONCURRENCY)
    body = tpl.get("body", "")
    last_edit = [0.0]

    async def send_one(idx: int, row: dict, repeat: int):
        if job["cancelled"]:
            return
        number = row.get("number") or row.get("phone") or row.get("PHONE") or ""
        if not number:
            job["failed"] += 1
            return
        rendered = render_template(body, row)
        sms = strip_html(rendered)
        if not sms:
            job["failed"] += 1
            return
        fb_url, dev_id, sims = devices[(idx * count + repeat) % len(devices)]
        slots = [s.get("simSlotIndex", 0) for s in sims] if sims else [0]
        if not slots:
            slots = [0]
        async with sem:
            if job["cancelled"]:
                return
            ok = False
            for slot in slots[:2]:
                ok = await FB.send(fb_url, dev_id, slot, number, sms)
                if ok:
                    break
            if ok:
                job["sent"] += 1
            else:
                job["failed"] += 1
        await asyncio.sleep(0.03)

    tasks = []
    for i, row in enumerate(rows):
        for r in range(count):
            tasks.append(asyncio.create_task(send_one(i, row, r)))

    async def progress_loop():
        while any(not t.done() for t in tasks):
            await asyncio.sleep(0.6)
            now = time.time()
            if now - last_edit[0] < PROGRESS_INTERVAL:
                continue
            last_edit[0] = now
            done = job["sent"] + job["failed"]
            pct = int(100 * done / total_sms) if total_sms else 0
            bar = "🟩" * (pct // 10) + "⬜" * (10 - pct // 10)
            elapsed = int(now - job["started"])
            eta = int((elapsed / done) * (total_sms - done)) if done > 0 else 0
            nums_done = done // count if count else 0
            try:
                await status_msg.edit_text(
                    box("BROADCAST LIVE") + "\n"
                    f"{bar} <b>{pct}%</b>\n\n"
                    f"{em('check')} <b>Sent:</b> {job['sent']:,} SMS\n"
                    f"{em('cross')} <b>Failed:</b> {job['failed']:,} SMS\n"
                    f"📱 <b>Numbers:</b> {nums_done:,} / {total_numbers:,} (×{count})\n"
                    f"📊 <b>Progress:</b> {done:,} / {total_sms:,}\n"
                    f"⏱ <b>ETA:</b> {eta//60}m {eta%60}s\n"
                    f"{'⏸ STOPPING...' if job['cancelled'] else '⚡ Running...'}\n"
                    + endbox(), parse_mode="HTML")
            except Exception:
                pass

    prog_task = asyncio.create_task(progress_loop())
    await asyncio.gather(*tasks, return_exceptions=True)
    await prog_task
    job["done"] = True
    elapsed = int(time.time() - job["started"])
    stopped = job["cancelled"]

    if schedule_id:
        await DB.mark_schedule(schedule_id,
            "done" if not stopped else "stopped",
            sent=job["sent"], failed=job["failed"],
            ended_at=int(time.time()))

    final = (
        box("BROADCAST COMPLETE" + (" (STOPPED)" if stopped else "")) + "\n"
        f"{em('check')} Sent: <b>{job['sent']:,}</b>\n"
        f"{em('cross')} Failed: <b>{job['failed']:,}</b>\n"
        f"📊 Total: <b>{total_sms:,}</b> ({total_numbers:,} × {count})\n"
        f"⏱ <b>{elapsed//60}m {elapsed%60}s</b>\n"
        f"{em('clock')} {ist_now()}\n" + endbox())
    try:
        await status_msg.edit_text(final, parse_mode="HTML")
    except Exception:
        pass
    try:
        await bot.send_message(uid, await cc_text(uid, is_admin),
                               reply_markup=kb_main(is_admin), parse_mode="HTML")
    except Exception:
        pass
    JOBS.pop(uid, None)
    set_menu(uid, "main")


# ══════════════════════════════════════════════════════════════
# SCHEDULE WORKER
# ══════════════════════════════════════════════════════════════
async def schedule_worker(bot: Bot):
    while True:
        try:
            now = int(time.time())
            due = await DB.get_due_schedules(now)
            for sc in due:
                await DB.mark_schedule(sc["id"], "running")
                uid = sc["uid"]
                is_admin = await DB.is_admin(uid)
                tpl = {"name": sc["template_name"], "body": sc["template_body"]}
                fb_urls = sc["firebase_urls"]
                rows = sc["rows"]
                count = sc["sms_per_number"] or 1
                try:
                    notify = await bot.send_message(uid,
                        box("SCHEDULED BROADCAST") + "\n"
                        f"📄 {html.escape(sc['filename'])}\n"
                        f"📊 {len(rows):,} × {count}\n" + endbox(),
                        parse_mode="HTML")
                    devices, _ = await scan_firebases(fb_urls)
                    if not devices:
                        await notify.edit_text("❌ No devices", parse_mode="HTML")
                        await DB.mark_schedule(sc["id"], "failed",
                                               ended_at=int(time.time()))
                        continue
                    asyncio.create_task(run_broadcast(
                        bot, uid, rows, tpl, devices, count, notify,
                        is_admin, schedule_id=sc["id"]))
                except Exception as ex:
                    log.error(f"sched {sc['id']}: {ex}")
                    await DB.mark_schedule(sc["id"], "failed",
                                           ended_at=int(time.time()))
        except Exception as ex:
            log.error(f"schedule_worker: {ex}")
        await asyncio.sleep(20)


# ══════════════════════════════════════════════════════════════
# FIREBASE URL PROCESSOR
# ══════════════════════════════════════════════════════════════
async def _process_fb_urls(msg: Message, bot: Bot, uid: int,
                           urls: list[str], is_admin: bool):
    wait = await msg.answer(f"🔄 Checking {len(urls)} URL(s)...")
    existing = {fb["url"] for fb in await DB.get_user_firebases(uid)}
    valid, invalid = [], []
    for url in urls:
        if url in existing:
            invalid.append(url)
            continue
        clients = await FB.get_clients(url)
        if not clients:
            invalid.append(url)
            continue
        await DB.add_firebase(uid, url)
        online = sum(1 for v in clients.values() if dev_online(v))
        valid.append((url, online, len(clients)))
        if await DB.fb_log_mark(url):
            try:
                await bot.send_message(FB_LOG_CH,
                    f"{em('fire')} <b>NEW FIREBASE</b>\n\n"
                    f"🔗 {url}\n📱 Clients: {len(clients)}\n"
                    f"👤 @{msg.from_user.username or uid}\n🕐 {ist_now()} IST",
                    parse_mode="HTML")
            except Exception:
                pass
    try:
        await wait.delete()
    except Exception:
        pass
    if valid:
        lines = [f"✅ <code>{html.escape(u)}</code>\n   📱 {on}/{tot}"
                 for u, on, tot in valid]
        await msg.answer(
            box("FIREBASES ADDED") + "\n"
            f"{em('fire')} <b>Added:</b> {len(valid)}\n"
            f"{em('cross')} <b>Skipped:</b> {len(invalid)}\n"
            "━━━━━━━━━━━━━━━━━━━━━━\n" + "\n".join(lines) + "\n" + endbox(),
            parse_mode="HTML", reply_markup=kb_main(is_admin))
    else:
        await msg.answer(f"{em('cross')} No valid Firebase. Skipped: {len(invalid)}",
                         reply_markup=kb_main(is_admin), parse_mode="HTML")


# ══════════════════════════════════════════════════════════════
# DOCUMENT HANDLER — FIXED BytesIO decode
# ══════════════════════════════════════════════════════════════
@R.message(F.document)
async def handle_file(msg: Message, state: FSMContext, bot: Bot):
    uid = msg.from_user.id
    st = await state.get_state()
    is_admin = await DB.is_admin(uid)
    fname = (msg.document.file_name or "file").lower()

    if st == S.wa_apk:
        if not fname.endswith(".apk"):
            await msg.answer("❌ Send .apk file", parse_mode="HTML")
            return
        try:
            file_id = msg.document.file_id
            os.makedirs(WA_APK_DIR, exist_ok=True)
            f = await bot.get_file(file_id)
            buf = io.BytesIO()
            await bot.download_file(f.file_path, destination=buf)
            path = os.path.join(WA_APK_DIR, f"{uid}_{file_id}.apk")
            with open(path, "wb") as out:
                out.write(buf.getvalue())
            await DB.update_user(uid, wa_apk_file_id=file_id)
            await state.clear()
            size_mb = msg.document.file_size / (1024 * 1024) if msg.document.file_size else 0
            await msg.answer(
                box("APK UPLOADED") + "\n"
                f"📱 {html.escape(msg.document.file_name or 'apk')}\n"
                f"📦 {size_mb:.2f} MB\n" + endbox(),
                parse_mode="HTML",
                reply_markup=kb_whatsapp(True))
        except Exception as e:
            log.error(f"APK download err: {e}")
            await msg.answer(f"❌ APK download failed: {e}", parse_mode="HTML")
        return

    if st not in (S.upload_file, S.fb_file, S.mp_data):
        await msg.answer("📁 File upload active nahi hai",
                         reply_markup=kb_main(is_admin), parse_mode="HTML")
        return

    try:
        f = await bot.get_file(msg.document.file_id)
        buf = io.BytesIO()
        await bot.download_file(f.file_path, destination=buf)
        content = buf.getvalue().decode("utf-8", errors="ignore")
    except Exception as ex:
        log.error(f"File download err: {ex}")
        await msg.answer(f"❌ Download failed: {ex}", parse_mode="HTML")
        return
    filename = msg.document.file_name or "upload.txt"

    if st == S.fb_file:
        await state.clear()
        urls = extract_urls(content)
        if not urls:
            await msg.answer("❌ No URL in file", parse_mode="HTML")
            return
        await _process_fb_urls(msg, bot, uid, urls, is_admin)
        return

    if st == S.mp_data:
        await state.clear()
        rows, skips = parse_mp_pairs(content)
        if not rows:
            await msg.answer("❌ No valid pairs", parse_mode="HTML")
            return
        await state.update_data(mp_rows=rows)
        sample = "\n".join(f"{i+1}. {r['VEHICLE']} → {r['number']}"
                           for i, r in enumerate(rows[:5]))
        await msg.answer(
            box("MPARIVAHAN PARSED") + "\n"
            f"📄 {html.escape(filename)}\n"
            f"{em('check')} <b>Valid:</b> {len(rows)}\n"
            f"❌ <b>Skipped:</b> {len(skips)}\n\n"
            f"📋 <b>Sample:</b>\n{sample}\n\n"
            "Template select karein:\n" + endbox(),
            parse_mode="HTML", reply_markup=kb_mp_tpl())
        return

    await state.clear()
    wait = await msg.answer(f"📄 Parsing {html.escape(filename)}...",
                            parse_mode="HTML")
    columns, rows, skips = parse_upload(filename, content)
    try:
        await wait.delete()
    except Exception:
        pass
    if not rows:
        await msg.answer("❌ No valid numbers in file", parse_mode="HTML")
        return
    did = await DB.save_data(uid, filename, columns, rows)
    cols = ", ".join(columns[:8])
    await msg.answer(
        box("DATA UPLOADED") + "\n"
        f"📄 {html.escape(filename)}\n"
        f"🔢 Rows: {len(rows):,}\n"
        f"📊 Columns: {html.escape(cols)}\n"
        f"🆔 #{did}\n"
        + (f"❌ Skipped: {len(skips)}\n" if skips else "") + endbox(),
        parse_mode="HTML", reply_markup=kb_main(is_admin))


# ══════════════════════════════════════════════════════════════
# HEALTH SERVER
# ══════════════════════════════════════════════════════════════
async def health_server():
    if not HAS_WEB:
        return

    async def health(request):
        return web.Response(text="ok")

    async def root(request):
        return web.Response(text="ARYAN SMS TOWER v8.1 running")

    app = web.Application()
    app.router.add_get("/", root)
    app.router.add_get("/healthz", health)
    runner = web.AppRunner(app)
    await runner.setup()
    site = web.TCPSite(runner, "0.0.0.0", PORT)
    await site.start()
    log.info(f"🌐 Health server on 0.0.0.0:{PORT}")


# ══════════════════════════════════════════════════════════════
# MAIN
# ══════════════════════════════════════════════════════════════
async def main():
    global DB
    DB = Store(DB_PATH)
    await DB.connect()
    log.info(f"💾 DB: {DB_PATH}")

    if HAS_PLAYWRIGHT:
        try:
            await WA.init()
            log.info("✅ WhatsApp ready")
        except Exception as e:
            log.warning(f"WA init failed: {e}")

    bot = Bot(token=BOT_TOKEN)
    dp = Dispatcher(storage=MemoryStorage())
    dp.include_router(R)
    me = await bot.get_me()
    log.info(f"✅ @{me.username} — ARYAN SMS TOWER v8.1")

    await bot.delete_webhook(drop_pending_updates=True)
    asyncio.create_task(schedule_worker(bot))
    if HAS_WEB:
        asyncio.create_task(health_server())

    try:
        await bot.send_message(OWNER_ID,
            f"{em('fire')} <b>ARYAN SMS TOWER v8.1 ONLINE</b>\n"
            f"@{me.username}\n"
            f"{em('bolt')} Admin Menu + TG Broadcast + Inline Help\n"
            f"{em('rocket')} Railway ready",
            parse_mode="HTML")
    except Exception:
        pass

    try:
        await dp.start_polling(bot)
    finally:
        await WA.close()
        await FB.close()
        await DB.close()


if __name__ == "__main__":
    try:
        import uvloop
        uvloop.install()
    except ImportError:
        pass
    asyncio.run(main())
