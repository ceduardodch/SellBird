"""Tech-stack detection — what tools a company's website reveals.

A curated subset of Wappalyzer-style fingerprints matched against HTML
Sellbird already downloads while researching a company. Zero extra network
requests, zero dependencies. Knowing a prospect runs Shopify / HubSpot /
Intercom (or conspicuously lacks something) is a concrete, verifiable
personalization hook — the kind that actually earns replies.

Patterns are intentionally conservative: match distinctive script hosts,
cookie names, or generator tags — not generic words — so false positives
stay rare.
"""

import re

# name -> list of regexes; any match counts. Compiled lazily, matched
# case-insensitively against the raw HTML.
FINGERPRINTS: dict[str, list[str]] = {
    # CMS / site builders
    "WordPress": [r"wp-content/", r"wp-includes/", r'<meta name="generator" content="WordPress'],
    "Shopify": [r"cdn\.shopify\.com", r"myshopify\.com"],
    "Wix": [r"static\.parastorage\.com", r"wix\.com/website-builder"],
    "Squarespace": [r"static1\.squarespace\.com", r'<!-- This is Squarespace'],
    "Webflow": [r"assets\.website-files\.com", r'data-wf-domain'],
    "Framer": [r"framerusercontent\.com"],
    "Drupal": [r'<meta name="generator" content="Drupal', r"sites/default/files"],
    "Ghost": [r'<meta name="generator" content="Ghost'],
    "Next.js": [r"/_next/static/"],
    "Gatsby": [r"/page-data/app-data\.json", r"id=\"___gatsby\""],

    # Analytics / tracking
    "Google Analytics": [r"googletagmanager\.com/gtag", r"google-analytics\.com/analytics\.js"],
    "Google Tag Manager": [r"googletagmanager\.com/gtm\.js"],
    "Segment": [r"cdn\.segment\.com/analytics\.js"],
    "Mixpanel": [r"cdn\.mxpnl\.com"],
    "Hotjar": [r"static\.hotjar\.com"],
    "Plausible": [r"plausible\.io/js"],
    "Meta Pixel": [r"connect\.facebook\.net/[^\"']*fbevents\.js"],

    # Marketing / CRM
    "HubSpot": [r"js\.hs-scripts\.com", r"js\.hsforms\.net", r"hubspot\.com/api"],
    "Marketo": [r"munchkin\.marketo\.net"],
    "Mailchimp": [r"chimpstatic\.com", r"list-manage\.com/subscribe"],
    "Klaviyo": [r"static\.klaviyo\.com"],
    "ActiveCampaign": [r"trackcmp\.net"],
    "Salesforce": [r"force\.com", r"salesforce\.com/embeddedservice"],

    # Chat / support
    "Intercom": [r"widget\.intercom\.io", r"js\.intercomcdn\.com"],
    "Drift": [r"js\.driftt\.com"],
    "Zendesk": [r"static\.zdassets\.com", r"zendesk\.com/embeddable"],
    "Crisp": [r"client\.crisp\.chat"],
    "Tidio": [r"code\.tidio\.co"],
    "LiveChat": [r"cdn\.livechatinc\.com"],

    # Scheduling / payments
    "Calendly": [r"assets\.calendly\.com", r"calendly\.com/[\w\-]+/"],
    "Stripe": [r"js\.stripe\.com"],
    "Typeform": [r"embed\.typeform\.com"],

    # E-commerce (non-Shopify)
    "WooCommerce": [r"woocommerce", r"wc-ajax"],
    "BigCommerce": [r"cdn\d*\.bigcommerce\.com"],

    # Hosting/infra hints
    "Cloudflare": [r"/cdn-cgi/"],
    "Vercel": [r"vercel\.app", r"x-vercel"],

    # Cloud hosts. Hostnames and agent snippets only: the word "aws" or a
    # link to azure.com docs is not evidence the site runs there. Fonts and
    # Maps (fonts.googleapis.com, maps.googleapis.com) are not Google Cloud.
    "AWS": [
        r"cloudfront\.net",
        r"\.amazonaws\.com",
        r"\.s3[.-][a-z0-9-]+\.amazonaws\.com",
    ],
    "Azure": [
        r"azurefd\.net",
        r"azureedge\.net",
        r"azurewebsites\.net",
        r"blob\.core\.windows\.net",
        r"azurestaticapps\.net",
        r"trafficmanager\.net",
    ],
    "Google Cloud": [
        r"storage\.googleapis\.com",
        r"firebasestorage\.googleapis\.com",
        r"\.appspot\.com",
        r"\.run\.app",
        r"cloudfunctions\.net",
        r"firebaseio\.com",
    ],
    "Datadog": [
        r"datadoghq\.com",
        r"datadoghq-browser-agent",
        r"\bDD_RUM\b",
        r"browser-intake-datadoghq",
    ],
}

# Response headers of the page itself (not a third-party script). ELB/ALB
# and Front Door announce themselves here even when the HTML is quiet.
HEADER_FINGERPRINTS: dict[str, list[str]] = {
    "AWS": [
        r"(?im)^x-amzn-",
        r"(?im)^x-amz-",
        r"(?im)^x-cache:.*cloudfront",
        r"(?im)^via:.*(cloudfront|awselb)",
        r"(?im)^server:.*(awselb|amazons3)",
    ],
    "Azure": [
        r"(?im)^x-azure-ref:",
        r"(?im)^x-azure-requestchain:",
    ],
    "Google Cloud": [
        r"(?im)^x-goog-",
        r"(?im)^x-cloud-trace-context:",
        r"(?im)^x-guploader-uploadid:",
    ],
}

CLOUD_VENDORS = ("AWS", "Azure", "Google Cloud", "Datadog")

_compiled: dict[str, list[re.Pattern]] | None = None
_header_compiled: dict[str, list[re.Pattern]] | None = None


def _get_compiled() -> dict[str, list[re.Pattern]]:
    global _compiled
    if _compiled is None:
        _compiled = {
            name: [re.compile(p, re.IGNORECASE) for p in patterns]
            for name, patterns in FINGERPRINTS.items()
        }
    return _compiled


def _get_header_compiled() -> dict[str, list[re.Pattern]]:
    global _header_compiled
    if _header_compiled is None:
        _header_compiled = {
            name: [re.compile(p) for p in patterns]
            for name, patterns in HEADER_FINGERPRINTS.items()
        }
    return _header_compiled


def _header_blob(headers) -> str:
    if not headers:
        return ""
    lines = []
    for key, value in headers.items():
        lines.append(f"{key}: {value}")
    return "\n".join(lines)


def detect_tech(html: str, headers=None, max_bytes: int = 300_000) -> list[str]:
    """Return the tools detectable in a page, alphabetized.

    ``headers`` is the homepage response headers. AWS load balancers and
    Azure Front Door often show up there and nowhere in the HTML.
    """
    sample = (html or "")[:max_bytes]
    blob = _header_blob(headers)
    found = []
    if sample:
        for name, patterns in _get_compiled().items():
            if any(p.search(sample) for p in patterns):
                found.append(name)
    if blob:
        have = set(found)
        for name, patterns in _get_header_compiled().items():
            if name not in have and any(p.search(blob) for p in patterns):
                found.append(name)
    return sorted(found)


def cloud_vendors(html: str, headers=None) -> list[str]:
    """AWS, Azure, Google Cloud and Datadog, in that order, when detected."""
    found = set(detect_tech(html, headers))
    return [name for name in CLOUD_VENDORS if name in found]
