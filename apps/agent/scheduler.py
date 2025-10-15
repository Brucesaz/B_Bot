from __future__ import annotations
from datetime import datetime, timedelta, timezone
from typing import Optional

from jobs import get_job_store


def _parse_time(hhmm: str) -> tuple[int, int]:
    hh, mm = hhmm.split(":")
    return int(hh), int(mm)


def compute_next(now_utc: datetime, rule: str, last_run_at: Optional[str]) -> datetime:
    rule = (rule or "").strip()
    if rule.startswith("daily@"):
        hh, mm = _parse_time(rule.split("@", 1)[1])
        candidate = now_utc.replace(hour=hh, minute=mm, second=0, microsecond=0)
        if candidate <= now_utc:
            candidate = candidate + timedelta(days=1)
        return candidate
    if rule.startswith("weekly@"):
        parts = rule.split("@")
        if len(parts) != 3:
            raise ValueError("Invalid weekly rule")
        dow_name = parts[1]
        hh, mm = _parse_time(parts[2])
        dow_map = {"Mon": 0, "Tue": 1, "Wed": 2, "Thu": 3, "Fri": 4, "Sat": 5, "Sun": 6}
        target_dow = dow_map.get(dow_name)
        if target_dow is None:
            raise ValueError("Invalid weekday in rule")
        current_dow = now_utc.weekday()
        days_ahead = (target_dow - current_dow) % 7
        candidate = now_utc.replace(hour=hh, minute=mm, second=0, microsecond=0) + timedelta(days=days_ahead)
        if candidate <= now_utc:
            candidate = candidate + timedelta(days=7)
        return candidate
    if rule.startswith("every@") and rule.endswith("min"):
        try:
            n = int(rule.split("@", 1)[1].removesuffix("min"))
        except Exception:
            raise ValueError("Invalid every@Nmin rule")
        if last_run_at:
            try:
                last_dt = datetime.fromisoformat(last_run_at.replace("Z", "+00:00"))
            except Exception:
                last_dt = now_utc
        else:
            last_dt = now_utc
        return max(last_dt, now_utc) + timedelta(minutes=n)
    raise ValueError("Unsupported rule")


async def scheduler_loop():
    import asyncio
    store = get_job_store()
    while True:
        now = datetime.now(timezone.utc)
        now_iso = now.replace(microsecond=0).isoformat().replace("+00:00", "Z")
        try:
            due = store.get_due_schedules(now_iso)
            for s in due:
                # enqueue job
                job_id = store.create_job(s["kind"], {"schedule_id": s["id"], "name": s["name"]})
                run_id = store.create_run(job_id)
                store.append_event(run_id, "info", f"Scheduled run fired: {s['name']}")
                store.finish_run(run_id, "succeeded")
                store.update_job_status(job_id, "succeeded")
                # compute next
                sch = store.get_schedule(s["id"]) or {}
                try:
                    nxt = compute_next(now, s["rule"], sch.get("last_run_at"))
                    nxt_iso = nxt.replace(microsecond=0).isoformat().replace("+00:00", "Z")
                except Exception:
                    nxt_iso = None
                store.update_schedule_times(s["id"], last_run_at=now_iso, next_run_at=nxt_iso)
        except Exception:
            # swallow errors to keep loop alive
            pass
        await asyncio.sleep(30)


