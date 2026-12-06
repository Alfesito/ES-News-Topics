import json
import tempfile
import unittest
from pathlib import Path

from tags.trends_scraper import (
    cargar_tendencias_tags,
    count_news_by_trend,
    tendencias_como_trends,
)


class TrendsScraperTests(unittest.TestCase):
    def test_usa_tendencias_tags_ya_calculadas_sin_recalcular(self):
        entradas = [
            {
                "tag": "Clima",
                "peso_actual": 3,
                "peso_anterior": 1,
                "variacion": 2,
                "estado": "subida",
                "proximos": ["Medio ambiente"],
            }
        ]
        with tempfile.TemporaryDirectory() as tmp:
            ruta = Path(tmp) / "tendencias_tags.json"
            ruta.write_text(
                json.dumps({"t_ref": "2026-01-01T00:00:00+00:00", "tendencias_activas": entradas}),
                encoding="utf-8",
            )

            cargadas = cargar_tendencias_tags(ruta)

        self.assertEqual(cargadas, entradas)
        trends = tendencias_como_trends(cargadas)
        self.assertEqual(len(trends), 1)
        self.assertEqual(trends[0]["source"], "news_tags")
        self.assertEqual(trends[0]["title"], "Clima")
        self.assertEqual(trends[0]["news_count"], 3)
        self.assertEqual(trends[0]["timeframe"], "24h noticias")
        self.assertEqual(trends[0]["volume"], "3 artículos")
        self.assertNotIn("peso_actual", trends[0])

    def test_news_tags_no_recalcula_ni_resetea_peso_actual(self):
        trends = tendencias_como_trends([{"tag": "Clima", "peso_actual": 3}])
        articulos = [
            {"tags": ["Clima"], "title": "Clima", "subtitle": "", "body": "", "url": "https://ejemplo.test/1"}
        ]

        resultado = count_news_by_trend(trends, articulos)

        self.assertEqual(resultado[0]["news_count"], 3)
        self.assertEqual(resultado[0]["_article_evidence"], [])

    def test_no_cuenta_coincidencias_solo_en_body(self):
        trends = [{"id": 1, "title": "Madrid", "source": "google", "news_count": 0}]
        articulos = [
            {
                "tags": [],
                "title": "Crónica local",
                "subtitle": "",
                "body": "Madrid",
                "newspaper": "Ejemplo",
                "date": "2026-12-07T10:00:00+00:00",
                "url": "https://ejemplo.test/1",
            }
        ]

        resultado = count_news_by_trend(trends, articulos)

        self.assertEqual(resultado[0]["news_count"], 0)
        self.assertEqual(resultado[0]["_article_evidence"], [])


if __name__ == "__main__":
    unittest.main()
