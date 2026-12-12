"""Polite HTTP: one request per second per host, real User-Agent, response cache."""
from __future__ import annotations

import hashlib
import json
import threading
import time
from urllib.parse import urlparse

import httpx

from jobber.config import config, state_dir

DEFAULT_UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) Jobber/0.1 (personal job search)"


class PoliteClient:
    def __init__(self, min_interval: float | None = None, cache_ttl: float = 3600):
        fetch = config().get("fetch", {}) or {}
        self.min_interval = min_interval if min_interval is not None else max(1.0, float(fetch.get("min_seconds_per_host", 1.0)))
        ua = fetch.get("user_agent") or DEFAULT_UA
        self.client = httpx.Client(headers={"User-Agent": ua, "Accept": "application/json"},
                                   timeout=30, follow_redirects=True)
        self.cache_ttl = cache_ttl
        self._last: dict[str, float] = {}
        self._locks: dict[str, threading.Lock] = {}
        self._guard = threading.Lock()
        self.cache_dir = state_dir() / "cache"
        self.requests_made = 0

    def _lock(self, host: str) -> threading.Lock:
        with self._guard:
            return self._locks.setdefault(host, threading.Lock())

    def _cache_path(self, url: str):
        h = hashlib.sha256(url.encode()).hexdigest()[:24]
        return self.cache_dir / urlparse(url).netloc / f"{h}.json"

    def get_json(self, url: str, use_cache: bool = True):
        """Return (status_code, parsed_json_or_None). Caches 200 and 404 responses."""
        cp = self._cache_path(url)
        if use_cache and cp.exists() and time.time() - cp.stat().st_mtime < self.cache_ttl:
            c = json.loads(cp.read_text(encoding="utf-8"))
            return c["status"], c["body"]
        host = urlparse(url).netloc
        with self._lock(host):
            wait = self._last.get(host, 0) + self.min_interval - time.monotonic()
            if wait > 0:
                time.sleep(wait)
            status, body = self._fetch(url)
            self._last[host] = time.monotonic()
        if status in (200, 404):
            cp.parent.mkdir(parents=True, exist_ok=True)
            cp.write_text(json.dumps({"url": url, "status": status, "body": body}), encoding="utf-8")
        return status, body

    def _fetch(self, url: str):
        for attempt in range(3):
            try:
                r = self.client.get(url)
                self.requests_made += 1
            except httpx.HTTPError:
                time.sleep(2 * (attempt + 1))
                continue
            if r.status_code in (429, 500, 502, 503, 504):
                wait = r.headers.get("Retry-After", "")        # seconds, or sometimes a date
                time.sleep((int(wait) if wait.isdigit() else 0) or 3 * (attempt + 1))
                continue
            if r.status_code != 200:
                return r.status_code, None
            try:
                return 200, r.json()
            except ValueError:
                return 200, None
        return 0, None
