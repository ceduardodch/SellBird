"""Ecuador LOPDP extras for cold email: footer, corporate contacts, retention.

Off unless ``compliance.lopdp.enabled`` is true. Nothing here approves or
sends mail. The existing outbox still waits for a person.
"""

from __future__ import annotations

# Consumer mailbox providers. A corporate address is any other domain.
# Role mail on the company's own domain (info@, gerencia@) still needs a title.
FREE_MAIL_DOMAINS = frozenset({
    "gmail.com", "googlemail.com", "hotmail.com", "outlook.com", "live.com",
    "msn.com", "yahoo.com", "yahoo.es", "ymail.com", "icloud.com", "me.com",
    "mac.com", "proton.me", "protonmail.com", "aol.com", "gmx.com", "gmx.es",
    "mail.com",
})


def lopdp_of(config):
    compliance = getattr(config, "compliance", None)
    return getattr(compliance, "lopdp", None)


def lopdp_enabled(config) -> bool:
    section = lopdp_of(config)
    return bool(getattr(section, "enabled", False))


def corporate_only(config) -> bool:
    section = lopdp_of(config)
    if not lopdp_enabled(config):
        return False
    return bool(getattr(section, "corporate_only", True))


def retention_days(config) -> int:
    section = lopdp_of(config)
    if not lopdp_enabled(config):
        return 0
    try:
        return max(0, int(getattr(section, "retention_days", 0) or 0))
    except (TypeError, ValueError):
        return 0


def is_free_mail(email: str) -> bool:
    host = (email or "").strip().lower().split("@")[-1]
    return host in FREE_MAIL_DOMAINS


def corporate_block(email: str, title: str, *, company_inbox: bool = False) -> str:
    """Why this cold recipient is not a corporate role contact, or ""."""
    if company_inbox or not (title or "").strip():
        return "not a named role contact"
    if is_free_mail(email):
        return "personal mailbox, corporate contacts only"
    return ""


def footer_lines(config, prospect=None) -> list[str]:
    """Spanish notice added under the postal address and the opt-out line.

    Identifies the sender, where the contact data came from, the legitimate
    interest basis, and how to opt out. A link, if configured, is its own
    line so the opt-out sentence itself stays free of links.
    """
    section = lopdp_of(config)
    if not lopdp_enabled(config) or section is None:
        return []
    persona = getattr(config, "persona", None)
    legal = (getattr(section, "legal_name", "") or "").strip()
    if not legal:
        legal = (getattr(persona, "company", "") or "").strip()
    city = (getattr(section, "city", "") or "").strip()
    tax_id = (getattr(section, "tax_id", "") or "").strip()
    who = legal or "El remitente"
    if city:
        who = f"{who}, {city}"
    if tax_id:
        who = f"{who}. RUC {tax_id}"
    source = (getattr(section, "data_source", "") or "").strip()
    origin = ""
    when = ""
    if prospect is not None:
        origin = (getattr(prospect, "data_origin", "") or "").strip()
        when = (getattr(prospect, "data_origin_at", "") or "").strip()[:10]
    if origin and when:
        obtained = f"{source or 'un proveedor de datos B2B'} ({origin}, {when})"
    elif origin:
        obtained = f"{source or 'un proveedor de datos B2B'} ({origin})"
    else:
        obtained = source or "fuentes profesionales de acceso corporativo"
    basis = (getattr(section, "basis", "") or "").strip() or (
        "el interes legitimo de escribirle por su cargo sobre servicios de nube"
    )
    lines = [
        who + ".",
        (
            "Tratamos su nombre, cargo y correo corporativo, obtenidos de "
            f"{obtained}, con base en {basis}. Ley Organica de Proteccion de Datos Personales."
        ),
    ]
    url = (getattr(section, "opt_out_url", "") or "").strip()
    if url:
        lines.append(url)
    return lines
