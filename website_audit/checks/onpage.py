"""Home page basics that search engines and AI systems read first: indexability, title, description,
heading outline and JSON-LD that parses."""
from __future__ import annotations

import json

from ..context import Context
from ..model import FAIL, INFO, PASS, WARN, Finding

NAME = "onpage"


def _types(node: object) -> list[str]:
    found: list[str] = []
    if isinstance(node, dict):
        t = node.get("@type")
        if isinstance(t, str):
            found.append(t)
        elif isinstance(t, list):
            found.extend(x for x in t if isinstance(x, str))
        for value in node.values():
            found.extend(_types(value))
    elif isinstance(node, list):
        for item in node:
            found.extend(_types(item))
    return found


def run(ctx: Context) -> list[Finding]:
    home = ctx.home
    url = home.url or ctx.root + "/"
    if not home.ok:
        return [Finding(NAME, FAIL, f"Home page returned HTTP {home.status or home.error}", url=url)]
    page = ctx.home_page
    out: list[Finding] = []
    robots = (page.meta("robots") + " " + home.header("x-robots-tag")).lower()
    if "noindex" in robots:
        out.append(Finding(NAME, FAIL, "Home page is marked noindex", robots.strip(), url))
    else:
        out.append(Finding(NAME, PASS, "Home page is indexable", url=url))

    title = page.title
    if not title:
        out.append(Finding(NAME, FAIL, "No <title>", url=url))
    elif not 15 <= len(title) <= 70:
        out.append(Finding(NAME, WARN, f"Title is {len(title)} characters", title, url))
    else:
        out.append(Finding(NAME, PASS, "Title length is reasonable", title, url))

    desc = page.meta("description")
    if not desc:
        out.append(Finding(NAME, WARN, "No meta description", "Search snippets and link previews fall back to "
                           "page text.", url))
    else:
        out.append(Finding(NAME, PASS, f"Meta description present ({len(desc)} characters)", url=url))

    levels = [lvl for lvl, _ in page.headings]
    h1 = levels.count(1)
    if h1 != 1:
        out.append(Finding(NAME, WARN, f"{h1} H1 elements on the home page", "One clear H1 is easiest to read.",
                           url))
    skips = [f"h{a}->h{b}" for a, b in zip(levels, levels[1:], strict=False) if b > a + 1]
    if skips:
        out.append(Finding(NAME, INFO, "Heading levels are skipped", ", ".join(skips[:8]), url))
    if h1 == 1 and not skips:
        out.append(Finding(NAME, PASS, "Heading outline has one H1 and no skipped levels", url=url))

    types: list[str] = []
    broken = 0
    for block in page.jsonld:
        try:
            types.extend(_types(json.loads(block)))
        except json.JSONDecodeError:
            broken += 1
    if broken:
        out.append(Finding(NAME, FAIL, f"{broken} JSON-LD block(s) do not parse", url=url))
    if types:
        out.append(Finding(NAME, PASS, "Structured data found", ", ".join(dict.fromkeys(types)), url))
        if not any(t in ("Organization", "LocalBusiness", "ProfessionalService", "Person") for t in types):
            out.append(Finding(NAME, INFO, "No Organization or Person entity in the home page JSON-LD",
                               "AI systems and Google use it to connect the site to the business.", url))
    elif not broken:
        out.append(Finding(NAME, INFO, "No JSON-LD structured data on the home page", url=url))
    return out
