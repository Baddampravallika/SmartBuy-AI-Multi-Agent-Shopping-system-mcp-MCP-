"""Persistent SQLite cache for SmartBuy product searches."""
import hashlib
import json
import sqlite3
import time
from pathlib import Path

CACHE_DB = Path(__file__).resolve().parent.parent / "smartbuy_cache.db"

def _connect():
    conn = sqlite3.connect(CACHE_DB, timeout=30)
    conn.execute("PRAGMA journal_mode=WAL")
    return conn

def init_cache():
    with _connect() as conn:
        conn.execute("""CREATE TABLE IF NOT EXISTS search_cache (
            cache_key TEXT PRIMARY KEY, query TEXT NOT NULL, payload TEXT NOT NULL,
            created_at REAL NOT NULL, expires_at REAL NOT NULL)""")
        conn.execute("CREATE INDEX IF NOT EXISTS idx_search_cache_expiry ON search_cache(expires_at)")

def make_cache_key(query, config):
    raw = json.dumps({"query": " ".join(query.casefold().split()), **config}, sort_keys=True)
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()

def get_cached_search(cache_key):
    init_cache()
    now = time.time()
    with _connect() as conn:
        row = conn.execute("SELECT payload, expires_at FROM search_cache WHERE cache_key=?", (cache_key,)).fetchone()
        if not row:
            return None
        if row[1] <= now:
            conn.execute("DELETE FROM search_cache WHERE cache_key=?", (cache_key,))
            return None
        try:
            return json.loads(row[0])
        except (TypeError, json.JSONDecodeError):
            conn.execute("DELETE FROM search_cache WHERE cache_key=?", (cache_key,))
            return None

def save_cached_search(cache_key, query, products, ttl_seconds):
    if not products or ttl_seconds <= 0:
        return
    init_cache()
    now = time.time()
    payload = json.dumps(products, ensure_ascii=False, default=str)
    with _connect() as conn:
        conn.execute("""INSERT INTO search_cache(cache_key, query, payload, created_at, expires_at)
            VALUES(?,?,?,?,?) ON CONFLICT(cache_key) DO UPDATE SET
            query=excluded.query, payload=excluded.payload, created_at=excluded.created_at, expires_at=excluded.expires_at""",
            (cache_key, query, payload, now, now + ttl_seconds))

def clear_cache():
    init_cache()
    with _connect() as conn:
        conn.execute("DELETE FROM search_cache")

def cache_stats():
    init_cache()
    now = time.time()
    with _connect() as conn:
        conn.execute("DELETE FROM search_cache WHERE expires_at <= ?", (now,))
        total = conn.execute("SELECT COUNT(*) FROM search_cache").fetchone()[0]
        return {"entries": total}
