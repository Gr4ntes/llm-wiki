#!/usr/bin/env python3

from __future__ import annotations

import argparse
import re
import sys
from dataclasses import dataclass, field
from datetime import date
from pathlib import Path
from urllib.parse import unquote

DEFAULT_ROOT = Path(__file__).resolve().parent.parent
CONTENT_DIRS = ("sources", "entities", "concepts", "syntheses")
REQUIRED_FILES = ("wiki/index.md", "wiki/log.md", "wiki/overview.md")
IGNORED_PAGES = {"index.md", "log.md", "health-report.md"}

COMMENT_RE = re.compile(r"<!--.*?-->", re.DOTALL)
PLACEHOLDER_RE = re.compile(r"^<[^>]*>$")
LIST_MARKER_RE = re.compile(r"^(?:[-*+]|\d+\.)\s+")
MD_LINK_RE = re.compile(r"\[[^\]]*\]\(([^)]+)\)")
WIKI_LINK_RE = re.compile(r"\[\[([^\]]+)\]\]")
EXTERNAL_RE = re.compile(r"^[a-zA-Z][a-zA-Z0-9+.-]*://|^mailto:", re.IGNORECASE)


@dataclass
class WikiPages:
    content: list[Path] = field(default_factory=list)
    meta: dict[Path, dict[str, str]] = field(default_factory=dict)
    by_key: dict[str, set[Path]] = field(default_factory=dict)


def split_frontmatter(text: str) -> tuple[dict[str, str], str]:
    lines = text.splitlines()
    if not lines or lines[0].strip() != "---":
        return {}, text
    for i in range(1, len(lines)):
        if lines[i].strip() in ("---", "..."):
            meta: dict[str, str] = {}
            for line in lines[1:i]:
                stripped = line.strip()
                if not stripped or stripped.startswith("#") or ":" not in stripped:
                    continue
                key, _, value = stripped.partition(":")
                meta[key.strip().lower()] = value.strip().strip('"').strip("'")
            return meta, "\n".join(lines[i + 1 :])
    return {}, text


def norm_rel(value: str) -> str:
    p = value.replace("\\", "/").strip().lstrip("/")
    while p.startswith("./"):
        p = p[2:]
    if p.lower().startswith("wiki/"):
        p = p[5:]
    if p.lower().endswith(".md"):
        p = p[:-3]
    return p.lower().rstrip("/")


def norm_key(value: str) -> str:
    return re.sub(r"[\s_]+", "-", norm_rel(value)).strip("-")


def read_text(path: Path) -> str:
    return path.read_text(encoding="utf-8", errors="replace")


def classify_stub(meta: dict[str, str], body: str) -> str | None:
    cleaned = COMMENT_RE.sub("", body)
    if not cleaned.strip():
        return "empty (frontmatter only)" if meta else "empty (no content)"

    has_substance = False
    for raw_line in cleaned.splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#"):
            continue
        item = LIST_MARKER_RE.sub("", line).strip()
        if PLACEHOLDER_RE.match(item):
            continue
        has_substance = True
        break

    if not has_substance:
        return "stub (only headings or template placeholders)"
    return None


def extract_index_links(index_text: str) -> list[tuple[str, str]]:
    links: list[tuple[str, str]] = []
    for match in MD_LINK_RE.finditer(index_text):
        raw = match.group(1).strip()
        if raw.startswith("<") and ">" in raw:
            target = raw[1 : raw.index(">")]
        else:
            target = raw.split()[0] if raw else ""
        target = unquote(target)
        if not target or target.startswith("#") or EXTERNAL_RE.match(target):
            continue
        links.append((target.split("#", 1)[0], match.group(0)))
    for match in WIKI_LINK_RE.finditer(index_text):
        target = match.group(1).split("|", 1)[0].split("#", 1)[0].strip()
        if target:
            links.append((target, match.group(0)))
    return links


def collect_pages(wiki_dir: Path) -> WikiPages:
    pages = WikiPages()
    for path in sorted(wiki_dir.rglob("*.md")):
        rel = path.relative_to(wiki_dir).as_posix()
        if rel in IGNORED_PAGES:
            continue
        meta, _ = split_frontmatter(read_text(path))
        pages.content.append(path)
        pages.meta[path] = meta

        keys = {
            norm_rel(rel),
            norm_key(rel),
            norm_key(path.stem),
        }
        title = meta.get("title", "").strip()
        if title and title.lower() != "page title":
            keys.add(norm_key(title))
        for key in keys:
            if key:
                pages.by_key.setdefault(key, set()).add(path)
    return pages


def check_structure(root: Path, wiki_dir: Path) -> list[str]:
    issues: list[str] = []
    for rel in REQUIRED_FILES:
        if not (root / rel).is_file():
            issues.append(f"Missing required file: `{rel}`")
    for subdir in CONTENT_DIRS:
        if not (wiki_dir / subdir).is_dir():
            issues.append(f"Missing directory: `wiki/{subdir}/`")
    if not (root / "raw").is_dir():
        issues.append("Missing directory: `raw/`")
    return issues


def check_stubs(wiki_dir: Path, pages: WikiPages) -> list[str]:
    issues: list[str] = []
    for path in pages.content:
        _, body = split_frontmatter(read_text(path))
        reason = classify_stub(pages.meta[path], body)
        if reason:
            issues.append(f"`{path.relative_to(wiki_dir.parent).as_posix()}`: {reason}")
    return issues


def check_index(root: Path, wiki_dir: Path, pages: WikiPages) -> tuple[list[str], list[str]]:
    broken: list[str] = []
    unindexed: list[str] = []
    index_path = wiki_dir / "index.md"
    if not index_path.is_file():
        return broken, unindexed

    indexed_paths: set[Path] = set()
    for target, raw_link in extract_index_links(read_text(index_path)):
        rel_candidates = {norm_rel(target), norm_key(target)}
        direct = (wiki_dir / target).resolve()
        repo_direct = (root / target).resolve()
        if direct.exists() or repo_direct.exists():
            if direct.is_file() and direct in pages.content:
                indexed_paths.add(direct)
            continue

        matched: set[Path] = set()
        for key in rel_candidates:
            matched.update(pages.by_key.get(key, set()))

        if matched:
            indexed_paths.update(matched)
        elif target.lower().endswith(".md") or "[[" in raw_link or "/" in target:
            broken.append(f"Index entry `{raw_link}` points to missing page `{target}`")

    for path in pages.content:
        rel = path.relative_to(wiki_dir)
        if rel.parts and rel.parts[0] in CONTENT_DIRS and path not in indexed_paths:
            unindexed.append(
                f"`{path.relative_to(wiki_dir.parent).as_posix()}` is not linked from `wiki/index.md`"
            )

    return broken, unindexed


def parse_source_list(raw: str) -> list[str]:
    value = raw.strip()
    if value.startswith("[") and value.endswith("]"):
        items = value[1:-1].split(",")
    else:
        items = [value]
    return [item.strip().strip('"').strip("'") for item in items if item.strip().strip('"').strip("'")]


def check_log_coverage(wiki_dir: Path, pages: WikiPages) -> list[str]:
    issues: list[str] = []
    log_path = wiki_dir / "log.md"
    if not log_path.is_file():
        return issues

    log_text = read_text(log_path).lower()
    sources_dir = wiki_dir / "sources"
    if not sources_dir.is_dir():
        return issues

    for path in sorted(sources_dir.rglob("*.md")):
        rel = path.relative_to(wiki_dir).as_posix()
        meta = pages.meta.get(path, {})
        needles = {
            rel.lower(),
            path.name.lower(),
            path.stem.lower(),
        }
        title = meta.get("title", "").strip()
        if title and title.lower() != "page title":
            needles.add(title.lower())
        for src in parse_source_list(meta.get("sources", "")):
            needles.add(src.lower())
            needles.add(Path(src).name.lower())

        if not any(needle and needle in log_text for needle in needles):
            issues.append(
                f"`{path.relative_to(wiki_dir.parent).as_posix()}` has no matching ingest record in `wiki/log.md`"
            )
    return issues


def build_report(
    root: Path,
    wiki_exists: bool,
    structure: list[str],
    stubs: list[str],
    broken: list[str],
    unindexed: list[str],
    coverage: list[str],
    page_count: int,
) -> tuple[str, int]:
    total = len(structure) + len(stubs) + len(broken) + len(unindexed) + len(coverage)
    if not wiki_exists:
        status = "Not initialized"
    else:
        status = "Healthy" if total == 0 else f"{total} issue(s) found"

    def section(title: str, items: list[str]) -> list[str]:
        lines = [f"## {title}", ""]
        if items:
            lines.extend(f"- {item}" for item in items)
        else:
            lines.append("No issues found.")
        lines.append("")
        return lines

    lines = [
        "# Wiki Health Report",
        "",
        f"- **Date:** {date.today().isoformat()}",
        f"- **Root:** `{root}`",
        f"- **Status:** {status}",
        f"- **Content pages scanned:** {page_count}",
        "",
        "## Summary",
        "",
        f"- Structural issues: {len(structure)}",
        f"- Empty / stub pages: {len(stubs)}",
        f"- Broken index links: {len(broken)}",
        f"- Unindexed pages: {len(unindexed)}",
        f"- Sources missing from log: {len(coverage)}",
        "",
    ]
    if not wiki_exists:
        lines.extend([
            "Wiki is not initialized. Run `python3 scripts/init_wiki.py` first.",
            "",
        ])
    else:
        lines.extend(section("Structure", structure))
        lines.extend(section("Empty / Stub Pages", stubs))
        lines.extend(section("Broken Index Links", broken))
        lines.extend(section("Unindexed Pages", unindexed))
        lines.extend(section("Log Coverage", coverage))

    return "\n".join(lines), total


def maybe_save_report(report: str, report_path: Path, assume_yes: bool, no_save: bool) -> None:
    if no_save or not report_path.parent.is_dir():
        return

    if assume_yes:
        save = True
    elif sys.stdin.isatty():
        answer = input(f"Save report to {report_path}? [y/N]: ").strip().lower()
        save = answer in ("y", "yes")
    else:
        print("Non-interactive session: re-run with --yes to save the report to wiki/health-report.md.")
        return

    if save:
        report_path.write_text(report, encoding="utf-8")
        print(f"Saved report to {report_path}")


def main() -> int:
    parser = argparse.ArgumentParser(description="Check the health of the llm-wiki knowledge base.")
    parser.add_argument(
        "--root",
        type=Path,
        default=DEFAULT_ROOT,
        help="Repository root containing wiki/ (defaults to the parent directory of scripts/).",
    )
    save_group = parser.add_mutually_exclusive_group()
    save_group.add_argument(
        "--yes",
        "-y",
        action="store_true",
        help="Save wiki/health-report.md without prompting.",
    )
    save_group.add_argument(
        "--no-save",
        action="store_true",
        help="Do not prompt to save the report.",
    )
    args = parser.parse_args()

    root = args.root.resolve()
    wiki_dir = root / "wiki"
    wiki_exists = wiki_dir.is_dir()

    pages = WikiPages()
    if wiki_exists:
        pages = collect_pages(wiki_dir)
        structure = check_structure(root, wiki_dir)
        stubs = check_stubs(wiki_dir, pages)
        broken, unindexed = check_index(root, wiki_dir, pages)
        coverage = check_log_coverage(wiki_dir, pages)
    else:
        structure, stubs, broken, unindexed, coverage = [], [], [], [], []

    report, total = build_report(
        root, wiki_exists, structure, stubs, broken, unindexed, coverage, len(pages.content)
    )
    print(report)
    maybe_save_report(report, wiki_dir / "health-report.md", args.yes, args.no_save)

    if not wiki_exists:
        return 2
    return 1 if total > 0 else 0


if __name__ == "__main__":
    sys.exit(main())
