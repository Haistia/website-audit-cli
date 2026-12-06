"""Shared state for one run: the client, the site root and responses that several checks reuse."""
from __future__ import annotations

import xml.etree.ElementTree as ET
import xml.parsers.expat
from urllib.parse import urljoin, urlsplit

from .http import Client, Response
from .page import Page, parse_html

SITEMAP_NS = "{http://www.sitemaps.org/schemas/sitemap/0.9}"


def site_root(url: str) -> str:
    parts = urlsplit(url if "://" in url else "https://" + url)
    if not parts.netloc:
        raise ValueError(f"not a URL: {url}")
    return f"{parts.scheme}://{parts.netloc}"


def _forbid(*_args: object) -> None:
    raise ValueError("XML with a DTD or entity declarations is not parsed")


def safe_xml(text: str) -> ET.Element:
    """Parse XML that comes from the network without the risks of DTDs (XXE, entity expansion).

    Two layers, like defusedxml but without the dependency: a text check, then expat handlers that abort
    on any doctype or entity declaration. Sitemaps never need either.
    """
    lowered = text.lower()
    if "<!doctype" in lowered or "<!entity" in lowered:
        _forbid()
    check = xml.parsers.expat.ParserCreate()
    check.StartDoctypeDeclHandler = _forbid
    check.EntityDeclHandler = _forbid
    check.UnparsedEntityDeclHandler = _forbid
    check.ExternalEntityRefHandler = _forbid
    try:
        check.Parse(text, True)
    except xml.parsers.expat.ExpatError as err:
        raise ValueError(f"malformed XML: {err}") from None
    return ET.fromstring(text)


class Context:
    def __init__(self, url: str, client: Client, max_urls: int = 20) -> None:
        self.root = site_root(url)
        self.client = client
        self.max_urls = max_urls
        self._home: Response | None = None
        self._home_page: Page | None = None
        self._robots: Response | None = None
        self._sitemap_urls: list[str] | None = None
        self.sitemap_sources: list[str] = []
        self.sitemap_errors: list[str] = []

    def url(self, path: str) -> str:
        return urljoin(self.root + "/", path.lstrip("/"))

    @property
    def home(self) -> Response:
        if self._home is None:
            self._home = self.client.get(self.root + "/")
        return self._home

    @property
    def home_page(self) -> Page:
        if self._home_page is None:
            self._home_page = parse_html(self.home.text) if "html" in self.home.content_type else Page()
        return self._home_page

    @property
    def robots(self) -> Response:
        if self._robots is None:
            self._robots = self.client.get(self.url("/robots.txt"))
        return self._robots

    def sitemap_urls(self) -> list[str]:
        """URLs listed in the site's sitemaps (robots.txt Sitemap lines, else /sitemap.xml), one index level deep."""
        if self._sitemap_urls is not None:
            return self._sitemap_urls
        sources: list[str] = []
        if self.robots.ok:
            for line in self.robots.text.splitlines():
                key, _, value = line.partition(":")
                if key.strip().lower() == "sitemap" and value.strip():
                    sources.append(value.strip())
        if not sources:
            sources = [self.url("/sitemap.xml")]
        urls: list[str] = []
        queue = list(dict.fromkeys(sources))
        seen: set[str] = set()
        while queue and len(seen) < 6:
            src = queue.pop(0)
            if src in seen:
                continue
            seen.add(src)
            resp = self.client.get(src)
            if not resp.ok:
                self.sitemap_errors.append(f"{src} returned HTTP {resp.status or resp.error}")
                continue
            try:
                root = safe_xml(resp.text)
            except (ET.ParseError, ValueError) as err:
                self.sitemap_errors.append(f"{src} is not usable XML: {err}")
                continue
            self.sitemap_sources.append(src)
            if root.tag == SITEMAP_NS + "sitemapindex":
                queue.extend(el.text.strip() for el in root.iter(SITEMAP_NS + "loc") if el.text)
            else:
                urls.extend(el.text.strip() for el in root.iter(SITEMAP_NS + "loc") if el.text)
        self._sitemap_urls = list(dict.fromkeys(urls))
        return self._sitemap_urls
