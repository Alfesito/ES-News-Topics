import unittest

from bs4 import BeautifulSoup

from scraping.Newspapers.api_elmundo import ElMundoScraper
from scraping.scraper_cron import _noticia_valida


class ElMundoEnriquecimientoTests(unittest.TestCase):
    def test_lista_completa_campos_esenciales_sin_cambiar_contrato(self):
        html = """
        <html><body><main><article class="ue-c-cover-content">
          <h2 class="ue-c-cover-content__headline">Título original suficientemente largo</h2>
          <a class="ue-c-cover-content__link-whole-content" href="/noticia.html"></a>
        </article></main></body></html>
        """
        scraper = ElMundoScraper()
        etiquetas = ["Política", "Política", "España", ""]

        def detalles(_url):
            return {
                "title": "Título accesible",
                "subtitle": "Subtítulo accesible",
                "author": "Autora",
                "body": "Cuerpo accesible con información suficiente.",
                "tags": etiquetas,
                "image": {"url": "https://ejemplo.test/imagen.jpg", "credits": "Agencia"},
            }

        scraper.scrape_article_details = detalles

        resultados = scraper._scrape_list_articles(
            BeautifulSoup(html, "html.parser"),
            "https://www.elmundo.es/",
        )

        self.assertEqual(len(resultados), 1)
        articulo = resultados[0]
        self.assertEqual(articulo["title"], "Título accesible")
        self.assertEqual(articulo["subtitle"], "Subtítulo accesible")
        self.assertEqual(articulo["author"], "Autora")
        self.assertEqual(articulo["body"], "Cuerpo accesible con información suficiente.")
        self.assertEqual(articulo["tags"], etiquetas)
        self.assertEqual(set(articulo["image"]), {"url", "credits"})
        self.assertTrue(_noticia_valida(articulo))


if __name__ == "__main__":
    unittest.main()
