"""Do redirects keep ad click parameters?

Ad platforms append parameters such as gclid, fbclid and utm_* to the landing URL. If that URL redirects
(missing trailing slash, www vs apex, http vs https, an old slug) and the redirect drops the query string,
the click arrives without its identifier and conversion tracking quietly loses it. Some page caches cause
exactly this by ignoring those parameters in their cache key and replaying a cached redirect.

The check requests common variants of each landing URL without following redirects and inspects Location.
"""
from __future__ import annotations

import ipaddress
from urllib.parse import parse_qs, urlsplit, urlunsplit

from ..context import Context
from ..model import FAIL, INFO, PASS, WARN, Finding

NAME = "redirects"
MARKER = {"gclid": "website-audit-test", "utm_source": "website-audit"}


def _with_params(url: str) -> str:
    p = urlsplit(url)
    extra = "&".join(f"{k}={v}" for k, v in MARKER.items())
    return urlunsplit((p.scheme, p.netloc, p.path, (p.query + "&" if p.query else "") + extra, ""))


def _is_ip_or_local(host: str) -> bool:
    host = host.split(":")[0]
    if host == "localhost":
        return True
    try:
        ipaddress.ip_address(host)
        return True
    except ValueError:
        return False


def variants(url: str) -> list[str]:
    """Common wrong-but-reachable forms of a canonical URL."""
    p = urlsplit(url)
    out = []
    if p.path not in ("", "/") and p.path.endswith("/"):
        out.append(urlunsplit((p.scheme, p.netloc, p.path.rstrip("/"), "", "")))
    if not _is_ip_or_local(p.netloc):
        host = p.netloc
        swapped = host[4:] if host.startswith("www.") else "www." + host
        out.append(urlunsplit((p.scheme, swapped, p.path, "", "")))
        if p.scheme == "https":
            out.append(urlunsplit(("http", host, p.path, "", "")))
    return out


def keeps_params(location: str) -> bool:
    q = parse_qs(urlsplit(location).query)
    return all(q.get(k) == [v] for k, v in MARKER.items())


def run(ctx: Context) -> list[Finding]:
    landing = [ctx.root + "/"] + [u for u in ctx.sitemap_urls()
                                  if urlsplit(u).netloc == urlsplit(ctx.root).netloc][:4]
    landing = list(dict.fromkeys(landing))
    out: list[Finding] = []
    dropped, kept, direct_bad = [], 0, []
    for url in landing:
        direct = ctx.client.get(_with_params(url), follow_redirects=False)
        if direct.is_redirect:
            direct_bad.append(f"{url} -> {direct.header('location')}")
        for v in variants(url):
            resp = ctx.client.get(_with_params(v), follow_redirects=False)
            if resp.status == 0 or not resp.is_redirect:
                continue
            if keeps_params(resp.header("location")):
                kept += 1
            else:
                dropped.append(f"{v} -> {resp.header('location')}")
    if direct_bad:
        out.append(Finding(NAME, WARN, "Canonical landing URLs redirect when click parameters are added",
                           "; ".join(direct_bad[:5])))
    if dropped:
        out.append(Finding(NAME, FAIL, f"{len(dropped)} redirect(s) drop gclid/utm parameters",
                           "Use the exact final URL in ads, and fix the redirect or cache rule. "
                           + "; ".join(dropped[:5])))
    elif kept:
        out.append(Finding(NAME, PASS, f"{kept} redirect(s) checked, all keep the query string"))
    else:
        out.append(Finding(NAME, INFO, "No redirecting variants found to test"))
    if not direct_bad:
        out.append(Finding(NAME, PASS, f"{len(landing)} landing URL(s) answer directly with parameters attached"))
    return out
