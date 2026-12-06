"""Link previews (Open Graph and X/Twitter cards): the tags exist, the image loads and is described."""
from __future__ import annotations

from urllib.parse import urljoin

from ..context import Context
from ..model import FAIL, INFO, PASS, WARN, Finding

NAME = "opengraph"
MAX_IMAGE_BYTES = 8 * 1024 * 1024  # Meta's documented limit for og:image


def run(ctx: Context) -> list[Finding]:
    home = ctx.home
    url = home.url or ctx.root + "/"
    if not home.ok:
        return [Finding(NAME, FAIL, "Home page could not be read", str(home.status or home.error), url)]
    page = ctx.home_page
    out: list[Finding] = []
    missing = [k for k in ("og:title", "og:description", "og:image", "og:url") if not page.meta(k)]
    if missing:
        out.append(Finding(NAME, WARN, "Open Graph tags missing", ", ".join(missing), url))
    else:
        out.append(Finding(NAME, PASS, "og:title, og:description, og:image and og:url are present", url=url))
    if not page.meta("twitter:card"):
        out.append(Finding(NAME, INFO, "No twitter:card tag", "X falls back to Open Graph, with a small card.", url))
    og_url, canonical = page.meta("og:url"), page.canonical()
    if og_url and canonical and og_url.rstrip("/") != canonical.rstrip("/"):
        out.append(Finding(NAME, WARN, "og:url and canonical disagree", f"og:url={og_url} canonical={canonical}", url))
    image = page.meta("og:image")
    if image:
        if not page.meta("og:image:alt"):
            out.append(Finding(NAME, WARN, "og:image has no og:image:alt",
                               "Screen reader users get no description of the preview image.", url))
        if not (page.meta("og:image:width") and page.meta("og:image:height")):
            out.append(Finding(NAME, INFO, "og:image width/height not declared",
                               "Without them some platforms render the first share without an image.", url))
        img = ctx.client.get(urljoin(url, image), headers={"Accept": "image/*"})
        if not img.ok:
            out.append(Finding(NAME, FAIL, f"og:image returns HTTP {img.status or img.error}", image, url))
        elif not img.content_type.startswith("image/"):
            out.append(Finding(NAME, FAIL, "og:image is not served as an image", img.content_type, url))
        elif len(img.body) >= ctx.client.max_bytes or len(img.body) > MAX_IMAGE_BYTES:
            out.append(Finding(NAME, WARN, "og:image is larger than 8 MB", image, url))
        else:
            out.append(Finding(NAME, PASS, f"og:image loads ({img.content_type}, {len(img.body) // 1024} KB)",
                               image, url))
    return out
