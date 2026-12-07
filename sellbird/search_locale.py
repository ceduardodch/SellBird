"""Search language and country for discovery and Scout.

Blank ``icp.language`` and ``icp.country`` stay English with no country hint,
which is what a United States campaign already did. A campaign whose geography
is Ecuador (the country, or a mainland city such as Quito) infers Spanish and
EC unless the config says otherwise.
"""

from __future__ import annotations

from dataclasses import dataclass

# Mainland cities a campaign is likely to name without also writing "Ecuador".
# Galápagos is a different time zone and is not inferred from these names.
_ECUADOR_CITIES = frozenset({
    "quito", "guayaquil", "cuenca", "ambato", "manta", "loja", "esmeraldas",
    "riobamba", "ibarra", "quevedo", "machala", "portoviejo", "santo domingo",
    "latacunga", "tulcan", "babahoyo",
})
_ECUADOR_COUNTRY = frozenset({"ecuador", "ec"})

# DataForSEO location codes (Google Ads geotargets) when a search has no city.
COUNTRY_LOCATION_CODES = {
    "US": 2840,
    "EC": 2218,
    "ES": 2724,
    "MX": 2484,
    "CO": 2170,
    "PE": 2604,
    "CL": 2152,
    "AR": 2032,
}
COUNTRY_NAMES = {
    "EC": "Ecuador",
    "US": "United States",
    "ES": "Spain",
    "MX": "Mexico",
    "CO": "Colombia",
    "PE": "Peru",
    "CL": "Chile",
    "AR": "Argentina",
}


@dataclass(frozen=True)
class SearchLocale:
    language: str = "en"   # two-letter, lowercase
    country: str = ""      # two-letter, uppercase, or ""


def _parts(place: str) -> list[str]:
    return [p.strip().lower() for p in (place or "").split(",") if p.strip()]


def targets_ecuador(places, country: str = "") -> bool:
    """True when the campaign is aimed at Ecuador, not at a US state code."""
    if (country or "").strip().upper() in ("EC", "ECUADOR"):
        return True
    for place in places or []:
        parts = _parts(str(place))
        if not parts:
            continue
        if any(p in _ECUADOR_COUNTRY for p in parts):
            return True
        # A bare city ("Quito"), not the trailing region of "Denver, CO".
        if len(parts) == 1 and parts[0] in _ECUADOR_CITIES:
            return True
    return False


def search_locale(config) -> SearchLocale:
    """Language and country for this config. Explicit fields win over inference."""
    icp = getattr(config, "icp", None)
    language = (getattr(icp, "language", "") or "").strip().lower()
    country = (getattr(icp, "country", "") or "").strip().upper()
    places = list(getattr(icp, "geography", None) or [])
    ecuador = targets_ecuador(places, country)
    if not language:
        language = "es" if ecuador else "en"
    if not country and ecuador:
        country = "EC"
    return SearchLocale(language=language or "en", country=country)


def suggested_timezone(places, country: str = "") -> str:
    """Quiet-hours zone to offer. Ecuador mainland is one zone; everyone else
    keeps the historical New York default."""
    if targets_ecuador(places, country):
        return "America/Guayaquil"
    return "America/New_York"


def directory_queries(industries, geography, locale: SearchLocale) -> list[str]:
    """Scout's directory searches. Spanish when the campaign's language is es."""
    place = next((str(g).strip() for g in (geography or []) if str(g).strip()), "")
    out = []
    for industry in list(industries or [])[:2]:
        industry = str(industry).strip()
        if not industry:
            continue
        if locale.language == "es":
            where = f" {place}" if place else ""
            out.extend([
                f'site:g2.com/categories "{industry}"',
                f'site:clutch.co "{industry}" empresas',
                f'"{industry}" directorio de empresas{where}',
            ])
        else:
            out.extend([
                f'site:g2.com/categories "{industry}"',
                f'site:clutch.co "{industry}" companies',
                f'"{industry}" company directory list',
            ])
    return out
