"""Tests for the shared SVG-to-WebP illustration toolkit."""

from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

from PIL import Image

from tools.illustrations import palette
from tools.illustrations.contact_sheet import collect_batch_images, make_contact_sheet, post_key
from tools.illustrations.render import svg_to_webp

ROOT = Path(__file__).resolve().parents[1]

SIMPLE_SVG = """\
<svg xmlns="http://www.w3.org/2000/svg" width="1600" height="900" viewBox="0 0 1600 900">
  <rect width="1600" height="900" fill="#FBF8F1"/>
  <rect x="120" y="120" width="1360" height="660" rx="32" fill="#F2D9C8"/>
  <circle cx="800" cy="450" r="180" fill="#C36D3F"/>
  <text x="800" y="470" text-anchor="middle" font-size="72" fill="#22201B">OINK</text>
</svg>
"""


class PaletteTest(unittest.TestCase):
    def test_constants_exact(self) -> None:
        expected = {
            "INK": "#22201B",
            "PAPER": "#FBF8F1",
            "BG": "#F3EEE4",
            "COPPER": "#C36D3F",
            "COPPER_DEEP": "#9C5530",
            "COPPER_SOFT": "#F2D9C8",
            "BLUE": "#3E6F91",
            "BLUE_SOFT": "#D9E5ED",
            "SAGE": "#7D8C6F",
            "SAGE_SOFT": "#E1E7D8",
            "MUSTARD": "#DDAA4A",
        }
        for name, value in expected.items():
            self.assertEqual(getattr(palette, name), value, name)

    def test_font_stacks(self) -> None:
        for name in ("SANS_FONT", "MONO_FONT"):
            value = getattr(palette, name)
            self.assertIsInstance(value, str)
            self.assertTrue(value.strip(), name)
        self.assertIn("DejaVu", palette.SANS_FONT)
        self.assertIn("Liberation", palette.SANS_FONT)
        self.assertIn("DejaVu", palette.MONO_FONT)
        self.assertIn("Liberation", palette.MONO_FONT)

    def test_background_defs(self) -> None:
        defs = palette.background_defs()
        self.assertIsInstance(defs, str)
        for pattern_id in ("dots", "hatch", "grain"):
            self.assertIn(f'id="{pattern_id}"', defs)


class RenderTest(unittest.TestCase):
    def test_svg_to_webp(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            svg = root / "sample.svg"
            out = root / "nested" / "sample.webp"
            svg.write_text(SIMPLE_SVG, encoding="utf-8")

            size = svg_to_webp(svg, out, max_kb=500)

            self.assertTrue(out.is_file())
            self.assertEqual(out.stat().st_size, size)
            with Image.open(out) as image:
                self.assertEqual(image.format, "WEBP")
                self.assertEqual(image.size, (1600, 900))

    def test_svg_to_webp_raises_when_over_limit(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            svg = root / "sample.svg"
            out = root / "sample.webp"
            svg.write_text(SIMPLE_SVG, encoding="utf-8")

            with self.assertRaises(RuntimeError):
                svg_to_webp(svg, out, max_kb=1)


class ContactSheetTest(unittest.TestCase):
    def test_make_contact_sheet(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            images = []
            for name, color in (("first.png", "#C36D3F"), ("second.png", "#3E6F91")):
                path = root / name
                Image.new("RGB", (800, 450), color).save(path)
                images.append(path)
            out = root / "sheet.jpg"

            make_contact_sheet(images, out, columns=2)

            self.assertTrue(out.is_file())
            with Image.open(out) as image:
                self.assertEqual(image.format, "JPEG")

    def test_missing_image_gets_placeholder(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            existing = root / "existing.png"
            Image.new("RGB", (800, 450), "#C36D3F").save(existing)
            missing = root / "missing.png"
            out = root / "sheet.jpg"

            make_contact_sheet([existing, missing], out, columns=2)

            self.assertTrue(out.is_file())
            with Image.open(out) as image:
                self.assertEqual(image.format, "JPEG")
                self.assertIn("red", self._dominant_color_name(image))

    @staticmethod
    def _dominant_color_name(image: Image.Image) -> str:
        data = image.convert("RGB").resize((32, 32)).tobytes()
        pixels = len(data) // 3
        red = sum(
            1
            for offset in range(0, len(data), 3)
            if data[offset] > 150
            and data[offset + 1] < 90
            and data[offset + 2] < 90
        )
        return "red" if red > pixels // 4 else "other"

    def test_post_key_matches_content_lint(self) -> None:
        self.assertEqual(post_key(Path("content/post/cmake/cmake-with-ninja.md")), "cmake-with-ninja")
        self.assertEqual(
            post_key(Path("content/post/cmake/learn-cmake-in-30-min/index.md")),
            "learn-cmake-in-30-min",
        )

    def test_collect_batch_images_includes_each_cover(self) -> None:
        manifest = json.loads((ROOT / "tools" / "content_batches.json").read_text(encoding="utf-8"))
        batch = next(item for item in manifest["batches"] if item["id"] == 0)
        images = collect_batch_images(0)
        for post in batch["posts"]:
            key = post_key(Path(post))
            cover = ROOT / "static" / "images" / "covers" / f"{key}.webp"
            self.assertIn(cover, images)


if __name__ == "__main__":
    unittest.main()
