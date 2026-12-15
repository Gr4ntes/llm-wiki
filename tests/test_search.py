from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "search.py"


class SearchTest(unittest.TestCase):
    def test_search(self):
        with tempfile.TemporaryDirectory() as root:
            wiki = Path(root) / "wiki"
            (wiki / "concepts").mkdir(parents=True)
            (wiki / "sources").mkdir()
            concept = wiki / "concepts" / "a.md"
            source = wiki / "sources" / "b.md"
            concept.write_text('---\ntitle: "Self Attention"\ntype: concept\n---\nExample')
            source.write_text("---\ntype: source\n---\nSelf-attention paper")
            (wiki / "index.md").write_text("Self attention")

            def search(*args):
                return subprocess.check_output(
                    [sys.executable, SCRIPT, "--root", root, "self-attention", *args],
                    text=True,
                )

            output = search()
            self.assertIn("wiki/concepts/a.md", output)
            self.assertIn("wiki/sources/b.md", output)
            self.assertNotIn("index.md", output)
            self.assertTrue((wiki / ".meta/search.db").is_file())
            filtered = search("--type", "source")
            self.assertIn("paper", filtered)
            self.assertNotIn("concepts", filtered)
            source.write_text("---\ntype: source\n---\nAttention only")
            concept.unlink()
            self.assertEqual(search().strip(), "No matching pages.")


if __name__ == "__main__":
    unittest.main()
