"""What the home page returns to search and AI crawler user agents compared with a browser.

Limits, stated plainly: this sends requests with the crawlers' published user-agent strings from your own
IP address. Firewalls that verify crawlers by IP range (as they should) may block these requests while
letting the real crawler through. Treat a block here as a lead to check in your firewall logs, not proof.
"""
from __future__ import annotations

from ..context import Context
from ..model import INFO, PASS, WARN, Finding

NAME = "agents"

BROWSER = ("Browser", "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) "
                      "Chrome/131.0.0.0 Safari/537.36")
CRAWLERS = [
    ("Googlebot", "Mozilla/5.0 (compatible; Googlebot/2.1; +http://www.google.com/bot.html)"),
    ("Bingbot", "Mozilla/5.0 (compatible; bingbot/2.0; +http://www.bing.com/bingbot.htm)"),
    ("GPTBot", "Mozilla/5.0 AppleWebKit/537.36 (KHTML, like Gecko); compatible; GPTBot/1.1; "
               "+https://openai.com/gptbot"),
    ("OAI-SearchBot", "Mozilla/5.0 AppleWebKit/537.36 (KHTML, like Gecko); compatible; OAI-SearchBot/1.0; "
                      "+https://openai.com/searchbot"),
    ("ChatGPT-User", "Mozilla/5.0 AppleWebKit/537.36 (KHTML, like Gecko); compatible; ChatGPT-User/1.0; "
                     "+https://openai.com/bot"),
    ("ClaudeBot", "Mozilla/5.0 AppleWebKit/537.36 (KHTML, like Gecko); compatible; ClaudeBot/1.0; "
                  "+claudebot@anthropic.com"),
    ("PerplexityBot", "Mozilla/5.0 AppleWebKit/537.36 (KHTML, like Gecko); compatible; PerplexityBot/1.0; "
                      "+https://perplexity.ai/perplexitybot"),
]


def run(ctx: Context) -> list[Finding]:
    url = ctx.root + "/"
    browser = ctx.client.get(url, headers={"User-Agent": BROWSER[1]})
    results = {name: ctx.client.get(url, headers={"User-Agent": ua}).status for name, ua in CRAWLERS}
    summary = ", ".join(f"{name} {code or 'error'}" for name, code in results.items())
    blocked = [name for name, code in results.items() if code in (0, 401, 403, 429, 503)]
    if blocked and browser.ok:
        return [Finding(NAME, WARN, "Crawler user agents get a different answer than a browser",
                        f"browser {browser.status}; {summary}. If your firewall verifies crawlers by IP, "
                        "this can be expected for spoofed requests; confirm in its logs.", url)]
    if not browser.ok:
        return [Finding(NAME, INFO, f"Browser request returned HTTP {browser.status or browser.error}",
                        summary, url)]
    return [Finding(NAME, PASS, "Crawler user agents get the same 200 as a browser", summary, url)]
