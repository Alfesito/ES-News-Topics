import unittest
from unittest import mock

import requests

from scraping.Newspapers.api_elpais import ElPaisScraper


class ElPaisAislamientoTests(unittest.TestCase):
    def test_extrae_titulo_y_bajada_del_html_actual_y_conserva_legacy(self):
        from bs4 import BeautifulSoup

        scraper = ElPaisScraper()
        actual = BeautifulSoup(
            """
            <html><body><main>
              <h1 class="a_t">Título actual</h1>
              <p class="a_st">Bajada actual con contenido</p>
              <div class="a_c" data-dtm-region="articulo_cuerpo">
                <p>Párrafo del cuerpo con contenido suficiente.</p>
              </div>
            </main></body></html>
            """,
            "html.parser",
        )
        legacy = BeautifulSoup(
            """
            <html><body>
              <h1 class="at">Título anterior</h1>
              <p class="ast">Bajada anterior</p>
            </body></html>
            """,
            "html.parser",
        )

        detalles_actuales = scraper._scrape_article_details(actual)
        detalles_legacy = scraper._scrape_article_details(legacy)

        self.assertEqual(detalles_actuales["title"], "Título actual")
        self.assertEqual(detalles_actuales["subtitle"], "Bajada actual con contenido")
        self.assertEqual(detalles_legacy["title"], "Título anterior")
        self.assertEqual(detalles_legacy["subtitle"], "Bajada anterior")

    def test_articulo_http_bloqueado_no_descarta_articulos_accesibles(self):
        html = """
        <html><body><main><section>
          <article><h2><a href="/espana/2026-12-08/primera.html">Primera</a></h2></article>
          <article><h2><a href="/espana/2026-12-08/segunda.html">Segunda</a></h2></article>
          <article><h2><a href="/espana/2026-12-08/tercera.html">Tercera</a></h2></article>
        </section></main></body></html>
        """
        scraper = ElPaisScraper()
        # Usar BeautifulSoup real sin acceder a la red.
        from bs4 import BeautifulSoup

        soup = BeautifulSoup(html, "html.parser")

        def detalles(url):
            if url.endswith("/segunda.html"):
                raise requests.HTTPError("403 Client Error: Forbidden")
            nombre = "Primera" if url.endswith("/primera.html") else "Tercera"
            return {
                "title": nombre,
                "subtitle": "Subtítulo accesible",
                "author": "Autora",
                "tags": [],
                "body": "Cuerpo accesible con contenido suficiente.",
                "image": {"url": "", "credits": ""},
            }

        scraper.scrape_article_details = detalles

        with mock.patch("builtins.print") as imprimir:
            resultados = scraper._scrape_list_articles(soup, "https://elpais.com/")

        self.assertEqual(len(resultados), 2)
        self.assertEqual(
            [articulo["url"] for articulo in resultados],
            [
                "https://elpais.com/espana/2026-12-08/primera.html",
                "https://elpais.com/espana/2026-12-08/tercera.html",
            ],
        )
        mensajes = "\n".join(str(llamada.args[0]) for llamada in imprimir.call_args_list)
        self.assertIn("artículo omitido por un error HTTP", mensajes)
        self.assertIn("https://elpais.com/espana/2026-12-08/segunda.html", mensajes)
        self.assertIn("403", mensajes)


if __name__ == "__main__":
    unittest.main()
