#!/usr/bin/env python3
# /// script
# requires-python = ">=3.10"
# dependencies = ["PyMuPDF>=1.24.3"]
# ///
"""Stage PDF pages for model review and publish selected images."""

import argparse
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def store_image(directory, data, extension):
    name = hashlib.sha256(data).hexdigest() + "." + extension
    path = directory / name
    if not path.exists():
        path.write_bytes(data)
    return name


def extract(pdf, root, previews):
    try:
        import pymupdf
    except ImportError:
        raise ValueError("Run with uv run or install 'PyMuPDF>=1.24.3' with pip.") from None

    with pymupdf.open(pdf, filetype="pdf") as doc:
        if doc.needs_pass:
            raise ValueError("Password-protected PDF requires an unlocked copy.")
        cache = root / ".pdf-cache"
        cache.mkdir(parents=True, exist_ok=True)
        manifest = cache / (pdf.name + ".jsonl")
        with manifest.open("w", encoding="utf-8") as output:
            for number, page in enumerate(doc, 1):
                record = {"source": pdf.name, "page": number, "blocks": []}
                # Include inline images and keep text adjacent to nearby figures.
                for block in page.get_text("dict", sort=True)["blocks"]:
                    item = {"bbox": block["bbox"]}
                    if block["type"] == 0:
                        item["text"] = "\n".join(
                            "".join(span["text"] for span in line["spans"])
                            for line in block["lines"]
                        )
                    elif block["type"] == 1:
                        data, ext = block["image"], block["ext"]
                        if ext not in ("jpeg", "jpg", "png") or block.get("mask"):
                            rect = pymupdf.Rect(block["bbox"]) * page.rotation_matrix
                            data = page.get_pixmap(clip=rect, dpi=180).tobytes()
                            ext = "png"
                        item["image"] = store_image(cache, data, ext)
                    else:
                        continue
                    record["blocks"].append(item)
                if previews or not any(b.get("text", "").strip() for b in record["blocks"]):
                    record["preview"] = store_image(cache, page.get_pixmap(dpi=120).tobytes(), "png")
                print(json.dumps(record, ensure_ascii=False), file=output)
        print(manifest)


def publish(root, names):
    directory = root / "wiki" / "assets"
    for name in names:
        source = root / ".pdf-cache" / name
        if Path(name).name != name or source.suffix not in (".jpg", ".jpeg", ".png"):
            raise ValueError(f"Invalid image name: {name}")
        data = source.read_bytes()
        if hashlib.sha256(data).hexdigest() != source.stem:
            raise ValueError(f"Cached image changed: {name}")
        directory.mkdir(parents=True, exist_ok=True)
        store_image(directory, data, source.suffix[1:])
        print(f"![Description](../assets/{name})")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=ROOT)
    commands = parser.add_subparsers(dest="command", required=True)
    stage = commands.add_parser("extract", help="Write page JSONL and images to .pdf-cache/")
    stage.add_argument("pdf", type=Path)
    stage.add_argument("--previews", action="store_true", help="Render every page including vector graphics")
    keep = commands.add_parser("publish", help="Copy selected cache images and print Markdown")
    keep.add_argument("images", nargs="+", help="Image filenames from the JSONL")
    args = parser.parse_args()
    try:
        if args.command == "extract":
            extract(args.pdf, args.root, args.previews)
        else:
            publish(args.root, args.images)
    except (OSError, ValueError, RuntimeError) as error:
        parser.error(str(error))


if __name__ == "__main__":
    main()
