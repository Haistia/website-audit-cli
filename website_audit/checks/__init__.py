"""Check registry. Order matters only for the report: cheap, single-request checks first."""
from __future__ import annotations

from . import agents, headers, markdown, onpage, opengraph, redirects, robots, sitemap, wellknown

ALL = {m.NAME: m for m in (robots, onpage, headers, opengraph, wellknown, markdown, agents, sitemap, redirects)}

DESCRIPTIONS = {
    "robots": "robots.txt rules for search engines and AI crawlers, sitemap declarations",
    "onpage": "indexability, title, meta description, heading outline, JSON-LD",
    "headers": "HSTS, nosniff, framing, Referrer-Policy, CSP, version disclosure",
    "opengraph": "link preview tags, og:image availability, size and alt text",
    "wellknown": "security.txt (RFC 9116) and llms.txt",
    "markdown": "Accept: text/markdown negotiation, q-values and Vary",
    "agents": "home page status for crawler user agents compared with a browser",
    "sitemap": "listed URLs answer 200, are indexable and self-canonical",
    "redirects": "redirect variants keep gclid/utm parameters",
}
