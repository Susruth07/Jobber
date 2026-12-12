"""Shared HTML bits for the reports (no external dependencies)."""
from __future__ import annotations

import html

SRC_COLORS = {"greenhouse": ("#0b8a5f", "#e3f6ee"), "lever": ("#1f6feb", "#e6f0ff"), "ashby": ("#8250df", "#f1e9ff")}
SRC_NAMES = {"greenhouse": "Greenhouse", "lever": "Lever", "ashby": "Ashby"}

CSS = """
:root{--bg:#f5f7fb;--card:#fff;--ink:#1c2333;--mute:#667085;--line:#e4e8f0;--brand:#4f46e5;--good:#12805c;--warn:#b54708;--bad:#c0362c;--gold:#f5b301}
*{box-sizing:border-box}body{margin:0;background:var(--bg);color:var(--ink);font:15px/1.5 "Segoe UI",system-ui,Arial,sans-serif}
.wrap{max-width:1180px;margin:0 auto;padding:28px 20px 60px}
header.hero{background:linear-gradient(120deg,#4f46e5,#7c3aed 55%,#db2777);color:#fff;border-radius:18px;padding:26px 30px;margin-bottom:22px}
.hero h1{margin:0 0 4px;font-size:26px}.hero p{margin:0;opacity:.92}
.cards{display:grid;grid-template-columns:repeat(auto-fit,minmax(190px,1fr));gap:14px;margin:0 0 22px}
.card{background:var(--card);border:1px solid var(--line);border-radius:14px;padding:16px 18px;box-shadow:0 1px 2px rgba(16,24,40,.04)}
.card .n{font-size:30px;font-weight:700;line-height:1.1}.card .l{color:var(--mute);font-size:13px;margin-top:4px}
.card.c1 .n{color:#4f46e5}.card.c2 .n{color:#0b8a5f}.card.c3 .n{color:#db2777}.card.c4 .n{color:#b54708}
section{background:var(--card);border:1px solid var(--line);border-radius:16px;padding:20px 22px;margin-bottom:22px;box-shadow:0 1px 2px rgba(16,24,40,.04)}
section h2{margin:0 0 4px;font-size:19px}.sub{color:var(--mute);margin:0 0 14px;font-size:14px}
.help{background:#eef2ff;border:1px solid #d9e0ff;border-radius:12px;padding:12px 16px;margin-bottom:22px;font-size:14px}
.help b{color:#3730a3}
.frow{display:grid;grid-template-columns:230px 1fr 150px;gap:14px;align-items:center;padding:9px 0;border-top:1px solid var(--line)}
.frow:first-of-type{border-top:none}
.fname{font-weight:600}.fwhy{color:var(--mute);font-size:12.5px;font-weight:400;margin-top:2px;line-height:1.35}
.bar{height:26px;background:#eef0f6;border-radius:8px;overflow:hidden}
.bar i{display:block;height:100%;border-radius:8px;min-width:6px}
.fnum{text-align:right}.fnum b{font-size:18px}.fnum span{display:block;color:var(--bad);font-size:12.5px}
details.ex{grid-column:2/4;margin-top:-2px}details.ex summary{cursor:pointer;color:var(--brand);font-size:12.5px}
details.ex ul{margin:6px 0 2px;padding-left:18px;color:#475467;font-size:12.5px}
.src{display:grid;grid-template-columns:repeat(auto-fit,minmax(250px,1fr));gap:14px}
.scard{border-radius:14px;padding:16px 18px;border:1px solid}
.scard h3{margin:0 0 8px;font-size:16px}.scard dl{margin:0;display:grid;grid-template-columns:1fr auto;gap:3px 10px;font-size:14px}
.scard dt{color:#475467}.scard dd{margin:0;font-weight:700;text-align:right}
.pill{display:inline-block;border-radius:999px;padding:1px 9px;font-size:12px;font-weight:600;white-space:nowrap}
.toolbar{display:flex;flex-wrap:wrap;gap:10px;margin:6px 0 14px;align-items:center}
.toolbar input[type=text]{flex:1;min-width:220px;padding:9px 12px;border:1px solid var(--line);border-radius:10px;font-size:14px}
.toolbar label{font-size:13.5px;color:#475467;user-select:none}
.job{display:grid;grid-template-columns:34px 1fr auto;gap:14px;padding:14px 4px;border-top:1px solid var(--line);align-items:start}
.job.prio{background:linear-gradient(90deg,#fff8e1,#fff 60%);border-left:4px solid var(--gold);padding-left:10px;border-radius:8px}
.rank{font-weight:700;color:#98a2b3;text-align:center;padding-top:2px}
.jt{font-weight:650;font-size:15.5px;color:var(--ink);text-decoration:none}.jt:hover{color:var(--brand)}
.jco{color:#475467;font-size:14px;margin-top:1px}
.meta{margin-top:6px;display:flex;flex-wrap:wrap;gap:6px;align-items:center;font-size:12.5px;color:var(--mute)}
.chip{background:#f2f4f7;border-radius:6px;padding:1px 8px;color:#344054;font-size:12px}
.chip.loc{background:#ecfdf3;color:#067647}.chip.remote{background:#e0f2fe;color:#075985}.chip.kw{background:#f4f3ff;color:#4338ca}
.btn{display:inline-block;background:var(--brand);color:#fff;border-radius:10px;padding:8px 16px;text-decoration:none;font-weight:600;font-size:14px;white-space:nowrap}
.btn:hover{background:#4338ca}.btn.alt{background:#fff;color:var(--brand);border:1px solid #c7d2fe;margin-top:6px;display:block;text-align:center}
.star{color:var(--gold);font-weight:700}
.legend{font-size:12.5px;color:var(--mute)}
table.t{width:100%;border-collapse:collapse;font-size:14px}
table.t th{text-align:left;background:#f8f9fc;color:#475467;font-size:12.5px;text-transform:uppercase;letter-spacing:.03em;padding:9px 10px;position:sticky;top:0}
table.t td{padding:8px 10px;border-top:1px solid var(--line);vertical-align:top}
.ok{color:var(--good);font-weight:600}.no{color:var(--bad);font-weight:600}
a{color:var(--brand)}
@media(max-width:720px){.frow{grid-template-columns:1fr}.fnum{text-align:left}details.ex{grid-column:1}.job{grid-template-columns:1fr}.rank{text-align:left}}
"""


def e(s) -> str:
    return html.escape(str(s if s is not None else ""))


def src_pill(src: str) -> str:
    fg, bg = SRC_COLORS.get(src, ("#475467", "#f2f4f7"))
    return f"<span class='pill' style='color:{fg};background:{bg}'>{e(SRC_NAMES.get(src, src))}</span>"


def page(title: str, body: str, extra_js: str = "") -> str:
    return (f"<!DOCTYPE html><html lang='en'><head><meta charset='utf-8'>"
            f"<meta name='viewport' content='width=device-width,initial-scale=1'>"
            f"<title>{e(title)}</title><style>{CSS}</style></head><body><div class='wrap'>{body}</div>"
            f"<script>{extra_js}</script></body></html>")
