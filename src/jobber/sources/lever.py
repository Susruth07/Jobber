"""Lever postings API: api.lever.co/v0/postings/{company}?mode=json"""
from __future__ import annotations

from jobber.models import Job, iso_from_ms

API = "https://api.lever.co/v0/postings/{slug}?mode=json"


def _desc_html(j: dict) -> str:
    parts = [j.get("description") or ""]
    for lst in j.get("lists") or []:
        parts.append(f"<h3>{lst.get('text', '')}</h3><ul>{lst.get('content', '')}</ul>")
    parts.append(j.get("additional") or "")
    return "\n".join(parts)


def parse(slug: str, company: str, body: list) -> list[Job]:
    jobs = []
    for j in body or []:
        cat = j.get("categories") or {}
        locs = cat.get("allLocations") or ([cat.get("location")] if cat.get("location") else [])
        jid = j.get("id")
        jobs.append(Job(
            source="lever", board=slug, company=company or slug, ext_id=jid,
            title=(j.get("text") or "").strip(), location="; ".join(l for l in locs if l),
            url=j.get("hostedUrl") or f"https://jobs.lever.co/{slug}/{jid}",
            apply_url=j.get("applyUrl") or f"https://jobs.lever.co/{slug}/{jid}/apply",
            posted_at=iso_from_ms(j.get("createdAt")),
            employment_type=cat.get("commitment") or "",
            workplace=(j.get("workplaceType") or "").lower().replace("unspecified", ""),
            description_html=_desc_html(j),
            extra={"team": cat.get("team"), "country": j.get("country")},
        ))
    return jobs


def fetch(client, slug: str, company: str) -> list[Job] | None:
    status, body = client.get_json(API.format(slug=slug))
    if status != 200 or not isinstance(body, list):
        return None
    return parse(slug, company, body)


def probe(client, slug: str):
    status, body = client.get_json(API.format(slug=slug))
    if status == 200 and isinstance(body, list):
        return len(body)
    return None
