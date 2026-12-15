#!/usr/bin/env python3
"""Search whole wiki pages using SQLite FTS5."""

import argparse
from contextlib import closing
from pathlib import Path
import re
import sqlite3

from health import IGNORED_PAGES, split_frontmatter

PAGE_TYPES = ("source", "entity", "concept", "synthesis")


def refresh(db, wiki):
    db.execute("""
        CREATE VIRTUAL TABLE IF NOT EXISTS pages USING fts5(
            path UNINDEXED, stamp UNINDEXED, kind UNINDEXED, title, body
        )
    """)
    previous = dict(db.execute("SELECT path, stamp FROM pages"))
    for page in wiki.rglob("*.md"):
        path = page.relative_to(wiki).as_posix()
        if path in IGNORED_PAGES or path.startswith(("assets/", ".meta/")):
            continue
        stat = page.stat()
        stamp = f"{stat.st_mtime_ns}:{stat.st_size}"
        old = previous.pop(path, None)
        if old == stamp:
            continue
        meta, body = split_frontmatter(page.read_text(encoding="utf-8"))
        if old is not None:
            db.execute("DELETE FROM pages WHERE path = ?", (path,))
        db.execute(
            "INSERT INTO pages VALUES (?, ?, ?, ?, ?)",
            (path, stamp, meta.get("type"), meta.get("title") or page.stem, body),
        )
    db.executemany("DELETE FROM pages WHERE path = ?", ((path,) for path in previous))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", required=True, type=Path, help="Workspace containing wiki/")
    parser.add_argument("--type", choices=PAGE_TYPES, help="Filter by frontmatter type")
    parser.add_argument("query", help="Find pages containing all words")
    args = parser.parse_args()
    wiki = args.root / "wiki"
    if not wiki.is_dir():
        parser.error(f"Missing wiki directory: {wiki}")

    # Quote each word so punctuation and FTS operators remain ordinary input.
    words = re.findall(r"[^\W_]+", args.query)
    if not words:
        parser.error("Enter at least one search word")
    expression = " AND ".join(f'"{word}"' for word in words)
    cache = wiki / ".meta"
    try:
        cache.mkdir(exist_ok=True)
        with closing(sqlite3.connect(cache / "search.db")) as db, db:
            db.execute("BEGIN IMMEDIATE")
            refresh(db, wiki)
            rows = db.execute("""
                SELECT path, title, snippet(pages, 4, '', '', '…', 32)
                FROM pages WHERE pages MATCH ? AND (? IS NULL OR kind = ?)
                ORDER BY rank, path
            """, (expression, args.type, args.type)).fetchall()
    except (OSError, UnicodeError, sqlite3.Error) as error:
        parser.error(str(error))

    for path, title, excerpt in rows:
        print(f"{title} (wiki/{path})")
        print(" ".join(excerpt.split()))
    if not rows:
        print("No matching pages.")


if __name__ == "__main__":
    main()
