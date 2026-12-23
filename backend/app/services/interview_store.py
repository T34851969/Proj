from datetime import datetime, timezone

from app.config import settings
from app.core.errors import AppError, NotFoundError
from app.models.schemas import InterviewSessionDetail, InterviewSessionMeta, InterviewTurn
from app.storage.sqlite import SQLiteDatabase

_SCHEMA = """
CREATE TABLE IF NOT EXISTS interview_sessions (
    id TEXT PRIMARY KEY, user_id INTEGER NOT NULL, updated TEXT NOT NULL,
    snapshot TEXT NOT NULL, material TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS interview_owner ON interview_sessions(user_id, updated DESC);
CREATE TABLE IF NOT EXISTS interview_turns (
    session_id TEXT REFERENCES interview_sessions(id) ON DELETE CASCADE,
    seq INTEGER NOT NULL, turn TEXT NOT NULL, PRIMARY KEY(session_id, seq)
);
"""
db = SQLiteDatabase(lambda: settings.interviews_db_path, [(1, _SCHEMA)])


def now():
    return datetime.now(timezone.utc).isoformat()


def save(uid, detail, material=None, offset=0):
    previous = detail.updatedAt
    detail.updatedAt = now()
    snapshot = detail.model_dump_json(exclude={'turns'})
    with db.connection() as conn:
        conn.execute('BEGIN IMMEDIATE')
        if material is not None:
            count = conn.execute('SELECT count(*) FROM interview_sessions WHERE user_id=?', (uid,)).fetchone()[0]
            if count >= 50:
                raise AppError(409, 'SESSION_LIMIT', '已达 50 场上限，请先删除旧面试')
            conn.execute('INSERT INTO interview_sessions VALUES (?,?,?,?,?)',
                         (detail.id, uid, detail.updatedAt, snapshot, material))
        else:
            changed = conn.execute('''UPDATE interview_sessions SET updated=?, snapshot=?
                                      WHERE id=? AND user_id=? AND updated=?''',
                                   (detail.updatedAt, snapshot, detail.id, uid, previous))
            if not changed.rowcount:
                raise AppError(409, 'STALE_SESSION', '会话已变更，请重新加载')
        conn.executemany('INSERT INTO interview_turns VALUES (?,?,?)',
                         [(detail.id, i, t.model_dump_json()) for i, t in enumerate(detail.turns) if i >= offset])
    return detail


def history(uid):
    with db.connection() as conn:
        rows = conn.execute('SELECT snapshot FROM interview_sessions WHERE user_id=? ORDER BY updated DESC', (uid,))
        return [InterviewSessionMeta.model_validate_json(row[0]) for row in rows]


def load(uid, sid):
    with db.connection() as conn:
        conn.execute('BEGIN')
        row = conn.execute('SELECT snapshot,material FROM interview_sessions WHERE id=? AND user_id=?',
                           (sid, uid)).fetchone()
        if not row:
            raise NotFoundError('未找到面试')
        turns = conn.execute('SELECT turn FROM interview_turns WHERE session_id=? ORDER BY seq', (sid,))
        import json
        return InterviewSessionDetail(**json.loads(row[0]), turns=[InterviewTurn.model_validate_json(t[0])
                                                                    for t in turns]), row[1]


def delete(uid, sid):
    with db.connection() as conn:
        if not conn.execute('DELETE FROM interview_sessions WHERE user_id=? AND id=?', (uid, sid)).rowcount:
            raise NotFoundError('未找到面试')
