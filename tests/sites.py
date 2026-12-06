"""Two fixture sites: one that does things right, one with the mistakes the tool is meant to catch."""
from __future__ import annotations

from datetime import datetime, timedelta, timezone

from tests.fixture_server import Request, Site, html, redirect

PNG = bytes.fromhex("89504e470d0a1a0a0000000d4948445200000001000000010806000000"
                    "1f15c4890000000d49444154789c6360000002000154a24f5d0000000049454e44ae426082")


def _prefers_markdown(accept: str) -> bool:
    """Correct negotiation: Markdown only when its q is the highest (simplified for the fixture)."""
    best_md, best_html = -1.0, -1.0
    for part in accept.split(","):
        bits = [b.strip() for b in part.split(";")]
        q = 1.0
        for b in bits[1:]:
            if b.startswith("q="):
                q = float(b[2:] or 0)
        if bits[0] == "text/markdown":
            best_md = max(best_md, q)
        elif bits[0] in ("text/html", "*/*"):
            best_html = max(best_html, q)
    return best_md > 0 and best_md >= best_html


def good_site() -> Site:
    site = Site({})
    expires = (datetime.now(timezone.utc) + timedelta(days=180)).strftime("%Y-%m-%dT%H:%M:%SZ")

    def home(req: Request):
        if _prefers_markdown(req.headers.get("accept", "")):
            return 200, {"Content-Type": "text/markdown; charset=utf-8", "Vary": "Accept",
                         "X-Robots-Tag": "noindex"}, "# Example\n"
        return html(200, f"""<!doctype html><html><head><title>Example Studio: web and search work</title>
<meta name="description" content="A fixture page for tests.">
<link rel="canonical" href="{site.base}/">
<meta property="og:title" content="Example"><meta property="og:description" content="Fixture">
<meta property="og:url" content="{site.base}/"><meta property="og:image" content="{site.base}/og.png">
<meta property="og:image:alt" content="Example logo"><meta property="og:image:width" content="1200">
<meta property="og:image:height" content="630"><meta name="twitter:card" content="summary_large_image">
<script type="application/ld+json">{{"@context":"https://schema.org","@type":"Organization","name":"Example"}}</script>
</head><body><h1>Example</h1><h2>Work</h2><h3>Detail</h3></body></html>""",
                    Vary="Accept", X_Content_Type_Options="nosniff", X_Frame_Options="SAMEORIGIN",
                    Referrer_Policy="strict-origin-when-cross-origin")

    def page(path: str):
        return lambda req: html(200, f'<html><head><title>Page</title><link rel="canonical" href="{site.base}{path}">'
                                     f'</head><body><h1>Page</h1></body></html>')

    def no_slash(req: Request):
        return redirect(f"{site.base}/a/" + (f"?{req.query}" if req.query else ""))

    site.routes.update({
        "/": home,
        "/a/": page("/a/"),
        "/b/": page("/b/"),
        "/a": no_slash,
        "/og.png": lambda req: (200, {"Content-Type": "image/png"}, PNG),
        "/robots.txt": lambda req: (200, {"Content-Type": "text/plain"},
                                    f"User-agent: *\nAllow: /\n\nSitemap: {site.base}/sitemap.xml\n"),
        "/sitemap.xml": lambda req: (200, {"Content-Type": "application/xml"},
                                     '<?xml version="1.0" encoding="UTF-8"?>'
                                     '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">'
                                     f"<url><loc>{site.base}/a/</loc></url><url><loc>{site.base}/b/</loc></url>"
                                     "</urlset>"),
        "/.well-known/security.txt": lambda req: (200, {"Content-Type": "text/plain; charset=utf-8"},
                                                  f"Contact: mailto:security@example.com\nExpires: {expires}\n"),
        "/llms.txt": lambda req: (200, {"Content-Type": "text/plain; charset=utf-8"},
                                  f"# Example\n\n- [A]({site.base}/a/): first page\n"),
    })
    return site


def bad_site() -> Site:
    site = Site({})

    def home(req: Request):
        if "text/markdown" in req.headers.get("accept", ""):
            return 200, {"Content-Type": "text/markdown"}, "# Example\n"  # ignores q, no Vary
        return html(200, """<html><head><title>Hi</title><meta name="robots" content="noindex">
<script type="application/ld+json">{broken</script></head>
<body><h1>One</h1><h1>Two</h1><h4>Deep</h4></body></html>""", Server="Apache/2.4.58", X_Powered_By="PHP/8.1.2")

    site.routes.update({
        "/": home,
        "/a/": lambda req: html(200, "<html><head><title>A</title></head><body><h1>A</h1></body></html>"),
        "/a": lambda req: redirect(f"{site.base}/a/"),  # drops the query string
        "/redir/": lambda req: redirect(f"{site.base}/a/"),
        "/noidx/": lambda req: html(200, "<html><head><title>N</title><meta name='robots' content='noindex'>"
                                         "</head><body><h1>N</h1></body></html>"),
        "/robots.txt": lambda req: (200, {"Content-Type": "text/plain"},
                                    "User-agent: Googlebot\nDisallow: /\n\nUser-agent: *\nAllow: /\n"),
        "/sitemap.xml": lambda req: (200, {"Content-Type": "application/xml"},
                                     '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">'
                                     f"<url><loc>{site.base}/a/</loc></url><url><loc>{site.base}/missing/</loc></url>"
                                     f"<url><loc>{site.base}/redir/</loc></url><url><loc>{site.base}/noidx/</loc></url>"
                                     "</urlset>"),
        "/.well-known/security.txt": lambda req: (200, {"Content-Type": "text/html"},
                                                  "Contact: mailto:a@example.com\nExpires: 2020-01-01T00:00:00Z\n"),
        "/llms.txt": lambda req: (200, {"Content-Type": "text/plain"},
                                  f"# Example\n- [Gone]({site.base}/gone/)\n- [Other](https://other.example/mcp)\n"),
    })
    return site
