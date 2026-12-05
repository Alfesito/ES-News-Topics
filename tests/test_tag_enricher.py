import ast
import json
import tempfile
import unittest
from pathlib import Path

from scraping.Newspapers.TagEnricher import TagEnricher


ROOT = Path(__file__).resolve().parents[1]


class TagEnricherTests(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.relations_path = Path(self.temp_dir.name) / "tag_relations.json"
        payload = {
            "tag_stats": {
                "Gobierno de España": {"frequency": 12, "related_tags": []},
                "España": {"frequency": 20, "related_tags": []},
                "Política": {"frequency": 20, "related_tags": []},
                "Pedro Sánchez": {"frequency": 10, "related_tags": []},
                "ONU": {"frequency": 8, "related_tags": []},
                "IA": {"frequency": 8, "related_tags": []},
                "BID": {"frequency": 8, "related_tags": []},
                "Rusia": {"frequency": 5, "related_tags": []},
                "Newsletter": {"frequency": 10, "related_tags": []},
                "Tema Único": {"frequency": 1, "related_tags": []},
            }
        }
        self.relations_path.write_text(
            json.dumps(payload, ensure_ascii=False),
            encoding="utf-8",
        )
        self.enricher = TagEnricher(relations_path=str(self.relations_path))

    def tearDown(self):
        self.temp_dir.cleanup()

    def test_normalizes_aliases_and_removes_noise(self):
        result = self.enricher.enrich_tags(
            [
                "Pedro Sanchez",
                "Pedro Sánchez",
                "UCO",
                "Espana-newsletter",
                "General",
            ],
            "Pedro Sanchez comparece ante los medios",
            "",
        )

        self.assertEqual(result.count("Pedro Sánchez"), 1)
        self.assertIn("UCO", result)
        self.assertNotIn("Espana-newsletter", result)
        self.assertNotIn("General", result)

    def test_infers_longest_phrase_and_not_its_subphrase(self):
        result = self.enricher.enrich_tags(
            [],
            "El Gobierno de Espana anuncia nuevas medidas",
            "",
        )

        self.assertIn("Gobierno de España", result)
        self.assertNotIn("España", result)

    def test_does_not_infer_generic_tag_from_one_title_match(self):
        result = self.enricher.enrich_tags([], "La política cambia de rumbo", "")

        self.assertNotIn("Política", result)

    def test_generic_tag_needs_evidence_in_two_fields(self):
        result = self.enricher.enrich_tags(
            [],
            "La política cambia de rumbo",
            "",
            "El debate político domina la política nacional.",
        )

        self.assertIn("Política", result)

    def test_body_can_infer_repeated_specific_tag(self):
        result = self.enricher.enrich_tags(
            [],
            "Nuevas medidas anunciadas",
            "",
            (
                "La situación en Rusia preocupa a los aliados. "
                "Rusia ha respondido al anuncio. "
                "El Gobierno mantiene contactos con Rusia."
            ),
        )

        self.assertIn("Rusia", result)

    def test_allowlisted_short_tag_can_be_inferred_from_title(self):
        result = self.enricher.enrich_tags([], "La ONU estudia una nueva misión", "")

        self.assertIn("ONU", result)

    def test_ambiguous_short_tag_needs_more_than_one_field(self):
        result = self.enricher.enrich_tags([], "El BID publica un informe", "")

        self.assertNotIn("BID", result)

    def test_singleton_catalog_tag_is_not_inferred_but_explicit_tag_is_kept(self):
        inferred = self.enricher.enrich_tags([], "Tema Único aparece en portada", "")
        explicit = self.enricher.enrich_tags(
            ["Tema Único"],
            "Tema Único aparece en portada",
            "",
        )

        self.assertNotIn("Tema Único", inferred)
        self.assertIn("Tema Único", explicit)

    def test_inferred_tags_are_bounded(self):
        tags = [
            "Gobierno de España",
            "Pedro Sánchez",
            "ONU",
            "IA",
            "Rusia",
            "Política",
            "España",
            "BID",
            "Tema Uno",
            "Tema Dos",
        ]
        self.enricher.tag_catalog.update(
            {
                "tema uno": "Tema Uno",
                "tema dos": "Tema Dos",
            }
        )
        self.enricher.candidates_by_first_token["tema"].extend(
            [
                (("tema", "uno"), "tema uno"),
                (("tema", "dos"), "tema dos"),
            ]
        )
        title = " ".join(tags)

        result = self.enricher.enrich_tags([], title, "")

        self.assertLessEqual(len(result), self.enricher.MAX_INFERRED_TAGS)


class NewspaperTagIntegrationTests(unittest.TestCase):
    def test_every_newspaper_scraper_enriches_with_body(self):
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
                self.assertTrue(calls, "El scraper no usa TagEnricher")
                self.assertTrue(
                    any(len(call.args) >= 4 for call in calls),
                    "El scraper no pasa el cuerpo al enriquecedor",
                )
                self.assertIn("'tags': enriched_tags", source)


if __name__ == "__main__":
    unittest.main()
