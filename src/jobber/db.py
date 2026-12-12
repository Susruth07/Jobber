"""SQLite storage (state/jobs.db)."""
from __future__ import annotations

import json
import sqlite3
from datetime import datetime, timedelta, timezone

from jobber.config import state_dir
from jobber.jd_clean import html_to_text
from jobber.models import Job

SCHEMA = """
CREATE TABLE IF NOT EXISTS jobs (
  id INTEGER PRIMARY KEY,
  source TEXT NOT NULL, board TEXT NOT NULL, ext_id TEXT NOT NULL,
  company TEXT NOT NULL, title TEXT NOT NULL, location TEXT,
  url TEXT NOT NULL UNIQUE, apply_url TEXT,
  posted_at TEXT, employment_type TEXT, workplace TEXT,
  description_text TEXT, dedup_key TEXT NOT NULL,
  first_seen_at TEXT NOT NULL, last_seen_at TEXT NOT NULL, closed_at TEXT,
  status TEXT NOT NULL DEFAULT 'found',      -- found|filtered|scored|tailored|opened|applied|skipped|response
  filter_reason TEXT, filtered_on TEXT, prescore REAL,
  applied_at TEXT, extra TEXT,
  UNIQUE(source, board, ext_id)
);
CREATE INDEX IF NOT EXISTS ix_jobs_dedup ON jobs(dedup_key);
CREATE INDEX IF NOT EXISTS ix_jobs_seen ON jobs(first_seen_at);
CREATE TABLE IF NOT EXISTS runs (
  id INTEGER PRIMARY KEY, started_at TEXT, step TEXT, stats TEXT
);
"""


def utcnow() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def connect(path=None) -> sqlite3.Connection:
    path = path or state_dir() / "jobs.db"
    con = sqlite3.connect(path)
    con.row_factory = sqlite3.Row
    con.execute("PRAGMA journal_mode=WAL")
    con.executescript(SCHEMA)
    return con


def upsert(con: sqlite3.Connection, job: Job, now: str) -> str:
    """Insert a job if new. Returns 'new', 'seen', 'dup_url' or 'dup_key'."""
    row = con.execute("SELECT id FROM jobs WHERE source=? AND board=? AND ext_id=?",
                      (job.source, job.board, job.ext_id)).fetchone()
    text = html_to_text(job.description_html)   # full text: the filter must see every line
    if row:
        con.execute("UPDATE jobs SET last_seen_at=?, closed_at=NULL, title=?, location=?, description_text=?, "
                    "posted_at=COALESCE(posted_at, ?) WHERE id=?",
                    (now, job.title, job.location, text, job.posted_at, row["id"]))
        return "seen"
    if con.execute("SELECT 1 FROM jobs WHERE url=?", (job.url,)).fetchone():
        return "dup_url"
    cutoff = (datetime.fromisoformat(now) - timedelta(days=60)).isoformat(timespec="seconds")
    if con.execute("SELECT 1 FROM jobs WHERE dedup_key=? AND closed_at IS NULL AND last_seen_at>=?", (job.dedup_key, cutoff)).fetchone():
        return "dup_key"
    con.execute(
        "INSERT INTO jobs (source, board, ext_id, company, title, location, url, apply_url, posted_at, "
        "employment_type, workplace, description_text, dedup_key, first_seen_at, last_seen_at, extra) "
        "VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
        (job.source, job.board, job.ext_id, job.company, job.title, job.location, job.url, job.apply_url,
         job.posted_at, job.employment_type, job.workplace, text, job.dedup_key, now, now,
         json.dumps(job.extra, default=str)))
    return "new"


def mark_closed(con: sqlite3.Connection, source: str, board: str, seen_ids: set[str], now: str) -> int:
    rows = con.execute("SELECT id, ext_id FROM jobs WHERE source=? AND board=? AND closed_at IS NULL",
                       (source, board)).fetchall()
    gone = [r["id"] for r in rows if r["ext_id"] not in seen_ids]
    con.executemany("UPDATE jobs SET closed_at=? WHERE id=?", [(now, i) for i in gone])
    return len(gone)


def log_run(con, step: str, stats: dict) -> None:
    con.execute("INSERT INTO runs (started_at, step, stats) VALUES (?,?,?)", (utcnow(), step, json.dumps(stats)))
    con.commit()
