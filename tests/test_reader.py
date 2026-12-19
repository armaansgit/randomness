import contextlib
import io
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
from urllib.error import URLError

from ranlogs_cli.cli import main
from ranlogs_cli.reader import LoadError, load_posts, parse_posts
from ranlogs_cli.tui import cell_width, clip_cells, wrap_text


PAGE = """
<html><body>
<p>Introduction</p>
<details class="log-entry"><summary>1/1/26</summary>
<div><h1>First</h1><p>One &amp; two<br>Next line</p></div></details>
<details class="other"><summary>Not a log</summary><p>Skip</p></details>
<details class="log-entry"><summary>2/1/26</summary>
<div><h1>Second</h1><ul><li>Item</li></ul>
<p><a href="https://example.com/">Link</a> <img alt="Photo"></p></div></details>
</body></html>
"""


class ReaderTests(unittest.TestCase):
    def test_parse_newest_first_and_preserve_content(self):
        posts = parse_posts(PAGE)
        self.assertEqual([p.date for p in posts], ["2/1/26", "1/1/26"])
        self.assertEqual(posts[0].title, "Second")
        self.assertIn("• Item", posts[0].body)
        self.assertIn("https://example.com/", posts[0].body)
        self.assertIn("[Image: Photo]", posts[0].body)
        self.assertIn("One & two\nNext line", posts[1].body)

    def test_local_file_and_plain_cli(self):
        with tempfile.TemporaryDirectory() as directory:
            page = Path(directory) / "index.html"
            page.write_text(PAGE, encoding="utf-8")
            output = io.StringIO()
            with contextlib.redirect_stdout(output):
                self.assertEqual(main(["--file", str(page), "--list"]), 0)
            self.assertEqual(output.getvalue().splitlines(), ["2/1/26  Second", "1/1/26  First"])
            output = io.StringIO()
            with contextlib.redirect_stdout(output):
                self.assertEqual(main(["--file", str(page), "--read", "1/1/26"]), 0)
            self.assertIn("One & two", output.getvalue())

    def test_offline_cache(self):
        with tempfile.TemporaryDirectory() as directory:
            cache = Path(directory) / "cached.html"
            cache.write_text(PAGE, encoding="utf-8")
            with patch("ranlogs_cli.reader.cache_path", return_value=cache), patch(
                "ranlogs_cli.reader.urlopen", side_effect=URLError("offline")
            ):
                posts, source = load_posts()
            self.assertEqual(source, "Cached, offline")
            self.assertEqual(posts[0].title, "Second")

    def test_missing_logs_report_error(self):
        with tempfile.TemporaryDirectory() as directory:
            page = Path(directory) / "index.html"
            page.write_text("<p>No logs</p>", encoding="utf-8")
            with self.assertRaises(LoadError):
                load_posts(file=page)

    def test_display_width(self):
        self.assertEqual(cell_width("a界"), 3)
        self.assertEqual(clip_cells("a界b", 3), "a界")
        self.assertEqual(wrap_text("one two three", 7), ["one two", "three"])


if __name__ == "__main__":
    unittest.main()
