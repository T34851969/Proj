import sqlite3
from collections.abc import Callable, Sequence
from contextlib import contextmanager
from pathlib import Path
from threading import Lock


class SQLiteDatabase:
    def __init__(self, db_path_getter: Callable[[], Path], migrations: Sequence[tuple[int, str]],
                 *, schema='', row_factory=None, seed=None):
        self.schema = schema
        self.row_factory = row_factory
        self.seed = seed
        self.path = db_path_getter
        self.migrations = sorted(migrations)
        self._lock = Lock()
        self._initialized = None

    def init_db(self):
        with self.connection():
            pass

    def reset_state(self):
        with self._lock:
            self._initialized = None

    @contextmanager
    def connection(self):
        path = self.path()
        path.parent.mkdir(parents=True, exist_ok=True)
        conn = sqlite3.connect(path, timeout=30)
        try:
            conn.row_factory = self.row_factory
            with conn:
                conn.execute('PRAGMA busy_timeout=30000')
                conn.execute('PRAGMA foreign_keys=ON')
                with self._lock:
                    if path != self._initialized:
                        conn.execute('PRAGMA journal_mode=WAL')
                        # Existing databases keep their original user_version.
                        if self.schema:
                            conn.executescript(self.schema)
                        if self.seed:
                            self.seed(conn)
                            conn.commit()
                        current = conn.execute('PRAGMA user_version').fetchone()[0]
                        for version, sql in self.migrations:
                            if version > current:
                                conn.executescript(f'BEGIN IMMEDIATE;\n{sql}\n;PRAGMA user_version={version}; COMMIT;')
                                current = version
                        self._initialized = path
                yield conn
        finally:
            conn.close()
