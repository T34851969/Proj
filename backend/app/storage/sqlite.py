import sqlite3
from collections.abc import Callable, Sequence
from contextlib import contextmanager
from pathlib import Path
from threading import Lock


class SQLiteDatabase:
    def __init__(self, db_path_getter: Callable[[], Path], migrations: Sequence[tuple[int, str]]):
        self.path = db_path_getter
        self.migrations = sorted(migrations)
        self._lock = Lock()
        self._initialized = None

    def reset_state(self):
        with self._lock:
            self._initialized = None

    @contextmanager
    def connection(self):
        path = self.path()
        path.parent.mkdir(parents=True, exist_ok=True)
        conn = sqlite3.connect(path, timeout=30)
        try:
            with conn:
                conn.execute('PRAGMA busy_timeout=30000')
                conn.execute('PRAGMA foreign_keys=ON')
                with self._lock:
                    if path != self._initialized:
                        conn.execute('PRAGMA journal_mode=WAL')
                        current = conn.execute('PRAGMA user_version').fetchone()[0]
                        for version, sql in self.migrations:
                            if version > current:
                                conn.executescript(f'BEGIN IMMEDIATE;\n{sql}\n;PRAGMA user_version={version}; COMMIT;')
                                current = version
                        self._initialized = path
                yield conn
        finally:
            conn.close()
