"""Spanish cloud emails and the Ecuador LOPDP footer. No mail is sent."""

import os
import tempfile
from datetime import datetime, timedelta, timezone

import pytest
import pytest_asyncio

from sellbird.agents.handler import _opt_out_reason
from sellbird.agents.sender import Sender
from sellbird.agents.writer import Writer
from sellbird.config import EnvConfig, compliance_footer_lines, load_config
from sellbird.email_style import style_problems
from sellbird.gate import pre_send_check
from sellbird.lopdp import corporate_block, is_free_mail
from sellbird.models.prospect import Prospect
from sellbird.spanish_outreach import ANGLES, cloud_angle, follow_up, sample_email, uses_spanish
from sellbird.state import StateManager


@pytest_asyncio.fixture
async def state():
    with tempfile.TemporaryDirectory() as tmp:
        sm = StateManager(os.path.join(tmp, "test.db"))
        await sm.init_db()
        yield sm


def test_ecuador_campaign_is_spanish_and_angles_follow_the_signals():
    config = load_config("examples/ecuador-cloud.yaml")
    assert uses_spanish(config)
    assert cloud_angle({"NO_CLOUD": 1}) == "no_cloud"
    assert cloud_angle({"ON_AWS": 1}) == "aws"
    assert cloud_angle({"ON_AZURE": 1}) == "azure"
    assert cloud_angle({"ON_GCP": 1}) == "gcp"
    assert cloud_angle({"ON_DATADOG": 1, "ON_AWS": 1}) == "datadog"
    assert cloud_angle({"ON_AWS": 1, "ON_AZURE": 1}) == "multicloud"
    assert cloud_angle({}) == "generic"
    assert config.channels.email.require_approval is True


@pytest.mark.parametrize("angle", [a for a in ANGLES])
def test_each_cloud_angle_has_a_short_usted_email(angle):
    mail = sample_email(angle)
    text = mail["subject"] + "\n" + mail["body"]
    assert "usted" in text or "Le parece" in text or "con usted" in text
    assert "tu " not in text.lower()
    assert "!" not in text
    assert "20 minutos" in mail["body"]
    assert style_problems(mail["subject"], mail["body"], names=("Ana", "Luis", "Andes Hosting", "Nubelar", "Alex")) == []
    later = follow_up(angle, 3)
    assert "20 minutos" in later
    assert style_problems("cierre", later, step=3, last=True,
                          names=("Ana", "Nubelar")) == []


def test_lopdp_footer_names_the_sender_the_source_and_baja():
    config = load_config("examples/ecuador-cloud.yaml")
    person = Prospect(
        first_name="Ana", last_name="Mora", title="Gerente de TI",
        email="ana@andes-hosting.example", email_status="verified",
        data_origin="apollo", data_origin_at="2026-12-01",
    )
    footer = "\n".join(compliance_footer_lines(config, person))
    assert "Nubelar SAS" in footer
    assert "Quito" in footer
    assert "apollo" in footer and "2026-12-01" in footer
    assert "interes legitimo" in footer
    assert "responda BAJA" in footer
    assert "https://nubelar.example/baja" in footer
    # The notice is one link, so it still fits the cold-email link cap.
    body = sample_email("no_cloud")["body"] + "\n\n" + footer
    gate = pre_send_check(
        person.email, sample_email("no_cloud")["subject"], body,
        prospect=person, kind="sequence",
        postal_address=config.compliance.postal_address,
    )
    assert gate, gate.reasons


def test_english_campaign_does_not_use_the_spanish_prompt():
    config = load_config()
    assert not uses_spanish(config)
    seen = {}

    class Brain:
        def load_prompt(self, name, **kw):
            seen["name"] = name
            return "ok"
        def load_skills_for_agent(self, agent):
            return ""

    writer = Writer(Brain(), None, config)
    assert writer._base_prompt("") == "ok"
    assert seen["name"] == "writer"
    assert writer._language_block("aws") == ""


def test_spanish_campaign_loads_the_spanish_prompt_and_the_aws_angle():
    config = load_config("examples/ecuador-cloud.yaml")
    seen = {}

    class Brain:
        def load_prompt(self, name, **kw):
            seen["name"] = name
            seen["angle"] = kw.get("cloud_angle")
            return name
        def load_skills_for_agent(self, agent):
            return ""

    writer = Writer(Brain(), None, config)
    assert writer._base_prompt("aws") == "writer_es"
    assert seen["name"] == "writer_es"
    assert "AWS" in seen["angle"]
    block = writer._language_block("no_cloud")
    assert "usted" in block and "20 minutos" in block


def test_baja_is_an_opt_out_and_personal_mail_is_refused():
    assert _opt_out_reason("BAJA", "BAJA")
    assert _opt_out_reason("Por favor denme de baja", "Por favor denme de baja")
    assert is_free_mail("person@gmail.com")
    assert not is_free_mail("ana@andes-hosting.example")
    assert corporate_block("person@gmail.com", "CIO")
    assert corporate_block("ana@andes-hosting.example", "")
    assert corporate_block("ana@andes-hosting.example", "Gerente de TI") == ""


@pytest.mark.asyncio
async def test_opt_out_suppression_blocks_a_later_send(state):
    config = load_config("examples/ecuador-cloud.yaml")
    await state.add_suppression("address", "ana@andes-hosting.example", "opted_out", source="reply")
    person = Prospect(
        first_name="Ana", last_name="Mora", title="Gerente de TI",
        email="ana@andes-hosting.example", email_status="verified", company="Andes Hosting",
    )
    person.id = await state.add_prospect(person)
    sender = Sender(None, state, config, EnvConfig())
    blocked = await sender._blocked(
        {"to_email": person.email, "kind": "sequence", "subject": "costos en aws",
         "body": "Estimada Ana,\n\nLe parece una llamada de 20 minutos?",
         "step": 1, "approved_by": "you"},
        person, False)
    assert blocked[0] == "cancelled"
    assert "suppressed" in blocked[1]


@pytest.mark.asyncio
async def test_corporate_only_blocks_gmail_and_a_missing_title(state):
    config = load_config("examples/ecuador-cloud.yaml")
    sender = Sender(None, state, config, EnvConfig())
    gmail = Prospect(
        first_name="Ana", last_name="Mora", title="CIO",
        email="ana@gmail.com", email_status="verified",
    )
    gmail.id = await state.add_prospect(gmail)
    blocked = await sender._blocked(
        {"to_email": gmail.email, "kind": "sequence", "subject": "hola",
         "body": "Estimada Ana,\n\nLe parece una llamada de 20 minutos?",
         "step": 1, "approved_by": "you"},
        gmail, False)
    assert blocked[0] == "cancelled"
    assert "personal mailbox" in blocked[1]
    roleless = Prospect(
        first_name="Ana", last_name="Mora", title="",
        email="ana@andes-hosting.example", email_status="verified",
    )
    # A contact with no title is not valid to store as a person, so the
    # block is checked on the object the sender would see.
    reason = await sender._blocked(
        {"to_email": roleless.email, "kind": "sequence", "subject": "hola",
         "body": "Estimada Ana,\n\nLe parece una llamada de 20 minutos?",
         "step": 1, "approved_by": "you"},
        roleless, False)
    assert reason[0] == "cancelled"
    assert "role" in reason[1]


@pytest.mark.asyncio
async def test_origin_is_recorded_and_old_unengaged_contacts_are_purged(state):
    old = Prospect(
        first_name="Ana", last_name="Mora", title="CIO",
        email="ana@andes-hosting.example", email_status="verified",
        source="apollo", company="Andes Hosting",
        created_at=datetime.now(timezone.utc).replace(tzinfo=None) - timedelta(days=400),
    )
    recent = Prospect(
        first_name="Luis", last_name="Paz", title="CTO",
        email="luis@andes-hosting.example", email_status="verified",
        source="apollo", company="Andes Hosting",
    )
    opted = Prospect(
        first_name="Rosa", last_name="Vega", title="Gerente de TI",
        email="rosa@andes-hosting.example", email_status="verified",
        source="apollo", status="opted_out", company="Andes Hosting",
        created_at=datetime.now(timezone.utc).replace(tzinfo=None) - timedelta(days=400),
    )
    old_id = await state.add_prospect(old)
    recent_id = await state.add_prospect(recent)
    opted_id = await state.add_prospect(opted)
    stored = await state.get_prospect(old_id)
    assert stored.data_origin == "apollo"
    assert stored.data_origin_at
    removed = await state.purge_unengaged(365)
    assert removed == 1
    assert await state.get_prospect(old_id) is None
    assert await state.get_prospect(recent_id) is not None
    assert await state.get_prospect(opted_id) is not None
