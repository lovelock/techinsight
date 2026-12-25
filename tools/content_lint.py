#!/usr/bin/env python3
"""Lint OINK post front matter, body structure, and internal links."""

from __future__ import annotations

import argparse
import json
import re
import sys
import unicodedata
from pathlib import Path
from urllib.parse import unquote, urlsplit

import yaml
from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
ALLOWED_FIELDS = {
    "title",
    "date",
    "description",
    "categories",
    "tags",
    "images",
    "draft",
    "lastmod",
    "slug",
}
COVER_SIZE = (1600, 900)
COVER_MAX_BYTES = 150 * 1024

_FENCE_RE = re.compile(r"^[ \t]{0,3}(`{3,}|~{3,})(.*)$")
_INLINE_CODE_RE = re.compile(r"(`+)(.*?)\1", re.DOTALL)
_HTML_COMMENT_RE = re.compile(r"<!--.*?-->", re.DOTALL)
_MD_IMAGE_RE = re.compile(r"!\[[^\]]*\]\(([^)]*)\)")
_MD_LINK_RE = re.compile(r"(?<!!)\[[^\]]*\]\(([^)]*)\)")
_REF_DEF_RE = re.compile(
    r"(?m)^[ \t]{0,3}\[[^\]]+\]:[ \t]*(?:<([^>]+)>|(\S+))"
)
_HTML_TAG_RE = re.compile(r"<([a-zA-Z][a-zA-Z0-9:-]*)\b([^>]*)>")
_HTML_ATTR_RE = re.compile(
    r"""(?ix)\b(?:src|href)\s*=\s*(?:"([^"]*)"|'([^']*)'|([^\s"'=<>`]+))"""
)
_POST_LINK_RE = re.compile(r"^/p/([^/]+)/$")


def post_key(path: Path) -> str:
    """Return the canonical key for a post file or leaf bundle."""
    path = Path(path)
    if path.name == "index.md":
        return path.parent.name
    return path.stem


def _load_taxonomy(root: Path) -> tuple[dict, dict, list[str]]:
    taxonomy_path = root / "tools" / "taxonomy.yaml"
    errors: list[str] = []
    try:
        data = yaml.safe_load(taxonomy_path.read_text(encoding="utf-8"))
    except (OSError, yaml.YAMLError) as exc:
        return {}, {}, [f"taxonomy: cannot load {taxonomy_path}: {exc}"]
    if not isinstance(data, dict):
        return {}, {}, [f"taxonomy: {taxonomy_path} must be a mapping"]
    categories = data.get("categories") or {}
    tags = data.get("tags") or {}
    if not isinstance(categories, dict) or not isinstance(tags, dict):
        return {}, {}, ["taxonomy: categories and tags must be mappings"]
    allowed = categories.get("allowed") or []
    if not isinstance(allowed, list):
        errors.append("taxonomy: categories.allowed must be a list")
        allowed = []
    return categories, tags, errors


def _alias_map(section: dict) -> dict[str, str]:
    aliases = section.get("aliases") or {}
    if not isinstance(aliases, dict):
        return {}
    return {str(key).casefold(): str(value) for key, value in aliases.items()}


def _hugo_slug(title: str) -> str:
    """Reproduce Hugo's paths.Sanitize + URLize for post permalinks."""
    kept: list[str] = []
    prepend_hyphen = False
    was_hyphen = False
    index = 0
    while index < len(title):
        char = title[index]
        if (
            char == "%"
            and index + 2 < len(title)
            and all(c in "0123456789abcdefABCDEF" for c in title[index + 1 : index + 3])
        ):
            kept.append(title[index : index + 3])
            index += 3
            prepend_hyphen = False
            was_hyphen = False
            continue
        if char.isspace():
            prepend_hyphen = True
            index += 1
            continue
        if char == "-":
            if kept and not was_hyphen:
                kept.append("-")
                was_hyphen = True
            prepend_hyphen = False
            index += 1
            continue
        category = unicodedata.category(char)
        allowed = (
            category[0] in "LNM"
            or char.isdigit()
            or char in "./\\_+~@"
        )
        if allowed:
            if prepend_hyphen and kept and not was_hyphen:
                kept.append("-")
            kept.append(char)
            prepend_hyphen = False
            was_hyphen = False
        index += 1

    slug = "".join(kept).lower()
    slug = slug.replace("/", "-").replace("+", "-")
    slug = re.sub(r"-+", "-", slug)
    return slug.strip("-")


def _url_slug(path: Path, front: dict) -> str:
    explicit = front.get("slug")
    if isinstance(explicit, str) and explicit.strip():
        return explicit.strip()
    title = front.get("title")
    if not isinstance(title, str) or not title.strip():
        return post_key(path)
    return _hugo_slug(title)


def _post_corpus(root: Path) -> dict[str, bool]:
    """Map each post URL slug to whether its source is a draft."""
    corpus: dict[str, bool] = {}
    post_root = root / "content" / "post"
    if not post_root.is_dir():
        return corpus
    for path in sorted(post_root.rglob("*.md")):
        if path.name == "_index.md":
            continue
        draft = False
        try:
            lines = path.read_text(encoding="utf-8").splitlines()
            if lines and lines[0].strip() == "---":
                end = next(
                    (i for i in range(1, len(lines)) if lines[i].strip() == "---"),
                    None,
                )
                if end is not None:
                    front = yaml.safe_load("\n".join(lines[1:end]))
                    if isinstance(front, dict):
                        draft = front.get("draft") is True
                        corpus[_url_slug(path, front)] = draft
        except (OSError, yaml.YAMLError):
            pass
    return corpus


def _split_front_matter(text: str) -> tuple[dict | None, str, list[str]]:
    lines = text.splitlines()
    if not lines or lines[0] != "---":
        return None, "", ["front matter must start with ---"]
    end = next(
        (i for i in range(1, len(lines)) if lines[i].strip() == "---"), None
    )
    if end is None:
        return None, "", ["front matter is not closed with ---"]
    front_text = "\n".join(lines[1:end])
    body = "\n".join(lines[end + 1 :])
    try:
        front = yaml.safe_load(front_text)
    except yaml.YAMLError as exc:
        return None, body, [f"invalid front matter YAML: {exc}"]
    if not isinstance(front, dict):
        return None, body, ["front matter must be a YAML mapping"]
    return front, body, []


def _strip_code(body: str) -> tuple[str, list[str]]:
    """Remove fenced/inline code and check fence pairing/languages."""
    errors: list[str] = []
    kept: list[str] = []
    fence_char: str | None = None
    fence_len = 0
    fence_line = 0

    for line_no, line in enumerate(body.splitlines(), start=1):
        match = _FENCE_RE.match(line)
        if fence_char is None:
            if match:
                fence = match.group(1)
                info = match.group(2).strip()
                fence_char = fence[0]
                fence_len = len(fence)
                fence_line = line_no
                if not info:
                    errors.append(
                        f"code fence missing language at body line {line_no}"
                    )
            else:
                kept.append(line)
        else:
            if (
                match
                and match.group(1)[0] == fence_char
                and len(match.group(1)) >= fence_len
                and not match.group(2).strip()
            ):
                fence_char = None

    if fence_char is not None:
        errors.append(
            f"unclosed code fence starting at body line {fence_line}"
        )

    text = "\n".join(kept)
    text = _INLINE_CODE_RE.sub("", text)
    text = _HTML_COMMENT_RE.sub("", text)
    return text, errors


def _markdown_target(raw: str) -> str:
    value = raw.strip()
    if value.startswith("<") and ">" in value:
        return value[1 : value.index(">")]
    parts = value.split()
    return parts[0] if parts else ""


def _check_image_path(
    target: str,
    path_text: str,
    root: Path,
    errors: list[str],
) -> None:
    if not path_text.startswith("/images/"):
        errors.append(f"image must be under /images/: {target}")
        return
    decoded = unquote(path_text)
    parts = [part for part in decoded.split("/") if part]
    if any(part in {".", ".."} for part in parts):
        errors.append(f"invalid image path: {target}")
        return
    image_file = root / "static" / decoded.lstrip("/")
    if not image_file.is_file():
        errors.append(f"missing image: {target}")


def _check_target(
    target: str,
    *,
    image: bool,
    root: Path,
    corpus: dict[str, bool],
    source_draft: bool,
    errors: list[str],
) -> None:
    if not target:
        errors.append("empty link target")
        return
    if target.startswith("https://") or target.startswith("#"):
        return
    if not target.startswith("/"):
        label = "image" if image else "link"
        errors.append(
            f"relative or unsupported {label}: {target} (use /... or https://)"
        )
        return
    if target.startswith("//"):
        errors.append(f"protocol-relative URL not allowed: {target}")
        return

    path_text = urlsplit(target).path
    segments = [part for part in path_text.split("/") if part]
    if any(part in {".", ".."} for part in segments):
        errors.append(f"invalid relative path segment: {target}")
        return

    if image:
        _check_image_path(target, path_text, root, errors)
        return

    post_match = _POST_LINK_RE.match(path_text)
    if path_text.startswith("/p/"):
        if not post_match:
            errors.append(f"invalid post link format (expected /p/<slug>/): {target}")
            return
        slug = unquote(post_match.group(1))
        if slug not in corpus:
            errors.append(f"post link not found: {target}")
        elif corpus[slug] and not source_draft:
            errors.append(f"post link targets draft: {target}")
        return

    if path_text == "/post" or path_text.startswith("/post/"):
        errors.append(f"old post link not allowed: {target} (use /p/<slug>/)")
        return

    if path_text.startswith("/images/"):
        _check_image_path(target, path_text, root, errors)


def _check_links(
    text: str,
    *,
    root: Path,
    corpus: dict[str, bool],
    source_draft: bool,
    errors: list[str],
) -> None:
    for match in _MD_IMAGE_RE.finditer(text):
        _check_target(
            _markdown_target(match.group(1)),
            image=True,
            root=root,
            corpus=corpus,
            source_draft=source_draft,
            errors=errors,
        )
    for match in _MD_LINK_RE.finditer(text):
        _check_target(
            _markdown_target(match.group(1)),
            image=False,
            root=root,
            corpus=corpus,
            source_draft=source_draft,
            errors=errors,
        )
    for match in _REF_DEF_RE.finditer(text):
        target = match.group(1) or match.group(2) or ""
        _check_target(
            target,
            image=False,
            root=root,
            corpus=corpus,
            source_draft=source_draft,
            errors=errors,
        )
    for tag in _HTML_TAG_RE.finditer(text):
        for attr in _HTML_ATTR_RE.finditer(tag.group(2)):
            target = attr.group(1) or attr.group(2) or attr.group(3) or ""
            _check_target(
                target,
                image=tag.group(1).casefold() == "img",
                root=root,
                corpus=corpus,
                source_draft=source_draft,
                errors=errors,
            )


def _has_h1(body: str) -> bool:
    fence_char: str | None = None
    fence_len = 0
    for line in body.splitlines():
        match = _FENCE_RE.match(line)
        if fence_char is None:
            if match:
                fence_char = match.group(1)[0]
                fence_len = len(match.group(1))
            elif re.match(r"^[ \t]{0,3}#(?:[ \t]|$)", line):
                return True
        elif (
            match
            and match.group(1)[0] == fence_char
            and len(match.group(1)) >= fence_len
            and not match.group(2).strip()
        ):
            fence_char = None
    return False


def lint_post(path: Path, root: Path = ROOT) -> list[str]:
    """Return a list of content-rule violations for one post."""
    path = Path(path)
    root = Path(root)
    errors: list[str] = []

    try:
        raw = path.read_text(encoding="utf-8")
    except OSError as exc:
        return [f"cannot read post: {exc}"]

    front, body, front_errors = _split_front_matter(raw)
    errors.extend(front_errors)
    if front is None:
        return errors

    categories_section, tags_section, taxonomy_errors = _load_taxonomy(root)
    errors.extend(taxonomy_errors)
    category_aliases = _alias_map(categories_section)
    tag_aliases = _alias_map(tags_section)
    allowed_categories = {
        str(value) for value in (categories_section.get("allowed") or [])
    }

    for field in front:
        if field not in ALLOWED_FIELDS:
            errors.append(f"forbidden front matter field: {field}")

    for field in ("title", "date"):
        value = front.get(field)
        if value is None or (isinstance(value, str) and not value.strip()):
            errors.append(f"missing or empty required field: {field}")

    description = front.get("description")
    if not isinstance(description, str) or not description.strip():
        errors.append("missing required field: description")
    else:
        length = len(description.strip())
        if not 30 <= length <= 120:
            errors.append(
                f"description length must be 30-120 characters, got {length}"
            )

    categories = front.get("categories")
    if not isinstance(categories, list) or not categories:
        errors.append("categories must be a non-empty list")
    else:
        for category in categories:
            if not isinstance(category, str):
                errors.append(f"invalid category: {category!r}")
            elif category in allowed_categories:
                continue
            else:
                canonical = category_aliases.get(category.casefold())
                if canonical:
                    errors.append(
                        f"category not normalized: {category} (use {canonical})"
                    )
                else:
                    errors.append(f"category not allowed: {category}")

    tags = front.get("tags")
    if not isinstance(tags, list) or not 2 <= len(tags) <= 5:
        count = len(tags) if isinstance(tags, list) else 0
        errors.append(f"tags must contain 2-5 entries, got {count}")
    else:
        seen_tags: set[str] = set()
        for tag in tags:
            if not isinstance(tag, str):
                errors.append(f"invalid tag: {tag!r}")
                continue
            if tag in seen_tags:
                errors.append(f"duplicate tag: {tag}")
            seen_tags.add(tag)
            canonical = tag_aliases.get(tag.casefold())
            if canonical and tag != canonical:
                errors.append(f"tag not normalized: {tag} (use {canonical})")

    if "draft" in front and not isinstance(front["draft"], bool):
        errors.append("draft must be a boolean")

    key = post_key(path)
    expected_cover = f"/images/covers/{key}.webp"
    images = front.get("images")
    if not isinstance(images, list) or not images:
        errors.append("images must contain the cover image")
    elif images[0] != expected_cover:
        errors.append(
            f"cover image must be {expected_cover}, got {images[0]!r}"
        )
    cover_path = root / "static" / expected_cover.lstrip("/")
    if not cover_path.is_file():
        errors.append(f"missing cover image: {expected_cover}")
    elif cover_path.stat().st_size > COVER_MAX_BYTES:
        errors.append(f"cover image exceeds 150 KiB: {expected_cover}")
    else:
        try:
            with Image.open(cover_path) as image:
                image_format = image.format
                image_size = image.size
            if image_format != "WEBP":
                errors.append(
                    f"cover image must be WebP, got {image_format}: {expected_cover}"
                )
            if image_size != COVER_SIZE:
                errors.append(
                    f"cover image must be 1600x900, got {image_size[0]}x{image_size[1]}: {expected_cover}"
                )
        except Exception as exc:  # Pillow raises several image errors
            errors.append(f"invalid cover image {expected_cover}: {exc}")

    if "<!--more-->" in body:
        errors.append("more marker not allowed: <!--more-->")
    if "{{<" in body or "{{%" in body:
        errors.append("legacy shortcode syntax not allowed: {{< / {{%")
    if _has_h1(body):
        errors.append("H1 heading not allowed in post body")

    scan_text, body_errors = _strip_code(body)
    errors.extend(body_errors)

    source_draft = front.get("draft") is True
    _check_links(
        scan_text,
        root=root,
        corpus=_post_corpus(root),
        source_draft=source_draft,
        errors=errors,
    )
    return errors


def _all_posts(root: Path) -> list[Path]:
    post_root = root / "content" / "post"
    if not post_root.is_dir():
        return []
    return [
        path
        for path in sorted(post_root.rglob("*.md"))
        if path.name != "_index.md"
    ]


def _batch_posts(root: Path, batch_id: int) -> tuple[list[Path], str | None]:
    manifest_path = root / "tools" / "content_batches.json"
    try:
        data = json.loads(manifest_path.read_text(encoding="utf-8"))
        batches = data["batches"]
        batch = next(item for item in batches if item["id"] == batch_id)
        return [root / post for post in batch["posts"]], None
    except (OSError, ValueError, KeyError, StopIteration, TypeError) as exc:
        return [], f"cannot load batch {batch_id} from {manifest_path}: {exc}"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--batch", type=int, metavar="N", help="validate batch N")
    parser.add_argument("paths", nargs="*", type=Path, help="post files to validate")
    args = parser.parse_args(argv)

    root = ROOT
    if args.batch is not None:
        paths, batch_error = _batch_posts(root, args.batch)
        if batch_error:
            print(batch_error, file=sys.stderr)
            return 1
    elif args.paths:
        paths = args.paths
    else:
        paths = _all_posts(root)

    error_count = 0
    for path in paths:
        post_errors = lint_post(path, root=root)
        if post_errors:
            try:
                display = path.relative_to(root).as_posix()
            except ValueError:
                display = str(path)
            for error in post_errors:
                print(f"{display}: {error}")
                error_count += 1
    return 1 if error_count else 0


if __name__ == "__main__":
    sys.exit(main())
