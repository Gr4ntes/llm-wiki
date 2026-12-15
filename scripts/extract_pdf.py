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


def reading_order(items, width):
    """Read left-to-right columns between spanning headings or figures."""
    rows = sorted(items, key=lambda item: (item["bbox"][1], item["bbox"][0]))
    # Find a central gutter supported by text on both sides. Penalize
    # intersections so uneven columns can shift the split off center.
    def score(x):
        left = right = crossing = 0
        for item in rows:
            if not item.get("text", "").strip():
                continue
            x0, _, x1, _ = item["bbox"]
            # Centered headings should not pull the gutter to one side.
            if abs((x0 + x1) / 2 - width / 2) < width * 0.04:
                continue
            if x1 <= x:
                left += 1
            elif x0 >= x:
                right += 1
            else:
                crossing += 1
        return min(left, right) - crossing, -abs(x - width / 2)

    split = max((width * i / 100 for i in range(35, 66)), key=score)
    left, right = [], []
    ordered = []

    def flush():
        # Staggered indents without vertical overlap form a single flow.
        left_bottom = max((b["bbox"][3] for b in left), default=0)
        right_bottom = max((b["bbox"][3] for b in right), default=0)
        if (left and right
                and right[0]["bbox"][1] < left_bottom
                and left[0]["bbox"][1] < right_bottom):
            ordered.extend(left + right)
        else:
            ordered.extend(sorted(left + right, key=lambda b: b["bbox"][1]))
        left.clear()
        right.clear()

    for item in rows:
        x0, _, x1, _ = item["bbox"]
        if x1 <= split:
            left.append(item)
        elif x0 >= split:
            right.append(item)
        else:
            flush()
            ordered.append(item)
    flush()
    return ordered


def extract(pdf, root, vision, previews):
    try:
        import pymupdf  # pyright: ignore[reportMissingImports]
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
                flags = pymupdf.TEXTFLAGS_DICT
                if not vision:
                    flags &= ~pymupdf.TEXT_PRESERVE_IMAGES
                for block in page.get_text("dict", flags=flags)["blocks"]:
                    if block["type"] == 0:
                        # A single PDF block can contain lines from both columns.
                        for line in block["lines"]:
                            text = "".join(span["text"] for span in line["spans"])
                            record["blocks"].append({"bbox": line["bbox"], "text": text})
                    elif vision and block["type"] == 1:
                        item = {"bbox": block["bbox"]}
                        data, ext = block["image"], block["ext"]
                        if ext not in ("jpeg", "jpg", "png") or block.get("mask"):
                            rect = pymupdf.Rect(block["bbox"]) * page.rotation_matrix
                            data = page.get_pixmap(clip=rect, dpi=180).tobytes()
                            ext = "png"
                        item["image"] = store_image(cache, data, ext)
                        record["blocks"].append(item)
                record["blocks"] = reading_order(record["blocks"], page.cropbox.width)
                has_text = any(b.get("text", "").strip() for b in record["blocks"])
                if vision and (previews or not has_text):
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
    stage = commands.add_parser("extract", help="Write page JSONL and optional images to .pdf-cache/")
    stage.add_argument("pdf", type=Path)
    stage.add_argument("--vision", action="store_true",
                       help="Extract images only for a confirmed vision-capable model")
    stage.add_argument("--previews", action="store_true", help="Render every page (requires --vision)")
    keep = commands.add_parser("publish", help="Copy selected cache images and print Markdown")
    keep.add_argument("images", nargs="+", help="Image filenames from the JSONL")
    args = parser.parse_args()
    try:
        if args.command == "extract":
            if args.previews and not args.vision:
                parser.error("--previews requires --vision")
            extract(args.pdf, args.root, args.vision, args.previews)
        else:
            publish(args.root, args.images)
    except (OSError, ValueError, RuntimeError) as error:
        parser.error(str(error))


if __name__ == "__main__":
    main()
