"""security.txt (RFC 9116) and llms.txt (llmstxt.org proposal)."""
from __future__ import annotations

import re
from datetime import datetime, timedelta, timezone
from urllib.parse import urljoin, urlsplit

from ..context import Context
from ..model import FAIL, INFO, PASS, WARN, Finding

NAME = "wellknown"
MD_LINK = re.compile(r"\[[^\]]*\]\((https?://[^)\s]+)\)")


def parse_security_txt(text: str) -> dict[str, list[str]]:
    fields: dict[str, list[str]] = {}
    for raw in text.splitlines():
        line = raw.strip()
        if not line or line.startswith("#") or ":" not in line:
            continue
        key, _, value = line.partition(":")
        fields.setdefault(key.strip().lower(), []).append(value.strip())
    return fields


def evaluate_security_txt(text: str, content_type: str, url: str, now: datetime | None = None) -> list[Finding]:
    now = now or datetime.now(timezone.utc)
    fields = parse_security_txt(text)
    out: list[Finding] = []
    if not fields.get("contact"):
        out.append(Finding(NAME, FAIL, "security.txt has no Contact field (required)", url=url))
    expires = fields.get("expires", [])
    if not expires:
        out.append(Finding(NAME, FAIL, "security.txt has no Expires field (required)", url=url))
    else:
        try:
            when = datetime.fromisoformat(expires[0].replace("Z", "+00:00"))
            if when.tzinfo is None:
                when = when.replace(tzinfo=timezone.utc)
        except ValueError:
            out.append(Finding(NAME, FAIL, "security.txt Expires is not an RFC 3339 date", expires[0], url))
        else:
            if when < now:
                out.append(Finding(NAME, FAIL, "security.txt has expired", expires[0], url))
            elif when - now > timedelta(days=366):
                out.append(Finding(NAME, WARN, "security.txt Expires is more than a year away",
                                   "RFC 9116 recommends less than a year, so stale contacts age out.", url))
            elif when - now < timedelta(days=30):
                out.append(Finding(NAME, WARN, "security.txt expires within 30 days", expires[0], url))
            else:
                out.append(Finding(NAME, PASS, "security.txt has Contact and a valid Expires",
                                   f"expires {expires[0]}", url))
    if content_type != "text/plain":
        out.append(Finding(NAME, WARN, "security.txt is not served as text/plain", content_type or "none", url))
    return out


def run(ctx: Context) -> list[Finding]:
    out: list[Finding] = []
    sec_url = ctx.url("/.well-known/security.txt")
    sec = ctx.client.get(sec_url, headers={"Accept": "text/plain"})
    if sec.ok:
        out.extend(evaluate_security_txt(sec.text, sec.content_type, sec_url))
    else:
        out.append(Finding(NAME, WARN, f"No security.txt (HTTP {sec.status or sec.error})",
                           "Gives security researchers a contact. https://securitytxt.org", sec_url))

    llms_url = ctx.url("/llms.txt")
    llms = ctx.client.get(llms_url, headers={"Accept": "text/plain, text/markdown"})
    if not llms.ok:
        out.append(Finding(NAME, INFO, f"No llms.txt (HTTP {llms.status or llms.error})",
                           "Optional. A short Markdown map of the site for AI agents.", llms_url))
        return out
    lines = [ln for ln in llms.text.splitlines() if ln.strip()]
    if not lines or not lines[0].startswith("# "):
        out.append(Finding(NAME, WARN, "llms.txt does not start with a '# ' title line", url=llms_url))
    else:
        out.append(Finding(NAME, PASS, "llms.txt is present", lines[0][2:].strip(), llms_url))
    host = urlsplit(ctx.root).netloc
    links = list(dict.fromkeys(MD_LINK.findall(llms.text)))
    external = [u for u in links if urlsplit(u).netloc not in (host, "")]
    internal = [u for u in links if u not in external]
    if external:
        out.append(Finding(NAME, INFO, f"llms.txt links to {len(external)} URL(s) on other hosts",
                           "Make sure you still control and want to recommend them: " + ", ".join(external[:5]),
                           llms_url))
    broken = []
    for link in internal[: ctx.max_urls]:
        resp = ctx.client.get(urljoin(llms_url, link))
        if not resp.ok:
            broken.append(f"{link} ({resp.status or resp.error})")
    if broken:
        out.append(Finding(NAME, WARN, f"{len(broken)} broken link(s) in llms.txt", ", ".join(broken[:5]), llms_url))
    elif internal:
        checked = min(len(internal), ctx.max_urls)
        out.append(Finding(NAME, PASS, f"{checked} same-site link(s) in llms.txt resolve", url=llms_url))
    return out
