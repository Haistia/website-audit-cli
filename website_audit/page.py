"""Extracts the parts of an HTML page the checks need: head metadata, headings and JSON-LD blocks."""
from __future__ import annotations

from dataclasses import dataclass, field
from html.parser import HTMLParser


@dataclass
class Page:
    title: str = ""
    metas: list[dict[str, str]] = field(default_factory=list)
    links: list[dict[str, str]] = field(default_factory=list)
    headings: list[tuple[int, str]] = field(default_factory=list)
    jsonld: list[str] = field(default_factory=list)

    def meta(self, key: str) -> str:
        """Value of <meta name=key> or <meta property=key>, first match, case-insensitive key."""
        key = key.lower()
        for m in self.metas:
            if m.get("name", "").lower() == key or m.get("property", "").lower() == key:
                return m.get("content", "")
        return ""

    def canonical(self) -> str:
        for link in self.links:
            if "canonical" in link.get("rel", "").lower().split():
                return link.get("href", "")
        return ""


class _Parser(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.page = Page()
        self._in_title = False
        self._heading: int | None = None
        self._heading_text: list[str] = []
        self._in_jsonld = False
        self._jsonld_buf: list[str] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        a = {k.lower(): (v or "") for k, v in attrs}
        if tag == "title":
            self._in_title = True
        elif tag == "meta":
            self.page.metas.append(a)
        elif tag == "link":
            self.page.links.append(a)
        elif tag in ("h1", "h2", "h3", "h4", "h5", "h6"):
            self._heading = int(tag[1])
            self._heading_text = []
        elif tag == "script" and a.get("type", "").lower() == "application/ld+json":
            self._in_jsonld = True
            self._jsonld_buf = []

    def handle_endtag(self, tag: str) -> None:
        if tag == "title":
            self._in_title = False
        elif self._heading is not None and tag == f"h{self._heading}":
            self.page.headings.append((self._heading, " ".join("".join(self._heading_text).split())))
            self._heading = None
        elif tag == "script" and self._in_jsonld:
            self.page.jsonld.append("".join(self._jsonld_buf))
            self._in_jsonld = False

    def handle_data(self, data: str) -> None:
        if self._in_title:
            self.page.title += data
        if self._heading is not None:
            self._heading_text.append(data)
        if self._in_jsonld:
            self._jsonld_buf.append(data)


def parse_html(text: str) -> Page:
    parser = _Parser()
    parser.feed(text)
    parser.close()
    parser.page.title = " ".join(parser.page.title.split())
    return parser.page
