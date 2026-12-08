from types import SimpleNamespace

import httpx
import pytest

from sellbird import dashboard as dash, leads
from sellbird.config import GoogleAdsLeadConfig, InboundConfig
from sellbird.dashboard_auth import GOOGLE_ADS_LEAD_PATH

ORIGIN = "http://127.0.0.1:5555"
KEY = "google-ads-test-key"
FORM_ID = "1234567890"


@pytest.fixture
def config(tmp_path, monkeypatch):
    monkeypatch.setattr(dash, "DB_PATH", tmp_path / "sellbird.db")
    monkeypatch.setenv("GOOGLE_ADS_LEAD_KEY", KEY)
    value = SimpleNamespace(
        inbound=InboundConfig(
            google_ads=GoogleAdsLeadConfig(enabled=True, form_ids=[FORM_ID]),
            answers_wait_for_approval=False,
        ),
        channels=SimpleNamespace(email=SimpleNamespace(provider="smtp", require_approval=False)),
        webhooks=[],
    )
    monkeypatch.setattr(dash, "_events_config", lambda: value)
    return value


def submission():
    return {
        "google_key": KEY,
        "lead_id": "sample-ads-lead",
        "form_id": int(FORM_ID),
        "campaign_id": 12345,
        "unrecognized_field": "ignored",
        "user_column_data": [
            {"column_id": "FULL_NAME", "string_value": "Pat Example"},
            {"column_id": "WORK_EMAIL", "string_value": "pat@example.com"},
            {"column_id": "SERVICE", "string_value": "Cloud review"},
            {"column_id": "VEHICLE_MODEL", "string_value": "ignored"},
        ],
    }


@pytest.mark.asyncio
async def test_webhook_keeps_attribution_and_retry_preserves_one_waiting_answer(config):
    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=dash.app), base_url=ORIGIN) as client:
        first = await client.post(GOOGLE_ADS_LEAD_PATH, json=submission())
        assert first.status_code == 200 and first.json() == {}

        state = dash._state()
        [entry] = await state.get_leads()
        assert (entry["source"], entry["via"]) == ("google_ads", "google_ads_webhook")
        assert (entry["email"], entry["message"]) == ("pat@example.com", "Cloud review")
        assert leads.their_words(entry) == "Cloud review"
        assert entry["fields"] == {
            "Google Ads lead ID": "sample-ads-lead",
            "Google Ads form ID": FORM_ID,
            "Google Ads campaign ID": "12345",
        }
        person = await state.person_record(entry["prospect_id"])
        assert person["person"]["lead_source"] == "google_ads"

        answer = await leads.queue_answer(state, config, entry["id"], body="Thanks for your note.")
        assert answer["status"] == "pending_review"

        retry = await client.post(GOOGLE_ADS_LEAD_PATH, json=submission())
        assert retry.status_code == 200 and retry.json() == {}
        [same_entry] = await state.get_leads()
        assert same_entry["id"] == entry["id"]
        assert same_entry["outbox_id"] == answer["outbox_id"]
        assert same_entry["answer_status"] == "pending_review"


@pytest.mark.asyncio
async def test_webhook_requires_key_and_form_and_discards_google_editor_test(config, monkeypatch):
    payload = submission()
    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=dash.app), base_url=ORIGIN) as client:
        assert (await client.post(GOOGLE_ADS_LEAD_PATH, json={**payload, "google_key": "wrong"})).status_code == 403
        assert (await client.post(GOOGLE_ADS_LEAD_PATH, json={**payload, "form_id": 99})).status_code == 400
        assert (await client.post(GOOGLE_ADS_LEAD_PATH, json={**payload, "is_test": "true"})).status_code == 400
        assert (await client.post(GOOGLE_ADS_LEAD_PATH, json=payload,
                                  headers={"Origin": "https://elsewhere.example"})).status_code == 403
        assert (await client.post(GOOGLE_ADS_LEAD_PATH, content="{}", headers={"Content-Type": "text/plain"})).status_code == 415
        assert (await client.post(GOOGLE_ADS_LEAD_PATH, json={"value": "x" * (64 * 1024)})).status_code == 413

        config.inbound.google_ads.form_ids = []
        test = await client.post(GOOGLE_ADS_LEAD_PATH, json={**payload, "is_test": True, "form_id": 99})
        assert test.status_code == 200 and test.json() == {}
        assert not dash.DB_PATH.exists()

        monkeypatch.delenv("GOOGLE_ADS_LEAD_KEY")
        assert (await client.post(GOOGLE_ADS_LEAD_PATH, json=payload)).status_code == 404
        monkeypatch.setenv("GOOGLE_ADS_LEAD_KEY", KEY)
        config.inbound.google_ads.enabled = False
        assert (await client.post(GOOGLE_ADS_LEAD_PATH, json=payload)).status_code == 404
        assert not dash.DB_PATH.exists()
