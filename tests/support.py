"""Shared helpers for Hugo build tests."""

from __future__ import annotations

import os
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
HUGO_BIN = os.environ.get("HUGO_BIN", "hugo")

_BUILD_CACHE: dict[tuple[bool, bool], Path] = {}


def run_hugo(
    destination: Path,
    *,
    drafts: bool = False,
    minify: bool = False,
) -> subprocess.CompletedProcess[str]:
    """Run a production Hugo build into ``destination``."""
    command = [
        HUGO_BIN,
        "--destination",
        str(destination),
        "--cleanDestinationDir",
        "--gc",
        "--environment",
        "production",
        "--printPathWarnings",
    ]
    if drafts:
        command.append("--buildDrafts")
    if minify:
        command.append("--minify")
    return subprocess.run(
        command,
        cwd=ROOT,
        capture_output=True,
        text=True,
        check=False,
    )


def build_site(*, drafts: bool = False, minify: bool = False) -> Path:
    """Build the site once per process and return the output directory."""
    key = (drafts, minify)
    cached = _BUILD_CACHE.get(key)
    if cached is not None:
        return cached

    destination = Path(
        f"/tmp/opencode/techinsight-build-{'drafts' if drafts else 'prod'}"
    )
    result = run_hugo(destination, drafts=drafts, minify=minify)
    output = f"{result.stdout}\n{result.stderr}"
    assert result.returncode == 0, (
        f"Hugo build failed with exit code {result.returncode}:\n{output}"
    )
    assert "WARN" not in output and "ERROR" not in output, (
        f"Hugo build emitted warnings or errors:\n{output}"
    )
    _BUILD_CACHE[key] = destination
    return destination
