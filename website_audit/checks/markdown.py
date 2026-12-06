"""Markdown content negotiation for AI agents.

Some sites return a Markdown version of a page when the client sends `Accept: text/markdown`. That is
useful for agents, but it has to respect quality values (RFC 9110, section 12.5.1): a browser-like client
that lists Markdown with a low q, or q=0, must still get HTML. A cache in front of the site must also
know that the response depends on Accept, or it can hand Markdown to the next browser.
"""
from __future__ import annotations

from ..context import Context
from ..model import FAIL, INFO, PASS, WARN, Finding

NAME = "markdown"

HTML_PREFERRED = [
    "text/html,application/xhtml+xml,text/markdown;q=0.1",
    "text/markdown;q=0, text/html",
    "text/markdown;q=0",
]


def run(ctx: Context) -> list[Finding]:
    url = ctx.root + "/"
    md = ctx.client.get(url, headers={"Accept": "text/markdown"})
    if md.status == 0:
        return [Finding(NAME, FAIL, "Home page could not be fetched", md.error, url)]
    if md.content_type != "text/markdown":
        return [Finding(NAME, INFO, "No Markdown version is offered via Accept: text/markdown",
                        f"Got {md.content_type or 'no content type'}. Optional; llms.txt is the other way to "
                        "point agents at clean text.", url)]
    out = [Finding(NAME, PASS, "Accept: text/markdown returns Markdown", url=url)]
    if "accept" not in md.header("vary").lower():
        out.append(Finding(NAME, WARN, "Markdown response has no 'Vary: Accept'",
                           "A shared cache can store the Markdown response and serve it to browsers.", url))
    if "noindex" not in md.header("x-robots-tag").lower():
        out.append(Finding(NAME, INFO, "Markdown response is not marked noindex",
                           "If a crawler ever indexes it, it competes with the HTML page.", url))
    wrong = []
    for accept in HTML_PREFERRED:
        resp = ctx.client.get(url, headers={"Accept": accept})
        if resp.content_type == "text/markdown":
            wrong.append(accept)
    if wrong:
        out.append(Finding(NAME, FAIL, "Markdown is served although the client prefers HTML",
                           "Accept values that got Markdown: " + " | ".join(wrong), url))
    else:
        out.append(Finding(NAME, PASS, "Quality values are respected (low or zero q for Markdown gets HTML)",
                           url=url))
    return out
