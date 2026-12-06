"""A small, polite HTTP client on top of urllib.

It waits between requests, retries 429 responses a limited number of times, caps the body size and can
return a redirect response instead of following it (needed to see what a redirect does to query strings).
"""
from __future__ import annotations

import ssl
import time
import urllib.error
import urllib.request
from dataclasses import dataclass, field
from email.message import Message

DEFAULT_UA = "website-audit/0.1 (+https://github.com/Haistia/website-audit-cli)"
BROWSER_ACCEPT = "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8"


@dataclass
class Response:
    url: str
    status: int
    headers: dict[str, str] = field(default_factory=dict)
    body: bytes = b""
    error: str = ""

    def header(self, name: str, default: str = "") -> str:
        return self.headers.get(name.lower(), default)

    @property
    def content_type(self) -> str:
        return self.header("content-type").split(";")[0].strip().lower()

    @property
    def text(self) -> str:
        charset = "utf-8"
        for part in self.header("content-type").split(";")[1:]:
            key, _, value = part.partition("=")
            if key.strip().lower() == "charset" and value.strip():
                charset = value.strip().strip('"')
        try:
            return self.body.decode(charset, errors="replace")
        except LookupError:
            return self.body.decode("utf-8", errors="replace")

    @property
    def ok(self) -> bool:
        return 200 <= self.status < 300

    @property
    def is_redirect(self) -> bool:
        return self.status in (301, 302, 303, 307, 308)


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def _flatten(msg: Message) -> dict[str, str]:
    out: dict[str, str] = {}
    for key in msg.keys():
        values = msg.get_all(key) or []
        out[key.lower()] = ", ".join(values)
    return out


class Client:
    def __init__(self, user_agent: str = DEFAULT_UA, timeout: float = 20.0, delay: float = 1.0,
                 max_bytes: int = 5_000_000, retries_on_429: int = 2) -> None:
        self.user_agent = user_agent
        self.timeout = timeout
        self.delay = delay
        self.max_bytes = max_bytes
        self.retries_on_429 = retries_on_429
        self.requests = 0
        self._last = 0.0
        ctx = ssl.create_default_context()
        https = urllib.request.HTTPSHandler(context=ctx)
        self._follow = urllib.request.build_opener(https)
        self._nofollow = urllib.request.build_opener(https, _NoRedirect())

    def _wait(self) -> None:
        gap = time.monotonic() - self._last
        if self._last and gap < self.delay:
            time.sleep(self.delay - gap)
        self._last = time.monotonic()

    def get(self, url: str, headers: dict[str, str] | None = None, follow_redirects: bool = True) -> Response:
        hdrs = {"User-Agent": self.user_agent, "Accept": BROWSER_ACCEPT}
        hdrs.update(headers or {})
        opener = self._follow if follow_redirects else self._nofollow
        attempt = 0
        while True:
            self._wait()
            self.requests += 1
            req = urllib.request.Request(url, headers=hdrs, method="GET")
            try:
                with opener.open(req, timeout=self.timeout) as resp:
                    body = resp.read(self.max_bytes)
                    return Response(resp.geturl(), resp.status, _flatten(resp.headers), body)
            except urllib.error.HTTPError as err:
                body = b""
                try:
                    body = err.read(self.max_bytes)
                except Exception:
                    pass
                result = Response(url, err.code, _flatten(err.headers) if err.headers else {}, body)
                if err.code == 429 and attempt < self.retries_on_429:
                    attempt += 1
                    retry_after = result.header("retry-after")
                    time.sleep(min(int(retry_after), 30) if retry_after.isdigit() else 5 * attempt)
                    continue
                return result
            except (urllib.error.URLError, TimeoutError, ConnectionError, ssl.SSLError) as err:
                reason = getattr(err, "reason", err)
                return Response(url, 0, error=str(reason))
