"""HTML -> plain text."""
from __future__ import annotations

import html
import re

_BLOCK = re.compile(r"</?(p|div|br|li|ul|ol|h[1-6]|tr|section)[^>]*>", re.I)
_TAG = re.compile(r"<[^>]+>")
def html_to_text(s: str | None) -> str:
    if not s:
        return ""
    s = html.unescape(s)          # Greenhouse returns escaped HTML
    s = _BLOCK.sub("\n", s)
    s = _TAG.sub("", s)
    s = html.unescape(s)
    lines = [re.sub(r"[ \t\xa0]+", " ", ln).strip() for ln in s.splitlines()]
    out, blank = [], False
    for ln in lines:
        if not ln:
            if not blank and out:
                out.append("")
            blank = True
            continue
        out.append(ln)
        blank = False
    return "\n".join(out).strip()
