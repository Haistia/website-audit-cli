"""End-to-end runs of every check against local fixture sites (no network access)."""
from __future__ import annotations

import json
import os
import tempfile
import unittest

from tests.sites import bad_site, good_site
from website_audit.cli import main, run
from website_audit.http import Client


def statuses(findings, check):
    return [(f.status, f.title) for f in findings if f.check == check]


class GoodSiteTests(unittest.TestCase):
    def test_no_failures_except_plain_http(self) -> None:
        with good_site() as site:
            findings = run(site.base, ["robots", "onpage", "headers", "opengraph", "wellknown", "markdown",
                                       "agents", "sitemap", "redirects"], Client(delay=0), max_urls=10)
        fails = [(f.check, f.title) for f in findings if f.status == "fail"]
        # The fixture serves plain HTTP, so the HTTPS finding is the only expected failure.
        self.assertEqual(fails, [("headers", "Site root is not served over HTTPS")])
        self.assertIn(("pass", "Quality values are respected (low or zero q for Markdown gets HTML)"),
                      statuses(findings, "markdown"))
        self.assertIn(("pass", "1 redirect(s) checked, all keep the query string"), statuses(findings, "redirects"))
        self.assertTrue(any(s == "pass" and "All 2 checked URL(s)" in t for s, t in statuses(findings, "sitemap")))


class BadSiteTests(unittest.TestCase):
    def setUp(self) -> None:
        with bad_site() as site:
            self.findings = run(site.base, ["robots", "onpage", "headers", "opengraph", "wellknown", "markdown",
                                            "sitemap", "redirects"], Client(delay=0), max_urls=10)

    def titles(self, check: str, status: str) -> str:
        return " | ".join(t for s, t in statuses(self.findings, check) if s == status)

    def test_robots_blocking_googlebot(self) -> None:
        self.assertIn("Search engines are blocked", self.titles("robots", "fail"))

    def test_onpage_problems(self) -> None:
        self.assertIn("noindex", self.titles("onpage", "fail"))
        self.assertIn("JSON-LD", self.titles("onpage", "fail"))
        self.assertIn("2 H1 elements", self.titles("onpage", "warn"))

    def test_version_disclosure(self) -> None:
        self.assertIn("Software versions are disclosed", self.titles("headers", "warn"))

    def test_markdown_ignores_q_and_vary(self) -> None:
        self.assertIn("client prefers HTML", self.titles("markdown", "fail"))
        self.assertIn("Vary: Accept", self.titles("markdown", "warn"))

    def test_sitemap_problems(self) -> None:
        fails = self.titles("sitemap", "fail")
        self.assertIn("do not return 200", fails)
        self.assertIn("noindex URL(s) listed", fails)
        self.assertIn("redirect", self.titles("sitemap", "warn"))

    def test_redirect_drops_click_parameters(self) -> None:
        self.assertIn("drop gclid/utm", self.titles("redirects", "fail"))

    def test_wellknown(self) -> None:
        self.assertIn("expired", self.titles("wellknown", "fail"))
        self.assertIn("not served as text/plain", self.titles("wellknown", "warn"))
        self.assertIn("broken link", self.titles("wellknown", "warn"))
        self.assertIn("other hosts", self.titles("wellknown", "info"))


class CliTests(unittest.TestCase):
    def test_json_report_and_exit_code(self) -> None:
        with bad_site() as site, tempfile.TemporaryDirectory() as tmp:
            out = os.path.join(tmp, "r.json")
            code = main([site.base, "--checks", "robots,wellknown", "--delay", "0", "--format", "json",
                         "--output", out])
            with open(out, encoding="utf-8") as fh:
                data = json.load(fh)
        self.assertEqual(code, 1)
        self.assertGreaterEqual(data["summary"]["fail"], 1)
        self.assertEqual(data["target"], site.base)

    def test_fail_on_never(self) -> None:
        with bad_site() as site, tempfile.TemporaryDirectory() as tmp:
            code = main([site.base, "--checks", "robots", "--delay", "0", "--fail-on", "never",
                         "--format", "markdown", "--output", os.path.join(tmp, "r.md")])
        self.assertEqual(code, 0)


if __name__ == "__main__":
    unittest.main()
