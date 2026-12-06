from __future__ import annotations

import unittest
from datetime import datetime, timedelta, timezone

from website_audit.checks import headers, redirects
from website_audit.checks.robots import is_allowed, parse_robots, select_group
from website_audit.checks.wellknown import evaluate_security_txt
from website_audit.context import safe_xml
from website_audit.page import parse_html


class RobotsTests(unittest.TestCase):
    def test_longest_match_wins_and_allow_wins_ties(self) -> None:
        groups, _ = parse_robots("User-agent: *\nDisallow: /private\nAllow: /private/ok\nDisallow: /x\nAllow: /x\n")
        self.assertFalse(is_allowed(groups, "AnyBot", "/private/secret"))
        self.assertTrue(is_allowed(groups, "AnyBot", "/private/ok/page"))
        self.assertTrue(is_allowed(groups, "AnyBot", "/x"))

    def test_wildcards_and_end_anchor(self) -> None:
        groups, _ = parse_robots("User-agent: *\nDisallow: /*.pdf$\n")
        self.assertFalse(is_allowed(groups, "Bot", "/files/a.pdf"))
        self.assertTrue(is_allowed(groups, "Bot", "/files/a.pdf?x=1"))

    def test_specific_group_beats_star_and_empty_disallow_allows(self) -> None:
        groups, sitemaps = parse_robots("User-agent: *\nDisallow: /\n\nUser-agent: GPTBot\nDisallow:\n"
                                        "Sitemap: https://example.com/sitemap.xml\n")
        self.assertTrue(is_allowed(groups, "GPTBot"))
        self.assertFalse(is_allowed(groups, "ClaudeBot"))
        self.assertEqual(sitemaps, ["https://example.com/sitemap.xml"])

    def test_consecutive_user_agent_lines_share_a_group(self) -> None:
        groups, _ = parse_robots("User-agent: GPTBot\nUser-agent: ClaudeBot\nDisallow: /\n")
        self.assertIs(select_group(groups, "ClaudeBot"), select_group(groups, "GPTBot"))
        self.assertFalse(is_allowed(groups, "ClaudeBot"))

    def test_no_rules_means_allowed(self) -> None:
        self.assertTrue(is_allowed([], "Googlebot"))


class SecurityTxtTests(unittest.TestCase):
    now = datetime(2026, 1, 1, tzinfo=timezone.utc)

    def statuses(self, text: str, ctype: str = "text/plain") -> list[str]:
        return [f.status for f in evaluate_security_txt(text, ctype, "u", now=self.now)]

    def test_valid(self) -> None:
        exp = (self.now + timedelta(days=200)).strftime("%Y-%m-%dT%H:%M:%SZ")
        self.assertEqual(self.statuses(f"Contact: mailto:a@b.c\nExpires: {exp}\n"), ["pass"])

    def test_expired_missing_fields_and_type(self) -> None:
        self.assertIn("fail", self.statuses("Contact: mailto:a@b.c\nExpires: 2025-01-01T00:00:00Z\n"))
        self.assertEqual(self.statuses("Expires: 2026-06-01T00:00:00Z\n").count("fail"), 1)
        self.assertIn("warn", self.statuses("Contact: x\nExpires: 2026-06-01T00:00:00Z\n", "text/html"))

    def test_more_than_a_year_ahead_warns(self) -> None:
        exp = (self.now + timedelta(days=500)).strftime("%Y-%m-%dT%H:%M:%SZ")
        self.assertEqual(self.statuses(f"Contact: x\nExpires: {exp}\n"), ["warn"])


class HeaderTests(unittest.TestCase):
    def test_good_headers(self) -> None:
        found = headers.evaluate({"Strict-Transport-Security": "max-age=31536000", "X-Content-Type-Options": "nosniff",
                                  "Content-Security-Policy": "frame-ancestors 'self'", "Referrer-Policy": "no-referrer",
                                  "Permissions-Policy": "camera=()", "Server": "cloudflare"}, https=True)
        self.assertEqual({f.status for f in found}, {"pass"})

    def test_versions_and_short_hsts(self) -> None:
        found = headers.evaluate({"Strict-Transport-Security": "max-age=300", "Server": "nginx/1.25.3"}, https=True,
                                 generator="WordPress 6.8")
        titles = " ".join(f.title for f in found)
        self.assertIn("shorter than six months", titles)
        self.assertIn("Software versions are disclosed", titles)


class RedirectTests(unittest.TestCase):
    def test_variants(self) -> None:
        self.assertEqual(redirects.variants("https://www.example.com/a/"),
                         ["https://www.example.com/a", "https://example.com/a/", "http://www.example.com/a/"])
        self.assertEqual(redirects.variants("http://127.0.0.1:8000/"), [])

    def test_keeps_params(self) -> None:
        ok = "https://example.com/a/?gclid=website-audit-test&utm_source=website-audit"
        self.assertTrue(redirects.keeps_params(ok))
        self.assertFalse(redirects.keeps_params("https://example.com/a/"))


class XmlAndHtmlTests(unittest.TestCase):
    def test_safe_xml_refuses_dtd(self) -> None:
        with self.assertRaises(ValueError):
            safe_xml('<?xml version="1.0"?><!DOCTYPE x [<!ENTITY a "b">]><x>&a;</x>')
        with self.assertRaises(ValueError):
            safe_xml("<!-- " + "x" * 5000 + ' --><!DOCTYPE x SYSTEM "file:///etc/passwd"><x/>')

    def test_page_parser(self) -> None:
        page = parse_html('<title> A  B </title><meta property="og:title" content="T">'
                          '<link rel="canonical" href="https://e/"><h1>One <b>x</b></h1><h3>Three</h3>'
                          '<script type="application/ld+json">{"@type":"Organization"}</script>')
        self.assertEqual(page.title, "A B")
        self.assertEqual(page.meta("OG:TITLE"), "T")
        self.assertEqual(page.canonical(), "https://e/")
        self.assertEqual(page.headings, [(1, "One x"), (3, "Three")])
        self.assertEqual(len(page.jsonld), 1)


if __name__ == "__main__":
    unittest.main()
