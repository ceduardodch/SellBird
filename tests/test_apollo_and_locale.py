"""Apollo discovery, Ecuador search locale, and the example quiet-hours zone.

HTTP is mocked. No test uses a real Apollo key.
"""

import json
import os
import tempfile
from types import SimpleNamespace

import httpx
import pytest
import pytest_asyncio

from sellbird.collectors import discover as D
from sellbird.config import EnvConfig, load_config
from sellbird.integrations import apollo
from sellbird.integrations.tech_detect import cloud_vendors, detect_tech
from sellbird.search_locale import directory_queries, search_locale, suggested_timezone
from sellbird.signals import SIGNAL_CATALOG, seed_signal_catalog
from sellbird.state import StateManager


@pytest_asyncio.fixture
async def state():
    with tempfile.TemporaryDirectory() as tmp:
        sm = StateManager(os.path.join(tmp, "test.db"))
        await sm.init_db()
        await seed_signal_catalog(sm)
        for sig in SIGNAL_CATALOG:
            await sm.set_signal_status(sig["code"], "confirmed")
        yield sm


def _config(**icp):
    base = {
        "industries": ["software"],
        "company_size": "50-500 employees",
        "titles": ["CIO", "Gerente de TI"],
        "geography": ["United States"],
        "language": "",
        "country": "",
    }
    base.update(icp)
    return SimpleNamespace(icp=SimpleNamespace(**base), product=SimpleNamespace(name="Nubelar"))


def test_united_states_stays_english():
    locale = search_locale(_config())
    assert locale.language == "en"
    assert locale.country == ""
    assert suggested_timezone(["United States"]) == "America/New_York"
    assert directory_queries(["software"], ["United States"], locale) == [
        'site:g2.com/categories "software"',
        'site:clutch.co "software" companies',
        '"software" company directory list',
    ]


def test_ecuador_infers_spanish_and_guayaquil():
    locale = search_locale(_config(geography=["Quito, Ecuador", "Guayaquil, Ecuador"]))
    assert locale.language == "es"
    assert locale.country == "EC"
    assert suggested_timezone(["Quito"], "") == "America/Guayaquil"
    # "Denver, CO" is Colorado, not Colombia and not Ecuador.
    assert search_locale(_config(geography=["Denver, CO"])).country == ""
    explicit = search_locale(_config(
        geography=["Quito, Ecuador"], language="en", country=""))
    assert explicit.language == "en" and explicit.country == "EC"


def test_spanish_directory_queries_name_the_place():
    locale = search_locale(_config(geography=["Quito, Ecuador"]))
    queries = directory_queries(["software"], ["Quito, Ecuador"], locale)
    assert '"software" directorio de empresas Quito, Ecuador' in queries
    assert "company directory list" not in " ".join(queries)


def test_employee_ranges_overlap_apollo_buckets():
    assert apollo.employee_ranges("50-500 employees") == [
        "21,50", "51,100", "101,200", "201,500"]
    assert apollo.employee_ranges("mid-market") == []


def test_email_status_maps_into_sellbird():
    assert apollo.map_email_status("verified", "a@example.com") == "verified"
    assert apollo.map_email_status("likely to engage", "a@example.com") == "risky"
    assert apollo.map_email_status("unverified", "a@example.com") == "guess"
    assert apollo.map_email_status("unavailable", "") == "invalid"
    assert apollo.map_email_status("", "email_not_unlocked@example.com") == "guess"
    assert apollo.person_record({
        "first_name": "Ana", "last_name": "Mora", "title": "Gerente de TI",
        "email": "ana.mora@andes-hosting.example", "email_status": "verified",
    })["email_status"] == "verified"
    assert apollo.person_record({"first_name": "Ana", "title": "CIO"}) is None


COMPANY = {
    "organizations": [{
        "id": "org1",
        "name": "Andes Hosting",
        "primary_domain": "andes-hosting.example",
        "website_url": "https://andes-hosting.example",
        "estimated_num_employees": 120,
        "industry": "information technology",
        "city": "Quito",
        "country": "Ecuador",
    }],
}
PEOPLE = {"people": [
    {"id": "p1", "first_name": "Ana", "title": "Gerente de TI"},
    {"id": "p2", "first_name": "Luis", "title": "CTO"},
]}
MATCH = {"status_code": None, "matches": [{
    "id": "p1",
    "first_name": "Ana",
    "last_name": "Mora",
    "title": "Gerente de TI",
    "email": "ana.mora@andes-hosting.example",
    "email_status": "verified",
    "linkedin_url": "https://www.linkedin.com/in/example-ana-mora",
    "seniority": "manager",
}], "credits_consumed": 1}


def _query():
    return D.DiscoveryQuery(
        term="software", location="Quito, Ecuador", limit=5,
        language="es", country="EC",
        titles=("CIO", "Gerente de TI"),
        employee_ranges=("51,100", "101,200", "201,500"),
    )


def _transport(handler):
    return httpx.MockTransport(handler)


@pytest.mark.asyncio
async def test_apollo_fetch_stores_verified_email_and_headcount():
    seen = []

    def handler(request: httpx.Request):
        seen.append((request.url.path, json.loads(request.content)))
        if request.url.path.endswith("/mixed_companies/search"):
            return httpx.Response(200, json=COMPANY)
        if request.url.path.endswith("/api_search"):
            return httpx.Response(200, json=PEOPLE)
        if request.url.path.endswith("/bulk_match"):
            return httpx.Response(200, json=MATCH)
        return httpx.Response(404, json={})

    provider = D.Apollo()
    provider.remaining_budget = 5
    async with httpx.AsyncClient(transport=_transport(handler)) as client:
        found = await provider.fetch(client, {"apollo_api_key": "fixture"}, _query())

    company_body = seen[0][1]
    assert company_body["organization_locations"] == ["Quito, Ecuador"]
    assert company_body["q_organization_keyword_tags"] == ["software"]
    assert "51,100" in company_body["organization_num_employees_ranges"]
    assert company_body["per_page"] == 5
    assert seen[1][1]["person_titles"] == ["CIO", "Gerente de TI"]
    assert seen[1][1]["organization_ids"] == ["org1"]
    assert seen[2][1]["reveal_personal_emails"] is False
    assert seen[2][1]["reveal_phone_number"] is False
    assert seen[2][1]["details"] == [{"id": "p1"}, {"id": "p2"}]

    assert len(found) == 1
    biz = found[0]
    assert biz.domain == "andes-hosting.example"
    assert biz.employee_count == 120
    assert biz.external_id == "apollo:org1"
    assert biz.contacts[0]["email"] == "ana.mora@andes-hosting.example"
    assert biz.contacts[0]["email_status"] == "verified"
    # p2 had no enrichment match, so only Ana is a contact.
    assert len(biz.contacts) == 1
    # Company page (1) + the credit Apollo said the enrichment used (1).
    assert provider.last_cost == pytest.approx(0.40)


@pytest.mark.asyncio
async def test_apollo_stops_before_enriching_past_the_budget():
    def handler(request: httpx.Request):
        if request.url.path.endswith("/mixed_companies/search"):
            return httpx.Response(200, json=COMPANY)
        if request.url.path.endswith("/api_search"):
            return httpx.Response(200, json=PEOPLE)
        raise AssertionError("enrichment must not run once the cap is spent")

    provider = D.Apollo()
    # Company search is $0.20. One more credit does not fit in $0.30, so the
    # free people search is skipped and nothing is enriched.
    provider.remaining_budget = 0.30
    async with httpx.AsyncClient(transport=_transport(handler)) as client:
        found = await provider.fetch(client, {"apollo_api_key": "fixture"}, _query())
    assert found[0].contacts == []
    assert found[0].name == "Andes Hosting"
    assert provider.stop_reason.startswith("Apollo: budget")
    assert provider.last_cost == pytest.approx(0.20)


@pytest.mark.asyncio
async def test_apollo_rejected_key_stops_the_provider():
    def handler(request: httpx.Request):
        return httpx.Response(401, json={"error": "bad key"})

    provider = D.Apollo()
    provider.remaining_budget = 5
    async with httpx.AsyncClient(transport=_transport(handler)) as client:
        with pytest.raises(D.ProviderExhausted, match="API key"):
            await provider.fetch(client, {"apollo_api_key": "fixture"}, _query())


def test_apollo_is_off_without_a_key():
    provider = D.PROVIDERS["apollo"]
    assert provider.configured({}) is False
    assert provider.missing_keys({"apollo_api_key": ""}) == ["apollo_api_key"]
    assert provider.missing_keys({"apollo_api_key": "your_api_key_here"}) == ["apollo_api_key"]
    assert provider.configured({"apollo_api_key": "fixture"}) is True


def test_apollo_estimate_is_a_ceiling_the_budget_can_refuse():
    query = _query()
    # 1 company-page credit + 5 companies * 2 people, at $0.20.
    assert D.estimate_cost("apollo", [query]) == pytest.approx(0.20 * (1 + 5 * 2))
    bare = D.DiscoveryQuery(term="software", location="Quito", titles=())
    assert D.estimate_cost("apollo", [bare]) == pytest.approx(0.20)


@pytest.mark.asyncio
async def test_apollo_run_writes_the_prospect_and_headcount(state, monkeypatch):
    def handler(request: httpx.Request):
        if request.url.path.endswith("/mixed_companies/search"):
            return httpx.Response(200, json=COMPANY)
        if request.url.path.endswith("/api_search"):
            return httpx.Response(200, json={"people": [PEOPLE["people"][0]]})
        if request.url.path.endswith("/bulk_match"):
            return httpx.Response(200, json=MATCH)
        return httpx.Response(404, json={})

    transport = httpx.MockTransport(handler)
    real = httpx.AsyncClient

    def client(*args, **kwargs):
        kwargs["transport"] = transport
        return real(*args, **kwargs)

    monkeypatch.setattr(D.httpx, "AsyncClient", client)
    monkeypatch.setattr("sellbird.config.load_env",
                        lambda: EnvConfig(apollo_api_key="fixture"))
    report = await D.run_discovery(
        state, load_config(), "apollo", [_query()], max_spend=5)
    assert report.stopped == ""
    assert report.errors == []
    assert report.new_companies == 1
    people = await state.get_prospects_by_status("new")
    assert len(people) == 1
    person = people[0]
    assert person.email == "ana.mora@andes-hosting.example"
    assert person.email_status == "verified"
    assert person.email_verified is True
    assert person.title == "Gerente de TI"
    assert person.source == "apollo"
    assert person.timezone == "America/Guayaquil"
    size, rows = await state.cohort_companies(
        [], [], ranges=[{"code": "EMPLOYEE_COUNT", "min": 100, "max": 150}])
    assert size == 1
    assert rows[0]["domain"] == "andes-hosting.example"


def test_ecuador_example_config_uses_guayaquil_and_spanish():
    config = load_config("examples/ecuador-cloud.yaml")
    assert config.usage.quiet_hours.timezone == "America/Guayaquil"
    assert config.channels.email.send_window.start == "08:00"
    assert config.channels.email.send_window.end == "17:00"
    assert config.icp.language == "es" and config.icp.country == "EC"
    queries = D.build_queries(config, limit=2)
    assert {q.location for q in queries} == {
        "Quito, Ecuador", "Guayaquil, Ecuador", "Cuenca, Ecuador"}
    assert all(q.language == "es" and q.country == "EC" for q in queries)
    assert "Gerente de TI" in queries[0].titles


@pytest.mark.asyncio
async def test_dataforseo_and_serper_use_the_query_language():
    captured = {}

    def handler(request: httpx.Request):
        captured["url"] = str(request.url)
        captured["body"] = json.loads(request.content)
        url = str(request.url)
        if "dataforseo" in url:
            return httpx.Response(200, json={
                "status_code": 20000, "cost": 0.002,
                "tasks": [{"status_code": 20000, "result": [{"items": []}]}],
            })
        if "scavio" in url:
            return httpx.Response(200, json={"local_results": [], "credits_used": 1})
        return httpx.Response(200, json={"organic": []})

    query = _query()
    async with httpx.AsyncClient(transport=_transport(handler)) as client:
        await D.DataForSEOSerp().fetch(
            client, {"dataforseo_login": "u", "dataforseo_password": "p"}, query)
        task = captured["body"][0]
        assert task["language_code"] == "es"
        assert task["location_name"] == "Quito,Ecuador"
        await D.DataForSEOMaps().fetch(
            client, {"dataforseo_login": "u", "dataforseo_password": "p"}, query)
        assert captured["body"][0]["language_code"] == "es"
        await D.Serper().fetch(client, {"serper_api_key": "fixture"}, query)
        assert captured["body"]["hl"] == "es"
        assert captured["body"]["gl"] == "ec"
        assert captured["body"]["location"] == "Quito, Ecuador"
        await D.ScavioMaps().fetch(client, {"scavio_api_key": "k"}, query)
        assert captured["body"]["hl"] == "es"
        assert captured["body"]["gl"] == "ec"


def test_cloud_fingerprints_and_headers():
    html = """
    <script src="https://d111111.cloudfront.net/app.js"></script>
    <img src="https://assets.example.s3.amazonaws.com/a.png">
    <script src="https://cdn.example.azurefd.net/lib.js"></script>
    <script src="https://cdn.example.blob.core.windows.net/x"></script>
    <script src="https://storage.googleapis.com/bucket/app.js"></script>
    <script src="https://www.datadoghq-browser-agent.com/datadog-rum.js"></script>
    """
    found = set(cloud_vendors(html))
    assert found == {"AWS", "Azure", "Google Cloud", "Datadog"}
    assert "AWS" in detect_tech(html)
    # A site-builder asset host and a docs mention are not a cloud host.
    plain = '<script src="https://d1.awsstatic.com/builder.js"></script><p>we use AWS and Azure</p>'
    assert cloud_vendors(plain) == []
    fonts = '<link href="https://fonts.googleapis.com/css?family=Inter">'
    assert cloud_vendors(fonts) == []
    headers = {"x-amzn-trace-id": "Root=1-abcdef", "x-azure-ref": "abc"}
    assert cloud_vendors("<html></html>", headers) == ["AWS", "Azure"]
    assert cloud_vendors("", {}) == []


@pytest.mark.asyncio
async def test_profile_records_aws_and_no_cloud(state):
    from sellbird.collectors.profile import ProfileCollector
    from sellbird.models.company import Company

    cid = await state.add_company(Company(name="Andes Hosting", domain="andes-hosting.example"))
    empty = await state.add_company(Company(name="Quiet Co", domain="quiet.example"))
    pages = {
        "andes-hosting.example": '<script src="https://d111.cloudfront.net/app.js"></script>',
        "quiet.example": "<html><body><h1>Quiet Co</h1></body></html>",
    }

    async def fake_resolve(self, domain):
        self.page_headers = {}
        return f"https://{domain}", pages[domain]

    async def fake_first(self, site, paths):
        return "", ""

    collector = ProfileCollector(state, {"ON_AWS", "NO_CLOUD", "TECH_STACK"})
    collector._resolve_site = fake_resolve.__get__(collector, ProfileCollector)
    collector._first_present = fake_first.__get__(collector, ProfileCollector)
    aws = await collector.profile_company(cid, "andes-hosting.example")
    quiet = await collector.profile_company(empty, "quiet.example")
    aws_by = {row["signal_code"]: row["value_num"] for row in aws}
    quiet_by = {row["signal_code"]: row["value_num"] for row in quiet}
    assert aws_by["ON_AWS"] == 1
    assert aws_by["NO_CLOUD"] == 0
    assert "AWS" in next(row["value_text"] for row in aws if row["signal_code"] == "TECH_STACK")
    assert quiet_by["ON_AWS"] == 0
    assert quiet_by["NO_CLOUD"] == 1
    await state.add_observations(
        [{"company_id": cid, "signal_code": row["signal_code"], "collector": "profile",
          "value_num": row["value_num"], "value_text": row.get("value_text") or ""}
         for row in aws]
        + [{"company_id": empty, "signal_code": row["signal_code"], "collector": "profile",
            "value_num": row["value_num"], "value_text": row.get("value_text") or ""}
           for row in quiet])
    assert await state.cohort(["ON_AWS"]) == [cid]
    assert await state.cohort(["NO_CLOUD"]) == [empty]


def test_english_query_does_not_add_locale_fields():
    body = D._serper_body(D.DiscoveryQuery(term="roofer", depth=10))
    assert body == {"q": "roofer", "num": 10}
    assert D._maps_locale(D.DiscoveryQuery(term="roofer")) == {}
    assert D.dataforseo_location_name("Denver, CO") == "Denver,Colorado,United States"
