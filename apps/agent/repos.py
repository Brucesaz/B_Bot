import json
import os
import sqlite3
import threading
from contextlib import contextmanager
from typing import Any, Dict, List, Optional


def _db_path() -> str:
    here = os.path.dirname(__file__)
    data_dir = os.path.join(here, "data")
    os.makedirs(data_dir, exist_ok=True)
    return os.path.join(data_dir, "jobs.sqlite")


class RepoRegistry:
    def __init__(self, db_path: Optional[str] = None) -> None:
        self.db_path = db_path or _db_path()
        self._lock = threading.RLock()
        self._init_db()

    def _init_db(self) -> None:
        with self._conn() as conn:
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS repos (
                    name TEXT PRIMARY KEY,
                    path TEXT NOT NULL,
                    owner TEXT,
                    repo TEXT,
                    default_branch TEXT NOT NULL DEFAULT 'main',
                    allow_list TEXT
                );
                """
            )

    @contextmanager
    def _conn(self):
        with self._lock:
            conn = sqlite3.connect(self.db_path)
            try:
                yield conn
                conn.commit()
            finally:
                conn.close()

    def upsert_repo(self, name: str, path: str, owner: Optional[str], repo: Optional[str], default_branch: Optional[str], allow_list: Optional[List[str]]) -> None:
        allow_json = json.dumps(allow_list or [])
        with self._conn() as conn:
            conn.execute(
                """
                INSERT INTO repos(name, path, owner, repo, default_branch, allow_list)
                VALUES(?,?,?,?,?,?)
                ON CONFLICT(name) DO UPDATE SET
                  path=excluded.path,
                  owner=excluded.owner,
                  repo=excluded.repo,
                  default_branch=COALESCE(excluded.default_branch, repos.default_branch),
                  allow_list=excluded.allow_list
                """,
                (name, path, owner, repo, default_branch or 'main', allow_json),
            )

    def list_repos(self) -> List[Dict[str, Any]]:
        with self._conn() as conn:
            cur = conn.execute("SELECT name, path, owner, repo, default_branch, allow_list FROM repos ORDER BY name")
            rows = cur.fetchall()
            out = []
            for name, path, owner, repo, default_branch, allow_list in rows:
                out.append({
                    "name": name,
                    "path": path,
                    "owner": owner,
                    "repo": repo,
                    "default_branch": default_branch,
                    "allow_list": json.loads(allow_list or '[]'),
                })
            return out

    def get_repo(self, name: str) -> Optional[Dict[str, Any]]:
        with self._conn() as conn:
            cur = conn.execute("SELECT name, path, owner, repo, default_branch, allow_list FROM repos WHERE name = ?", (name,))
            row = cur.fetchone()
            if not row:
                return None
            return {
                "name": row[0],
                "path": row[1],
                "owner": row[2],
                "repo": row[3],
                "default_branch": row[4],
                "allow_list": json.loads(row[5] or '[]'),
            }


_singleton: Optional[RepoRegistry] = None


def get_repo_registry() -> RepoRegistry:
    global _singleton
    if _singleton is None:
        _singleton = RepoRegistry()
    return _singleton


