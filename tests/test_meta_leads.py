import asyncio
from datetime import datetime, timezone
from types import SimpleNamespace

import httpx
import pytest

from sellbird.config import InboundConfig, MetaLeadConfig
from sellbird.integrations import meta_leads
from tests.test_outbox_native import FakeProvider, make_handler, state  # noqa: F401


@pytest.mark.asyncio
async def test_meta_import_preserves_attribution_and_waits_for_approval(state, monkeypatch):  # noqa: F811
    now = 1796688000
    clock = SimpleNamespace(time=lambda: now)
    monkeypatch.setattr(meta_leads, "time", clock)
    provider = FakeProvider()
    handler = make_handler(state, provider)
    settings = MetaLeadConfig(form_ids=["123"], answer_fields=["service"])
    handler.config.inbound = InboundConfig(meta=settings, answers_wait_for_approval=False)
    handler.config.channels = SimpleNamespace(email=SimpleNamespace(provider="smtp", require_approval=False))
    submission = {
        "id": "1001", "form_id": "123", "platform": "ig", "ad_id": "32", "campaign_id": "33",
        "created_time": datetime.fromtimestamp(now - 60, timezone.utc).isoformat(),
        "field_data": [
            {"name": "full_name", "values": ["Pat Example"]},
            {"name": "work_email", "values": ["pat@example.com"]},
            {"name": "company_name", "values": ["Example Co"]},
            {"name": "service", "values": ["Cloud review"]},
            {"name": "unused", "values": ["Should not be imported"]},
        ],
    }

    def graph(request):
        assert request.url.host == "graph.facebook.com"
        assert request.url.path == "/v23.0/123/leads"
        assert request.headers["Authorization"] == "Bearer test-token"
        assert "test-token" not in str(request.url)
        if request.url.params.get("after") == "cursor-2":
            return httpx.Response(200, json={"data": [submission]})
        return httpx.Response(200, json={"data": [], "paging": {
            "next": "https://example.invalid/never-follow", "cursors": {"after": "cursor-2"},
        }})

    async with httpx.AsyncClient(transport=httpx.MockTransport(graph)) as client:
        assert await meta_leads.check(state, handler.config, "test-token", client=client) == {}
        first = await meta_leads.check(state, handler.config, "test-token", client=client, manual=True)
        assert first == {"added": 1, "duplicates": 0, "unreadable": 0, "problems": []}
        [entry] = await state.get_leads()
        assert (entry["source"], entry["via"], entry["email"]) == ("meta", "meta_api", "pat@example.com")
        assert entry["fields"]["Meta platform"] == "Instagram"
        assert entry["fields"]["Meta campaign ID"] == "33"
        assert entry["fields"]["Form: service"] == "Cloud review"
        assert "unused" not in entry["fields"]
        person = await state.person_record(entry["prospect_id"])
        assert person["person"]["lead_source"] == "meta"

        assert await handler._draft_lead_answers() == 1
        [answered] = await state.get_leads()
        assert answered["answer_status"] == "pending_review"
        assert provider.sent == []

        now += 180
        second = await meta_leads.check(state, handler.config, "test-token", client=client, manual=True)
        assert second == {"added": 0, "duplicates": 1, "unreadable": 0, "problems": []}
        [after_retry] = await state.get_leads()
        assert after_retry["id"] == answered["id"]
        assert after_retry["answer_status"] == "pending_review"
        assert await handler._draft_lead_answers() == 0


@pytest.mark.asyncio
async def test_meta_check_serializes_a_concurrent_manual_run_and_sanitizes_errors(state):  # noqa: F811
    config = SimpleNamespace(inbound=InboundConfig(meta=MetaLeadConfig(form_ids=["123"])))
    requests = []

    def denied(request):
        requests.append(request)
        return httpx.Response(403, json={"error": {"message": "private diagnostic"}})

    async with httpx.AsyncClient(transport=httpx.MockTransport(denied)) as client:
        results = await asyncio.gather(*[
            meta_leads.check(state, config, "test-token", client=client, manual=True) for _ in range(2)
        ])
    assert len(requests) == 1
    assert {problem for report in results for problem in report["problems"]} == {
        "Form 123: Meta returned HTTP 403.", "A Meta check ran recently. Try again in a few minutes.",
    }
    assert await state.get_leads() == []
