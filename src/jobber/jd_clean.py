"""HTML -> plain text, strip EEO/benefits boilerplate, cap length."""
from __future__ import annotations

import html
import re

_BLOCK = re.compile(r"</?(p|div|br|li|ul|ol|h[1-6]|tr|section)[^>]*>", re.I)
_TAG = re.compile(r"<[^>]+>")
_BOILER = re.compile(
    r"(?i)^(.*\b(equal (employment )?opportunity|eeo\b|affirmative action|regardless of (race|age|gender)|"
    r"reasonable accommodation|e-verify|pay transparency|benefits include|we offer (competitive )?benefits|"
    r"401\(?k\)?|paid time off|parental leave|privacy (notice|policy)|applicant privacy)\b.*)$"
)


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


def clean_jd(text: str, max_words: int = 1200) -> str:
    keep = [ln for ln in text.splitlines() if not _BOILER.match(ln)]
    words = "\n".join(keep).split(" ")
    if len(words) > max_words:
        words = words[:max_words]
    return " ".join(words).strip()
