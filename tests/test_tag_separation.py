import ast
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


class ScrapingTagSeparationTests(unittest.TestCase):
    def test_every_newspaper_scraper_only_extracts_explicit_tags(self):
        scraper_files = sorted((ROOT / "scraping" / "Newspapers").glob("api_*.py"))
        self.assertTrue(scraper_files)

        for scraper_file in scraper_files:
            source = scraper_file.read_text(encoding="utf-8")
            tree = ast.parse(source, filename=str(scraper_file))
            calls = [
                node
                for node in ast.walk(tree)
                if isinstance(node, ast.Call)
                and isinstance(node.func, ast.Attribute)
                and node.func.attr == "enrich_tags"
            ]

            with self.subTest(scraper=scraper_file.name):
                self.assertEqual(calls, [], "El scraper no debe enriquecer tags")
                self.assertNotIn("TagEnricher", source)
                self.assertNotIn("tag_enricher", source)
                self.assertIn("'tags': tags", source)
                self.assertNotIn("enriched_tags", source)

    def test_no_existe_tag_enricher_dentro_de_scraping(self):
        self.assertFalse((ROOT / "scraping" / "Newspapers" / "TagEnricher.py").exists())


if __name__ == "__main__":
    unittest.main()
