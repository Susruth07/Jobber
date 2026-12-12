"""Greenhouse job board API: boards-api.greenhouse.io/v1/boards/{token}/jobs?content=true"""
from __future__ import annotations

from jobber.models import Job, iso_norm

API = "https://boards-api.greenhouse.io/v1/boards/{token}/jobs?content=true"
PROBE = "https://boards-api.greenhouse.io/v1/boards/{token}/jobs"


def parse(token: str, company: str, body: dict) -> list[Job]:
    jobs = []
    for j in (body or {}).get("jobs", []):
        jid = str(j.get("id"))
        loc = (j.get("location") or {}).get("name") or ""
        offices = [o.get("name") for o in j.get("offices") or [] if o.get("name")]
        if offices and loc.lower() in ("", "multiple locations", "multiple"):
            loc = "; ".join(offices)
        jobs.append(Job(
            source="greenhouse", board=token, company=company or j.get("company_name") or token,
            ext_id=jid, title=(j.get("title") or "").strip(), location=loc.strip(),
            url=j.get("absolute_url") or f"https://job-boards.greenhouse.io/{token}/jobs/{jid}",
            apply_url=f"https://job-boards.greenhouse.io/{token}/jobs/{jid}",
            posted_at=iso_norm(j.get("first_published") or j.get("updated_at")),
            description_html=j.get("content") or "",
            extra={"updated_at": j.get("updated_at"), "first_published": j.get("first_published"),
                   "departments": [d.get("name") for d in j.get("departments") or []]},
        ))
    return jobs


def fetch(client, token: str, company: str) -> list[Job] | None:
    status, body = client.get_json(API.format(token=token))
    if status != 200 or body is None:
        return None
    return parse(token, company, body)


def probe(client, token: str):
    status, body = client.get_json(PROBE.format(token=token))
    if status == 200 and isinstance(body, dict) and "jobs" in body:
        return len(body["jobs"])
    return None
