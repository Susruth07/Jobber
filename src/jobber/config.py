"""Where files live, and config loading.

defaults/ is shared by everyone and lives in Git. The user folder (user/, or $JOBBER_USER_DIR,
or `jobber --user DIR`) holds one person's settings, database and output, and is never committed.
"""
from __future__ import annotations

import os
from pathlib import Path

import yaml

from jobber import REPO_ROOT

DEFAULTS = REPO_ROOT / "defaults"


def user_dir() -> Path:
    return Path(os.environ.get("JOBBER_USER_DIR") or REPO_ROOT / "user")


def _subdir(name: str) -> Path:
    d = user_dir() / name
    d.mkdir(parents=True, exist_ok=True)
    return d


def state_dir() -> Path:
    return _subdir("state")


def output_dir() -> Path:
    return _subdir("output")


def read_yaml(path: Path, default=None):
    if not path.exists():
        return default
    with path.open(encoding="utf-8") as f:
        v = yaml.safe_load(f)
    return default if v is None else v


def shared_file(name: str) -> Path:
    """The user's own copy of a shared file if they have one, else the default."""
    own = user_dir() / name
    return own if own.exists() else DEFAULTS / name


def load_yaml(name: str, default=None):
    return read_yaml(shared_file(name), default)


def save_yaml(name: str, value) -> None:
    """Always writes to the user folder, never to defaults/."""
    p = user_dir() / name
    p.parent.mkdir(parents=True, exist_ok=True)
    tmp = p.with_suffix(p.suffix + ".tmp")
    with tmp.open("w", encoding="utf-8", newline="\n") as f:
        yaml.safe_dump(value, f, sort_keys=False, allow_unicode=True, width=120)
    tmp.replace(p)


def config() -> dict:
    """defaults/settings.yaml, with any section overridden by user/settings.yaml."""
    out = read_yaml(DEFAULTS / "settings.yaml", {})
    for key, val in (read_yaml(user_dir() / "settings.yaml", {}) or {}).items():
        out[key] = {**out[key], **val} if isinstance(val, dict) and isinstance(out.get(key), dict) else val
    return out
