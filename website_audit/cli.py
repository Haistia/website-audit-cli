"""Command line entry point."""
from __future__ import annotations

import argparse
import sys

from . import __version__
from .checks import ALL, DESCRIPTIONS
from .context import Context
from .http import DEFAULT_UA, Client
from .model import FAIL, INFO, WARN, Finding
from .report import as_json, as_markdown, as_text

EXIT_OK, EXIT_FINDINGS, EXIT_USAGE = 0, 1, 2


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        prog="website-audit",
        description="Check whether a website is ready for search engines, AI crawlers and paid traffic.",
        epilog="Checks: " + "; ".join(f"{k} ({v})" for k, v in DESCRIPTIONS.items()),
    )
    p.add_argument("url", nargs="?", help="site to check, e.g. https://example.com")
    p.add_argument("--checks", help="comma-separated subset, default all: " + ",".join(ALL))
    p.add_argument("--format", choices=("text", "json", "markdown"), default="text")
    p.add_argument("--output", help="write the report to this file instead of stdout")
    p.add_argument("--max-urls", type=int, default=20, help="sitemap/llms.txt URLs to fetch (default 20)")
    p.add_argument("--delay", type=float, default=1.0, help="seconds between requests (default 1.0)")
    p.add_argument("--timeout", type=float, default=20.0, help="per-request timeout in seconds (default 20)")
    p.add_argument("--user-agent", default=DEFAULT_UA, help="user agent for non-crawler requests")
    p.add_argument("--fail-on", choices=("fail", "warn", "never"), default="fail",
                   help="exit 1 when findings of this level exist (default fail)")
    p.add_argument("--list", action="store_true", help="list available checks and exit")
    p.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    return p


def run(url: str, names: list[str], client: Client, max_urls: int) -> list[Finding]:
    ctx = Context(url, client, max_urls=max_urls)
    findings: list[Finding] = []
    for name in names:
        try:
            findings.extend(ALL[name].run(ctx))
        except Exception as err:  # one broken check must not hide the others
            findings.append(Finding(name, WARN, "Check could not complete", f"{type(err).__name__}: {err}"))
    return findings


def _utf8_stdout() -> None:
    """Windows consoles default to a legacy code page; reports contain page titles in any language."""
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8", errors="replace")  # type: ignore[attr-defined]
        except (AttributeError, ValueError):
            pass


def main(argv: list[str] | None = None) -> int:
    _utf8_stdout()
    args = build_parser().parse_args(argv)
    if args.list:
        for name, desc in DESCRIPTIONS.items():
            print(f"{name:10} {desc}")
        return EXIT_OK
    if not args.url:
        build_parser().print_usage(sys.stderr)
        print("website-audit: error: a URL is required", file=sys.stderr)
        return EXIT_USAGE
    names = list(ALL)
    if args.checks:
        names = [n.strip() for n in args.checks.split(",") if n.strip()]
        unknown = [n for n in names if n not in ALL]
        if unknown:
            print(f"website-audit: error: unknown check(s): {', '.join(unknown)}", file=sys.stderr)
            return EXIT_USAGE
    if args.max_urls < 1 or args.delay < 0 or args.timeout <= 0:
        print("website-audit: error: --max-urls >= 1, --delay >= 0, --timeout > 0", file=sys.stderr)
        return EXIT_USAGE
    client = Client(user_agent=args.user_agent, timeout=args.timeout, delay=args.delay)
    try:
        findings = run(args.url, names, client, args.max_urls)
    except ValueError as err:
        print(f"website-audit: error: {err}", file=sys.stderr)
        return EXIT_USAGE
    render = {"text": as_text, "json": as_json, "markdown": as_markdown}[args.format]
    report = render(args.url, findings, client.requests)
    if args.output:
        with open(args.output, "w", encoding="utf-8", newline="\n") as fh:
            fh.write(report if report.endswith("\n") else report + "\n")
    else:
        print(report)
    levels = {"fail": {FAIL}, "warn": {FAIL, WARN}, "never": set()}[args.fail_on]
    return EXIT_FINDINGS if any(f.status in levels for f in findings if f.status != INFO) else EXIT_OK
