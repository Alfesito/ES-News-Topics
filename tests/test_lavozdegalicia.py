import unittest

from bs4 import BeautifulSoup

from scraping.Newspapers.api_lavozdegalicia import LaVozDeGaliciaScraper


class LaVozDeGaliciaCuerpoTests(unittest.TestCase):
    def test_extrae_subtitulo_autor_y_cuerpo_actual_sin_contenedor_vacio(self):
        html = """
        <html><body><main>
          <div class="a-min-content"></div>
          <article class="root container">
            <h1>Título real de La Voz</h1>
            <h3 class="subtitle t-bld">Bajada real de la noticia</h3>
            <p class="a-min-author">Serxio González</p>
            <div class="col sz-dk-67 txt-blk">
              <p class="first-paragraph txt">Primer párrafo con contenido suficiente.</p>
              <p class="txt">Segundo párrafo, también real y sin truncar.</p>
            </div>
          </article>
        </main></body></html>
        """
        scraper = LaVozDeGaliciaScraper()

        detalles = scraper._scrape_article_details(BeautifulSoup(html, "html.parser"))

        self.assertEqual(detalles["title"], "Título real de La Voz")
        self.assertEqual(detalles["subtitle"], "Bajada real de la noticia")
        self.assertIn("Primer párrafo con contenido suficiente.", detalles["body"])
        self.assertIn("Segundo párrafo, también real y sin truncar.", detalles["body"])
        # El autor real está en `a-min-author`; no se inventa.
        self.assertEqual(detalles["author"], "Serxio González")

    def test_autor_explicito_y_periódico_interno_coherente(self):
        html = """
        <html><body><article class="root container">
          <h1>Título real</h1>
          <a rel="author">Serxio González</a>
        </article></body></html>
        """
        scraper = LaVozDeGaliciaScraper()

        detalles = scraper._scrape_article_details(BeautifulSoup(html, "html.parser"))

        self.assertEqual(detalles["author"], "Serxio González")
        self.assertEqual(scraper.name, "La Voz De Galicia")

    def test_lista_publica_periódico_registrado_y_articulo_fallido_no_detiene_otros(self):
        html = """
        <html><body><main>
          <article><h2><a href="/noticia-primera.htm">Primera noticia accesible</a></h2></article>
          <article><h2><a href="/noticia-segunda.htm">Segunda noticia accesible</a></h2></article>
        </main></body></html>
        """
        scraper = LaVozDeGaliciaScraper()

        def detalles(url):
            if url.endswith("/noticia-primera.htm"):
                raise RuntimeError("HTML inesperado")
            return {
                "title": "Segunda noticia accesible",
                "subtitle": "Bajada accesible",
                "author": "Autora",
                "body": "Cuerpo accesible con información suficiente.",
                "tags": [],
                "image": {"url": "", "credits": ""},
            }

        scraper.scrape_article_details = detalles

        resultados = scraper._scrape_list_articles(
            BeautifulSoup(html, "html.parser"),
            "https://www.lavozdegalicia.es/internacional/",
        )

        self.assertEqual(len(resultados), 1)
        self.assertEqual(resultados[0]["newspaper"], "La Voz De Galicia")
        self.assertEqual(resultados[0]["url"], "https://www.lavozdegalicia.es/noticia-segunda.htm")


if __name__ == "__main__":
    unittest.main()
