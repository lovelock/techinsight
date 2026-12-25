"""Tests for archived routes, redirects, and retired demo content."""

from __future__ import annotations

import re
import sys
import unittest
from pathlib import Path
from urllib.parse import urlparse

import yaml

sys.path.insert(0, str(Path(__file__).resolve().parent))
from support import ROOT, build_site  # noqa: E402


class RouteTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.public = build_site()
        cls.config = yaml.safe_load((ROOT / "hugo.yaml").read_text())

    def assert_alias_to(self, source: str, target: str) -> None:
        alias = self.public / source.strip("/") / "index.html"
        self.assertTrue(alias.exists(), f"missing alias page for {source}")
        html = alias.read_text(encoding="utf-8")
        refresh = re.search(
            r'<meta\s+http-equiv=["\']refresh["\']\s+content=["\'][^"\']*url=([^"\']+)["\']',
            html,
            flags=re.IGNORECASE,
        )
        canonical = re.search(
            r'<link\s+rel=["\']canonical["\']\s+href=["\']([^"\']+)["\']',
            html,
            flags=re.IGNORECASE,
        )
        urls = [m.group(1) for m in (refresh, canonical) if m]
        self.assertTrue(urls, f"{source} is not a redirect page")
        self.assertTrue(
            any(urlparse(url).path == target for url in urls),
            f"{source} does not redirect to {target}: {urls}",
        )

    def test_archives_redirects_to_post(self) -> None:
        self.assert_alias_to("/archives/", "/post/")

    def test_legacy_pages_redirect_home(self) -> None:
        for source in ("/links/", "/page/"):
            with self.subTest(source=source):
                self.assert_alias_to(source, "/")

    def test_example_category_redirects_to_categories(self) -> None:
        self.assert_alias_to("/categories/example-category/", "/categories/")

    def test_search_route_is_redirect_or_native_search(self) -> None:
        alias = self.public / "search" / "index.html"
        self.assertTrue(alias.exists(), "missing /search/ route")
        html = alias.read_text(encoding="utf-8")
        is_redirect = bool(
            re.search(
                r'<meta\s+http-equiv=["\']refresh["\']\s+content=["\'][^"\']*url=([^"\']+)["\']',
                html,
                flags=re.IGNORECASE,
            )
        )
        native_search = any(
            marker in html for marker in ("td-shell-search", "data-td-shell-search-open")
        )
        self.assertTrue(is_redirect or native_search, "/search/ is neither a redirect nor search")

    def test_demo_content_removed(self) -> None:
        self.assertFalse((ROOT / "content" / "page").exists())
        self.assertFalse(
            (ROOT / "content" / "categories" / "example-category").exists()
        )

    def test_redirects_file_has_301_targets(self) -> None:
        path = ROOT / "static" / "_redirects"
        self.assertTrue(path.exists(), "missing static/_redirects")
        entries: dict[str, tuple[str, str]] = {}
        for line in path.read_text(encoding="utf-8").splitlines():
            line = line.strip()
            if not line or line.startswith("#"):
                continue
            parts = line.split()
            self.assertEqual(len(parts), 3, f"bad _redirects line: {line}")
            entries[parts[0]] = (parts[1], parts[2])

        expected = {
            "/archives/": "/post/",
            "/links/": "/",
            "/page/": "/",
            "/search/": "/",
            "/categories/example-category/": "/categories/",
        }
        for source, target in expected.items():
            with self.subTest(source=source):
                self.assertIn(source, entries)
                destination, status = entries[source]
                self.assertEqual(destination, target)
                self.assertEqual(status, "301")

    def test_menu_has_no_legacy_entries(self) -> None:
        menu = self.config["languages"]["zh-cn"]["menus"]["main"]
        for entry in menu:
            haystack = " ".join(
                str(entry.get(key, "")) for key in ("identifier", "name", "url")
            ).lower()
            for legacy in ("archives", "links", "about"):
                with self.subTest(entry=entry, legacy=legacy):
                    self.assertNotIn(legacy, haystack)

    def test_post_section_uses_blog_type_and_archives_alias(self) -> None:
        front = (ROOT / "content" / "post" / "_index.md").read_text(encoding="utf-8")
        self.assertIn("title: 文章", front)
        self.assertIn("type: blog", front)
        self.assertIn("cascade:", front)
        self.assertIn("/archives/", front)


if __name__ == "__main__":
    unittest.main()
