"""robots.txt: are search engines and AI crawlers allowed to fetch the site root, and are sitemaps declared?

Matching follows RFC 9309: the group with the most specific matching user-agent token applies, and within
it the longest matching path rule wins; on a tie, Allow wins.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field

from ..context import Context
from ..model import FAIL, INFO, PASS, WARN, Finding

NAME = "robots"

SEARCH_BOTS = ["Googlebot", "Bingbot"]
AI_BOTS = ["GPTBot", "OAI-SearchBot", "ChatGPT-User", "ClaudeBot", "Claude-SearchBot", "Claude-User",
           "PerplexityBot", "Perplexity-User", "Google-Extended", "Applebot-Extended", "CCBot"]


@dataclass
class Group:
    agents: list[str] = field(default_factory=list)
    rules: list[tuple[str, str]] = field(default_factory=list)  # ("allow" | "disallow", path)


def parse_robots(text: str) -> tuple[list[Group], list[str]]:
    groups: list[Group] = []
    sitemaps: list[str] = []
    current: Group | None = None
    last_was_agent = False
    for raw in text.splitlines():
        line = raw.split("#", 1)[0].strip()
        if not line or ":" not in line:
            continue
        key, _, value = line.partition(":")
        key, value = key.strip().lower(), value.strip()
        if key == "user-agent":
            if current is None or not last_was_agent:
                current = Group()
                groups.append(current)
            current.agents.append(value.lower())
            last_was_agent = True
            continue
        last_was_agent = False
        if key == "sitemap" and value:
            sitemaps.append(value)
        elif key in ("allow", "disallow") and current is not None:
            current.rules.append((key, value))
    return groups, sitemaps


def _pattern(path: str) -> re.Pattern[str]:
    anchored = path.endswith("$")
    body = re.escape(path[:-1] if anchored else path).replace(r"\*", ".*")
    return re.compile("^" + body + ("$" if anchored else ""))


def select_group(groups: list[Group], agent: str) -> Group | None:
    agent = agent.lower()
    best: tuple[int, Group] | None = None
    for g in groups:
        for token in g.agents:
            if token != "*" and token in agent:
                if best is None or len(token) > best[0]:
                    best = (len(token), g)
    if best:
        return best[1]
    return next((g for g in groups if "*" in g.agents), None)


def is_allowed(groups: list[Group], agent: str, path: str = "/") -> bool:
    group = select_group(groups, agent)
    if group is None:
        return True
    verdict, length = True, -1
    for kind, rule_path in group.rules:
        if kind == "disallow" and rule_path == "":
            continue  # "Disallow:" with no value allows everything
        if _pattern(rule_path).match(path):
            size = len(rule_path)
            if size > length or (size == length and kind == "allow"):
                verdict, length = (kind == "allow"), size
    return verdict


def run(ctx: Context) -> list[Finding]:
    resp = ctx.robots
    url = ctx.url("/robots.txt")
    if resp.status == 0:
        return [Finding(NAME, FAIL, "robots.txt could not be fetched", resp.error, url)]
    if resp.status == 404:
        return [Finding(NAME, WARN, "No robots.txt (404)", "Crawlers treat a missing file as 'allow all'; "
                        "a file is still useful to declare sitemaps.", url)]
    if not resp.ok:
        return [Finding(NAME, FAIL, f"robots.txt returned HTTP {resp.status}",
                        "Google treats 5xx on robots.txt as 'disallow all' for a while.", url)]
    groups, sitemaps = parse_robots(resp.text)
    out: list[Finding] = []
    blocked_search = [b for b in SEARCH_BOTS if not is_allowed(groups, b)]
    if blocked_search:
        out.append(Finding(NAME, FAIL, "Search engines are blocked from the site root",
                           ", ".join(blocked_search), url))
    else:
        out.append(Finding(NAME, PASS, "Googlebot and Bingbot may crawl the site root", url=url))
    allowed_ai = [b for b in AI_BOTS if is_allowed(groups, b)]
    blocked_ai = [b for b in AI_BOTS if b not in allowed_ai]
    detail = f"allowed: {', '.join(allowed_ai) or 'none'}; blocked: {', '.join(blocked_ai) or 'none'}"
    out.append(Finding(NAME, INFO, "AI crawler policy (a choice, not an error)", detail, url))
    if sitemaps:
        out.append(Finding(NAME, PASS, f"{len(sitemaps)} sitemap(s) declared", ", ".join(sitemaps), url))
    else:
        out.append(Finding(NAME, WARN, "No Sitemap line in robots.txt",
                           "Declaring the sitemap helps crawlers other than the ones you submit it to.", url))
    return out
