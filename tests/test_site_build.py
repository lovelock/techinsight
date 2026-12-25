"""Build and configuration checks for the OINK-based Tech In Sight site."""

from __future__ import annotations

import sys
import unittest
from pathlib import Path

import yaml

sys.path.insert(0, str(Path(__file__).resolve().parent))
from support import ROOT, build_site  # noqa: E402


class SiteBuildTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.config = yaml.safe_load((ROOT / "hugo.yaml").read_text())

    def test_oink_only_module(self) -> None:
        gomod = (ROOT / "go.mod").read_text()
        assert "github.com/pgsty/oink v1.9.1" in gomod
        assert "hugo-theme-stack" not in gomod

        cfg = self.config
        assert cfg["module"]["imports"] == [{"path": "github.com/pgsty/oink"}]
        assert cfg["baseURL"].rstrip("/") == "https://techinsight.pages.dev"
        assert cfg["title"] == "Tech In Sight"
        assert cfg["defaultContentLanguage"] == "zh-cn"
        assert cfg["markup"]["goldmark"]["renderer"]["unsafe"] is True
        assert cfg["markup"]["goldmark"]["parser"]["attribute"]["block"] is True
        assert (
            cfg["markup"]["goldmark"]["parser"][
                "wrapStandAloneImageWithinParagraph"
            ]
            is False
        )
        assert cfg["markup"]["highlight"]["noClasses"] is False

    def test_site_settings(self) -> None:
        cfg = self.config
        assert cfg["enableRobotsTXT"] is True
        assert cfg["params"]["description"] == "聊聊技术，聊聊人生"
        assert cfg["params"]["offline_search"] is True
        ui = cfg["params"]["ui"]
        assert ui["preset"] == "paper"
        assert ui["preset_menu"] == [
            "paper",
            "slate",
            "github",
            "ink",
            "news",
            "terminal",
        ]
        assert ui["dark_mode"] is True
        assert ui["featured_image"] == "banner"
        assert ui["blog_section"] == "post"
        assert "logo" not in cfg["params"]
        assert "wordmark" not in cfg["params"]
        assert cfg["outputs"]["home"] == ["HTML", "RSS", "markdown", "LLMS"]
        assert cfg["outputs"]["page"] == ["HTML", "markdown"]
        assert cfg["outputs"]["section"] == [
            "HTML",
            "RSS",
            "print",
            "markdown",
        ]
        assert cfg["languages"]["zh-cn"]["label"]
        assert cfg["languages"]["zh-cn"]["locale"]
        assert cfg["languages"]["zh-cn"]["weight"] == 1

        comments = cfg["params"].get("comments")
        assert not comments or not comments.get("enable")

        passthrough = (
            cfg["markup"]["goldmark"].get("extensions", {}).get("passthrough", {})
        )
        assert passthrough.get("enable") is True
        delimiters = passthrough.get("delimiters", {})
        assert delimiters["block"] == [[r"\[", r"\]"], ["$$", "$$"]]
        assert delimiters["inline"] == [[r"\(", r"\)"]]
        # Single-dollar math is intentionally unsupported.
        assert all(item not in ("$", "$$") for item in delimiters["inline"])

    def test_stack_files_removed(self) -> None:
        removed = [
            "config",
            "layouts/_default",
            "layouts/partials",
            "assets/scss",
            "assets/img",
            "image.py",
            "content/cleaner.py",
            ".github/workflows/update-theme.yml",
        ]
        for relative in removed:
            with self.subTest(path=relative):
                assert not (ROOT / relative).exists(), f"{relative} should be removed"

        for shortcode in ["layouts/shortcodes/callout.html", "layouts/shortcodes/bilibili.html"]:
            with self.subTest(shortcode=shortcode):
                assert not (ROOT / shortcode).exists(), f"{shortcode} should be removed"
        for favicon in [
            "static/favicon.ico",
            "static/favicon.png",
            "static/apple-touch-icon.png",
            "static/googlef90cf55587a49c13.html",
        ]:
            with self.subTest(favicon=favicon):
                assert (ROOT / favicon).exists(), f"{favicon} should be retained"

    def test_math_pages_render_katex(self) -> None:
        destination = build_site()
        math_pages = [
            "p/线性代数快速入门从矩阵到线性方程组用例子看懂核心概念/index.html",
            "p/java基础/index.html",
            "p/深度解构-flink2000-并行度下的性能延迟与一致性博弈/index.html",
        ]
        for relative in math_pages:
            with self.subTest(page=relative):
                html = (destination / relative).read_text(encoding="utf-8")
                assert 'class="katex"' in html, f"{relative} did not render KaTeX"
                assert r"\(" not in html, f"{relative} leaked inline LaTeX source"
                assert "$$" not in html, f"{relative} leaked block LaTeX source"

    def test_build_site(self) -> None:
        destination = build_site()
        assert destination == Path("/tmp/opencode/techinsight-build-prod")
        assert (destination / "index.html").exists()
        assert (destination / "post/index.html").exists()
        # A second call uses the cached build result.
        assert build_site() == destination


if __name__ == "__main__":
    unittest.main()
