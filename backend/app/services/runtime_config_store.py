"""Thread-safe cache for database overrides. Environment settings remain immutable."""
from threading import RLock

import json
from app.storage.sqlite import SQLiteDatabase
from typing import Optional

from app.config import settings

LLM_KEY = "llm"

_SCHEMA = """
CREATE TABLE IF NOT EXISTS config (
    key   TEXT PRIMARY KEY,
    value TEXT NOT NULL
);
"""


db = SQLiteDatabase(lambda: settings.data_dir / "runtime.sqlite3", [], schema=_SCHEMA)
_connect = db.connection
init_db = db.init_db


def _read_llm_override() -> Optional[dict]:
    with _connect() as conn:
        row = conn.execute(
            "SELECT value FROM config WHERE key = ?", (LLM_KEY,)
        ).fetchone()
    if row is None:
        return None
    try:
        parsed = json.loads(row[0])
        return parsed if isinstance(parsed, dict) else None
    except json.JSONDecodeError:
        return None


_lock = RLock()
_cache = None


def reset_state():
    global _cache
    with _lock:
        db.reset_state()
        _cache = None


def load_and_apply() -> bool:
    global _cache
    with _lock:
        _cache = _read_llm_override() or {}
        return bool(_cache)


def get_llm_config() -> dict:
    with _lock:
        if _cache is None:
            load_and_apply()
        return dict(_cache)


def save_llm_config(api_url: str, api_key: str, model: str) -> dict:
    global _cache
    with _lock:
        merged = dict(apiUrl=api_url, apiKey=api_key or get_llm_config().get('apiKey', ''), model=model)
        with _connect() as conn:
            conn.execute('INSERT OR REPLACE INTO config(key,value) VALUES (?,?)',
                         (LLM_KEY, json.dumps(merged, ensure_ascii=False)))
        _cache = merged
        return dict(merged)


def clear_llm_config() -> dict:
    global _cache
    with _lock:
        with _connect() as conn:
            conn.execute('DELETE FROM config WHERE key=?', (LLM_KEY,))
        _cache = {}
        return dict(apiUrl=settings.llm_api_url, apiKey=settings.llm_api_key, model=settings.llm_model)
