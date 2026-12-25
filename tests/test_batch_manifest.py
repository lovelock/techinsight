"""Tests for the deterministic content batch manifest."""

from __future__ import annotations

import json
import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "tools" / "batch_manifest.py"
MANIFEST = ROOT / "tools" / "content_batches.json"


class BatchManifestTest(unittest.TestCase):
    def run_manifest(self, *args: str) -> subprocess.CompletedProcess[str]:
        return subprocess.run(
            [sys.executable, str(SCRIPT), *args],
            cwd=ROOT,
            capture_output=True,
            text=True,
            check=False,
        )

    def test_write_and_check(self) -> None:
        result = self.run_manifest("--write")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertTrue(MANIFEST.is_file())

        first_bytes = MANIFEST.read_bytes()

        result = self.run_manifest("--check")
        self.assertEqual(result.returncode, 0, result.stderr)

        data = json.loads(first_bytes)
        batches = data["batches"]
        self.assertEqual(len(batches), 8)
        self.assertEqual([batch["id"] for batch in batches], list(range(8)))
        self.assertEqual([len(batch["posts"]) for batch in batches], [12, 12] + [11] * 6)

        posts = [post for batch in batches for post in batch["posts"]]
        self.assertEqual(len(posts), 90)
        self.assertEqual(len(set(posts)), 90)

        actual = sorted(
            path.relative_to(ROOT).as_posix()
            for path in (ROOT / "content" / "post").rglob("*.md")
            if path.name != "_index.md"
        )
        self.assertEqual(sorted(posts), actual)
        for post in posts:
            self.assertTrue(post.startswith("content/post/"))
            self.assertTrue((ROOT / post).is_file(), post)

        result = self.run_manifest("--write")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(MANIFEST.read_bytes(), first_bytes)

    def test_check_fails_when_stale(self) -> None:
        result = self.run_manifest("--write")
        self.assertEqual(result.returncode, 0, result.stderr)
        original = MANIFEST.read_bytes()
        try:
            data = json.loads(original)
            data["batches"][0]["posts"] = data["batches"][0]["posts"][1:]
            MANIFEST.write_text(
                json.dumps(data, ensure_ascii=False, indent=2) + "\n",
                encoding="utf-8",
            )
            result = self.run_manifest("--check")
            self.assertEqual(result.returncode, 1)
            self.assertIn("stale", result.stderr)
        finally:
            MANIFEST.write_bytes(original)


if __name__ == "__main__":
    unittest.main()
