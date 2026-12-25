"""CI workflow and documentation checks for the OINK blog."""

from __future__ import annotations

import re
import subprocess
import sys
import unittest
from pathlib import Path

import yaml

sys.path.insert(0, str(Path(__file__).resolve().parent))
from support import HUGO_BIN, ROOT  # noqa: E402

DEPLOY_WORKFLOW = ROOT / ".github" / "workflows" / "deploy.yml"
REDIRECTS_FILE = ROOT / "static" / "_redirects"
REMOVED_TAXONOMY = ROOT / "tests" / "fixtures" / "removed_taxonomy_redirects.txt"


def load_steps() -> list[dict]:
    workflow = yaml.safe_load(DEPLOY_WORKFLOW.read_text(encoding="utf-8"))
    return workflow["jobs"]["build"]["steps"]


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


class CiDocsTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.steps = load_steps()
        cls.workflow_text = DEPLOY_WORKFLOW.read_text(encoding="utf-8")
        cls.readme = (ROOT / "README.md").read_text(encoding="utf-8")

    def test_workflow_build_flags(self) -> None:
        build_steps = [
            step
            for step in self.steps
            if isinstance(step.get("run"), str)
            and "hugo" in step["run"]
            and "--" in step["run"]
        ]
        self.assertEqual(len(build_steps), 1, f"unexpected Hugo build steps: {build_steps}")
        command = build_steps[0]["run"]
        for flag in (
            "--cleanDestinationDir",
            "--gc",
            "--minify",
            "--environment",
            "production",
            "--printPathWarnings",
        ):
            with self.subTest(flag=flag):
                self.assertIn(flag, command)
        self.assertNotIn("--panicOnWarning", command)
        self.assertNotIn("--buildDrafts", command)

    def test_workflow_go_uses_go_mod(self) -> None:
        go_steps = [
            step
            for step in self.steps
            if "setup-go" in str(step.get("uses", ""))
        ]
        self.assertTrue(go_steps, "missing actions/setup-go step")
        with_config = go_steps[0].get("with") or {}
        self.assertEqual(with_config.get("go-version-file"), "go.mod")

    def test_workflow_hugo_uses_latest(self) -> None:
        hugo_steps = [
            step
            for step in self.steps
            if "hugo" in str(step.get("uses", "")).lower()
        ]
        self.assertTrue(hugo_steps, "missing Hugo setup action")
        with_config = hugo_steps[0].get("with") or {}
        self.assertEqual(str(with_config.get("hugo-version")), "latest")

    def test_workflow_deploys_only_on_master_push(self) -> None:
        deploy_steps = [
            step
            for step in self.steps
            if "github-pages-deploy-action" in str(step.get("uses", ""))
        ]
        self.assertEqual(len(deploy_steps), 1, f"unexpected deploy steps: {deploy_steps}")
        condition = str(deploy_steps[0].get("if", ""))
        self.assertIn("github.event_name == 'push'", condition)
        self.assertIn("github.ref == 'refs/heads/master'", condition)
        self.assertIn("&&", condition)
        self.assertIn("pull_request", self.workflow_text)
        self.assertNotIn("--panicOnWarning", self.workflow_text)

    def test_update_theme_workflow_removed(self) -> None:
        self.assertFalse(
            (ROOT / ".github" / "workflows" / "update-theme.yml").exists()
        )

    def test_readme_has_verified_hugo_and_commands(self) -> None:
        result = subprocess.run(
            [HUGO_BIN, "version"],
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        match = re.search(r"hugo v[\d.]+", result.stdout)
        self.assertIsNotNone(match, f"cannot parse hugo version: {result.stdout!r}")
        assert match is not None
        self.assertIn(match.group(0), self.readme)
        self.assertIn("python3 -m unittest discover -s tests -v", self.readme)
        self.assertIn("hugo --cleanDestinationDir --gc --minify", self.readme)
        self.assertIn("--environment production", self.readme)
        self.assertIn("--printPathWarnings", self.readme)
        self.assertIn("hugo server", self.readme)

    def test_readme_documents_oink_writing_and_illustrations(self) -> None:
        for token in (
            "front matter",
            "categories",
            "tags",
            "images",
            "draft",
            "tools/illustrations/render.py",
            "tools/illustrations/contact_sheet.py",
            "tools/illustrations/svg/",
            "tools/illustrations/svg/covers/",
            "tools/illustrations/svg/posts/",
            "tools/content_lint.py",
            "static/images/covers/",
            "static/images/posts/",
        ):
            with self.subTest(token=token):
                self.assertIn(token, self.readme)

    def test_readme_documents_cloudflare_pages_note(self) -> None:
        self.assertIn("Cloudflare Pages", self.readme)
        self.assertIn("构建命令", self.readme)
        self.assertIn("Hugo 版本", self.readme)

    def test_readme_illustration_and_redirect_details_match_tools(self) -> None:
        self.assertIn("--out /tmp/opencode/batch-01.jpg", self.readme)
        self.assertNotIn("batch-01.png", self.readme)
        self.assertNotIn("tools/illustrations/svg/<batch>/", self.readme)
        self.assertNotIn("均使用 301", self.readme)
        self.assertIn("meta refresh", self.readme.lower())

    def test_readme_has_no_legacy_stack_instructions(self) -> None:
        lowered = self.readme.lower()
        for forbidden in (
            "hugo-theme-stack",
            "hugo mod get",
            "image.py",
            "content/cleaner.py",
            "stack starter",
            "caijimmy",
            "update-theme.yml",
        ):
            with self.subTest(forbidden=forbidden):
                self.assertNotIn(forbidden.lower(), lowered)

    def test_static_redirects_cover_removed_taxonomies(self) -> None:
        self.assertTrue(REMOVED_TAXONOMY.exists())
        mapping = load_removed_taxonomy()
        self.assertTrue(mapping)
        entries = load_redirects()
        for source, target in mapping.items():
            with self.subTest(source=source):
                self.assertIn(source, entries)
                self.assertEqual(entries[source], (target, "301"))


if __name__ == "__main__":
    unittest.main()
