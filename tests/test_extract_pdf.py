import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

import pymupdf

SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "extract_pdf.py"


class ExtractionTest(unittest.TestCase):
    def test_columns_and_vision(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            pdf = root / "sample.pdf"
            with pymupdf.open() as doc:
                page = doc.new_page(width=600, height=800)
                for x, y, label in [
                    (270, 40, "Section heading"),
                    (330, 80, "R1"), (40, 90, "L1"),
                    (330, 110, "R2"), (40, 120, "L2"),
                    (270, 150, "Section divider"),
                    (330, 180, "R3"), (40, 185, "L3"),
                ]:
                    page.insert_text((x, y), label)
                image = page.get_pixmap().tobytes()
                doc.new_page().insert_image(pymupdf.Rect(0, 0, 300, 400), stream=image)
                doc.save(pdf)

            command = [sys.executable, SCRIPT, "--root", root, "extract", pdf]
            invalid = subprocess.run(command + ["--previews"], capture_output=True)
            self.assertIn(b"requires --vision", invalid.stderr)
            for flags in [[], ["--vision"], ["--vision", "--previews"]]:
                subprocess.run(command + flags, check=True, capture_output=True)
                cache = root / ".pdf-cache"
                lines = (cache / "sample.pdf.jsonl").read_text(encoding="utf-8").splitlines()
                first, scan = map(json.loads, lines)
                self.assertEqual(
                    [item["text"] for item in first["blocks"]],
                    ["Section heading", "L1", "L2", "R1", "R2", "Section divider", "L3", "R3"],
                )
                self.assertEqual("preview" in first, "--previews" in flags)
                if flags:
                    self.assertTrue((cache / scan["preview"]).is_file())
                    self.assertTrue((cache / scan["blocks"][0]["image"]).is_file())
                else:
                    self.assertEqual(scan["blocks"], [])
                    self.assertNotIn("preview", scan)
                    self.assertEqual(len(list(cache.iterdir())), 1)


if __name__ == "__main__":
    unittest.main()
