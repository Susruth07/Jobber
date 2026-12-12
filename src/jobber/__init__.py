"""Jobber package.

Loads the repo's .env on import (without overriding variables already set),
so PLAYWRIGHT_BROWSERS_PATH and API keys work from any terminal and from
the scheduled task.
"""
from pathlib import Path

from dotenv import load_dotenv

REPO_ROOT = Path(__file__).resolve().parents[2]
load_dotenv(REPO_ROOT / ".env", override=False)

__version__ = "0.1.0"
