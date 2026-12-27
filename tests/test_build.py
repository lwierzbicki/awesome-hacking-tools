import contextlib
import io
import shutil
import tempfile
import unittest
from pathlib import Path

from scripts import build
from scripts.lib import norm

RECORDS = [
    {"name": "XSStrike", "repo": "https://github.com/s0md3v/XSStrike", "category": "web-app",
     "description": "Most advanced <XSS> scanner_", "tags": ["xss", "scanner"],
     "auto": {"status": "ok", "stars": 13500, "language": "Python", "pushed_at": "2025-01-02",
              "archived": True, "fork": False}},
    {"name": "amass", "repo": "https://github.com/owasp-amass/amass", "category": "recon-osint",
     "description": "Attack surface mapping.", "tags": ["osint", "scanner"],
     "auto": {"status": "ok", "stars": 950, "language": "Go", "pushed_at": "2026-11-30",
              "archived": False, "fork": False}},
    {"name": "Amass", "repo": "https://github.com/other/Amass", "category": "recon-osint",
     "description": "A namesake.", "tags": ["osint"]},
]
README = "# Title\n\nHand-written intro.\n\n<!-- BEGIN GENERATED -->\nold\n<!-- END GENERATED -->\n\n## License\n\nMIT\n"
MKDOCS = "site_name: x\nnav:\n  # BEGIN GENERATED NAV\n  - old: old.md\n  # END GENERATED NAV\ntheme:\n  name: material\n"


class BuildTest(unittest.TestCase):
    def setUp(self):
        silence = contextlib.ExitStack()
        silence.enter_context(contextlib.redirect_stdout(io.StringIO()))
        silence.enter_context(contextlib.redirect_stderr(io.StringIO()))
        self.addCleanup(silence.close)
        self.root = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.root)
        (self.root / "data").mkdir()
        for name in ("categories.yaml", "schema.json"):
            shutil.copy(norm.DATA / name, self.root / "data" / name)
        norm.dump_yaml(RECORDS, self.root / "data" / "tools.yaml")
        (self.root / "README.md").write_text(README, encoding="utf-8")
        (self.root / "mkdocs.yml").write_text(MKDOCS, encoding="utf-8")
        (self.root / "docs" / "categories").mkdir(parents=True)
        (self.root / "docs" / "categories" / "stale.md").write_text("stale", encoding="utf-8")

    def read(self, relative):
        return (self.root / relative).read_text(encoding="utf-8")

    def test_readme_keeps_hand_written_text_and_orders_categories(self):
        build.build(self.root)
        readme = self.read("README.md")
        self.assertTrue(readme.startswith("# Title\n\nHand-written intro.\n\n<!-- BEGIN GENERATED -->\n"))
        self.assertTrue(readme.endswith("<!-- END GENERATED -->\n\n## License\n\nMIT\n"))
        self.assertNotIn("\nold\n", readme)
        self.assertLess(readme.index("## Reconnaissance & OSINT"), readme.index("## Web Application"))
        self.assertNotIn("## Wireless", readme)
        self.assertIn("- [Web Application](#web-application) (1)", readme)

    def test_readme_entry_shows_link_escaped_description_and_markers(self):
        build.build(self.root)
        self.assertIn(
            "- [XSStrike](https://github.com/s0md3v/XSStrike) - Most advanced &lt;XSS&gt; scanner\\_"
            " `Python` `★ 13.5k` `archived`",
            self.read("README.md"),
        )
        self.assertIn("- [Amass](https://github.com/other/Amass) - A namesake.\n", self.read("README.md"))

    def test_category_page_has_one_anchored_entry_per_tool(self):
        build.build(self.root)
        page = self.read("docs/categories/recon-osint.md")
        self.assertIn("# Reconnaissance & OSINT\n", page)
        self.assertIn("### [amass](https://github.com/owasp-amass/amass) { #amass }\n", page)
        self.assertIn("### [Amass](https://github.com/other/Amass) { #amass-other }\n", page)
        self.assertIn("[osint](../tags.md#osint)", page)
        self.assertLess(page.index("{ #amass }"), page.index("{ #amass-other }"))  # most starred first
        web = self.read("docs/categories/web-app.md")
        self.assertIn("Most advanced &lt;XSS&gt; scanner\\_\n", web)
        self.assertIn("archived", web)
        self.assertIn("★ 13.5k", web)

    def test_stale_category_pages_are_removed(self):
        build.build(self.root)
        self.assertFalse((self.root / "docs" / "categories" / "stale.md").exists())
        self.assertFalse((self.root / "docs" / "categories" / "wireless.md").exists())

    def test_index_tags_and_nav_are_generated(self):
        build.build(self.root)
        self.assertIn("(categories/web-app.md)", self.read("docs/index.md"))
        tags = self.read("docs/tags.md")
        self.assertIn("## scanner", tags)
        self.assertIn("[XSStrike](categories/web-app.md#xsstrike)", tags)
        self.assertNotIn("## xss", tags)  # a tag used once gets no section
        nav = self.read("mkdocs.yml")
        self.assertIn("  - Reconnaissance & OSINT: categories/recon-osint.md\n", nav)
        self.assertNotIn("old.md", nav)
        self.assertTrue(nav.endswith("theme:\n  name: material\n"))

    def test_second_build_changes_nothing(self):
        build.build(self.root)
        first = {p: p.read_bytes() for p in self.root.rglob("*") if p.is_file()}
        self.assertEqual(build.build(self.root), [])
        second = {p: p.read_bytes() for p in self.root.rglob("*") if p.is_file()}
        self.assertEqual(first, second)

    def test_invalid_data_aborts_before_writing(self):
        norm.dump_yaml([dict(RECORDS[0], category="nope")], self.root / "data" / "tools.yaml")
        with self.assertRaises(build.BuildError) as caught:
            build.build(self.root)
        self.assertIn("nope", str(caught.exception))
        self.assertEqual(self.read("README.md"), README)
        self.assertEqual(build.main(["--root", str(self.root)]), 1)

    def test_check_mode_reports_drift_without_writing(self):
        self.assertEqual(build.main(["--root", str(self.root), "--check"]), 1)
        self.assertEqual(self.read("README.md"), README)
        self.assertEqual(build.main(["--root", str(self.root)]), 0)
        self.assertEqual(build.main(["--root", str(self.root), "--check"]), 0)


class FormatTest(unittest.TestCase):
    def test_stars(self):
        self.assertEqual(build.format_stars(950), "950")
        self.assertEqual(build.format_stars(1000), "1k")
        self.assertEqual(build.format_stars(13549), "13.5k")
        self.assertEqual(build.format_stars(213000), "213k")


class CommittedOutputTest(unittest.TestCase):
    def test_committed_outputs_match_the_data(self):
        self.assertEqual(build.main(["--check"]), 0)


if __name__ == "__main__":
    unittest.main()
