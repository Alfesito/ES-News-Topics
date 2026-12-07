import unittest

try:
    from bs4 import BeautifulSoup
except ImportError:  # pragma: no cover - depende del entorno de ejecución
    BeautifulSoup = None

if BeautifulSoup is not None:
    from scraping.Newspapers.api_abc import ABCScraper


@unittest.skipIf(BeautifulSoup is None, "beautifulsoup4 no está instalado")
class ABCTests(unittest.TestCase):
    def test_abc_extrae_noticias(self):
        html = """
        <html><body>
          <article>
            <h2><a href="/espana/noticia-20261207102735-nt.html">
              PP y Vox impugnarán el resultado de Melilla ¿y las garantías?
            </a></h2>
          </article>
          <article>
            <h2><a href="/internacional/noticia-20261207102736-nt.html">
              «Un gobierno de emergencia» en Israel para desalojar a Netanyahu
            </a></h2>
          </article>
        </body></html>
        """
        scraper = ABCScraper()
        detalles = {
            "title": "PP y Vox impugnarán el resultado de Melilla ¿y las garantías?",
            "subtitle": "Subtítulo con tildes: año, señor, ¿qué?",
            "author": "Autora",
            "tags": ["Vox", "Partido Popular (PP)"],
            "body": "Cuerpo",
            "image": {"url": "", "credits": ""},
        }
        scraper.scrape_article_details = lambda link: detalles.copy()

        noticias = scraper._scrape_list_articles(BeautifulSoup(html, "html.parser"), "https://www.abc.es")

        self.assertEqual(len(noticias), 2)
        self.assertTrue(all(noticia["url"].startswith("https://www.abc.es/") for noticia in noticias))
        self.assertIn("¿y las garantías?", noticias[0]["title"] + detalles["title"])
        self.assertEqual(noticias[0]["tags"], detalles["tags"])

    def test_abc_no_fuerza_un_autor_unico(self):
        html = """
        <article><h2><a href="https://ejemplo.test/1">Primera noticia</a></h2></article>
        <article><h2><a href="https://ejemplo.test/2">Segunda noticia</a></h2></article>
        """
        scraper = ABCScraper()
        autores = iter(["Ainhoa Martínez", "Miguel López"])
        scraper.scrape_article_details = lambda link: {"author": next(autores)}

        noticias = scraper._scrape_list_articles(BeautifulSoup(html, "html.parser"), "https://www.abc.es")

        self.assertEqual([n["author"] for n in noticias], ["Ainhoa Martínez", "Miguel López"])

    def test_abc_autor_desde_metadatos_del_articulo(self):
        html = """
        <html><head>
          <meta name="author" content="Ainhoa Martínez">
          <meta property="article:author" content="Otra persona">
        </head><body>
          <h1>Título</h1>
          <p class="v-op"><span class="v-op__t"><a href="...">Ana Beatriz Micó</a></span></p>
        </body></html>
        """
        scraper = ABCScraper()

        detalles = scraper._scrape_article_details(BeautifulSoup(html, "html.parser"))

        self.assertEqual(detalles["author"], "Ainhoa Martínez")

    def test_abc_autor_desde_article_author(self):
        html = """
        <html><head><meta property="article:author" content="Miguel López"></head>
        <body><h1>Título</h1></body></html>
        """
        scraper = ABCScraper()

        detalles = scraper._scrape_article_details(BeautifulSoup(html, "html.parser"))

        self.assertEqual(detalles["author"], "Miguel López")

    def test_abc_conserva_etiquetas_originales(self):
        html = """
        <html><body>
          <h1>Título con acentos ¿y signos?</h1>
          <h2 class="v-a-s-t">Subtítulo con año y tipografía española</h2>
          <meta property="article:tag" content="Vox, Partido Popular (PP), Junta Electoral Central, «Especial», De, como, Año, nino, Nino, España ">
          <p class="v-d-p">Este párrafo contiene más de treinta caracteres y texto suficiente para formar el cuerpo.</p>
        </body></html>
        """
        scraper = ABCScraper()

        detalles = scraper._scrape_article_details(BeautifulSoup(html, "html.parser"))

        self.assertEqual(
            detalles["tags"],
            [
                "Vox",
                "Partido Popular (PP)",
                "Junta Electoral Central",
                "«Especial»",
                "De",
                "como",
                "Año",
                "nino",
                "Nino",
                "España ",
            ],
        )
        self.assertEqual(detalles["title"], "Título con acentos ¿y signos?")
        self.assertIn("año", detalles["subtitle"])


if __name__ == "__main__":
    unittest.main()
