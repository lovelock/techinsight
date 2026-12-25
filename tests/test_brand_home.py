"""Tests for the OINK home page, navigation, branding, and stylesheet."""

from __future__ import annotations

import re
import sys
import unittest
from html import unescape
from pathlib import Path
from urllib.parse import urlparse

import yaml

sys.path.insert(0, str(Path(__file__).resolve().parent))
from support import ROOT, build_site  # noqa: E402


def _about_page_references(html: str) -> list[str]:
    """Return About page/nav references without matching tags like About:config."""
    references: list[str] = []
    for href in re.findall(r'<a\b[^>]*\bhref=["\']([^"\']+)["\']', html, re.I):
        if urlparse(href).path.rstrip("/") == "/about":
            references.append(f"href={href}")
    for tag in re.findall(r"<[^>]+>", html):
        for attr in ("aria-label", "title", "data-td-navbar-label"):
            values = re.findall(rf"""\b{attr}=["']([^"']*)["']""", tag, re.I)
            for value in values:
                if unescape(value).strip().casefold() == "about":
                    references.append(f"{attr}={value}")
    for anchor in re.findall(r"<a\b[^>]*>(.*?)</a>", html, re.I | re.S):
        visible = unescape(re.sub(r"<[^>]+>", "", anchor)).strip()
        if visible.casefold() == "about":
            references.append(f"text={visible}")
    return references


def _stylesheet_files(html: str, public: Path) -> list[Path]:
    files: list[Path] = []
    for tag in re.findall(r"<link\b[^>]*>", html, flags=re.IGNORECASE):
        if "stylesheet" not in tag.lower():
            continue
        match = re.search(r'href=["\']([^"\']+)["\']', tag, flags=re.IGNORECASE)
        if not match:
            continue
        href = match.group(1)
        path = urlparse(href).path if "://" in href else href
        candidate = public / path.lstrip("/")
        assert candidate.exists(), f"stylesheet link does not resolve: {href}"
        files.append(candidate)
    return files


def _rules_with_selector(css: str, selector: str) -> list[str]:
    css = re.sub(r"/\*.*?\*/", "", css, flags=re.DOTALL)
    rules = []
    for match in re.finditer(r"([^{}]+)\{([^{}]*)\}", css):
        if selector in match.group(1):
            rules.append(match.group(2))
    return rules


class BrandHomeTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.public = build_site()
        cls.html = (cls.public / "index.html").read_text(encoding="utf-8")
        cls.config = yaml.safe_load((ROOT / "hugo.yaml").read_text())

    def test_home_hero_cards_and_cta(self) -> None:
        html = self.html
        self.assertIn("Tech In Sight", html)
        self.assertIn("聊聊技术，聊聊人生", html)
        self.assertIn('href="/post/"', html)
        self.assertIn("https://github.com/lovelock", html)

        category_links = set(re.findall(r'href="(/categories/[^"/]+/)"', html))
        self.assertGreaterEqual(len(category_links), 3, category_links)

    def test_navigation_menu(self) -> None:
        for item in ("post", "categories", "tags"):
            with self.subTest(menu=item):
                self.assertIn(f'href="/{item}/"', self.html)

    def test_local_search_marker(self) -> None:
        markers = (
            "data-search",
            "td-search",
            "data-td-shell-search-open",
            'type="search"',
        )
        self.assertTrue(
            any(marker in self.html for marker in markers),
            "home page has no OINK local search marker",
        )

    def test_footer_copyright_and_no_about(self) -> None:
        self.assertIn("2014", self.html)
        self.assertIn("CC BY-NC-SA 4.0", self.html)
        self.assertEqual(
            _about_page_references(self.html),
            [],
            "home page contains an About page/nav entry",
        )
        self.assertNotIn("/about/", self.html)

    def test_no_logo_or_wordmark_config(self) -> None:
        params = self.config["params"]
        self.assertNotIn("logo", params)
        self.assertNotIn("wordmark", params)

    def test_github_repo_and_branch_config(self) -> None:
        params = self.config["params"]
        self.assertEqual(
            params.get("github_repo"),
            "https://github.com/lovelock/techinsight",
        )
        self.assertEqual(params.get("github_branch"), "master")

    def test_built_github_action_links_target_repo_and_branch(self) -> None:
        article_pages = sorted(self.public.glob("p/*/index.html"))
        self.assertGreaterEqual(len(article_pages), 10)
        for page in article_pages[:10]:
            html = page.read_text(encoding="utf-8")
            with self.subTest(page=page.relative_to(self.public)):
                for expected in (
                    "https://github.com/lovelock/techinsight/edit/master/",
                    "https://github.com/lovelock/techinsight/commits/master/",
                    "https://github.com/lovelock/techinsight/new/master/",
                    "https://github.com/lovelock/techinsight/issues/new?",
                ):
                    self.assertIn(expected, html)

    def test_no_malformed_github_action_urls_in_built_pages(self) -> None:
        malformed = re.compile(
            r"https://github\.com/lovelock/(?:edit|commits|new|issues)/"
            r"|https://github\.com/lovelock/techinsight/(?:edit|commits|new)/main/"
        )
        for page in sorted(self.public.rglob("*.html")):
            html = page.read_text(encoding="utf-8")
            match = malformed.search(html)
            with self.subTest(page=page.relative_to(self.public)):
                self.assertIsNone(match, match.group(0) if match else "")

    def test_brand_images_are_hidden_by_css(self) -> None:
        css_files = _stylesheet_files(self.html, self.public)
        css = "\n".join(path.read_text(encoding="utf-8") for path in css_files)
        for selector in (
            "td-nav-logo",
            "td-nav-wordmark",
            "td-shell-brand-logo",
            "td-shell-sidebar__brand",
            "td-shell-subnav__brand",
            "td-site-footer__logo",
        ):
            with self.subTest(selector=selector):
                rules = _rules_with_selector(css, selector)
                self.assertTrue(rules, f"no CSS rule found for {selector}")
                self.assertTrue(
                    any(
                        "display:none!important" in re.sub(r"\s+", "", rule).lower()
                        for rule in rules
                    ),
                    f"{selector} is not hidden with display:none !important",
                )


if __name__ == "__main__":
    unittest.main()
