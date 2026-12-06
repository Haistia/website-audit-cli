"""Security headers on the home page and version strings that should not be public."""
from __future__ import annotations

import re

from ..context import Context
from ..model import FAIL, INFO, PASS, WARN, Finding

NAME = "headers"
SIX_MONTHS = 15_552_000


def evaluate(headers: dict[str, str], https: bool, generator: str = "") -> list[Finding]:
    h = {k.lower(): v for k, v in headers.items()}
    out: list[Finding] = []
    hsts = h.get("strict-transport-security", "")
    if not https:
        out.append(Finding(NAME, FAIL, "Site root is not served over HTTPS"))
    elif not hsts:
        out.append(Finding(NAME, WARN, "No Strict-Transport-Security header"))
    else:
        m = re.search(r"max-age\s*=\s*(\d+)", hsts, re.I)
        age = int(m.group(1)) if m else 0
        if age < SIX_MONTHS:
            out.append(Finding(NAME, WARN, "HSTS max-age is shorter than six months", hsts))
        else:
            out.append(Finding(NAME, PASS, "HSTS is set", hsts))
    if h.get("x-content-type-options", "").lower().strip() == "nosniff":
        out.append(Finding(NAME, PASS, "X-Content-Type-Options: nosniff"))
    else:
        out.append(Finding(NAME, WARN, "X-Content-Type-Options: nosniff is missing"))
    csp = h.get("content-security-policy", "")
    if h.get("x-frame-options") or "frame-ancestors" in csp.lower():
        out.append(Finding(NAME, PASS, "Framing is restricted (X-Frame-Options or frame-ancestors)"))
    else:
        out.append(Finding(NAME, WARN, "Nothing restricts framing (clickjacking)",
                           "Add X-Frame-Options: SAMEORIGIN or a CSP frame-ancestors directive."))
    if h.get("referrer-policy"):
        out.append(Finding(NAME, PASS, "Referrer-Policy is set", h["referrer-policy"]))
    else:
        out.append(Finding(NAME, WARN, "No Referrer-Policy header"))
    if not csp:
        out.append(Finding(NAME, INFO, "No Content-Security-Policy",
                           "Worth adding once the site's script sources are known; start in report-only mode."))
    if not h.get("permissions-policy"):
        out.append(Finding(NAME, INFO, "No Permissions-Policy header"))
    leaks = []
    server = h.get("server", "")
    if re.search(r"\d", server):
        leaks.append(f"Server: {server}")
    if h.get("x-powered-by"):
        leaks.append(f"X-Powered-By: {h['x-powered-by']}")
    if re.search(r"\d", generator):
        leaks.append(f"meta generator: {generator}")
    if leaks:
        out.append(Finding(NAME, WARN, "Software versions are disclosed", "; ".join(leaks)))
    else:
        out.append(Finding(NAME, PASS, "No software versions in Server, X-Powered-By or meta generator"))
    return out


def run(ctx: Context) -> list[Finding]:
    home = ctx.home
    if home.status == 0:
        return [Finding(NAME, FAIL, "Home page could not be fetched", home.error, ctx.root + "/")]
    findings = evaluate(home.headers, home.url.startswith("https://"), ctx.home_page.meta("generator"))
    for f in findings:
        f.url = home.url
    return findings
