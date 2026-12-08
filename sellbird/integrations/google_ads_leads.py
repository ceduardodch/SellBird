"""Translate Google Ads lead form webhook payloads into inbound leads."""

from __future__ import annotations

import re

MAX_BODY_BYTES = 64 * 1024
_ID = re.compile(r"[1-9][0-9]{0,18}")
_COLUMNS = {
    "FULL_NAME", "FIRST_NAME", "LAST_NAME", "EMAIL", "WORK_EMAIL",
    "PHONE_NUMBER", "WORK_PHONE", "COMPANY_NAME", "JOB_TITLE", "SERVICE",
}


def _identifier(value: object) -> str:
    if type(value) not in (str, int):
        return ""
    candidate = str(value)
    return candidate if _ID.fullmatch(candidate) else ""


def lead_arguments(body: dict, form_ids: list[str]) -> dict | None:
    """Return arguments for the inbound flow, or None for a provider test."""
    is_test = body.get("is_test", False)
    if not isinstance(is_test, bool):
        raise ValueError("Invalid Google Ads test flag.")
    columns = body.get("user_column_data")
    lead_id = body.get("lead_id")
    if not isinstance(lead_id, str) or not lead_id.strip() or len(lead_id) > 256:
        raise ValueError("Invalid Google Ads lead ID.")
    if not isinstance(columns, list):
        raise ValueError("Invalid Google Ads form data.")
    # The form editor can send a placeholder form ID before saving the form.
    # A test checks connectivity and is never treated as a real contact.
    if is_test:
        return None

    form_id = _identifier(body.get("form_id"))
    if not form_id or form_id not in form_ids:
        raise ValueError("This Google Ads form is not configured.")
    answers = {}
    for column in columns:
        if not isinstance(column, dict):
            continue
        name, value = column.get("column_id"), column.get("string_value")
        if isinstance(name, str) and name in _COLUMNS and isinstance(value, str) and value.strip():
            answers.setdefault(name, value.strip())

    fields = {"Google Ads lead ID": lead_id, "Google Ads form ID": form_id}
    for key, label in (
        ("campaign_id", "Google Ads campaign ID"),
        ("adgroup_id", "Google Ads ad group ID"),
        ("creative_id", "Google Ads creative ID"),
        ("asset_group_id", "Google Ads asset group ID"),
    ):
        if identifier := _identifier(body.get(key)):
            fields[label] = identifier

    return {
        "source": "google_ads",
        "via": "google_ads_webhook",
        "dedup_key": f"google_ads:{lead_id}",
        "form_name": f"Google Ads · {form_id}",
        "email": answers.get("WORK_EMAIL") or answers.get("EMAIL", ""),
        "phone": answers.get("WORK_PHONE") or answers.get("PHONE_NUMBER", ""),
        "name": answers.get("FULL_NAME") or " ".join(
            answers[key] for key in ("FIRST_NAME", "LAST_NAME") if key in answers
        ),
        "company": answers.get("COMPANY_NAME", ""),
        "title": answers.get("JOB_TITLE", ""),
        "message": answers.get("SERVICE", ""),
        "fields": fields,
    }
