"""SQLite storage for the template market (dynamic template center).

Follows the profile_store pattern:
- separate ``templates.sqlite3`` in settings.data_dir (settings.templates_db_path)
- WAL journal, short-lived per-call connections, lazy schema init + one-time seed

Schema:
    resume_templates(id, name, description, category, tags JSON, layout,
                     render_mode, folder_path, schema_config JSON, thumbnail,
                     author, link, status, sort_order, usage_count,
                     created_at, updated_at)
    template_meta(key, value)      -- seed bookkeeping ("seeded_v1")

Seeding runs exactly once per database: the 4 builtin Vue templates (IDs
202501–202504, frozen for existing users' ``currentTemplate``) plus the
schema-driven showcase templates. Extra entries an operator had added to the
legacy ``data/templates.json`` are carried over; builtin entries the operator
had removed from it are imported as ``archived`` (keeps prior visibility).
"""

from __future__ import annotations

import json
import re
import sqlite3
import threading
import uuid
from contextlib import contextmanager
from datetime import datetime, timezone
from typing import Any, Iterator, Optional

from pydantic import ValidationError

from app.config import settings
from app.models.schemas import TemplateSchemaConfig
from app.services.template_seeds import seed_rows

MAX_SCHEMA_JSON_BYTES = 16 * 1024
MAX_TEMPLATES = 200
SEED_KEY = "seeded_v1"

CATEGORIES = ("tech", "campus", "business", "creative")
LAYOUTS = ("single-column", "two-column", "banner-header")

_THUMB_FILE = re.compile(r"^[A-Za-z0-9._-]{1,64}$")
_THUMB_DATA_URL = re.compile(r"^data:image/(png|jpeg|webp|gif);base64,[A-Za-z0-9+/=]+$")
_HTTP_URL = re.compile(r"^https?://[^\s\"'<>]+$", re.I)

_SCHEMA = """
CREATE TABLE IF NOT EXISTS resume_templates (
    id            TEXT PRIMARY KEY,
    name          TEXT NOT NULL,
    description   TEXT NOT NULL DEFAULT '',
    category      TEXT NOT NULL DEFAULT 'campus',
    tags          TEXT NOT NULL DEFAULT '[]',
    layout        TEXT NOT NULL DEFAULT 'single-column',
    render_mode   TEXT NOT NULL,
    folder_path   TEXT NOT NULL DEFAULT '',
    schema_config TEXT,
    thumbnail     TEXT NOT NULL DEFAULT '',
    author        TEXT NOT NULL DEFAULT '',
    link          TEXT NOT NULL DEFAULT '',
    status        TEXT NOT NULL DEFAULT 'draft',
    sort_order    INTEGER NOT NULL DEFAULT 100,
    usage_count   INTEGER NOT NULL DEFAULT 0,
    created_at    TEXT NOT NULL,
    updated_at    TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_resume_templates_status ON resume_templates(status, sort_order);
CREATE TABLE IF NOT EXISTS template_meta (
    key   TEXT PRIMARY KEY,
    value TEXT NOT NULL
);
"""

_COLUMNS = (
    "id, name, description, category, tags, layout, render_mode, folder_path, schema_config,"
    " thumbnail, author, link, status, sort_order, usage_count, created_at, updated_at"
)

_init_lock = threading.Lock()
_initialized = False


class TemplateNotFound(LookupError):
    pass


class TemplateValidationError(ValueError):
    pass


class TemplateProtected(ValueError):
    pass


@contextmanager
def _connect() -> Iterator[sqlite3.Connection]:
    global _initialized
    path = settings.templates_db_path
    path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(path, timeout=30.0)
    conn.row_factory = sqlite3.Row
    try:
        conn.execute("PRAGMA journal_mode=WAL")
        conn.execute("PRAGMA busy_timeout=30000")
        if not _initialized:
            with _init_lock:
                if not _initialized:
                    conn.executescript(_SCHEMA)
                    _seed(conn)
                    _initialized = True
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def init_db() -> None:
    with _connect() as conn:
        conn.executescript(_SCHEMA)
        _seed(conn)


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


# ---------------------------------------------------------------------------
# Seeding
# ---------------------------------------------------------------------------

def _legacy_entries() -> Optional[list[dict[str, Any]]]:
    """Operator-maintained legacy list (``data/templates.json``), None if absent/broken."""
    path = settings.data_dir / "templates.json"
    if not path.exists():
        return None
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, OSError):
        return None
    if not isinstance(data, list):
        return None
    return [item for item in data if isinstance(item, dict) and item.get("id")]


def _seed(conn: sqlite3.Connection) -> None:
    if conn.execute("SELECT 1 FROM template_meta WHERE key = ?", (SEED_KEY,)).fetchone():
        return

    rows = seed_rows()
    legacy = _legacy_entries()
    seed_ids = {row["id"] for row in rows}
    if legacy:
        legacy_ids = {str(item["id"]) for item in legacy}
        for row in rows:
            # 运营者曾从旧清单移除的内置模板:保留数据但不上架
            if row["renderMode"] == "builtin" and row["id"] not in legacy_ids:
                row["status"] = "archived"
        for index, item in enumerate(legacy):
            folder = str(item.get("folderPath") or "")
            if str(item["id"]) in seed_ids or not re.fullmatch(r"[A-Za-z0-9_-]{1,64}", folder):
                continue
            name = str(item.get("name") or folder)[:40]
            rows.append(
                {
                    "id": str(item["id"])[:64],
                    "name": name,
                    "description": str(item.get("description") or "")[:200],
                    "category": "campus",
                    "tags": [],
                    "layout": "two-column" if "双栏" in name else "single-column",
                    "renderMode": "builtin",
                    "folderPath": folder,
                    "schemaConfig": None,
                    "thumbnail": str(item.get("thumbnail") or ""),
                    "author": str(item.get("author") or "")[:40],
                    "link": str(item.get("link") or "")[:300],
                    "status": "published",
                    "sortOrder": 80 + index,
                }
            )

    now = _now()
    for row in rows:
        conn.execute(
            f"INSERT OR IGNORE INTO resume_templates ({_COLUMNS})"
            " VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 0, ?, ?)",
            (
                row["id"],
                row["name"],
                row["description"],
                row["category"],
                json.dumps(row["tags"], ensure_ascii=False),
                row["layout"],
                row["renderMode"],
                row["folderPath"],
                json.dumps(row["schemaConfig"], ensure_ascii=False) if row["schemaConfig"] else None,
                row["thumbnail"],
                row["author"],
                row["link"],
                row["status"],
                row["sortOrder"],
                now,
                now,
            ),
        )
    conn.execute("INSERT OR IGNORE INTO template_meta(key, value) VALUES (?, ?)", (SEED_KEY, now))


# ---------------------------------------------------------------------------
# Validation
# ---------------------------------------------------------------------------

def validate_schema_config(raw: Any) -> dict[str, Any]:
    """Size cap + strict structural validation; returns the normalized dict."""
    if not isinstance(raw, dict):
        raise TemplateValidationError("schemaConfig 必须是 JSON 对象")
    encoded = json.dumps(raw, ensure_ascii=False).encode("utf-8")
    if len(encoded) > MAX_SCHEMA_JSON_BYTES:
        raise TemplateValidationError("schemaConfig 过大(上限 16KB)")
    try:
        model = TemplateSchemaConfig.model_validate(raw)
    except ValidationError as exc:
        first = exc.errors()[0]
        where = ".".join(str(p) for p in first.get("loc", ())) or "schemaConfig"
        raise TemplateValidationError(f"schemaConfig 非法:{where} — {first.get('msg', '')}") from exc
    return model.model_dump()


def _validate_thumbnail(value: str, render_mode: str) -> str:
    value = value.strip()
    if not value:
        return ""
    if _HTTP_URL.match(value) and len(value) <= 1000:
        return value
    if _THUMB_DATA_URL.match(value):
        return value
    if render_mode == "builtin" and _THUMB_FILE.match(value):
        return value
    raise TemplateValidationError("thumbnail 仅支持 http(s) 地址、data:image base64 或内置模板的相对文件名")


def _validate_link(value: str) -> str:
    value = value.strip()
    if value and not _HTTP_URL.match(value):
        raise TemplateValidationError("link 必须是 http(s) 地址")
    return value


# ---------------------------------------------------------------------------
# Queries
# ---------------------------------------------------------------------------

def _row_to_template(row: sqlite3.Row) -> dict[str, Any]:
    return {
        "id": row["id"],
        "name": row["name"],
        "description": row["description"],
        "category": row["category"],
        "tags": json.loads(row["tags"] or "[]"),
        "layout": row["layout"],
        "renderMode": row["render_mode"],
        "folderPath": row["folder_path"],
        "schemaConfig": json.loads(row["schema_config"]) if row["schema_config"] else None,
        "thumbnail": row["thumbnail"],
        "author": row["author"],
        "link": row["link"],
        "status": row["status"],
        "sortOrder": row["sort_order"],
        "usageCount": row["usage_count"],
        "createdAt": row["created_at"],
        "updatedAt": row["updated_at"],
    }


def list_templates(
    *,
    include_unpublished: bool = False,
    category: Optional[str] = None,
    layout: Optional[str] = None,
    q: Optional[str] = None,
    sort: str = "default",
) -> list[dict[str, Any]]:
    where: list[str] = []
    params: list[Any] = []
    if not include_unpublished:
        where.append("status = 'published'")
    if category:
        where.append("category = ?")
        params.append(category)
    if layout:
        where.append("layout = ?")
        params.append(layout)
    if q and q.strip():
        like = f"%{q.strip().lower()}%"
        where.append(
            "(lower(name) LIKE ? OR lower(description) LIKE ? OR lower(tags) LIKE ? OR lower(author) LIKE ?)"
        )
        params.extend([like, like, like, like])
    order = (
        "usage_count DESC, sort_order ASC, id ASC"
        if sort == "popular"
        else "sort_order ASC, created_at ASC, id ASC"
    )
    sql = f"SELECT {_COLUMNS} FROM resume_templates"
    if where:
        sql += " WHERE " + " AND ".join(where)
    sql += f" ORDER BY {order}"
    with _connect() as conn:
        rows = conn.execute(sql, params).fetchall()
    return [_row_to_template(row) for row in rows]


def get_template(template_id: str) -> Optional[dict[str, Any]]:
    with _connect() as conn:
        row = conn.execute(
            f"SELECT {_COLUMNS} FROM resume_templates WHERE id = ?", (template_id,)
        ).fetchone()
    return _row_to_template(row) if row else None


def create_template(payload: dict[str, Any]) -> dict[str, Any]:
    render_mode = payload["renderMode"]
    folder_path = payload.get("folderPath") or ""
    schema_config: Optional[dict[str, Any]] = None
    layout = payload["layout"]

    if render_mode == "schema":
        if payload.get("schemaConfig") is None:
            raise TemplateValidationError("schema 模板必须提供 schemaConfig")
        schema_config = validate_schema_config(payload["schemaConfig"])
        layout = schema_config["layout"]  # 顶层 layout 以 schema 为准,筛选不失真
        folder_path = ""
    else:
        if not folder_path:
            raise TemplateValidationError("builtin 模板必须提供 folderPath(客户端内置组件目录)")
        if payload.get("schemaConfig") is not None:
            raise TemplateValidationError("builtin 模板不接受 schemaConfig")

    thumbnail = _validate_thumbnail(payload.get("thumbnail") or "", render_mode)
    link = _validate_link(payload.get("link") or "")
    now = _now()
    template_id = f"tpl-{uuid.uuid4().hex[:12]}"

    with _connect() as conn:
        (count,) = conn.execute("SELECT COUNT(*) FROM resume_templates").fetchone()
        if count >= MAX_TEMPLATES:
            raise TemplateValidationError(f"模板数量已达上限({MAX_TEMPLATES} 套)")
        conn.execute(
            f"INSERT INTO resume_templates ({_COLUMNS})"
            " VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 0, ?, ?)",
            (
                template_id,
                payload["name"].strip(),
                payload.get("description", "").strip(),
                payload["category"],
                json.dumps(payload.get("tags") or [], ensure_ascii=False),
                layout,
                render_mode,
                folder_path,
                json.dumps(schema_config, ensure_ascii=False) if schema_config else None,
                thumbnail,
                payload.get("author", "").strip(),
                link,
                payload["status"],
                payload["sortOrder"],
                now,
                now,
            ),
        )
    created = get_template(template_id)
    assert created is not None
    return created


def update_template(template_id: str, changes: dict[str, Any]) -> dict[str, Any]:
    current = get_template(template_id)
    if current is None:
        raise TemplateNotFound(template_id)

    assignments: list[str] = []
    values: list[Any] = []

    def put(column: str, value: Any) -> None:
        assignments.append(f"{column} = ?")
        values.append(value)

    for field, column in (("name", "name"), ("description", "description"), ("author", "author")):
        if changes.get(field) is not None:
            put(column, changes[field].strip())
    for field, column in (("category", "category"), ("status", "status"), ("sortOrder", "sort_order")):
        if changes.get(field) is not None:
            put(column, changes[field])
    if changes.get("tags") is not None:
        put("tags", json.dumps(changes["tags"], ensure_ascii=False))
    if changes.get("thumbnail") is not None:
        put("thumbnail", _validate_thumbnail(changes["thumbnail"], current["renderMode"]))
    if changes.get("link") is not None:
        put("link", _validate_link(changes["link"]))

    if current["renderMode"] == "schema":
        if changes.get("schemaConfig") is not None:
            schema_config = validate_schema_config(changes["schemaConfig"])
            put("schema_config", json.dumps(schema_config, ensure_ascii=False))
            put("layout", schema_config["layout"])
        elif changes.get("layout") is not None and changes["layout"] != current["layout"]:
            raise TemplateValidationError("schema 模板的布局请通过 schemaConfig.layout 修改")
    else:
        if changes.get("schemaConfig") is not None:
            raise TemplateValidationError("builtin 模板不接受 schemaConfig")
        if changes.get("layout") is not None:
            put("layout", changes["layout"])

    if assignments:
        put("updated_at", _now())
        values.append(template_id)
        with _connect() as conn:
            conn.execute(
                f"UPDATE resume_templates SET {', '.join(assignments)} WHERE id = ?", values
            )
    updated = get_template(template_id)
    assert updated is not None
    return updated


def delete_template(template_id: str) -> dict[str, Any]:
    current = get_template(template_id)
    if current is None:
        raise TemplateNotFound(template_id)
    if current["renderMode"] == "builtin":
        raise TemplateProtected("内置模板随客户端发布且可能被存量用户使用,不可删除;如需隐藏请下架或归档")
    with _connect() as conn:
        conn.execute("DELETE FROM resume_templates WHERE id = ?", (template_id,))
    return current


def increment_usage(template_id: str, *, count: bool = True) -> Optional[int]:
    """+1 for a published template; ``count=False`` only reads. None if not usable."""
    with _connect() as conn:
        row = conn.execute(
            "SELECT usage_count FROM resume_templates WHERE id = ? AND status = 'published'",
            (template_id,),
        ).fetchone()
        if row is None:
            return None
        if not count:
            return int(row["usage_count"])
        conn.execute(
            "UPDATE resume_templates SET usage_count = usage_count + 1 WHERE id = ?",
            (template_id,),
        )
        (value,) = conn.execute(
            "SELECT usage_count FROM resume_templates WHERE id = ?", (template_id,)
        ).fetchone()
    return int(value)
