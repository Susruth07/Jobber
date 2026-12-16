"""Ask the AI for JSON, through the Claude command-line program (PLAN.md section 7, backend claude_cli).

No tools are given to the AI, the prompt goes in through stdin, and the program runs from a neutral folder so it
does not read this project's notes. Usage and cost of every call are appended to state/llm_log.csv.
"""
from __future__ import annotations

import csv
import json
import os
import re
import shutil
import subprocess
import tempfile
import time
from datetime import datetime, timezone

from jobber.config import state_dir


class LLMError(RuntimeError):
    pass


def _cli() -> str:
    path = os.environ.get("CLAUDE_CLI_PATH") or shutil.which("claude")
    if not path:
        raise LLMError("The Claude command-line program was not found. Install it, or set CLAUDE_CLI_PATH in .env.")
    return path


def extract_json(text: str):
    """The JSON object or list inside a reply, even if it is wrapped in a code fence or a sentence."""
    text = re.sub(r"```(?:json)?", "", text or "")
    starts = [i for i in (text.find("{"), text.find("[")) if i >= 0]
    if starts:
        i = min(starts)                                  # a list of objects starts with "[", not with its first "{"
        j = text.rfind("}" if text[i] == "{" else "]")
        if i < j:
            try:
                return json.loads(text[i:j + 1])
            except ValueError:
                pass
    raise ValueError("no JSON in the reply")


def complete_json(prompt: str, model: str, timeout: int = 300, run=subprocess.run):
    """Send prompt, return the parsed JSON. One retry if the reply is not valid JSON."""
    cmd = [_cli(), "-p", "--output-format", "json", "--model", model, "--tools", "",
           "--no-session-persistence", "--setting-sources", ""]
    last = ""
    for attempt in range(2):
        t0 = time.time()
        p = run(cmd, input=prompt if not attempt else prompt + "\n\nYour last reply was not valid JSON. Reply with JSON only.",
                text=True, encoding="utf-8", capture_output=True, timeout=timeout, cwd=tempfile.gettempdir())
        try:
            env = json.loads(p.stdout)
        except ValueError:
            raise LLMError(f"unreadable reply from the Claude program: {(p.stderr or p.stdout)[:200]}")
        if env.get("is_error"):
            raise LLMError(f"the Claude program stopped: {str(env.get('result'))[:200]} (a usage limit? try later)")
        _log(model, env, time.time() - t0)
        last = env.get("result", "")
        try:
            return extract_json(last)
        except ValueError:
            continue
    raise LLMError(f"no valid JSON after a retry: {last[:200]}")


def day_cost(day=None) -> float:
    """List-price cost of the AI calls made on a day (local time), from the log."""
    path = state_dir() / "llm_log.csv"
    if not path.exists():
        return 0.0
    day = day or datetime.now().date()
    with path.open(encoding="utf-8", newline="") as f:
        return sum(float(r["cost_usd"]) for r in csv.DictReader(f)
                   if datetime.fromisoformat(r["time"]).astimezone().date() == day)


def _log(model: str, env: dict, seconds: float) -> None:
    usage = env.get("usage") or {}
    path = state_dir() / "llm_log.csv"
    new = not path.exists()
    with path.open("a", encoding="utf-8", newline="") as f:
        w = csv.writer(f)
        if new:
            w.writerow(["time", "model", "seconds", "input_tokens", "cache_read_tokens", "output_tokens", "cost_usd"])
        w.writerow([datetime.now(timezone.utc).isoformat(timespec="seconds"), model, round(seconds, 1),
                    usage.get("input_tokens", 0) + usage.get("cache_creation_input_tokens", 0),
                    usage.get("cache_read_input_tokens", 0), usage.get("output_tokens", 0),
                    round(env.get("total_cost_usd", 0), 5)])
