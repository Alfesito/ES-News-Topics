import unittest

from bs4 import BeautifulSoup

from scraping.Newspapers.api_lavanguardia import LaVanguardiaScraper


class LaVanguardiaCuerpoTests(unittest.TestCase):
    def test_extrae_subtitulo_autor_y_cuerpo_actual_sin_contenedor_vacio(self):
        html = """
        <html><body><main>
          <div class="topic-module-content"></div>
          <article>
            <h1>Título real de la noticia</h1>
            <h2 class="subtitle">Bajada real de la noticia</h2>
            <div class="author_name">María-Paz López</div>
            <div class="article-modules"></div>
            <div class="article_story">
              <p class="paragraph">Primer párrafo con contenido suficiente.</p>
              <p class="paragraph">Segundo párrafo, también real y sin truncar.</p>
              <p class="epigraph">Lee también</p>
            </div>
          </article>
        </main></body></html>
        """
        scraper = LaVanguardiaScraper()

        detalles = scraper._scrape_article_details(BeautifulSoup(html, "html.parser"))

        self.assertEqual(detalles["title"], "Título real de la noticia")
        self.assertEqual(detalles["subtitle"], "Bajada real de la noticia")
        self.assertEqual(detalles["author"], "María-Paz López")
        self.assertIn("Primer párrafo con contenido suficiente.", detalles["body"])
        self.assertIn("Segundo párrafo, también real y sin truncar.", detalles["body"])
        self.assertNotIn("Lee también", detalles["body"])

    def test_usa_supra_title_y_url_relativa_y_un_articulo_fallido_no_detiene_otros(self):
        html = """
        <html><body><main>
          <article>
            <h2><a href="/articulo-primero.html">Primera noticia accesible</a></h2>
          </article>
          <article>
            <h2><a href="/articulo-segundo.html">Segunda noticia accesible</a></h2>
          </article>
        </main></body></html>
        """
        scraper = LaVanguardiaScraper()
        urls_intentadas = []

        def detalles(url):
            urls_intentadas.append(url)
            if url.endswith("/articulo-primero.html"):
                raise RuntimeError("HTML inesperado")
            return {
                "title": "Segunda noticia accesible",
                "subtitle": "Bajada accesible",
                "author": "Agencias",
                "body": "Cuerpo accesible con contenido suficiente.",
                "tags": [],
                "image": {"url": "", "credits": ""},
            }

        scraper.scrape_article_details = detalles

        resultados = scraper._scrape_list_articles(
            BeautifulSoup(html, "html.parser"),
            "https://www.lavanguardia.com/noticias/",
        )

        self.assertEqual(len(resultados), 1)
        self.assertEqual(resultados[0]["title"], "Segunda noticia accesible")
        self.assertEqual(resultados[0]["url"], "https://www.lavanguardia.com/articulo-segundo.html")
        self.assertEqual(
            urls_intentadas,
            [
                "https://www.lavanguardia.com/articulo-primero.html",
                "https://www.lavanguardia.com/articulo-segundo.html",
            ],
        )

    def test_subtitulo_supra_title_si_no_hay_bajada_lead(self):
        html = """
        <html><body><article>
          <h1>Título real</h1>
          <h2 class="supra-title">Los datos reales del telescopio</h2>
        </article></body></html>
        """
        scraper = LaVanguardiaScraper()

        detalles = scraper._scrape_article_details(BeautifulSoup(html, "html.parser"))

        self.assertEqual(detalles["subtitle"], "Los datos reales del telescopio")


if __name__ == "__main__":
    unittest.main()
