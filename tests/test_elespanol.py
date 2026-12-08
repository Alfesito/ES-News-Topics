import unittest

from bs4 import BeautifulSoup

from scraping.Newspapers.api_elespanol import ElEspanolScraper
from scraping.Utils.Image_Utils import ImageUtils


class ElEspanolTests(unittest.TestCase):
    def test_credito_de_imagen_no_sobrescribe_autor_del_articulo(self):
        html = """
        <html><body><article>
          <h1>Título real de la noticia</h1>
          <a rel="author">Alberto Cheli</a>
          <section class="article-media">
            <img src="imagen.jpg" alt="Imagen">
            <div class="article-media__caption">
              <span class="article-media__caption-description">Pie de foto</span>
              <span class="article-media__caption-author">Reuters</span>
              <span class="article-media__caption-provider">Agencia</span>
            </div>
          </section>
        </article></body></html>
        """
        scraper = ElEspanolScraper()

        detalles = scraper._scrape_article_details(BeautifulSoup(html, "html.parser"))

        self.assertEqual(detalles["author"], "Alberto Cheli")
        self.assertNotEqual(detalles["author"], "Reuters")
        self.assertIn("Reuters", detalles["image"]["credits"])

    def test_usa_subtitulo_amp_y_autor_json_ld_cuando_no_hay_marca_html(self):
        html = """
        <html><head>
          <script type="application/ld+json">
            {
              "@type": "AdvertiserContentArticle",
              "headline": "Título real",
              "author": [{"@type": "Person", "name": "Estibaliz Urcelay"}]
            }
          </script>
        </head><body><article>
          <h1>Título real</h1>
          <h2 class="main__apertura-subtitle">Bajada real en formato AMP</h2>
          <p class="section__text">Párrafo del cuerpo con contenido suficiente.</p>
        </article></body></html>
        """
        scraper = ElEspanolScraper()

        detalles = scraper._scrape_article_details(BeautifulSoup(html, "html.parser"))

        self.assertEqual(detalles["subtitle"], "Bajada real en formato AMP")
        self.assertEqual(detalles["author"], "Estibaliz Urcelay")

    def test_extrae_imagen_principal_y_creditos_sin_foto_de_autor(self):
        html = """
        <html><head>
          <link rel="canonical" href="https://www.elespanol.com/noticia/">
          <meta property="og:image" content="https://otro.test/no-usar.jpg">
        </head><body><article>
          <figure class="art__media--author"><img src="autor.jpg" alt="Autor"></figure>
          <section class="article-media">
            <img src="imagen-principal.jpg" alt="Alternativa">
            <div class="article-media__caption">
              <span class="article-media__caption-description">Pie de foto</span>
              <span class="article-media__caption-author">Autora de la foto</span>
              <span class="article-media__caption-provider">Agencia</span>
            </div>
          </section>
          <div class="article-body__content">
            <p>Este es un párrafo del cuerpo con contenido suficiente para validar la extracción.</p>
          </div>
        </article></body></html>
        """
        scraper = ElEspanolScraper()

        detalles = scraper._scrape_article_details(BeautifulSoup(html, "html.parser"))

        self.assertEqual(
            detalles["image"],
            {
                "url": "https://www.elespanol.com/noticia/imagen-principal.jpg",
                "credits": "Pie de foto — Autora de la foto — Agencia",
            },
        )

    def test_no_cuenta_pies_de_medios_ni_navegacion_como_cuerpo(self):
        html = """
        <article>
          <h1>Título de la noticia</h1>
          <div class="article-body__content">
            <div class="container--widgets"><p>Síguenos</p></div>
            <section class="article-media">
              <div class="article-media__caption">
                <p><span class="article-media__caption-description">Título de la noticia</span></p>
              </div>
            </section>
          </div>
        </article>
        """
        scraper = ElEspanolScraper()

        detalles = scraper._scrape_article_details(BeautifulSoup(html, "html.parser"))

        self.assertEqual(detalles["body"], "")

    def test_imagen_no_exige_src_y_resuelve_srcset_data_src_y_metadatos(self):
        canonical = '<link rel="canonical" href="https://www.elespanol.com/noticia/">'

        con_srcset = BeautifulSoup(
            canonical + '<img srcset="imagen.jpg 1x, imagen-2x.jpg 2x">', "html.parser"
        )
        con_data_src = BeautifulSoup(canonical + '<img data-src="/imagen.jpg">', "html.parser")
        con_og = BeautifulSoup(
            canonical + '<meta property="og:image" content="https://img.test/imagen.jpg">',
            "html.parser",
        )
        con_twitter = BeautifulSoup(
            canonical + '<meta name="twitter:image" content="/twitter.jpg">', "html.parser"
        )

        self.assertEqual(
            ImageUtils.extract_image(con_srcset, ["img"])["url"],
            "https://www.elespanol.com/noticia/imagen.jpg",
        )
        self.assertEqual(
            ImageUtils.extract_image(con_data_src, ["img"])["url"],
            "https://www.elespanol.com/imagen.jpg",
        )
        self.assertEqual(ImageUtils.extract_image(con_og)["url"], "https://img.test/imagen.jpg")
        self.assertEqual(
            ImageUtils.extract_image(con_twitter)["url"], "https://www.elespanol.com/twitter.jpg"
        )


if __name__ == "__main__":
    unittest.main()
