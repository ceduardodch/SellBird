"""Apollo.io company and people search.

Off unless ``APOLLO_API_KEY`` is set. Company search costs 1 Apollo credit per
page (up to 100 rows; this adapter asks for at most ``PAGE_CAP``). People
search (``mixed_people/api_search``) does not return emails and costs nothing.
Work emails come from bulk enrichment, which Apollo bills per person when it
finds credit-consuming data (1 credit for the email; phones are not requested).

Dollar figures are a planning estimate so Sellbird's existing ``max_spend``
cap still applies. Apollo bills credits, and a plan's price per credit varies.
"""

from __future__ import annotations

import math
import re
from typing import Any

import httpx

API = "https://api.apollo.io/api/v1"
COMPANY_SEARCH = f"{API}/mixed_companies/search"
PEOPLE_SEARCH = f"{API}/mixed_people/api_search"
BULK_MATCH = f"{API}/people/bulk_match"

# Published credit use: 1 per company-search page, 1 per enriched person
# whose email (or other demographic) Apollo actually returns. $0.20 is the
# planning price so a dollar cap can refuse a run before it starts.
CREDIT_USD = 0.20
PAGE_CAP = 25
PEOPLE_PER_COMPANY = 2
BULK_SIZE = 10

# Apollo's employee buckets. A configured "50-500" selects every bucket that
# overlaps that span.
_BUCKETS = (
    (1, 10, "1,10"),
    (11, 20, "11,20"),
    (21, 50, "21,50"),
    (51, 100, "51,100"),
    (101, 200, "101,200"),
    (201, 500, "201,500"),
    (501, 1000, "501,1000"),
    (1001, 2000, "1001,2000"),
    (2001, 5000, "2001,5000"),
    (5001, 10000, "5001,10000"),
    (10001, 10**9, "10001,1000000"),
)

# Apollo's email statuses -> Sellbird's verified / risky / guess / invalid.
_EMAIL_STATUS = {
    "verified": "verified",
    "likely to engage": "risky",
    "likely_to_engage": "risky",
    "unverified": "guess",
    "guessed": "guess",
    "extrapolated": "guess",
    "unavailable": "invalid",
    "invalid": "invalid",
    "bounced": "invalid",
}


class ApolloError(RuntimeError):
    """A failed Apollo call whose message is safe to show (no response body)."""


class ApolloStopped(ApolloError):
    """The key was refused, credits ran out, or the rate limit did. Stop the run."""


def employee_ranges(company_size: str) -> list[str]:
    """Apollo buckets overlapping a '50-500' style size, or [] if it isn't a range."""
    text = company_size or ""
    match = re.search(r"(\d[\d,]*)\s*(?:-|–|—|to)\s*(\d[\d,]*)", text, re.I)
    if not match:
        return []
    lo = int(match.group(1).replace(",", ""))
    hi = int(match.group(2).replace(",", ""))
    if hi < lo:
        lo, hi = hi, lo
    return [label for start, end, label in _BUCKETS if end >= lo and start <= hi]


def map_email_status(apollo_status: str, email: str) -> str:
    """Sellbird's email_status for one Apollo person."""
    status = _EMAIL_STATUS.get((apollo_status or "").strip().lower(), "")
    if _locked(email):
        return status or "guess"
    if status:
        return status
    return "guess" if email else "invalid"


def _locked(email: str) -> bool:
    return "email_not_unlocked" in (email or "").lower()


def _clean_email(email: str) -> str:
    email = (email or "").strip().lower()
    if not email or _locked(email) or "@" not in email:
        return ""
    return email


def estimate_usd(queries) -> float:
    """Ceiling in dollars: one company page per query, plus up to two
    enrichments for every company that page might return when titles are set."""
    credits = 0
    for query in queries:
        page = min(PAGE_CAP, max(1, int(getattr(query, "limit", 1) or 1)))
        people = page * PEOPLE_PER_COMPANY if getattr(query, "titles", ()) else 0
        credits += 1 + people
    return credits * CREDIT_USD


def company_search_body(query) -> dict:
    per_page = min(PAGE_CAP, max(1, int(getattr(query, "limit", 1) or 1)))
    body: dict[str, Any] = {"page": 1, "per_page": per_page}
    location = (getattr(query, "location", "") or "").strip()
    country = (getattr(query, "country", "") or "").strip().upper()
    if location:
        body["organization_locations"] = [location]
    elif country:
        from sellbird.search_locale import COUNTRY_NAMES
        body["organization_locations"] = [COUNTRY_NAMES.get(country, country)]
    term = (getattr(query, "term", "") or "").strip()
    if term:
        body["q_organization_keyword_tags"] = [term]
    ranges = list(getattr(query, "employee_ranges", ()) or [])
    if ranges:
        body["organization_num_employees_ranges"] = ranges
    return body


def people_search_body(organization_id: str, titles) -> dict:
    return {
        "page": 1,
        "per_page": PEOPLE_PER_COMPANY,
        "organization_ids": [organization_id],
        "person_titles": list(titles),
        # Skip "unavailable": enriching those spends a credit on no address.
        "contact_email_status": ["verified", "unverified", "likely to engage"],
    }


def organization_record(org: dict, fallback_location: str = "") -> dict | None:
    if not isinstance(org, dict):
        return None
    name = str(org.get("name") or "").strip()
    org_id = str(org.get("id") or "").strip()
    if not name and not org_id:
        return None
    domain = str(org.get("primary_domain") or "").strip()
    website = str(org.get("website_url") or "").strip()
    city = str(org.get("city") or "").strip()
    country = str(org.get("country") or "").strip()
    employees = org.get("estimated_num_employees")
    if isinstance(employees, bool) or not isinstance(employees, (int, float)):
        employees = None
    elif not math.isfinite(employees) or employees < 0:
        employees = None
    else:
        employees = int(employees)
    return {
        "name": name,
        "domain": domain,
        "website": website or (f"https://{domain}" if domain else ""),
        "phone": str(org.get("phone") or "").strip(),
        "location": ", ".join(p for p in (city, country) if p) or fallback_location,
        "category": str(org.get("industry") or "").strip(),
        "employee_count": employees,
        "external_id": f"apollo:{org_id}" if org_id else "",
        "organization_id": org_id,
        "source_url": website or "",
        "contacts": [],
    }


def person_record(person: dict) -> dict | None:
    if not isinstance(person, dict):
        return None
    first = str(person.get("first_name") or "").strip()
    last = str(person.get("last_name") or "").strip()
    title = str(person.get("title") or "").strip()
    email = _clean_email(str(person.get("email") or ""))
    if not first or not last or not title:
        return None
    return {
        "first_name": first,
        "last_name": last,
        "title": title[:80],
        "email": email,
        "email_status": map_email_status(str(person.get("email_status") or ""), email),
        "linkedin_url": str(person.get("linkedin_url") or "").strip(),
        "seniority": str(person.get("seniority") or "").strip(),
    }


def _headers(api_key: str) -> dict:
    return {
        "Content-Type": "application/json",
        "Cache-Control": "no-cache",
        "X-Api-Key": api_key,
    }


async def _post(client: httpx.AsyncClient, url: str, api_key: str, body: dict) -> dict:
    try:
        response = await client.post(url, headers=_headers(api_key), json=body)
    except httpx.HTTPError as exc:
        raise ApolloError(f"Apollo: request failed ({type(exc).__name__})") from None
    if response.status_code in (401, 403):
        raise ApolloStopped("Apollo rejected the API key")
    if response.status_code == 402:
        raise ApolloStopped("Apollo: out of credits")
    if response.status_code == 429:
        raise ApolloStopped("Apollo rate limit reached")
    if response.status_code >= 400:
        raise ApolloError(f"Apollo {response.status_code}: request failed")
    try:
        data = response.json()
    except ValueError:
        raise ApolloError("Apollo: invalid JSON response") from None
    if not isinstance(data, dict):
        raise ApolloError("Apollo: invalid response")
    return data


def _credits(data: dict, default: float) -> float:
    raw = data.get("credits_consumed")
    if isinstance(raw, bool) or not isinstance(raw, (int, float)):
        return default
    if not math.isfinite(raw) or raw < 0:
        return default
    return float(raw)


async def collect(client, api_key: str, query, remaining_usd: float) -> tuple[list[dict], float, str]:
    """Companies (and, when titles are set, their people) for one query.

    Returns ``(companies, dollars_spent, stop_reason)``. ``stop_reason`` is
    set when the dollar ceiling cuts off enrichment; the companies already
    fetched are still returned.
    """
    if remaining_usd < CREDIT_USD:
        raise ApolloStopped("Apollo: budget reached before the company search")

    spent = 0.0
    data = await _post(client, COMPANY_SEARCH, api_key, company_search_body(query))
    spent += _credits(data, 1) * CREDIT_USD
    orgs = data.get("organizations") or data.get("accounts") or []
    if not isinstance(orgs, list):
        raise ApolloError("Apollo: invalid organization list")

    companies = []
    pending: list[tuple[int, str]] = []
    titles = list(getattr(query, "titles", ()) or [])
    held_for_budget = False
    for org in orgs:
        record = organization_record(org, getattr(query, "location", "") or "")
        if record is None:
            continue
        companies.append(record)
        org_id = record["organization_id"]
        if not titles or not org_id:
            continue
        if spent + CREDIT_USD > remaining_usd + 1e-9:
            # People search itself is free, but there is no budget left to
            # enrich anyone it would return.
            held_for_budget = True
            continue
        people_data = await _post(client, PEOPLE_SEARCH, api_key, people_search_body(org_id, titles))
        people = people_data.get("people") or people_data.get("contacts") or []
        if not isinstance(people, list):
            raise ApolloError("Apollo: invalid people list")
        for person in people[:PEOPLE_PER_COMPANY]:
            if isinstance(person, dict) and person.get("id"):
                pending.append((len(companies) - 1, str(person["id"])))

    stop = "Apollo: budget reached before enriching more people" if held_for_budget else ""
    index = 0
    while index < len(pending):
        chunk = pending[index:index + BULK_SIZE]
        worst = len(chunk) * CREDIT_USD
        if spent + worst > remaining_usd + 1e-9:
            stop = "Apollo: budget reached before enriching more people"
            break
        # Work email only. Personal emails and phones are separate, larger charges.
        body = {
            "details": [{"id": person_id} for _, person_id in chunk],
            "reveal_personal_emails": False,
            "reveal_phone_number": False,
        }
        enriched = await _post(client, BULK_MATCH, api_key, body)
        matches = enriched.get("matches") or enriched.get("people") or []
        if not isinstance(matches, list):
            raise ApolloError("Apollo: invalid enrichment list")
        found = sum(1 for item in matches if isinstance(item, dict) and _clean_email(str(item.get("email") or "")))
        spent += _credits(enriched, found) * CREDIT_USD
        by_id = {
            str(item.get("id")): item
            for item in matches
            if isinstance(item, dict) and item.get("id")
        }
        for company_index, person_id in chunk:
            contact = person_record(by_id.get(person_id) or {})
            if contact:
                companies[company_index]["contacts"].append(contact)
        index += BULK_SIZE

    for company in companies:
        company.pop("organization_id", None)
    return companies, spent, stop
