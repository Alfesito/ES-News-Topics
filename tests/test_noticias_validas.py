from contextlib import redirect_stdout
from io import StringIO
import json
import tempfile
import unittest
from datetime import datetime, timezone
from pathlib import Path

from scraping.scraper_cron import scrape_all
from scraping.Newspapers.api_elpais import ElPaisScraper


def noticia(identificador: str, **cambios) -> dict:
    ahora = datetime.now(timezone.utc).isoformat()
    articulo = {
        "id": identificador,
        "newspaper": "Medio",
        "date": ahora,
        "tags": [],
        "title": f"Título {identificador}",
        "subtitle": "Subtítulo con contenido",
        "url": f"https://ejemplo.test/{identificador}",
        "author": "Autora",
        "image": {"url": "", "credits": ""},
        "body": "Cuerpo accesible con información suficiente.",
        "hash": identificador,
        "scraped_at": ahora,
    }
    articulo.update(cambios)
    return articulo


def ejecutar_con_historico(historico: list[dict], salida: Path) -> tuple[list[dict], list[dict]]:
    (salida / "noticias_completas.json").write_text(
        json.dumps(historico, ensure_ascii=False), encoding="utf-8"
    )
    scrape_all(
        scrapers={},
        urls={},
        data_dir=salida,
        ahora=datetime.now(timezone.utc),
        sleep_seconds=0,
    )
    completas = json.loads((salida / "noticias_completas.json").read_text(encoding="utf-8"))
    seleccion = json.loads((salida / "noticias_72h.json").read_text(encoding="utf-8"))
    return completas, seleccion


class NoticiasValidasTests(unittest.TestCase):
    def test_no_persiste_noticias_sin_cuerpo_ni_otros_campos_esenciales(self):
        invalidas = [
            noticia("sin-body", body=""),
            noticia("body-espacios", body="   "),
            noticia("body-nulo", body=None),
            noticia("body-no-accesible", body="Suscríbete para leer"),
            noticia("body-exclusivo", body="Contenido exclusivo para suscriptores"),
            noticia("body-solo-suscriptores", body="Sólo para suscriptores"),
            noticia("sin-subtitulo", subtitle=""),
            noticia("sin-autor", author="   "),
            noticia("sin-titulo", title=""),
            noticia("sin-url", url=""),
        ]
        valida = noticia("valida")

        with tempfile.TemporaryDirectory() as tmp:
            completas, seleccion_72h = ejecutar_con_historico([*invalidas, valida], Path(tmp))

        ids_completas = {articulo["id"] for articulo in completas}
        ids_seleccion = {articulo["id"] for articulo in seleccion_72h}
        self.assertEqual(ids_completas, {"valida"})
        self.assertEqual(ids_seleccion, {"valida"})
        for articulo in completas:
            self.assertTrue(articulo["body"].strip())

    def test_descarta_invalidas_recolectadas_pero_conserva_las_validas(self):
        class FuenteMixta:
            def scrape_list_page(self, url):
                return [
                    noticia("inaccesible", body=""),
                    noticia("suscripcion", body="Contenido exclusivo para suscriptores"),
                    noticia("abierta"),
                ]

        with tempfile.TemporaryDirectory() as tmp:
            salida = Path(tmp)
            (salida / "noticias_completas.json").write_text("[]", encoding="utf-8")
            scrape_all(
                scrapers={"Medio": FuenteMixta},
                urls={"Medio": ["https://ejemplo.test"]},
                data_dir=salida,
                ahora=None,
                sleep_seconds=0,
            )
            completas = json.loads((salida / "noticias_completas.json").read_text(encoding="utf-8"))
            seleccion = json.loads((salida / "noticias_72h.json").read_text(encoding="utf-8"))

        self.assertEqual([articulo["id"] for articulo in completas], ["abierta"])
        self.assertEqual([articulo["id"] for articulo in seleccion], ["abierta"])

    def test_workflow_avisa_si_hay_noticias_no_validas_sin_fallar(self):
        class FuenteMixta:
            def scrape_list_page(self, url):
                return [
                    noticia("inaccesible", body=""),
                    noticia("sin-autor", author=""),
                    noticia("abierta"),
                ]

        with tempfile.TemporaryDirectory() as tmp:
            salida = Path(tmp)
            (salida / "noticias_completas.json").write_text("[]", encoding="utf-8")
            salida_terminal = StringIO()
            with redirect_stdout(salida_terminal):
                scrape_all(
                    scrapers={"Medio": FuenteMixta},
                    urls={"Medio": ["https://ejemplo.test"]},
                    data_dir=salida,
                    sleep_seconds=0,
                )
            # El aviso no impide conservar las noticias válidas.
            completas = json.loads((salida / "noticias_completas.json").read_text(encoding="utf-8"))

        mensajes = salida_terminal.getvalue().splitlines()
        avisos = [
            mensaje
            for mensaje in mensajes
            if mensaje.startswith("::warning title=Noticias no válidas::")
        ]
        self.assertEqual(len(avisos), 1)
        self.assertIn("Se han descartado 2 noticias no válidas", avisos[0])
        self.assertIn("Revisa la salida del scraping", avisos[0])
        self.assertEqual([articulo["id"] for articulo in completas], ["abierta"])

    def test_workflow_avisa_si_fallback_de_seccion_no_produce_noticia_valida(self):
        class FuenteVacia(ElPaisScraper):
            def scrape_list_page(self, url):
                return []

            def scrape_article_details(self, url):
                return {}

        with tempfile.TemporaryDirectory() as tmp:
            salida = Path(tmp)
            (salida / "noticias_completas.json").write_text("[]", encoding="utf-8")
            salida_terminal = StringIO()
            with redirect_stdout(salida_terminal):
                scrape_all(
                    scrapers={"Medio": FuenteVacia},
                    urls={"Medio": ["https://ejemplo.test/internacional/"]},
                    data_dir=salida,
                    sleep_seconds=0,
                )

        mensajes = salida_terminal.getvalue().splitlines()
        self.assertIn("⚠️ Descartadas por no ser válidas: 1", mensajes)
        avisos = [m for m in mensajes if m.startswith("::warning title=Noticias no válidas::")]
        self.assertEqual(len(avisos), 1)
        self.assertIn("Se han descartado 1 noticias no válidas", avisos[0])

    def test_workflow_no_avisa_si_todas_las_noticias_son_validas(self):
        class FuenteValida:
            def scrape_list_page(self, url):
                return [noticia("abierta")]

        with tempfile.TemporaryDirectory() as tmp:
            salida = Path(tmp)
            (salida / "noticias_completas.json").write_text("[]", encoding="utf-8")
            salida_terminal = StringIO()
            with redirect_stdout(salida_terminal):
                scrape_all(
                    scrapers={"Medio": FuenteValida},
                    urls={"Medio": ["https://ejemplo.test"]},
                    data_dir=salida,
                    sleep_seconds=0,
                )

        mensajes = salida_terminal.getvalue().splitlines()
        self.assertIn("⚠️ Descartadas por no ser válidas: 0", mensajes)
        self.assertFalse(
            any(mensaje.startswith("::warning title=Noticias no válidas::") for mensaje in mensajes)
        )


if __name__ == "__main__":
    unittest.main()
