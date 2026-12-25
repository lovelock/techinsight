#!/usr/bin/env python3
"""Build per-batch contact sheets of rendered article illustrations."""

from __future__ import annotations

import argparse
import json
import math
import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

try:
    from .palette import BG, INK, PAPER
except ImportError:  # pragma: no cover - direct script execution
    from palette import BG, INK, PAPER

ROOT = Path(__file__).resolve().parents[2]
MANIFEST = ROOT / "tools" / "content_batches.json"
COVERS_DIR = ROOT / "static" / "images" / "covers"
POSTS_DIR = ROOT / "static" / "images" / "posts"

THUMB_WIDTH = 360
THUMB_HEIGHT = 240
GAP = 16
MARGIN = 16
LABEL_HEIGHT = 24
PLACEHOLDER_RED = (200, 45, 45)
WHITE = (255, 255, 255)

_FONT_CANDIDATES = (
    "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
    "/usr/share/fonts/TTF/DejaVuSans.ttf",
    "/usr/share/fonts/liberation/LiberationSans-Regular.ttf",
    "/usr/share/fonts/truetype/liberation/LiberationSans-Regular.ttf",
)


def post_key(path: Path) -> str:
    """Return the canonical key for a post file or leaf bundle."""
    path = Path(path)
    if path.name == "index.md":
        return path.parent.name
    return path.stem


def collect_batch_images(batch_id: int) -> list[Path]:
    """Collect cover and inline WebP paths for every post in ``batch_id``."""
    data = json.loads(MANIFEST.read_text(encoding="utf-8"))
    batches = data.get("batches", [])
    batch = next((item for item in batches if item.get("id") == batch_id), None)
    if batch is None:
        raise ValueError(f"unknown batch {batch_id} in {MANIFEST}")

    images: list[Path] = []
    for post in batch.get("posts", []):
        key = post_key(Path(post))
        images.append(COVERS_DIR / f"{key}.webp")
        inline_dir = POSTS_DIR / key
        if inline_dir.is_dir():
            images.extend(sorted(path for path in inline_dir.glob("*.webp") if path.is_file()))
    return images


def _load_label_font(size: int = 14) -> ImageFont.ImageFont:
    for candidate in _FONT_CANDIDATES:
        if Path(candidate).is_file():
            try:
                return ImageFont.truetype(candidate, size)
            except OSError:
                continue
    return ImageFont.load_default()


def _fit_label(text: str, max_width: int, font: ImageFont.ImageFont) -> str:
    if not text:
        return text
    probe = ImageDraw.Draw(Image.new("RGB", (1, 1)))
    if probe.textbbox((0, 0), text, font=font)[2] <= max_width:
        return text
    ellipsis = "…"
    trimmed = text
    while len(trimmed) > 1:
        trimmed = trimmed[:-1]
        if probe.textbbox((0, 0), trimmed + ellipsis, font=font)[2] <= max_width:
            return trimmed + ellipsis
    return ellipsis


def _draw_cell(
    sheet: Image.Image,
    draw: ImageDraw.ImageDraw,
    path: Path,
    x: int,
    y: int,
    font: ImageFont.ImageFont,
) -> None:
    draw.rectangle(
        [x, y, x + THUMB_WIDTH - 1, y + THUMB_HEIGHT - 1], fill=BG
    )
    try:
        if not path.is_file():
            raise FileNotFoundError(path)
        with Image.open(path) as source:
            thumb = source.convert("RGB")
            thumb.thumbnail(
                (THUMB_WIDTH, THUMB_HEIGHT), Image.Resampling.LANCZOS
            )
            offset_x = x + (THUMB_WIDTH - thumb.width) // 2
            offset_y = y + (THUMB_HEIGHT - thumb.height) // 2
            sheet.paste(thumb, (offset_x, offset_y))
    except Exception:
        draw.rectangle(
            [x, y, x + THUMB_WIDTH - 1, y + THUMB_HEIGHT - 1],
            fill=PLACEHOLDER_RED,
        )
        label = "MISSING"
        bbox = draw.textbbox((0, 0), label, font=font)
        text_w = bbox[2] - bbox[0]
        text_h = bbox[3] - bbox[1]
        draw.text(
            (x + (THUMB_WIDTH - text_w) // 2, y + (THUMB_HEIGHT - text_h) // 2),
            label,
            fill=WHITE,
            font=font,
        )

    label = _fit_label(path.name, THUMB_WIDTH - 4, font)
    draw.text((x + 2, y + THUMB_HEIGHT + 4), label, fill=INK, font=font)




def make_contact_sheet(
    images: list[Path], out: Path, *, columns: int = 4
) -> None:
    """Render thumbnails with filename labels and red missing-file placeholders."""
    if columns < 1:
        raise ValueError("columns must be at least 1")
    out = Path(out)
    out.parent.mkdir(parents=True, exist_ok=True)

    list_images = [Path(image) for image in images]
    rows = max(1, math.ceil(len(list_images) / columns))
    cell_height = THUMB_HEIGHT + LABEL_HEIGHT
    sheet_width = 2 * MARGIN + columns * THUMB_WIDTH + (columns - 1) * GAP
    sheet_height = 2 * MARGIN + rows * cell_height + (rows - 1) * GAP

    sheet = Image.new("RGB", (sheet_width, sheet_height), PAPER)
    draw = ImageDraw.Draw(sheet)
    font = _load_label_font()

    for index, path in enumerate(list_images):
        row, column = divmod(index, columns)
        x = MARGIN + column * (THUMB_WIDTH + GAP)
        y = MARGIN + row * (cell_height + GAP)
        _draw_cell(sheet, draw, path, x, y, font)

    if not list_images:
        draw.text(
            (MARGIN, MARGIN), "No images", fill=INK, font=font
        )

    sheet.save(out, format="JPEG", quality=88)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--batch", type=int, required=True, metavar="N")
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args(argv)
    images = collect_batch_images(args.batch)
    make_contact_sheet(images, args.out)
    print(f"{args.out}: {len(images)} images")
    return 0


if __name__ == "__main__":
    sys.exit(main())
