import importlib
import unittest
from pathlib import Path

try:
    from bs4 import BeautifulSoup
except ImportError:  # pragma: no cover - depende del entorno de ejecución
    BeautifulSoup = None


ROOT = Path(__file__).resolve().parents[1]
FIXTURES = ROOT / "tests" / "fixtures" / "newspapers"

ADAPTADORES = {
    "ABC": {
        "modulo": "scraping.Newspapers.api_abc",
        "clase": "ABCScraper",
        "slug": "abc",
        "url_lista": "https://www.abc.es/",
        "newspaper": "abc.es",
    },
    "El Diario": {
        "modulo": "scraping.Newspapers.api_eldiario",
        "clase": "ElDiarioScraper",
        "slug": "eldiario",
        "url_lista": "https://www.eldiario.es/",
        "newspaper": "eldiario.es",
    },
    "El País": {
        "modulo": "scraping.Newspapers.api_elpais",
        "clase": "ElPaisScraper",
        "slug": "elpais",
        "url_lista": "https://elpais.com/",
        "newspaper": "El País",
    },
    "La Razón": {
        "modulo": "scraping.Newspapers.api_larazon",
        "clase": "LaRazonScraper",
        "slug": "larazon",
        "url_lista": "https://www.larazon.es/",
        "newspaper": "larazon.es",
    },
    "Público": {
        "modulo": "scraping.Newspapers.api_publico",
        "clase": "PublicoScraper",
        "slug": "publico",
        "url_lista": "https://www.publico.es/",
        "newspaper": "Publico",
    },
    "El Español": {
        "modulo": "scraping.Newspapers.api_elespanol",
        "clase": "ElEspanolScraper",
        "slug": "elespanol",
        "url_lista": "https://www.elespanol.com/",
        "newspaper": "El Español",
    },
    "La Voz De Galicia": {
        "modulo": "scraping.Newspapers.api_lavozdegalicia",
        "clase": "LaVozDeGaliciaScraper",
        "slug": "lavoz",
        "url_lista": "https://www.lavozdegalicia.es/",
        "newspaper": "La Voz De Galicia",
    },
    "El Mundo": {
        "modulo": "scraping.Newspapers.api_elmundo",
        "clase": "ElMundoScraper",
        "slug": "elmundo",
        "url_lista": "https://www.elmundo.es/",
        "newspaper": "El Mundo",
    },
    "La Vanguardia": {
        "modulo": "scraping.Newspapers.api_lavanguardia",
        "clase": "LaVanguardiaScraper",
        "slug": "lavanguardia",
        "url_lista": "https://www.lavanguardia.com/",
        "newspaper": "La Vanguardia",
    },
    "20 Minutos": {
        "modulo": "scraping.Newspapers.api_20minutos",
        "clase": "VeinteMinutosScraper",
        "slug": "20minutos",
        "url_lista": "https://www.20minutos.es/",
        "newspaper": "20 Minutos",
    },
}


@unittest.skipIf(BeautifulSoup is None, "beautifulsoup4 no está instalado")
class NewspaperAdapterTests(unittest.TestCase):
    def _cargar_scraper(self, config):
        modulo = importlib.import_module(config["modulo"])
        return getattr(modulo, config["clase"])()

    def _leer_fixture(self, slug, tipo):
        return (FIXTURES / f"{slug}_{tipo}.html").read_text(encoding="utf-8")

    def _scraper_con_paginas(self, config):
        lista_html = self._leer_fixture(config["slug"], "lista")
        articulo_html = self._leer_fixture(config["slug"], "articulo")
        llamadas = []

        def get_page(url):
            llamadas.append(url)
            html = lista_html if url == config["url_lista"] else articulo_html
            return BeautifulSoup(html, "html.parser")

        scraper = self._cargar_scraper(config)
        scraper.get_page = get_page
        return scraper, llamadas

    def test_los_diez_adaptadores_extraen_dos_noticias_de_la_lista(self):
        for nombre, config in ADAPTADORES.items():
            with self.subTest(fuente=nombre):
                scraper, llamadas = self._scraper_con_paginas(config)
                noticias = scraper.scrape_list_page(config["url_lista"])

                self.assertEqual(len(noticias), 2)
                self.assertIn(config["url_lista"], llamadas)
                self.assertEqual(len({noticia["url"] for noticia in noticias}), 2)

                for noticia in noticias:
                    self.assertEqual(noticia["newspaper"], config["newspaper"])
                    self.assertTrue(noticia["title"].strip())
                    self.assertTrue(noticia["subtitle"].strip())
                    self.assertTrue(noticia["author"].strip())
                    self.assertTrue(noticia["url"].startswith("https://"))
                    self.assertIsInstance(noticia["tags"], list)
                    self.assertIsInstance(noticia["id"], str)
                    self.assertTrue(noticia["id"])
                    self.assertEqual(set(noticia["image"]), {"url", "credits"})

    def test_los_diez_adaptadores_extraen_los_detalles_del_articulo(self):
        for nombre, config in ADAPTADORES.items():
            with self.subTest(fuente=nombre):
                scraper, llamadas = self._scraper_con_paginas(config)
                url_articulo = "https://ejemplo.test/articulo"
                detalles = scraper.scrape_article_details(url_articulo)

                self.assertEqual(llamadas, [url_articulo])
                self.assertTrue(detalles["title"].strip())
                self.assertTrue(detalles["subtitle"].strip())
                self.assertTrue(detalles["author"].strip())
                self.assertTrue(detalles["body"].strip())
                self.assertIsInstance(detalles["tags"], list)
                self.assertEqual(set(detalles["image"]), {"url", "credits"})


if __name__ == "__main__":
    unittest.main()
