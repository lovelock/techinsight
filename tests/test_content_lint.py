"""Tests for the OINK content linter using an isolated fake root."""

from __future__ import annotations

import contextlib
import io
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import yaml
from PIL import Image

from tools import content_lint
from tools.content_lint import lint_post, post_key

ALLOWED_CATEGORIES = [
    "in-action",
    "theory",
    "records",
    "tech",
    "research",
    "后端开发",
    "系统设计",
    "技术文章",
    "软件开发",
    "人工智能",
    "工程效率",
    "数学",
    "Java",
    "Python",
    "Rust",
    "Go",
    "macOS",
    "Linux",
    "Windows",
    "Hugo",
    "CMake",
    "Git",
    "LLM",
    "DevOps",
    "Flink",
    "Code",
    "VS Code",
    "PHP",
    "Spring Boot",
]

BASE_POST = """---
title: Demo
date: 2026-01-02T03:04:05+08:00
description: 这是一段用于测试内容规范的示例摘要，长度满足三十到一百二十个字符的要求。
categories: [Rust]
tags: [Rust, Testing]
images: [/images/covers/demo.webp]
draft: false
---

正文第一段，包含一个[站内链接](/p/demo/)、一个[外部链接](https://example.com)和一个[锚点](#section)。

行内代码里的 `[假链接](../ignored.md)` 不应被检查。

```python
print("hello")
```
"""


class ContentLintTest(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.root = Path(self._tmp.name)
        (self.root / "content" / "post" / "demo").mkdir(parents=True)
        (self.root / "static" / "images" / "covers").mkdir(parents=True)
        (self.root / "tools").mkdir()
        self.post = self.root / "content" / "post" / "demo" / "demo.md"
        self.cover = self.root / "static" / "images" / "covers" / "demo.webp"
        Image.new("RGB", (1600, 900), (239, 229, 213)).save(
            self.cover, format="WEBP", quality=80
        )
        taxonomy = {
            "categories": {
                "aliases": {"rust": "Rust", "java": "Java"},
                "allowed": ALLOWED_CATEGORIES,
            },
            "tags": {"aliases": {"rust": "Rust", "java": "Java"}},
        }
        (self.root / "tools" / "taxonomy.yaml").write_text(
            yaml.safe_dump(taxonomy, allow_unicode=True, sort_keys=False),
            encoding="utf-8",
        )
        self.write_post(BASE_POST)

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def write_post(self, text: str) -> None:
        self.post.write_text(text, encoding="utf-8")

    def lint(self, text: str) -> list[str]:
        self.write_post(text)
        return lint_post(self.post, root=self.root)

    def assert_error_contains(self, text: str, keyword: str) -> None:
        errors = self.lint(text)
        self.assertTrue(errors, f"expected an error containing {keyword!r}")
        self.assertTrue(
            any(keyword in error for error in errors),
            f"expected {keyword!r} in {errors!r}",
        )

    def test_valid_post_has_no_errors(self) -> None:
        self.assertEqual(self.lint(BASE_POST), [])

    def test_post_key(self) -> None:
        self.assertEqual(post_key(self.post), "demo")
        self.assertEqual(
            post_key(self.root / "content" / "post" / "bundle" / "index.md"),
            "bundle",
        )

    def test_missing_description(self) -> None:
        text = BASE_POST.replace(
            "description: 这是一段用于测试内容规范的示例摘要，长度满足三十到一百二十个字符的要求。\n",
            "",
        )
        self.assert_error_contains(text, "description")

    def test_rejects_stack_math_field(self) -> None:
        text = BASE_POST.replace("draft: false\n", "draft: false\nmath: true\n")
        self.assert_error_contains(text, "math")

    def test_rejects_unnormalized_category(self) -> None:
        text = BASE_POST.replace("categories: [Rust]", "categories: [rust]")
        self.assert_error_contains(text, "rust")

    def test_rejects_single_tag(self) -> None:
        text = BASE_POST.replace("tags: [Rust, Testing]", "tags: [Rust]")
        self.assert_error_contains(text, "tags")

    def test_rejects_h1(self) -> None:
        self.assert_error_contains(BASE_POST + "\n# 重复标题\n", "H1")

    def test_rejects_code_fence_without_language(self) -> None:
        text = BASE_POST.replace("```python", "```")
        self.assert_error_contains(text, "language")

    def test_rejects_more_marker(self) -> None:
        self.assert_error_contains(BASE_POST + "\n<!--more-->\n", "more")

    def test_rejects_old_post_link(self) -> None:
        text = BASE_POST.replace("/p/demo/", "/post/java/foo/")
        self.assert_error_contains(text, "/post/java/foo/")

    def test_rejects_post_link_without_trailing_slash(self) -> None:
        text = BASE_POST.replace("/p/demo/", "/p/demo")
        self.assert_error_contains(text, "invalid post link format")

    def test_rejects_missing_body_image(self) -> None:
        text = BASE_POST + "\n![missing](/images/posts/demo/missing.webp)\n"
        self.assert_error_contains(text, "missing image")

    def test_rejects_relative_link(self) -> None:
        text = BASE_POST.replace("/p/demo/", "../other.md")
        self.assert_error_contains(text, "relative")

    def test_rejects_non_boolean_draft(self) -> None:
        text = BASE_POST.replace("draft: false", 'draft: "no"')
        self.assert_error_contains(text, "draft")

    def test_rejects_tag_alias_raw_key(self) -> None:
        text = BASE_POST.replace("tags: [Rust, Testing]", "tags: [java, Testing]")
        self.assert_error_contains(text, "java")

    def test_rejects_bad_description_length(self) -> None:
        text = BASE_POST.replace(
            "description: 这是一段用于测试内容规范的示例摘要，长度满足三十到一百二十个字符的要求。",
            "description: 太短了",
        )
        self.assert_error_contains(text, "description")

    def test_rejects_wrong_cover_dimensions(self) -> None:
        Image.new("RGB", (800, 450), (239, 229, 213)).save(
            self.cover, format="WEBP", quality=80
        )
        self.assert_error_contains(BASE_POST, "1600x900")

    def test_rejects_missing_html_image(self) -> None:
        text = BASE_POST + '\n<img src="/images/posts/demo/missing.webp">\n'
        self.assert_error_contains(text, "missing image")

    def test_draft_post_may_link_to_draft(self) -> None:
        target = self.root / "content" / "post" / "draft-target" / "index.md"
        target.parent.mkdir()
        target.write_text(
            "---\ntitle: Draft Target\ndraft: true\n---\n", encoding="utf-8"
        )

        draft_source = BASE_POST.replace(
            "/p/demo/", "/p/draft-target/"
        ).replace("draft: false", "draft: true")
        self.assertEqual(self.lint(draft_source), [])

        published_source = BASE_POST.replace("/p/demo/", "/p/draft-target/")
        self.assert_error_contains(published_source, "draft")

    def test_post_links_resolve_title_slug_not_post_key(self) -> None:
        other = self.root / "content" / "post" / "demo" / "other.md"
        other.write_text("---\ntitle: Other Title\n---\n", encoding="utf-8")
        self.assertEqual(
            self.lint(BASE_POST.replace("/p/demo/", "/p/other-title/")), []
        )
        self.assert_error_contains(
            BASE_POST.replace("/p/demo/", "/p/other/"), "not found"
        )

    def test_post_links_resolve_explicit_slug_override(self) -> None:
        other = self.root / "content" / "post" / "demo" / "other.md"
        other.write_text(
            "---\ntitle: Other Title\nslug: pinned-url\n---\n", encoding="utf-8"
        )
        self.assertEqual(
            self.lint(BASE_POST.replace("/p/demo/", "/p/pinned-url/")), []
        )
        self.assert_error_contains(
            BASE_POST.replace("/p/demo/", "/p/other-title/"), "not found"
        )

    def test_cli_uses_root_and_exit_code(self) -> None:
        with mock.patch.object(content_lint, "ROOT", self.root):
            with contextlib.redirect_stdout(io.StringIO()):
                self.assertEqual(content_lint.main([str(self.post)]), 0)
            self.write_post(
                BASE_POST.replace(
                    "description: 这是一段用于测试内容规范的示例摘要，长度满足三十到一百二十个字符的要求。\n",
                    "",
                )
            )
            stdout = io.StringIO()
            with contextlib.redirect_stdout(stdout):
                self.assertEqual(content_lint.main([str(self.post)]), 1)
            self.assertIn("description", stdout.getvalue())

    def test_all_posts_and_cli_exclude_section_index(self) -> None:
        section = self.root / "content" / "post" / "_index.md"
        section.write_text(
            "---\ntitle: Section Index\ntype: blog\n---\n\nSection body.\n",
            encoding="utf-8",
        )
        self.assertEqual(content_lint._all_posts(self.root), [self.post])
        with mock.patch.object(content_lint, "ROOT", self.root):
            stdout = io.StringIO()
            with contextlib.redirect_stdout(stdout):
                self.assertEqual(content_lint.main([]), 0)
            self.assertEqual(stdout.getvalue(), "")

    def test_post_corpus_excludes_section_index(self) -> None:
        section = self.root / "content" / "post" / "_index.md"
        section.write_text(
            "---\ntitle: Section Index\nslug: section-index\ndraft: true\n---\n",
            encoding="utf-8",
        )
        corpus = content_lint._post_corpus(self.root)
        self.assertNotIn("section-index", corpus)
        self.assertEqual(corpus.get("demo"), False)

    def test_explicit_section_index_path_still_lints(self) -> None:
        section = self.root / "content" / "post" / "_index.md"
        section.write_text(
            "---\ntitle: Section Index\ntype: blog\n---\n\nBody.\n",
            encoding="utf-8",
        )
        errors = lint_post(section, root=self.root)
        self.assertIn("forbidden front matter field: type", errors)


if __name__ == "__main__":
    unittest.main()
