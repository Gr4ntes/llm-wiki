#!/usr/bin/env python3

from __future__ import annotations

import argparse
from datetime import date
from pathlib import Path

DEFAULT_ROOT = Path(__file__).resolve().parent.parent
WIKI_SUBDIRS = ("sources", "entities", "concepts", "syntheses", "assets")


def seed_files(today: str) -> dict[str, str]:
    return {
        "wiki/index.md": (
            "# Wiki Index\n\n"
            "Table of contents for the wiki.\n\n"
            "## Sources\n\n"
            "## Entities\n\n"
            "## Concepts\n\n"
            "## Syntheses\n"
        ),
        "wiki/log.md": (
            "# Wiki Log\n\n"
            "Append-only chronological record of wiki changes.\n"
        ),
        "wiki/overview.md": (
            "---\n"
            'title: "Overview"\n'
            "type: synthesis\n"
            "tags: []\n"
            "sources: []\n"
            f"last-updated: {today}\n"
            "---\n\n"
            "# Overview\n\n"
            "Summary of the wiki and its purpose.\n"
        ),
    }


def ensure_dir(path: Path, keep_empty: bool, root: Path, created: list[str]) -> None:
    rel = path.relative_to(root).as_posix()
    if not path.exists():
        path.mkdir(parents=True)
        created.append(f"{rel}/")
    if keep_empty:
        keep = path / ".gitkeep"
        has_entries = any(entry.name != ".gitkeep" for entry in path.iterdir())
        if not has_entries and not keep.exists():
            keep.touch()


def init_wiki(root: Path) -> tuple[list[str], list[str]]:
    root = root.resolve()
    created: list[str] = []
    skipped: list[str] = []

    ensure_dir(root / "raw", keep_empty=True, root=root, created=created)
    ensure_dir(root / "wiki", keep_empty=False, root=root, created=created)
    for subdir in WIKI_SUBDIRS:
        ensure_dir(root / "wiki" / subdir, keep_empty=True, root=root, created=created)

    for rel_path, content in seed_files(date.today().isoformat()).items():
        target = root / rel_path
        if target.exists():
            skipped.append(rel_path)
        else:
            target.write_text(content, encoding="utf-8")
            created.append(rel_path)

    return created, skipped


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Initialize the llm-wiki directory structure defined in SKILL.md."
    )
    parser.add_argument(
        "--root",
        type=Path,
        default=DEFAULT_ROOT,
        help="Repository root to initialize (defaults to the parent directory of scripts/).",
    )
    args = parser.parse_args()

    created, skipped = init_wiki(args.root)

    for item in created:
        print(f"created: {item}")
    for item in skipped:
        print(f"exists:  {item}")
    print(f"Wiki structure ready at {args.root.resolve()}")


if __name__ == "__main__":
    main()
