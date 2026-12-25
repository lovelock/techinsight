"""Route, redirect, link, and static-image checks against the live sitemap baseline."""

from __future__ import annotations

import html
import re
import sys
import unittest
import xml.etree.ElementTree as ET
from pathlib import Path
from urllib.parse import unquote, urljoin, urlsplit

import yaml

sys.path.insert(0, str(Path(__file__).resolve().parent))
from support import ROOT, build_site  # noqa: E402
from tools.content_lint import _url_slug, post_key  # noqa: E402

BASELINE_SITEMAP = ROOT / "tests" / "fixtures" / "live-sitemap-2026-12-25.xml"
REMOVED_TAXONOMY = ROOT / "tests" / "fixtures" / "removed_taxonomy_redirects.txt"
REDIRECTS_FILE = ROOT / "static" / "_redirects"
SITE_HOST = "techinsight.pages.dev"

_REFRESH_RE = re.compile(
    r'<meta\s+http-equiv=["\']refresh["\']\s+content=["\'][^"\']*url=([^"\']+)["\']',
    flags=re.IGNORECASE,
)
_CANONICAL_RE = re.compile(
    r'<link\s+rel=["\']canonical["\']\s+href=["\']([^"\']+)["\']',
    flags=re.IGNORECASE,
)
_ATTR_RE = re.compile(
    r'\b(href|src)\s*=\s*(["\'])(.*?)\2', flags=re.IGNORECASE | re.DOTALL
)
_IMG_SRC_RE = re.compile(
    r'<img\b[^>]*?\bsrc\s*=\s*(["\'])(.*?)\1',
    flags=re.IGNORECASE | re.DOTALL,
)


def load_baseline_paths() -> set[str]:
    tree = ET.parse(BASELINE_SITEMAP)
    loc_tag = "{http://www.sitemaps.org/schemas/sitemap/0.9}loc"
    return {
        unquote(urlsplit(loc.text.strip()).path)
        for loc in tree.iter(loc_tag)
        if loc.text and loc.text.strip()
    }


def path_to_file(public: Path, path: str) -> Path | None:
    if path == "/":
        return public / "index.html"
    relative = path.lstrip("/")
    candidate = public / relative
    if path.endswith("/"):
        return candidate / "index.html"
    return candidate


def read_redirect_target(path: Path) -> str | None:
    if not path.is_file():
        return None
    text = path.read_text(encoding="utf-8")
    match = _REFRESH_RE.search(text)
    if not match:
        return None
    url = html.unescape(match.group(1)).strip()
    return unquote(urlsplit(url).path)


def page_redirect_target(public: Path, route: str) -> str | None:
    target = path_to_file(public, route)
    if target is None:
        return None
    return read_redirect_target(target)


def load_removed_taxonomy() -> dict[str, str]:
    mapping: dict[str, str] = {}
    for raw in REMOVED_TAXONOMY.read_text(encoding="utf-8").splitlines():
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        parts = line.split()
        if len(parts) not in (2, 3) or (len(parts) == 3 and parts[2] != "301"):
            raise AssertionError(f"bad removed taxonomy line: {raw!r}")
        mapping[parts[0]] = parts[1]
    return mapping


def load_redirects() -> dict[str, tuple[str, str]]:
    entries: dict[str, tuple[str, str]] = {}
    for raw in REDIRECTS_FILE.read_text(encoding="utf-8").splitlines():
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        parts = line.split()
        if len(parts) != 3:
            raise AssertionError(f"bad _redirects line: {raw!r}")
        entries[parts[0]] = (parts[1], parts[2])
    return entries


def front_matter(path: Path) -> dict:
    lines = path.read_text(encoding="utf-8").splitlines()
    end = lines.index("---", 1)
    data = yaml.safe_load("\n".join(lines[1:end]))
    if not isinstance(data, dict):
        raise AssertionError(f"front matter is not a mapping: {path}")
    return data


def collect_image_references(*, public: Path) -> set[str]:
    references: set[str] = set()
    token_re = re.compile(r"/images/[^\s\"'<>()\[\]]+")
    for source in (ROOT / "content" / "post").rglob("*.md"):
        for match in token_re.finditer(source.read_text(encoding="utf-8")):
            references.add(unquote(match.group(0)))
    for page in public.rglob("*.html"):
        text = page.read_text(encoding="utf-8")
        for match in _ATTR_RE.finditer(text):
            attr, _, raw_value = match.groups()
            value = html.unescape(raw_value).strip()
            if attr.lower() == "src" or "/images/" in value:
                path = unquote(urlsplit(value).path)
                if path.startswith("/images/"):
                    references.add(path)
    return references


class UrlMigrationTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.public = build_site()
        cls.baseline = load_baseline_paths()

    def test_baseline_sitemap_shape(self) -> None:
        self.assertTrue(BASELINE_SITEMAP.exists())
        self.assertEqual(len(self.baseline), 250)
        self.assertEqual(len([p for p in self.baseline if p.startswith("/p/")]), 88)
        self.assertEqual(
            len([p for p in self.baseline if p.startswith("/categories/")]), 26
        )
        self.assertEqual(len([p for p in self.baseline if p.startswith("/tags/")]), 130)

    def test_all_baseline_post_urls_have_pages(self) -> None:
        for route in sorted(p for p in self.baseline if p.startswith("/p/")):
            with self.subTest(route=route):
                target = path_to_file(self.public, route)
                self.assertIsNotNone(target)
                self.assertTrue(target.is_file(), f"missing post page for {route}")

    def test_current_post_urls_match_baseline(self) -> None:
        current = {
            "/" + page.parent.relative_to(self.public).as_posix() + "/"
            for page in (self.public / "p").rglob("index.html")
        }
        expected = {p for p in self.baseline if p.startswith("/p/")}
        self.assertEqual(current, expected)

    def test_drafts_are_not_in_production_output(self) -> None:
        drafts = [
            ROOT / "content" / "post" / "llm" / "001-wsl-env-startup.md",
            ROOT / "content" / "post" / "rust" / "rust_async_details" / "index.md",
        ]
        for draft in drafts:
            with self.subTest(draft=str(draft)):
                self.assertTrue(front_matter(draft).get("draft") is True)
                slug = _url_slug(draft, front_matter(draft))
                self.assertFalse((self.public / "p" / slug / "index.html").exists())

    def test_required_routes_exist(self) -> None:
        required = [
            "/",
            "/post/",
            "/categories/",
            "/tags/",
            "/index.xml",
            "/sitemap.xml",
            "/robots.txt",
        ]
        for route in required:
            with self.subTest(route=route):
                target = path_to_file(self.public, route)
                self.assertIsNotNone(target)
                self.assertTrue(target.is_file(), f"missing required route {route}")

    def test_legacy_redirects(self) -> None:
        expected = {
            "/archives/": "/post/",
            "/links/": "/",
            "/page/": "/",
            "/categories/example-category/": "/categories/",
        }
        for source, target in expected.items():
            with self.subTest(source=source):
                self.assertEqual(page_redirect_target(self.public, source), target)

    def test_search_route_is_redirect_or_oink_search(self) -> None:
        target = path_to_file(self.public, "/search/")
        self.assertIsNotNone(target)
        self.assertTrue(target.is_file(), "missing /search/ route")
        html_text = target.read_text(encoding="utf-8")
        is_redirect = read_redirect_target(target) is not None
        is_search = any(
            marker in html_text
            for marker in ("td-shell-search", "data-td-shell-search-open")
        )
        self.assertTrue(is_redirect or is_search)

    def test_redirects_file_matches_legacy_routes(self) -> None:
        entries = load_redirects()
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
                self.assertEqual(entries[source], (target, "301"))

    def test_missing_taxonomy_routes_are_redirected_and_recorded(self) -> None:
        missing = sorted(
            route
            for route in self.baseline
            if (route.startswith("/categories/") or route.startswith("/tags/"))
            and route not in {"/categories/", "/tags/", "/categories/example-category/"}
            and (
                not path_to_file(self.public, route).is_file()
                or read_redirect_target(path_to_file(self.public, route)) is not None
            )
        )
        self.assertTrue(missing, "expected some old taxonomy routes to be missing")
        fixture = load_removed_taxonomy()
        entries = load_redirects()
        for source in missing:
            with self.subTest(source=source):
                self.assertIn(source, fixture, f"unrecorded missing taxonomy: {source}")
                target = fixture[source]
                self.assertEqual(page_redirect_target(self.public, source), target)
                self.assertIn(source, entries)
                self.assertEqual(entries[source], (target, "301"))
                target_file = path_to_file(self.public, target)
                self.assertIsNotNone(target_file)
                self.assertTrue(target_file.is_file(), f"broken target {target}")
                self.assertIsNone(
                    read_redirect_target(target_file),
                    f"redirect chain {source} -> {target}",
                )

    def test_no_redirect_chains_and_valid_targets(self) -> None:
        for page in self.public.rglob("*.html"):
            with self.subTest(page=str(page.relative_to(self.public))):
                target = read_redirect_target(page)
                if target is None:
                    continue
                target_file = path_to_file(self.public, target)
                self.assertIsNotNone(target_file)
                self.assertTrue(target_file.is_file(), f"missing redirect target {target}")
                self.assertIsNone(
                    read_redirect_target(target_file),
                    f"redirect chain {page.relative_to(self.public)} -> {target}",
                )
        for source, (target, status) in load_redirects().items():
            with self.subTest(redirect=source):
                self.assertEqual(status, "301")
                self.assertTrue(target.startswith("/"), f"non-local target {target}")
                target_file = path_to_file(self.public, target)
                self.assertIsNotNone(target_file)
                self.assertTrue(target_file.is_file(), f"missing redirect target {target}")
                self.assertIsNone(
                    read_redirect_target(target_file),
                    f"redirect chain {source} -> {target}",
                )

    def test_internal_links_and_images_exist(self) -> None:
        missing: list[str] = []
        forbidden: list[str] = []
        for page in self.public.rglob("*.html"):
            page_route = "/" + page.relative_to(self.public).as_posix()
            if page_route.endswith("/index.html"):
                page_route = page_route[: -len("index.html")]
            text = page.read_text(encoding="utf-8")
            for match in _ATTR_RE.finditer(text):
                attr, _, raw_value = match.groups()
                attr = attr.lower()
                value = html.unescape(raw_value).strip()
                if not value or value.startswith(
                    ("#", "mailto:", "tel:", "javascript:", "data:", "blob:")
                ):
                    continue
                parsed = urlsplit(value)
                if parsed.scheme in ("http", "https"):
                    if parsed.netloc != SITE_HOST:
                        continue
                elif parsed.scheme:
                    continue
                elif parsed.netloc:
                    if parsed.netloc != SITE_HOST:
                        continue
                if value.startswith("//"):
                    if parsed.netloc != SITE_HOST:
                        continue
                path = unquote(parsed.path)
                if not path:
                    continue
                if not parsed.scheme and not parsed.netloc and not path.startswith("/"):
                    path = unquote(urlsplit(urljoin(page_route, value)).path)
                if "/static/" in path:
                    forbidden.append(
                        f"{page.relative_to(self.public)} {attr}={value!r} uses /static/"
                    )
                if attr == "src" and path.startswith("/post/") and path != "/post/":
                    forbidden.append(
                        f"{page.relative_to(self.public)} src={value!r} points under /post/"
                    )
                if not path.startswith("/"):
                    continue
                target = path_to_file(self.public, path)
                if target is None or not target.is_file():
                    missing.append(
                        f"{page.relative_to(self.public)} {attr}={value!r} -> {path}"
                    )
            for match in _IMG_SRC_RE.finditer(text):
                value = html.unescape(match.group(2)).strip()
                parsed = urlsplit(value)
                if parsed.scheme in ("http", "https") and parsed.netloc != SITE_HOST:
                    missing.append(
                        f"{page.relative_to(self.public)} external image {value!r}"
                    )
                    continue
                if parsed.scheme in ("data",):
                    continue
                path = unquote(parsed.path)
                if not path.startswith("/"):
                    path = unquote(urlsplit(urljoin(page_route, value)).path)
                target = path_to_file(self.public, path)
                if target is None or not target.is_file():
                    missing.append(
                        f"{page.relative_to(self.public)} img src={value!r} -> {path}"
                    )
        self.assertEqual(forbidden, [], "\n".join(forbidden[:20]))
        self.assertEqual(missing, [], "\n".join(missing[:20]))

    def test_static_images_are_referenced(self) -> None:
        referenced = collect_image_references(public=self.public)
        all_images = sorted(p for p in (ROOT / "static" / "images").rglob("*") if p.is_file())
        unreferenced = [
            str(path.relative_to(ROOT / "static"))
            for path in all_images
            if "/" + path.relative_to(ROOT / "static").as_posix() not in referenced
        ]
        self.assertEqual(unreferenced, [], f"unreferenced static images: {unreferenced}")

    def test_cover_files_match_post_keys(self) -> None:
        posts = [
            path
            for path in (ROOT / "content" / "post").rglob("*.md")
            if path.name != "_index.md"
        ]
        keys = {post_key(path) for path in posts}
        self.assertEqual(len(keys), 90)
        covers_dir = ROOT / "static" / "images" / "covers"
        covers = {path.name for path in covers_dir.iterdir() if path.is_file()}
        expected = {f"{key}.webp" for key in keys}
        self.assertEqual(covers, expected)
        self.assertEqual(len([name for name in covers if name.endswith(".webp")]), 90)


if __name__ == "__main__":
    unittest.main()
