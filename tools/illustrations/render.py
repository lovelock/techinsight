#!/usr/bin/env python3
"""Render SVG sources to size-limited WebP illustrations with rsvg-convert."""

from __future__ import annotations

import argparse
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

from PIL import Image

TEMP_DIR = Path("/tmp/opencode")
WEBP_QUALITIES = tuple(range(90, 34, -5))


def svg_to_webp(
    svg_path: Path,
    webp_path: Path,
    *,
    width: int = 1600,
    height: int = 900,
    max_kb: int = 150,
) -> int:
    """Render ``svg_path`` to WebP at ``width`` x ``height`` within ``max_kb``.

    Returns the actual byte size of the written WebP. Raises ``RuntimeError``
    if rendering fails or even quality 40 exceeds the size budget.
    """
    svg_path = Path(svg_path)
    webp_path = Path(webp_path)
    webp_path.parent.mkdir(parents=True, exist_ok=True)
    TEMP_DIR.mkdir(parents=True, exist_ok=True)

    png_tmp: Path | None = None
    webp_tmp: Path | None = None
    try:
        with tempfile.NamedTemporaryFile(
            dir=TEMP_DIR, prefix="illustration-", suffix=".png", delete=False
        ) as handle:
            png_tmp = Path(handle.name)
        with tempfile.NamedTemporaryFile(
            dir=TEMP_DIR, prefix="illustration-", suffix=".webp", delete=False
        ) as handle:
            webp_tmp = Path(handle.name)

        result = subprocess.run(
            [
                "rsvg-convert",
                "-w",
                str(width),
                "-h",
                str(height),
                "-o",
                str(png_tmp),
                str(svg_path),
            ],
            capture_output=True,
            text=True,
            check=False,
        )
        if result.returncode != 0:
            raise RuntimeError(
                f"rsvg-convert failed for {svg_path}: {result.stderr.strip()}"
            )

        limit = max_kb * 1024
        with Image.open(png_tmp) as rendered:
            if rendered.mode == "RGBA":
                alpha = rendered.getchannel("A")
                if alpha.getextrema()[0] == 255:
                    image = rendered.convert("RGB")
                else:
                    image = rendered.copy()
            else:
                image = rendered.convert("RGB")

            for quality in WEBP_QUALITIES:
                image.save(webp_tmp, format="WEBP", quality=quality, method=4)
                size = webp_tmp.stat().st_size
                if size <= limit:
                    shutil.copyfile(webp_tmp, webp_path)
                    return size

        raise RuntimeError(
            f"{webp_path} exceeds {max_kb} KB even at WebP quality "
            f"{WEBP_QUALITIES[-1]}"
        )
    finally:
        for temp_path in (png_tmp, webp_tmp):
            if temp_path is not None:
                temp_path.unlink(missing_ok=True)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("svg", type=Path, help="input SVG file")
    parser.add_argument("webp", type=Path, help="output WebP file")
    parser.add_argument("--width", type=int, default=1600)
    parser.add_argument("--height", type=int, default=900)
    parser.add_argument("--max-kb", type=int, default=150)
    args = parser.parse_args(argv)
    size = svg_to_webp(
        args.svg,
        args.webp,
        width=args.width,
        height=args.height,
        max_kb=args.max_kb,
    )
    print(f"{args.webp}: {size} bytes")
    return 0


if __name__ == "__main__":
    sys.exit(main())
