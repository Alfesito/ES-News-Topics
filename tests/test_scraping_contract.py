import ast
import unittest
from pathlib import Path

from scraping.Utils.Article_Utils import ArticleUtils

ROOT = Path(__file__).resolve().parents[1]


class ScrapingContractTests(unittest.TestCase):
    def test_explicit_tag_is_kept_without_inference(self):
        etiquetas = ["De", "Cómo", "DE", "Cómo", "", "España"]

        noticia = ArticleUtils.create_ordered_article(
            "Medio",
            "noticia-1",
            "2026-12-07T10:00:00+00:00",
            etiquetas,
            "Título",
            "Subtítulo",
            "https://ejemplo.test/noticia-1",
            "Autora",
            {"url": "", "credits": ""},
            "Cuerpo",
        )

        self.assertEqual(noticia["tags"], etiquetas)
        self.assertTrue(all(isinstance(tag, str) for tag in noticia["tags"]))

    def test_tags_se_conservan_tal_como_aparecen(self):
        etiquetas = [
            "Cómo",
            "¿Qué?",
            "¡Sí!",
            "año",
            "Año",
            "  espacios iniciales y finales  ",
            "«Cita»",
            "“Tipografía”",
            "niño",
            "nino",
            "puntuación...",
            "A--B",
            "A-B",
            "A B",
            "tag",
            "Tag",
            "tag",
        ]

        noticia = ArticleUtils.create_ordered_article(
            "Medio",
            "noticia-2",
            "2026-12-07T10:00:00+00:00",
            etiquetas,
            "Título",
            "Subtítulo",
            "https://ejemplo.test/noticia-2",
            "Autora",
            {"url": "", "credits": ""},
            "Cuerpo",
        )

        self.assertEqual(noticia["tags"], etiquetas)

    def test_no_normaliza_etiquetas_en_ningun_scraper(self):
        transformaciones_prohibidas = (
            ".lower()",
            ".casefold()",
            ".rstrip(",
            "unidecode(",
        )
        scraper_files = sorted((ROOT / "scraping" / "Newspapers").glob("api_*.py"))

        for scraper_file in scraper_files:
            source = scraper_file.read_text(encoding="utf-8")
            with self.subTest(scraper=scraper_file.name):
                for numero, linea in enumerate(source.splitlines(), start=1):
                    if not any(palabra in linea.casefold() for palabra in ("tag", "etiqueta")):
                        continue
                    for transformacion in transformaciones_prohibidas:
                        self.assertNotIn(transformacion, linea, f"{numero}: {linea}")

    def test_scrapers_only_transport_explicit_tags(self):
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
                self.assertEqual(calls, [], "El scraper no debe procesar etiquetas")
                self.assertNotIn("TagEnricher", source)
                self.assertNotIn("tag_enricher", source)
                self.assertIn("'tags': tags", source)
                self.assertNotIn("enriched_tags", source)

    def test_no_existe_procesamiento_de_etiquetas_dentro_de_scraping(self):
        self.assertFalse((ROOT / "scraping" / "Newspapers" / "TagEnricher.py").exists())


if __name__ == "__main__":
    unittest.main()
