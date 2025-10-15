import os
import sqlite3
import threading
from contextlib import contextmanager
from datetime import datetime, timezone
from typing import Any, Dict, Optional


def _utc_now_iso() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")


class JobStore:
    """Lightweight SQLite persistence for jobs, runs and events.

    Schema:
      - jobs(id PK, kind, payload_json, status, created_at, updated_at)
      - runs(id PK, job_id FK, status, started_at, ended_at)
      - events(id PK, run_id FK, ts, level, message, data_json)
    """

    def __init__(self, db_path: str) -> None:
        self.db_path = db_path
        self._lock = threading.RLock()
        os.makedirs(os.path.dirname(self.db_path), exist_ok=True)
        self._init_db()

    def _init_db(self) -> None:
        with self._conn() as conn:
            conn.execute("PRAGMA journal_mode=WAL;")
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS jobs (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    kind TEXT NOT NULL,
                    payload_json TEXT NOT NULL,
                    status TEXT NOT NULL DEFAULT 'pending',
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                );
                """
            )
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS runs (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    job_id INTEGER NOT NULL REFERENCES jobs(id) ON DELETE CASCADE,
                    status TEXT NOT NULL DEFAULT 'running',
                    started_at TEXT NOT NULL,
                    ended_at TEXT
                );
                """
            )
            # Backward-compat: if an older schema had `finished_at`, ensure `ended_at` exists
            try:
                cols = [r[1] for r in conn.execute("PRAGMA table_info(runs)").fetchall()]
                if "ended_at" not in cols:
                    conn.execute("ALTER TABLE runs ADD COLUMN ended_at TEXT")
            except Exception:
                pass
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS events (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    run_id INTEGER NOT NULL REFERENCES runs(id) ON DELETE CASCADE,
                    ts TEXT NOT NULL,
                    level TEXT NOT NULL,
                    message TEXT NOT NULL,
                    data_json TEXT
                );
                """
            )
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS schedules (
                    id TEXT PRIMARY KEY,
                    name TEXT NOT NULL,
                    kind TEXT NOT NULL,
                    payload_json TEXT NOT NULL,
                    rule TEXT NOT NULL,
                    enabled INTEGER NOT NULL DEFAULT 1,
                    last_run_at TEXT,
                    next_run_at TEXT,
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL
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

    # API
    def create_job(self, kind: str, payload_dict: Dict[str, Any]) -> int:
        import json as _json

        now = _utc_now_iso()
        payload_json = _json.dumps(payload_dict, separators=(",", ":"))
        with self._conn() as conn:
            cur = conn.execute(
                "INSERT INTO jobs(kind, payload_json, status, created_at, updated_at) VALUES(?,?,?,?,?)",
                (kind, payload_json, "pending", now, now),
            )
            return int(cur.lastrowid)

    def update_job_status(self, job_id: int, status: str) -> None:
        now = _utc_now_iso()
        with self._conn() as conn:
            conn.execute(
                "UPDATE jobs SET status = ?, updated_at = ? WHERE id = ?",
                (status, now, job_id),
            )

    def create_run(self, job_id: int) -> int:
        now = _utc_now_iso()
        with self._conn() as conn:
            cur = conn.execute(
                "INSERT INTO runs(job_id, status, started_at) VALUES(?,?,?)",
                (job_id, "running", now),
            )
            return int(cur.lastrowid)

    def finish_run(self, run_id: int, status: str) -> None:
        now = _utc_now_iso()
        with self._conn() as conn:
            try:
                conn.execute(
                    "UPDATE runs SET status = ?, ended_at = ? WHERE id = ?",
                    (status, now, run_id),
                )
            except sqlite3.OperationalError:
                # very old schema fallback
                conn.execute(
                    "UPDATE runs SET status = ?, finished_at = ? WHERE id = ?",
                    (status, now, run_id),
                )

    def append_event(self, run_id: int, level: str, message: str, data_dict: Optional[Dict[str, Any]] = None) -> int:
        import json as _json

        ts = _utc_now_iso()
        data_json = _json.dumps(data_dict, separators=(",", ":")) if data_dict else None
        with self._conn() as conn:
            cur = conn.execute(
                "INSERT INTO events(run_id, ts, level, message, data_json) VALUES(?,?,?,?,?)",
                (run_id, ts, level, message, data_json),
            )
            return int(cur.lastrowid)

    def get_job(self, job_id: int) -> Dict[str, Any]:
        import json as _json

        with self._conn() as conn:
            cur = conn.execute(
                "SELECT id, kind, payload_json, status, created_at, updated_at FROM jobs WHERE id = ?",
                (job_id,),
            )
            row = cur.fetchone()
            if not row:
                return {}
            job = {
                "id": row[0],
                "kind": row[1],
                "payload": _json.loads(row[2]) if row[2] else None,
                "status": row[3],
                "created_at": row[4],
                "updated_at": row[5],
                "runs": [],
            }

            # runs
            rcur = conn.execute(
                "SELECT id, status, started_at, COALESCE(ended_at, finished_at) FROM runs WHERE job_id = ? ORDER BY id DESC",
                (job_id,),
            )
            runs = []
            for rid, rstatus, started_at, ended_at in rcur.fetchall():
                # last 50 events per acceptance
                ecur = conn.execute(
                    "SELECT id, ts, level, message, data_json FROM events WHERE run_id = ? ORDER BY id DESC LIMIT 50",
                    (rid,),
                )
                events = []
                for eid, ts, level, message, data_json in ecur.fetchall():
                    events.append(
                        {
                            "id": eid,
                            "ts": ts,
                            "level": level,
                            "message": message,
                            "data": _json.loads(data_json) if data_json else None,
                        }
                    )
                runs.append(
                    {
                        "id": rid,
                        "status": rstatus,
                        "started_at": started_at,
                        "ended_at": ended_at,
                        "events": events,
                    }
                )
            job["runs"] = runs
            return job

    # Queries for listing
    def list_jobs(self, limit: int = 50, kind: Optional[str] = None) -> list[Dict[str, Any]]:
        with self._conn() as conn:
            if kind:
                cur = conn.execute(
                    "SELECT id, kind, status, created_at, updated_at FROM jobs WHERE kind = ? ORDER BY updated_at DESC LIMIT ?",
                    (kind, limit),
                )
            else:
                cur = conn.execute(
                    "SELECT id, kind, status, created_at, updated_at FROM jobs ORDER BY updated_at DESC LIMIT ?",
                    (limit,),
                )
            rows = cur.fetchall()
            return [
                {
                    "id": r[0],
                    "kind": r[1],
                    "status": r[2],
                    "created_at": r[3],
                    "updated_at": r[4],
                }
                for r in rows
            ]

    def tail_events(self, run_id: int, limit: int = 200) -> list[Dict[str, Any]]:
        import json as _json

        with self._conn() as conn:
            cur = conn.execute(
                "SELECT ts, level, message, data_json FROM events WHERE run_id = ? ORDER BY id DESC LIMIT ?",
                (run_id, limit),
            )
            rows = cur.fetchall()
            return [
                {
                    "ts": r[0],
                    "level": r[1],
                    "message": r[2],
                    # include data for richer logs (UI may ignore)
                    "data": _json.loads(r[3]) if r[3] else None,
                }
                for r in rows
            ]

    # Schedules API
    def create_schedule(self, name: str, kind: str, payload_dict: Dict[str, Any], rule: str) -> str:
        import json as _json
        sched_id = "sch_" + os.urandom(8).hex()
        now = _utc_now_iso()
        payload_json = _json.dumps(payload_dict, separators=(",", ":"))
        with self._conn() as conn:
            conn.execute(
                "INSERT INTO schedules(id, name, kind, payload_json, rule, enabled, last_run_at, next_run_at, created_at, updated_at) VALUES(?,?,?,?,?,1,NULL,NULL,?,?)",
                (sched_id, name, kind, payload_json, rule, now, now),
            )
        return sched_id

    def list_schedules(self) -> list[Dict[str, Any]]:
        with self._conn() as conn:
            cur = conn.execute(
                "SELECT id, name, kind, rule, enabled, next_run_at, last_run_at, created_at, updated_at FROM schedules ORDER BY updated_at DESC"
            )
            rows = cur.fetchall()
            return [
                {
                    "id": r[0],
                    "name": r[1],
                    "kind": r[2],
                    "rule": r[3],
                    "enabled": bool(r[4]),
                    "next_run_at": r[5],
                    "last_run_at": r[6],
                    "created_at": r[7],
                    "updated_at": r[8],
                }
                for r in rows
            ]

    def get_schedule(self, sched_id: str) -> Optional[Dict[str, Any]]:
        with self._conn() as conn:
            cur = conn.execute(
                "SELECT id, name, kind, payload_json, rule, enabled, last_run_at, next_run_at, created_at, updated_at FROM schedules WHERE id = ?",
                (sched_id,),
            )
            row = cur.fetchone()
            if not row:
                return None
            import json as _json
            return {
                "id": row[0],
                "name": row[1],
                "kind": row[2],
                "payload": _json.loads(row[3]) if row[3] else {},
                "rule": row[4],
                "enabled": bool(row[5]),
                "last_run_at": row[6],
                "next_run_at": row[7],
                "created_at": row[8],
                "updated_at": row[9],
            }

    def set_schedule_enabled(self, sched_id: str, enabled: bool) -> None:
        now = _utc_now_iso()
        with self._conn() as conn:
            conn.execute(
                "UPDATE schedules SET enabled = ?, updated_at = ? WHERE id = ?",
                (1 if enabled else 0, now, sched_id),
            )

    def update_schedule_times(self, sched_id: str, last_run_at: Optional[str], next_run_at: Optional[str]) -> None:
        now = _utc_now_iso()
        with self._conn() as conn:
            conn.execute(
                "UPDATE schedules SET last_run_at = ?, next_run_at = ?, updated_at = ? WHERE id = ?",
                (last_run_at, next_run_at, now, sched_id),
            )

    def get_due_schedules(self, now_iso: str, limit: int = 20) -> list[Dict[str, Any]]:
        with self._conn() as conn:
            cur = conn.execute(
                "SELECT id, name, kind, rule FROM schedules WHERE enabled = 1 AND (next_run_at IS NULL OR next_run_at <= ?) ORDER BY COALESCE(next_run_at, created_at) ASC LIMIT ?",
                (now_iso, limit),
            )
            rows = cur.fetchall()
            return [
                {"id": r[0], "name": r[1], "kind": r[2], "rule": r[3]}
                for r in rows
            ]


# Singleton accessor for app usage
_singleton: Optional[JobStore] = None


def get_job_store(base_dir: Optional[str] = None) -> JobStore:
    global _singleton
    if _singleton is None:
        # default location inside apps/agent/data/jobs.sqlite relative to this file
        if base_dir is None:
            here = os.path.dirname(__file__)
            base_dir = os.path.join(here, "data")
        db_path = os.path.join(base_dir, "jobs.sqlite")
        _singleton = JobStore(db_path)
    return _singleton

# Module-level singleton for convenient import
STORE = get_job_store()


