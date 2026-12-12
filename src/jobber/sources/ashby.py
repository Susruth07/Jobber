"""Ashby posting API: api.ashbyhq.com/posting-api/job-board/{name}?includeCompensation=true"""
from __future__ import annotations

from jobber.models import Job, iso_norm

API = "https://api.ashbyhq.com/posting-api/job-board/{name}?includeCompensation=true"

_WORKPLACE = {"remote": "remote", "hybrid": "hybrid", "onsite": "onsite", "on-site": "onsite"}


def parse(name: str, company: str, body: dict) -> list[Job]:
    jobs = []
    for j in (body or {}).get("jobs", []):
        if j.get("isListed") is False:
            continue
        locs = [j.get("location") or ""]
        for s in j.get("secondaryLocations") or []:
            locs.append(s.get("location") if isinstance(s, dict) else str(s))
        loc = "; ".join(l for l in locs if l)
        wp = _WORKPLACE.get((j.get("workplaceType") or "").lower(), "")
        if not wp and j.get("isRemote"):
            wp = "remote"
        jid = j.get("id")
        jobs.append(Job(
            source="ashby", board=name, company=company or name, ext_id=jid,
            title=(j.get("title") or "").strip(), location=loc,
            url=j.get("jobUrl") or f"https://jobs.ashbyhq.com/{name}/{jid}",
            apply_url=j.get("applyUrl") or f"https://jobs.ashbyhq.com/{name}/{jid}/application",
            posted_at=iso_norm(j.get("publishedAt")),
            employment_type=j.get("employmentType") or "",
            workplace=wp,
            description_html=j.get("descriptionHtml") or "",
            extra={"department": j.get("department"), "team": j.get("team"),
                   "compensation": (j.get("compensation") or {}).get("compensationTierSummary")},
        ))
    return jobs


def fetch(client, name: str, company: str) -> list[Job] | None:
    status, body = client.get_json(API.format(name=name))
    if status != 200 or not isinstance(body, dict):
        return None
    return parse(name, company, body)


def probe(client, name: str):
    status, body = client.get_json(API.format(name=name))
    if status == 200 and isinstance(body, dict) and "jobs" in body:
        return len(body["jobs"])
    return None
