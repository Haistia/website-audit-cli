# website-audit-cli

A command line check for the things that decide whether a website can be crawled, understood and measured
before you send paid traffic to it:

- robots.txt rules for search engines and AI crawlers, and declared sitemaps
- sitemap URLs that redirect, fail or are marked noindex
- link preview tags, and whether the preview image actually loads
- security headers and software version disclosure
- security.txt (RFC 9116) and llms.txt
- Markdown content negotiation for AI agents, including quality values
- redirects that drop ad click parameters such as `gclid` and `utm_*`

It uses only the Python standard library, sends one request at a time (one per second by default) and only
ever makes GET requests.

## Background

These checks started as scripts I wrote while preparing my own agency's website for its first ad campaign.
Two of them found real problems there: a page cache that replayed redirects without
the `gclid` parameter, so ad clicks lost their ID on the way in, and a Markdown endpoint for AI agents that
also answered clients which explicitly preferred HTML. This repository is the generic, cleaned-up version.

## Install

Python 3.10 or newer, no dependencies.

```sh
pip install git+https://github.com/Haistia/website-audit-cli
website-audit https://example.com
```

Or run it from a clone without installing:

```sh
git clone https://github.com/Haistia/website-audit-cli
cd website-audit-cli
python -m website_audit https://example.com
```

## Usage

```sh
website-audit https://example.com                              # all checks, text report
website-audit https://example.com --checks robots,redirects    # a subset
website-audit https://example.com --format markdown --output report.md
website-audit https://example.com --format json --fail-on warn  # for CI: exit 1 on any warning
website-audit --list                                            # what each check covers
```

| Option | Default | Meaning |
|---|---|---|
| `--checks` | all | comma-separated subset of `robots, onpage, headers, opengraph, wellknown, markdown, agents, sitemap, redirects` |
| `--format` | `text` | `text`, `json` or `markdown` |
| `--output` | stdout | write the report to a file |
| `--max-urls` | 20 | sitemap and llms.txt URLs to fetch |
| `--delay` | 1.0 | seconds between requests |
| `--timeout` | 20 | per-request timeout in seconds |
| `--user-agent` | `website-audit/0.1 (+repo URL)` | user agent for regular requests |
| `--fail-on` | `fail` | exit 1 on `fail`, on `warn` (and fail), or `never` |

Exit codes: `0` no findings at the chosen level, `1` findings, `2` usage error.

## Example

An excerpt from a run against the deliberately broken fixture site in `tests/sites.py`:

```text
[robots]
  FAIL  Search engines are blocked from the site root
        Googlebot
[markdown]
  PASS  Accept: text/markdown returns Markdown
  WARN  Markdown response has no 'Vary: Accept'
        A shared cache can store the Markdown response and serve it to browsers.
  FAIL  Markdown is served although the client prefers HTML
        Accept values that got Markdown: text/html,application/xhtml+xml,text/markdown;q=0.1 | ...
[redirects]
  FAIL  1 redirect(s) drop gclid/utm parameters
        Use the exact final URL in ads, and fix the redirect or cache rule. https://shop.example/a -> https://shop.example/a/
[wellknown]
  FAIL  security.txt has expired
        2020-01-01T00:00:00Z
  INFO  llms.txt links to 1 URL(s) on other hosts
        Make sure you still control and want to recommend them: https://other.example/mcp

7 fail, 12 warn, 2 pass, 6 info (19 requests)
```

## What each check does

| Check | Fails when | Warns when |
|---|---|---|
| `robots` | Googlebot or Bingbot may not fetch `/`, robots.txt returns 5xx | no robots.txt, no `Sitemap:` line |
| `onpage` | home page is noindex, no title, JSON-LD does not parse | title length, no meta description, H1 count |
| `headers` | site root is not HTTPS | HSTS missing or under six months, no nosniff, no framing restriction, no Referrer-Policy, version strings in `Server`, `X-Powered-By` or meta generator |
| `opengraph` | og:image does not load or is not an image | missing Open Graph tags, no `og:image:alt`, og:url and canonical disagree |
| `wellknown` | security.txt expired or missing Contact/Expires | no security.txt, Expires more than a year away, wrong content type, broken llms.txt links |
| `markdown` | Markdown is returned to a client that ranks HTML higher (including `q=0`) | Markdown response without `Vary: Accept` |
| `agents` | | crawler user agents get a different status than a browser |
| `sitemap` | listed URLs that do not return 200, or are noindex | listed URLs that redirect or declare another canonical |
| `redirects` | a redirect variant (no trailing slash, www/apex, http) drops `gclid` or `utm_source` | the canonical URL itself redirects when parameters are added |

AI crawler access is reported as information, not as a failure: allowing or blocking them is a policy
decision for the site owner.

## Limits

- The `agents` check sends requests with crawler user-agent strings from your own IP. A firewall that
  verifies crawlers by IP range may block these while allowing the real crawler. Confirm in its logs.
- JavaScript is not executed. Tags added only by client-side scripts are not seen.
- Only the first `--max-urls` sitemap URLs are fetched, and one sitemap index level is followed.
- It does not replace Search Console or Bing Webmaster Tools data; it checks what a crawler can fetch today.

## Development

```sh
python -m unittest discover -s tests -t . -v
```

The tests start a local HTTP server with two fixture sites (`tests/sites.py`) and never touch the network.
CI runs them on Python 3.10 to 3.13 and on Windows, plus `ruff check`. Contributions: see `CONTRIBUTING.md`.
Security reports: see `SECURITY.md`.

## License

MIT, see [LICENSE](LICENSE).

---

Built and maintained by Batuhan Erdal ([BatuEnchant](https://batuenchant.com)). This tool covers what can be
checked from the outside. For a full pre-launch audit (edge and firewall rules, analytics and consent setup,
ad account configuration), get in touch through the website.
