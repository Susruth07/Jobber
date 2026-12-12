"""Normalized job record shared by all sources."""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from datetime import datetime, timezone


@dataclass
class Job:
    source: str                 # greenhouse | lever | ashby
    board: str                  # ATS slug/token
    company: str
    ext_id: str
    title: str
    location: str
    url: str                    # public posting URL
    apply_url: str              # direct ATS application URL
    posted_at: str | None = None    # ISO-8601 UTC, when the ATS gives it
    employment_type: str = ""
    workplace: str = ""             # remote | hybrid | onsite | ""
    description_html: str = ""
    extra: dict = field(default_factory=dict)

    @property
    def dedup_key(self) -> str:
        return dedup_key(self.company, self.title, self.location)


def norm(s: str) -> str:
    s = (s or "").lower()
    s = re.sub(r"\b(inc|llc|ltd|corp|corporation|co)\b\.?", "", s)
    s = re.sub(r"[^a-z0-9]+", " ", s)
    return " ".join(s.split())


def dedup_key(company: str, title: str, location: str) -> str:
    return f"{norm(company)}|{norm(title)}|{norm(location)}"


def iso_from_ms(ms) -> str | None:
    if ms in (None, ""):
        return None
    return datetime.fromtimestamp(int(ms) / 1000, tz=timezone.utc).isoformat(timespec="seconds")


def iso_norm(s: str | None) -> str | None:
    if not s:
        return None
    try:
        dt = datetime.fromisoformat(s.replace("Z", "+00:00"))
    except ValueError:
        return None
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc).isoformat(timespec="seconds")
