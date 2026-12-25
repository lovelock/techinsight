#!/usr/bin/env python3
"""Build and verify the deterministic content rewrite batch manifest."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
MANIFEST = ROOT / "tools" / "content_batches.json"
BATCH_COUNT = 8


def iter_posts() -> list[str]:
    """Return repository-relative post paths in deterministic order."""
    post_root = ROOT / "content" / "post"
    return sorted(
        path.relative_to(ROOT).as_posix()
        for path in post_root.rglob("*.md")
        if path.name != "_index.md"
    )


def build_manifest() -> dict[str, object]:
    posts = iter_posts()
    base_size, remainder = divmod(len(posts), BATCH_COUNT)
    batches = []
    offset = 0
    for batch_id in range(BATCH_COUNT):
        size = base_size + (1 if batch_id < remainder else 0)
        batches.append({"id": batch_id, "posts": posts[offset : offset + size]})
        offset += size
    return {"batches": batches}


def render_manifest() -> str:
    return json.dumps(build_manifest(), ensure_ascii=False, indent=2) + "\n"


def write_manifest() -> int:
    MANIFEST.write_text(render_manifest(), encoding="utf-8")
    return 0


def check_manifest() -> int:
    if not MANIFEST.is_file():
        print(f"missing manifest: {MANIFEST}", file=sys.stderr)
        return 1
    if MANIFEST.read_text(encoding="utf-8") != render_manifest():
        print("content batch manifest is stale; run tools/batch_manifest.py --write", file=sys.stderr)
        return 1
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--write", action="store_true", help="write the manifest")
    mode.add_argument("--check", action="store_true", help="verify the manifest is current")
    args = parser.parse_args(argv)
    if args.write:
        return write_manifest()
    return check_manifest()


if __name__ == "__main__":
    sys.exit(main())
