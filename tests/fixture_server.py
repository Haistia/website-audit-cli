"""A tiny local HTTP server for tests. Routes are callables (request) -> (status, headers, body)."""
from __future__ import annotations

import threading
from collections.abc import Callable
from dataclasses import dataclass
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlsplit


@dataclass
class Request:
    path: str
    query: str
    headers: dict[str, str]


Route = Callable[[Request], tuple[int, dict[str, str], bytes | str]]


class Site:
    def __init__(self, routes: dict[str, Route]) -> None:
        self.routes = routes
        self.base = ""
        self.hits: list[str] = []
        site = self

        class Handler(BaseHTTPRequestHandler):
            def do_GET(self) -> None:  # noqa: N802
                parts = urlsplit(self.path)
                site.hits.append(self.path)
                req = Request(parts.path, parts.query, {k.lower(): v for k, v in self.headers.items()})
                route = site.routes.get(parts.path)
                status, headers, body = route(req) if route else (404, {"Content-Type": "text/plain"}, "not found")
                data = body.encode("utf-8") if isinstance(body, str) else body
                self.send_response(status)
                for k, v in headers.items():
                    self.send_header(k, v)
                self.send_header("Content-Length", str(len(data)))
                self.end_headers()
                self.wfile.write(data)

            def log_message(self, *_args: object) -> None:
                pass

        self._server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        self._thread = threading.Thread(target=self._server.serve_forever, daemon=True)

    def __enter__(self) -> Site:
        self._thread.start()
        host, port = self._server.server_address[:2]
        self.base = f"http://{host}:{port}"
        return self

    def __exit__(self, *_exc: object) -> None:
        self._server.shutdown()
        self._server.server_close()


def html(status: int = 200, body: str = "", **headers: str) -> tuple[int, dict[str, str], str]:
    h = {"Content-Type": "text/html; charset=utf-8"}
    h.update({k.replace("_", "-"): v for k, v in headers.items()})
    return status, h, body


def redirect(location: str, status: int = 301) -> tuple[int, dict[str, str], str]:
    return status, {"Location": location, "Content-Type": "text/html"}, ""
