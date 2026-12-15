import json
import sqlite3
from pathlib import Path
from config import DB_PATH


def _connect():
    Path(DB_PATH).parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def init_db():
    with _connect() as conn:
        conn.execute("""
            CREATE TABLE IF NOT EXISTS subscribers (
                chat_id INTEGER PRIMARY KEY,
                created_at TEXT DEFAULT CURRENT_TIMESTAMP
            )
        """)
        conn.execute("""
            CREATE TABLE IF NOT EXISTS snapshots (
                item_id TEXT PRIMARY KEY,
                payload TEXT NOT NULL,
                updated_at TEXT DEFAULT CURRENT_TIMESTAMP
            )
        """)
        conn.execute("""
            CREATE TABLE IF NOT EXISTS app_state (
                key TEXT PRIMARY KEY,
                value TEXT NOT NULL
            )
        """)


def add_subscriber(chat_id: int):
    with _connect() as conn:
        conn.execute("INSERT OR IGNORE INTO subscribers(chat_id) VALUES (?)", (chat_id,))


def remove_subscriber(chat_id: int):
    with _connect() as conn:
        conn.execute("DELETE FROM subscribers WHERE chat_id = ?", (chat_id,))


def get_subscribers():
    with _connect() as conn:
        return [row["chat_id"] for row in conn.execute("SELECT chat_id FROM subscribers")]


def get_snapshot(item_id: str):
    with _connect() as conn:
        row = conn.execute("SELECT payload FROM snapshots WHERE item_id = ?", (item_id,)).fetchone()
        return json.loads(row["payload"]) if row else None


def save_snapshot(item_id: str, payload: dict):
    with _connect() as conn:
        conn.execute("""
            INSERT INTO snapshots(item_id, payload, updated_at)
            VALUES (?, ?, CURRENT_TIMESTAMP)
            ON CONFLICT(item_id) DO UPDATE SET
                payload=excluded.payload,
                updated_at=CURRENT_TIMESTAMP
        """, (item_id, json.dumps(payload, ensure_ascii=False, sort_keys=True)))


def get_state(key: str):
    with _connect() as conn:
        row = conn.execute("SELECT value FROM app_state WHERE key = ?", (key,)).fetchone()
        return row["value"] if row else None


def set_state(key: str, value: str):
    with _connect() as conn:
        conn.execute("""
            INSERT INTO app_state(key, value) VALUES (?, ?)
            ON CONFLICT(key) DO UPDATE SET value=excluded.value
        """, (key, value))
