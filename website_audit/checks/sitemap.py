"""Sitemap health: every listed URL should answer 200 directly, be indexable and point its canonical at itself.

Only the first `--max-urls` URLs are fetched, one at a time with the configured delay.
"""
from __future__ import annotations

from urllib.parse import urlsplit

from ..context import Context
from ..model import FAIL, INFO, PASS, WARN, Finding
from ..page import parse_html

NAME = "sitemap"


def _norm(u: str) -> str:
    p = urlsplit(u)
    return f"{p.scheme}://{p.netloc.lower()}{p.path or '/'}"


def run(ctx: Context) -> list[Finding]:
    urls = ctx.sitemap_urls()
    out: list[Finding] = []
    for err in ctx.sitemap_errors:
        out.append(Finding(NAME, WARN, "Sitemap could not be read", err))
    if not urls:
        out.append(Finding(NAME, FAIL if not ctx.sitemap_sources else WARN, "No URLs found in the sitemap(s)",
                           ", ".join(ctx.sitemap_sources)))
        return out
    host = urlsplit(ctx.root).netloc.lower()
    foreign = [u for u in urls if urlsplit(u).netloc.lower() != host]
    out.append(Finding(NAME, INFO, f"{len(urls)} URL(s) listed", ", ".join(ctx.sitemap_sources)))
    if foreign:
        out.append(Finding(NAME, INFO, f"{len(foreign)} URL(s) on other hosts",
                           "Fine for subdomains you verified in Search Console; otherwise search engines "
                           "ignore them. " + ", ".join(foreign[:3])))
    sample = urls[: ctx.max_urls]
    bad, redirected, noindex, canon = [], [], [], []
    for u in sample:
        resp = ctx.client.get(u, follow_redirects=False)
        if resp.is_redirect:
            redirected.append(f"{u} -> {resp.header('location')}")
            continue
        if not resp.ok:
            bad.append(f"{u} ({resp.status or resp.error})")
            continue
        if "html" not in resp.content_type:
            continue
        page = parse_html(resp.text)
        robots = (page.meta("robots") + " " + resp.header("x-robots-tag")).lower()
        if "noindex" in robots:
            noindex.append(u)
        c = page.canonical()
        if c and _norm(c) != _norm(u):
            canon.append(f"{u} -> {c}")
    if bad:
        out.append(Finding(NAME, FAIL, f"{len(bad)} sitemap URL(s) do not return 200", "; ".join(bad[:5])))
    if redirected:
        out.append(Finding(NAME, WARN, f"{len(redirected)} sitemap URL(s) redirect",
                           "List the final URL instead. " + "; ".join(redirected[:5])))
    if noindex:
        out.append(Finding(NAME, FAIL, f"{len(noindex)} noindex URL(s) listed in the sitemap",
                           "; ".join(noindex[:5])))
    if canon:
        out.append(Finding(NAME, WARN, f"{len(canon)} URL(s) declare a different canonical", "; ".join(canon[:5])))
    if not (bad or redirected or noindex or canon):
        out.append(Finding(NAME, PASS, f"All {len(sample)} checked URL(s) return 200, indexable, self-canonical"))
    if len(urls) > len(sample):
        out.append(Finding(NAME, INFO, f"Checked {len(sample)} of {len(urls)} URLs (raise --max-urls for more)"))
    return out
