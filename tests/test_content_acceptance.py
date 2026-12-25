"""Global acceptance tests for OINK post content and illustrations."""

from __future__ import annotations

import unittest
from pathlib import Path

import yaml
from PIL import Image

from tools.content_lint import COVER_MAX_BYTES, COVER_SIZE, lint_post, post_key

ROOT = Path(__file__).resolve().parents[1]
POSTS_ROOT = ROOT / "content" / "post"
COVERS_DIR = ROOT / "static" / "images" / "covers"
SVG_COVERS_DIR = ROOT / "tools" / "illustrations" / "svg" / "covers"


def iter_posts() -> list[Path]:
    """Return every article source, excluding the section index."""
    if not POSTS_ROOT.is_dir():
        return []
    return sorted(
        path
        for path in POSTS_ROOT.rglob("*.md")
        if path.name != "_index.md"
    )


def read_front_matter(path: Path) -> tuple[dict | None, str | None]:
    """Parse a post's YAML front matter, returning an error string on failure."""
    try:
        lines = path.read_text(encoding="utf-8").splitlines()
    except OSError as exc:
        return None, f"cannot read post: {exc}"
    if not lines or lines[0] != "---":
        return None, "front matter must start with --- on the first line"
    end = next((i for i in range(1, len(lines)) if lines[i].strip() == "---"), None)
    if end is None:
        return None, "front matter is not closed with ---"
    try:
        front = yaml.safe_load("\n".join(lines[1:end]))
    except yaml.YAMLError as exc:
        return None, f"invalid front matter YAML: {exc}"
    if not isinstance(front, dict):
        return None, "front matter must be a YAML mapping"
    return front, None


class ContentAcceptanceTest(unittest.TestCase):
    def test_post_count_is_90(self) -> None:
        posts = iter_posts()
        self.assertEqual(len(posts), 90, "expected exactly 90 articles under content/post")

    def test_all_posts_pass_content_lint(self) -> None:
        posts = iter_posts()
        failures: dict[str, list[str]] = {}
        for path in posts:
            errors = lint_post(path)
            if errors:
                failures[path.relative_to(ROOT).as_posix()] = errors
        if failures:
            lines = [
                f"{rel}: {error}"
                for rel, post_errors in failures.items()
                for error in post_errors
            ]
            sample = "\n".join(lines[:25])
            self.fail(
                f"{len(failures)} of {len(posts)} posts failed content lint "
                f"({len(lines)} errors):\n{sample}"
            )

    def test_front_matter_has_no_math_field(self) -> None:
        offenders: list[str] = []
        for path in iter_posts():
            front, error = read_front_matter(path)
            if error is not None:
                offenders.append(
                    f"{path.relative_to(ROOT).as_posix()}: {error}"
                )
                continue
            assert front is not None
            if "math" in front:
                offenders.append(path.relative_to(ROOT).as_posix())
        self.assertFalse(
            offenders,
            "Stack math field must be removed from front matter:\n"
            + "\n".join(offenders[:25]),
        )

    def test_covers_are_unique_and_valid_webp(self) -> None:
        posts = iter_posts()
        errors: list[str] = []
        referenced: list[str] = []
        for path in posts:
            rel = path.relative_to(ROOT).as_posix()
            front, error = read_front_matter(path)
            if error is not None:
                errors.append(f"{rel}: {error}")
                continue
            assert front is not None
            images = front.get("images")
            if not isinstance(images, list) or not images or not isinstance(images[0], str):
                errors.append(f"{rel}: images[0] must be the cover path")
                continue
            cover = images[0]
            referenced.append(cover)
            if not cover.startswith("/images/"):
                errors.append(f"{rel}: cover path must start with /images/: {cover}")
                continue
            cover_path = ROOT / "static" / cover.lstrip("/")
            if not cover_path.is_file():
                errors.append(f"{rel}: missing cover file {cover}")
                continue
            if cover_path.stat().st_size > COVER_MAX_BYTES:
                errors.append(f"{rel}: cover exceeds 150 KiB: {cover}")
            try:
                with Image.open(cover_path) as image:
                    image_format = image.format
                    image_size = image.size
            except Exception as exc:  # Pillow raises several image errors
                errors.append(f"{rel}: invalid cover image {cover}: {exc}")
                continue
            if image_format != "WEBP":
                errors.append(f"{rel}: cover must be WebP, got {image_format}: {cover}")
            if image_size != COVER_SIZE:
                errors.append(
                    f"{rel}: cover must be 1600x900, got "
                    f"{image_size[0]}x{image_size[1]}: {cover}"
                )

        duplicates = sorted(
            {cover for cover in referenced if referenced.count(cover) > 1}
        )
        if duplicates:
            errors.append("duplicate cover references: " + ", ".join(duplicates))
        expected_unique = len(set(referenced))
        if not errors and expected_unique != len(posts):
            errors.append(
                f"expected {len(posts)} unique covers, got {expected_unique}"
            )
        self.assertFalse(errors, "\n".join(errors[:25]))

    def test_cover_directories_match_post_keys(self) -> None:
        keys = {post_key(path) for path in iter_posts()}
        expected_webp = {f"{key}.webp" for key in keys}
        expected_svg = {f"{key}.svg" for key in keys}

        self.assertTrue(
            COVERS_DIR.is_dir(),
            f"missing cover directory: {COVERS_DIR.relative_to(ROOT)}",
        )
        actual_webp = {
            path.name for path in COVERS_DIR.iterdir() if path.is_file()
        }
        self.assertEqual(expected_webp, actual_webp, "cover WebP set mismatch")

        self.assertTrue(
            SVG_COVERS_DIR.is_dir(),
            f"missing SVG cover directory: {SVG_COVERS_DIR.relative_to(ROOT)}",
        )
        actual_svg = {
            path.name for path in SVG_COVERS_DIR.iterdir() if path.is_file()
        }
        self.assertEqual(expected_svg, actual_svg, "cover SVG source set mismatch")


if __name__ == "__main__":
    unittest.main()
