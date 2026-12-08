"""Read Meta Instant Form submissions into Sellbird's inbound lead flow."""

from __future__ import annotations

import asyncio
import json
import re
import time
from datetime import datetime

import httpx

from sellbird import leads

GRAPH_URL = "https://graph.facebook.com/v23.0"
LEAD_FIELDS = "id,created_time,form_id,ad_id,campaign_id,platform,field_data"
CHECK_KEY = "meta_leads_last_check"
CHECK_TIMEOUT = 120
MANUAL_INTERVAL = CHECK_TIMEOUT + 30
_ID = re.compile(r"[0-9]{1,40}")


class MetaReadError(Exception):
    """A provider error safe to report without tokens or answers."""


def _identifier(value) -> str:
    candidate = str(value or "")
    return candidate if _ID.fullmatch(candidate) else ""


def _lead_arguments(item, form_id: str, answer_fields: list[str], since: int) -> dict | None:
    if not isinstance(item, dict):
        raise ValueError("Malformed lead")
    lead_id = _identifier(item.get("id"))
    if not lead_id or _identifier(item.get("form_id") or form_id) != form_id:
        raise ValueError("Invalid lead or form ID")
    date = datetime.fromisoformat(item.get("created_time") or "")
    if date.tzinfo is None:
        raise ValueError("Missing time zone")
    if date.timestamp() <= since:
        return None

    answers = {}
    for entry in item.get("field_data") or []:
        if not isinstance(entry, dict) or not isinstance(entry.get("name"), str):
            continue
        values = entry.get("values")
        if isinstance(values, list):
            clean_values = [value.strip() for value in values if isinstance(value, str) and value.strip()]
            if clean_values:
                answers[entry["name"]] = ", ".join(clean_values)

    platform = {"fb": "Facebook", "ig": "Instagram"}.get(str(item.get("platform") or "").lower(), "Meta")
    fields = {"Meta lead ID": lead_id, "Meta form ID": form_id,
              "Meta platform": platform, "Meta submitted at": date.isoformat()}
    for key, label in (("ad_id", "Meta ad ID"), ("campaign_id", "Meta campaign ID")):
        if identifier := _identifier(item.get(key)):
            fields[label] = identifier
    fields.update({"Form: " + key[:53]: answers[key] for key in answer_fields if key in answers})
    name = answers.get("full_name") or " ".join(
        answer for key in ("first_name", "last_name") if (answer := answers.get(key)))
    return {
        "source": "meta", "via": "meta_api", "form_name": f"{platform} · {form_id}",
        "email": answers.get("work_email") or answers.get("email", ""),
        "phone": answers.get("work_phone_number") or answers.get("phone_number", ""),
        "name": name, "company": answers.get("company_name", ""), "title": answers.get("job_title", ""),
        "message": answers.get("message", ""), "fields": fields, "dedup_key": f"meta:{lead_id}",
    }


async def _lead_pages(http: httpx.AsyncClient, form_id: str, token: str, since: int):
    params = {
        "fields": LEAD_FIELDS,
        "filtering": json.dumps([{"field": "time_created", "operator": "GREATER_THAN", "value": since}]),
        "limit": 100,
    }
    seen = set()
    while True:
        try:
            response = await http.get(f"{GRAPH_URL}/{form_id}/leads", params=params,
                                      headers={"Authorization": f"Bearer {token}"}, follow_redirects=False)
        except httpx.RequestError:
            raise MetaReadError("Meta could not be reached.") from None
        if not response.is_success:
            raise MetaReadError(f"Meta returned HTTP {response.status_code}.")
        try:
            result = response.json()
        except ValueError:
            raise MetaReadError("Meta returned invalid JSON.") from None
        if not isinstance(result, dict) or not isinstance(result.get("data"), list):
            raise MetaReadError("Meta returned an invalid lead page.")
        yield result["data"]
        paging = result.get("paging") or {}
        if not isinstance(paging, dict):
            raise MetaReadError("Meta returned invalid pagination.")
        if not paging.get("next"):
            return
        cursors = paging.get("cursors")
        after = cursors.get("after") if isinstance(cursors, dict) else None
        if not isinstance(after, str) or not after or after in seen:
            raise MetaReadError("Meta did not return a new page cursor.")
        # Use the cursor on the same trusted endpoint, never the supplied URL.
        seen.add(after)
        params["after"] = after


async def check(state, config, token: str, *, manual: bool = False, client=None) -> dict:
    """Import configured forms once per interval. Counts are safe to log."""
    settings = config.inbound.meta
    report = {"added": 0, "duplicates": 0, "unreadable": 0, "problems": []}
    if not manual and not settings.enabled:
        return {}
    if not settings.form_ids or not token:
        report["problems"].append("Configure inbound.meta.form_ids and META_LEAD_PAGE_TOKEN.")
        return report
    now = int(time.time())
    interval = MANUAL_INTERVAL if manual else settings.check_every_minutes * 60
    if not await state.claim_periodic_check(CHECK_KEY, now, interval):
        if manual:
            report["problems"].append("A Meta check ran recently. Try again in a few minutes.")
            return report
        return {}
    since = now - settings.lookback_days * 86400

    async def read_forms(http):
        for form_id in settings.form_ids:
            try:
                async for page in _lead_pages(http, form_id, token, since):
                    for item in page:
                        try:
                            arguments = _lead_arguments(item, form_id, settings.answer_fields, since)
                        except (TypeError, ValueError, OverflowError):
                            report["unreadable"] += 1
                            continue
                        if arguments is None:
                            continue
                        result = await leads.add_lead(state, config, **arguments)
                        if result.get("duplicate"):
                            report["duplicates"] += 1
                        elif result["success"]:
                            report["added"] += 1
                        else:
                            report["unreadable"] += 1
            except MetaReadError as error:
                report["problems"].append(f"Form {form_id}: {error}")

    try:
        async with asyncio.timeout(CHECK_TIMEOUT):
            if client is None:
                async with httpx.AsyncClient(timeout=15) as http:
                    await read_forms(http)
            else:
                await read_forms(client)
    except TimeoutError:
        report["problems"].append("The Meta check timed out. Leads already recorded were kept.")
    await state.log_action("meta_leads_checked", "meta", {
        "added": report["added"], "unreadable": report["unreadable"], "problems": len(report["problems"]),
    })
    return report
