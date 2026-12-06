import io
import importlib
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from datetime import datetime, timezone
from pathlib import Path
from unittest import mock

try:
    from bs4 import BeautifulSoup
except ImportError:  # pragma: no cover - depende del entorno de ejecución
    BeautifulSoup = None

from scraping.cli import ejecutar_cli
from scraping.contracts import EstadoFuente, NoticiaInvalida, ResultadoFuente
from scraping.history import (
    BloqueoEjecucion,
    actualizar_historico,
    cargar_historico,
    guardar_salidas,
)
from scraping.orchestrator import ejecutar_mvp
from scraping.Http_Client.transport import ErrorTransporte, obtener_texto
from scraping.reporting import ResumenEjecucion
from scraping.sources import (
    Fuente,
    ejecutar_fuente,
    fuentes_mvp,
    nombres_fuentes_mvp,
)
from scraping.validation import canonicalizar_url, validar_y_normalizar_articulo


UTC = timezone.utc
AHORA = datetime(2026, 12, 6, 12, 0, tzinfo=UTC)
ROOT = Path(__file__).resolve().parents[1]


def noticia(url="https://ejemplo.test/noticia", **cambios):
    base = {
        "id": "id-1",
        "newspaper": "El País",
        "tags": ["Espana", "España", "General"],
        "title": "Título válido",
        "subtitle": "Subtítulo válido",
        "url": url,
        "author": "Autor válido",
        "image": {"url": "", "credits": ""},
        "body": "Cuerpo válido",
    }
    base.update(cambios)
    return base


class ScraperFalso:
    def __init__(self, resultados_por_url, fallos=None):
        self.resultados_por_url = resultados_por_url
        self.fallos = set(fallos or [])

    def scrape_list_page(self, url):
        if url in self.fallos:
            raise RuntimeError("fallo controlado")
        return list(self.resultados_por_url.get(url, []))

    def enrich_article(self, article):
        return article

    def scrape_article_details(self, url):
        return {}


class ValidationTests(unittest.TestCase):
    def test_canonicaliza_url_y_elimina_fragmento(self):
        result = canonicalizar_url("HTTPS://Ejemplo.Test/noticia/#parte")
        self.assertEqual(result, "https://ejemplo.test/noticia")

    def test_canonicaliza_variantes_y_rechaza_url_invalida(self):
        self.assertEqual(
            canonicalizar_url("HTTPS://Ejemplo.Test/noticia/?a=1#parte"),
            "https://ejemplo.test/noticia?a=1",
        )
        for url in (None, "", "   ", "ftp://ejemplo.test/x", "ejemplo.test/x", 123):
            with self.subTest(url=url):
                self.assertEqual(canonicalizar_url(url), "")

    def test_descarta_url_y_campos_esenciales_invalidos(self):
        valores = {
            "url": (None, "", "   ", "ftp://ejemplo.test/x"),
            "title": (None, "", "   ", "-", "N/A", "sin título"),
            "subtitle": (None, "", "   ", "-", "N/A", "sin subtítulo"),
            "body": (None, "", "   ", "-", "N/A"),
            "author": (None, "", "   ", "-", "N/A", "sin autor"),
        }
        for campo, casos in valores.items():
            for valor in casos:
                articulo = noticia()
                articulo[campo] = valor
                with self.subTest(campo=campo, valor=valor):
                    result, motivo = validar_y_normalizar_articulo(
                        articulo, "El País"
                    )
                    self.assertIsNone(result)
                    self.assertIn(campo.lower(), motivo.lower())

    def test_conserva_opcionales_y_normaliza_tags(self):
        articulo = noticia()
        articulo.pop("image")
        result, motivo = validar_y_normalizar_articulo(articulo, "El País")
        self.assertIsNone(motivo)
        self.assertEqual(result["image"], {"url": "", "credits": ""})
        self.assertEqual(result["tags"], ["España"])

    def test_aplica_valores_compatibles_sin_añadir_campos(self):
        articulo = {
            "title": "Título mínimo",
            "subtitle": "Subtítulo mínimo",
            "url": "https://ejemplo.test/minima",
            "author": "Autor mínimo",
            "body": "Cuerpo mínimo",
        }
        result, motivo = validar_y_normalizar_articulo(articulo, "El País")
        self.assertIsNone(motivo)
        self.assertEqual(result["tags"], [])
        self.assertEqual(result["image"], {"url": "", "credits": ""})
        self.assertIsInstance(result["id"], str)
        self.assertTrue(result["id"])
        self.assertEqual(
            set(result),
            {
                "id",
                "newspaper",
                "tags",
                "title",
                "subtitle",
                "url",
                "author",
                "image",
                "body",
            },
        )

    def test_conserva_metadatos_y_tipos_del_contrato(self):
        articulo = noticia(
            date="2026-12-06T10:00:00Z",
            hash="hash-existente",
            scraped_at="2026-12-06T10:00:01Z",
            tags=["Política", "España"],
            image={"url": "https://ejemplo.test/imagen.jpg", "credits": "Medio"},
        )
        result, motivo = validar_y_normalizar_articulo(articulo, "El País")
        self.assertIsNone(motivo)
        self.assertEqual(result["date"], "2026-12-06T10:00:00Z")
        self.assertEqual(result["hash"], "hash-existente")
        self.assertEqual(result["scraped_at"], "2026-12-06T10:00:01Z")
        self.assertIsInstance(result["tags"], list)
        self.assertEqual(result["tags"], ["Política", "España"])
        self.assertEqual(
            result["image"],
            {"url": "https://ejemplo.test/imagen.jpg", "credits": "Medio"},
        )
        self.assertNotIn("subtitles", result)
        self.assertNotIn("images", result)

    def test_normaliza_tags_equivalentes_y_elimina_ruido(self):
        articulo = noticia(
            tags=[
                "  política ",
                "POLÍTICA",
                "politica",
                "España",
                "espana",
                "  ",
                "",
                None,
                "Newsletter",
                "General",
            ]
        )
        result, motivo = validar_y_normalizar_articulo(articulo, "El País")
        self.assertIsNone(motivo)
        self.assertEqual(result["tags"], ["Política", "España"])

    def test_no_infiere_etiquetas_ausentes(self):
        articulo = noticia(
            tags=[],
            title="El Gobierno anuncia medidas sobre política económica",
            subtitle="España afronta una nueva etapa",
            body="La política y la economía centran el debate en España.",
        )
        result, motivo = validar_y_normalizar_articulo(articulo, "El País")
        self.assertIsNone(motivo)
        self.assertEqual(result["tags"], [])


class TransportTests(unittest.TestCase):
    class Response:
        def __init__(self, text="", error=None):
            self.text = text
            self.error = error

        def raise_for_status(self):
            if self.error:
                raise self.error

    class Client:
        def __init__(self, response):
            self.response = response
            self.calls = 0

        def get(self, url):
            self.calls += 1
            return self.response

    def test_respuesta_valida_se_convierte_en_texto(self):
        cliente = self.Client(self.Response("<html>ok</html>"))
        self.assertEqual(obtener_texto(cliente, "https://ejemplo.test"), "<html>ok</html>")
        self.assertEqual(cliente.calls, 1)

    def test_respuesta_vacia_y_error_no_se_reintentan(self):
        for response in (
            self.Response(""),
            self.Response("ok", RuntimeError("error")),
        ):
            cliente = self.Client(response)
            with self.assertRaises(ErrorTransporte):
                obtener_texto(cliente, "https://ejemplo.test")
            self.assertEqual(cliente.calls, 1)


class SourceTests(unittest.TestCase):
    def test_mvp_tiene_nueve_fuentes_y_no_abc(self):
        fuentes = fuentes_mvp()
        self.assertEqual(len(fuentes), 9)
        self.assertNotIn("ABC", fuentes)

    def test_fuente_con_fallo_conserva_validas_y_marca_parcial(self):
        fuente = Fuente("Fuente de prueba", ScraperFalso, ("uno", "dos"))
        scraper = ScraperFalso(
            {"uno": [noticia("https://ejemplo.test/uno")]},
            fallos={"dos"},
        )
        resultado = ejecutar_fuente(fuente, scraper=scraper)
        self.assertEqual(resultado.estado, EstadoFuente.PARCIAL)
        self.assertEqual(len(resultado.noticias), 1)
        self.assertEqual(len(resultado.errores), 1)

    def test_fuente_sin_resultados_es_fallida(self):
        fuente = Fuente("Fuente vacía", ScraperFalso, ("uno",))
        resultado = ejecutar_fuente(
            fuente,
            scraper=ScraperFalso({"uno": []}),
        )
        self.assertEqual(resultado.estado, EstadoFuente.FALLIDA)
        self.assertTrue(resultado.errores)

    def test_procesa_todas_las_urls_accesibles(self):
        fuente = Fuente("Fuente paginada", ScraperFalso, ("uno", "dos", "tres"))
        scraper = ScraperFalso(
            {
                "uno": [noticia("https://ejemplo.test/1")],
                "dos": [noticia("https://ejemplo.test/2")],
                "tres": [noticia("https://ejemplo.test/3")],
            }
        )
        resultado = ejecutar_fuente(fuente, scraper=scraper)
        self.assertEqual(resultado.estado, EstadoFuente.COMPLETADA)
        self.assertEqual(
            {item["url"] for item in resultado.noticias},
            {
                "https://ejemplo.test/1",
                "https://ejemplo.test/2",
                "https://ejemplo.test/3",
            },
        )

    def test_coordinador_continua_con_las_fuentes_restantes(self):
        class FuenteValida:
            def scrape_list_page(self, url):
                return [noticia(url)]

            def enrich_article(self, article):
                return article

        class FuenteFallida:
            def scrape_list_page(self, url):
                raise RuntimeError("fallo controlado")

            def enrich_article(self, article):
                return article

        nombres = [f"Fuente {indice}" for indice in range(9)]
        registro = {
            nombre: Fuente(
                nombre,
                FuenteFallida if indice == 0 else FuenteValida,
                (f"https://ejemplo.test/{indice}",),
            )
            for indice, nombre in enumerate(nombres)
        }
        with tempfile.TemporaryDirectory() as directory:
            base = Path(directory)
            resumen = ejecutar_mvp(
                nombres,
                registro_fuentes=registro,
                historico_path=base / "historico.json",
                ultimas_24h_path=base / "ultimas.json",
                lock_path=base / "bloqueo",
                ahora=AHORA,
                usar_bloqueo=False,
            )
        self.assertEqual(len(resumen.resultados), 9)
        self.assertEqual(resumen.fuentes_fallidas, 1)
        self.assertEqual(resumen.validas, 8)

    def test_ejecucion_de_una_fuente_conserva_datos_de_las_demas(self):
        class ScraperA:
            def scrape_list_page(self, url):
                return [noticia("https://ejemplo.test/a")]

            def enrich_article(self, article):
                return article

        registro = {
            "Fuente A": Fuente(
                "Fuente A",
                ScraperA,
                ("https://ejemplo.test/lista-a",),
            )
        }
        with tempfile.TemporaryDirectory() as directory:
            base = Path(directory)
            historico_path = base / "historico.json"
            ultimas_path = base / "ultimas.json"
            anterior = [
                noticia(
                    "https://ejemplo.test/b",
                    newspaper="Fuente B",
                    date="2026-12-06T11:00:00Z",
                )
            ]
            historico_path.write_text(
                json.dumps(anterior, ensure_ascii=False),
                encoding="utf-8",
            )
            resumen = ejecutar_mvp(
                ["Fuente A"],
                registro_fuentes=registro,
                historico_path=historico_path,
                ultimas_24h_path=ultimas_path,
                lock_path=base / "bloqueo",
                ahora=AHORA,
                usar_bloqueo=False,
            )
        self.assertEqual(len(resumen.resultados), 1)
        self.assertEqual(resumen.resultados[0].nombre, "Fuente A")
        urls = {item["url"] for item in resumen.historico.historico}
        self.assertIn("https://ejemplo.test/a", urls)
        self.assertIn("https://ejemplo.test/b", urls)


FIXTURES_NEWSPAPERS = Path(__file__).resolve().parent / "fixtures" / "newspapers"

ADAPTADORES_MVP = {
    "El Diario": "eldiario",
    "El País": "elpais",
    "La Razón": "larazon",
    "Público": "publico",
    "El Español": "elespanol",
    "La Voz de Galicia": "lavoz",
    "El Mundo": "elmundo",
    "La Vanguardia": "lavanguardia",
    "20 Minutos": "20minutos",
}


@unittest.skipIf(BeautifulSoup is None, "beautifulsoup4 no está instalado")
class AdapterTests(unittest.TestCase):
    def _cargar_scraper(self, nombre):
        module_name, class_name = fuentes_mvp()[nombre].scraper_class.split(":", 1)
        return getattr(importlib.import_module(module_name), class_name)()

    def _leer_fixture(self, slug, tipo):
        return (FIXTURES_NEWSPAPERS / f"{slug}_{tipo}.html").read_text(
            encoding="utf-8"
        )

    def _ejecutar(self, nombre, *, articulo_html=None):
        fuente = fuentes_mvp()[nombre]
        list_url = fuente.urls[0]
        list_html = self._leer_fixture(ADAPTADORES_MVP[nombre], "lista")
        article_html = articulo_html or self._leer_fixture(
            ADAPTADORES_MVP[nombre], "articulo"
        )
        llamadas = []

        class Paginas:
            def get_page(self, url):
                llamadas.append(url)
                html = list_html if url == list_url else article_html
                return BeautifulSoup(html, "html.parser")

        scraper = self._cargar_scraper(nombre)
        scraper.get_page = Paginas().get_page
        resultado = ejecutar_fuente(
            Fuente(nombre, fuente.scraper_class, (list_url,)),
            scraper=scraper,
        )
        return resultado, llamadas

    def test_los_nueve_adaptadores_entregan_todas_las_noticias(self):
        for nombre in ADAPTADORES_MVP:
            with self.subTest(fuente=nombre):
                resultado, llamadas = self._ejecutar(nombre)
                motivos = resultado.errores + [
                    invalida.motivo for invalida in resultado.invalidas
                ]
                self.assertEqual(resultado.estado, EstadoFuente.COMPLETADA, motivos)
                self.assertEqual(len(resultado.noticias), 2)
                self.assertFalse(resultado.invalidas)
                self.assertIn(fuentes_mvp()[nombre].urls[0], llamadas)
                self.assertGreaterEqual(len(llamadas), 3)
                for articulo in resultado.noticias:
                    self.assertEqual(articulo["newspaper"], nombre)
                    self.assertTrue(articulo["title"].strip())
                    self.assertTrue(articulo["subtitle"].strip())
                    self.assertTrue(articulo["author"].strip())
                    self.assertTrue(articulo["body"].strip())
                    self.assertIsInstance(articulo["tags"], list)
                    self.assertIsInstance(articulo["id"], str)
                    self.assertTrue(articulo["id"])
                    self.assertEqual(set(articulo["image"]), {"url", "credits"})
                    self.assertTrue(articulo["url"].startswith("https://"))

    def test_los_nueve_adaptadores_clasifican_fallo_de_transporte(self):
        for nombre in ADAPTADORES_MVP:
            with self.subTest(fuente=nombre):
                fuente = fuentes_mvp()[nombre]
                scraper = self._cargar_scraper(nombre)

                def fallar(url):
                    raise ErrorTransporte(f"fallo controlado en {url}")

                scraper.get_page = fallar
                resultado = ejecutar_fuente(
                    Fuente(nombre, fuente.scraper_class, (fuente.urls[0],)),
                    scraper=scraper,
                )
                self.assertEqual(resultado.estado, EstadoFuente.FALLIDA)
                self.assertEqual(resultado.noticias, [])
                self.assertTrue(resultado.errores)

    def test_los_nueve_adaptadores_descartan_una_respuesta_invalida(self):
        for nombre in ADAPTADORES_MVP:
            with self.subTest(fuente=nombre):
                resultado, _ = self._ejecutar(
                    nombre,
                    articulo_html="<html><body></body></html>",
                )
                self.assertEqual(resultado.estado, EstadoFuente.FALLIDA)
                self.assertEqual(resultado.noticias, [])
                self.assertEqual(len(resultado.invalidas), 2)


class HistoryTests(unittest.TestCase):
    def test_version_idéntica_no_se_duplica(self):
        anterior = [noticia(date="2026-12-06T11:00:00Z")]
        resultado = actualizar_historico(
            anterior,
            [
                ResultadoFuente(
                    "El País",
                    EstadoFuente.COMPLETADA,
                    [noticia()],
                )
            ],
            AHORA,
        )
        self.assertEqual(len(resultado.historico), 1)
        self.assertEqual(resultado.repetidas, 1)

    def test_cambio_de_cuerpo_o_subtitulo_crea_version(self):
        anterior = [noticia(date="2026-12-06T11:00:00Z")]
        nueva = noticia(body="Cuerpo actualizado")
        resultado = actualizar_historico(
            anterior,
            [ResultadoFuente("El País", EstadoFuente.COMPLETADA, [nueva])],
            AHORA,
        )
        self.assertEqual(len(resultado.historico), 2)
        self.assertEqual(resultado.versiones, 1)
        self.assertEqual(resultado.historico[0]["date"], "2026-12-06T12:00:00Z")

    def test_cambio_no_determinante_se_ignora(self):
        anterior = [noticia(date="2026-12-06T11:00:00Z")]
        nueva = noticia(title="Título diferente", author="Otro autor")
        resultado = actualizar_historico(
            anterior,
            [ResultadoFuente("El País", EstadoFuente.COMPLETADA, [nueva])],
            AHORA,
        )
        self.assertEqual(len(resultado.historico), 1)
        self.assertEqual(resultado.repetidas, 1)

    def test_resultado_parcial_no_borra_historico(self):
        anterior = [noticia(date="2026-12-06T11:00:00Z")]
        resultado = actualizar_historico(
            anterior,
            [
                ResultadoFuente(
                    "El País",
                    EstadoFuente.PARCIAL,
                    [noticia("https://ejemplo.test/nueva")],
                    errores=["fallo"],
                )
            ],
            AHORA,
        )
        self.assertEqual(len(resultado.historico), 2)
        self.assertTrue(any(item["url"].endswith("noticia") for item in resultado.historico))

    def test_deduplica_dentro_de_una_misma_ejecucion(self):
        resultado = actualizar_historico(
            [],
            [
                ResultadoFuente(
                    "El País",
                    EstadoFuente.COMPLETADA,
                    [noticia(), noticia()],
                )
            ],
            AHORA,
        )
        self.assertEqual(len(resultado.historico), 1)
        self.assertEqual(resultado.nuevas, 1)
        self.assertEqual(resultado.repetidas, 1)

    def test_version_dentro_de_una_misma_ejecucion(self):
        resultado = actualizar_historico(
            [],
            [
                ResultadoFuente(
                    "El País",
                    EstadoFuente.COMPLETADA,
                    [noticia(), noticia(body="Cuerpo nuevo")],
                )
            ],
            AHORA,
        )
        self.assertEqual(len(resultado.historico), 2)
        self.assertEqual(resultado.versiones, 1)
        self.assertEqual(resultado.nuevas, 1)

    def test_compara_la_version_mas_reciente_por_fecha(self):
        anterior = [
            noticia(
                date="2026-12-06T09:00:00Z",
                body="Cuerpo reciente",
                subtitle="Subtítulo reciente",
            ),
            noticia(
                date="2026-12-04T09:00:00Z",
                body="Cuerpo antiguo",
                subtitle="Subtítulo antiguo",
            ),
        ]
        resultado = actualizar_historico(
            anterior,
            [
                ResultadoFuente(
                    "El País",
                    EstadoFuente.COMPLETADA,
                    [
                        noticia(
                            body="Cuerpo reciente",
                            subtitle="Subtítulo reciente",
                        )
                    ],
                )
            ],
            AHORA,
        )
        self.assertEqual(len(resultado.historico), 2)
        self.assertEqual(resultado.repetidas, 1)
        self.assertEqual(resultado.versiones, 0)

    def test_distingue_cambios_de_cuerpo_y_subtitulo(self):
        anterior = noticia(
            date="2026-12-06T11:00:00Z",
            body="Cuerpo anterior",
            subtitle="Subtítulo anterior",
        )
        casos = (
            (
                "idéntica",
                noticia(body="Cuerpo anterior", subtitle="Subtítulo anterior"),
                1,
                0,
                1,
            ),
            (
                "cuerpo",
                noticia(body="Cuerpo nuevo", subtitle="Subtítulo anterior"),
                2,
                1,
                0,
            ),
            (
                "subtítulo",
                noticia(body="Cuerpo anterior", subtitle="Subtítulo nuevo"),
                2,
                1,
                0,
            ),
            (
                "ambos",
                noticia(body="Cuerpo nuevo", subtitle="Subtítulo nuevo"),
                2,
                1,
                0,
            ),
        )
        for nombre, nueva, total, versiones, repetidas in casos:
            with self.subTest(caso=nombre):
                resultado = actualizar_historico(
                    [anterior],
                    [
                        ResultadoFuente(
                            "El País",
                            EstadoFuente.COMPLETADA,
                            [nueva],
                        )
                    ],
                    AHORA,
                )
                self.assertEqual(len(resultado.historico), total)
                self.assertEqual(resultado.versiones, versiones)
                self.assertEqual(resultado.repetidas, repetidas)

    def test_cambios_no_determinantes_no_modifican_el_registro(self):
        anterior = noticia(
            date="2026-12-06T11:00:00Z",
            title="Título original",
            author="Autor original",
            image={
                "url": "https://ejemplo.test/original.jpg",
                "credits": "Original",
            },
            tags=["Original"],
        )
        nueva = noticia(
            title="Título nuevo",
            author="Autor nuevo",
            image={
                "url": "https://ejemplo.test/nueva.jpg",
                "credits": "Nueva",
            },
            tags=["Nueva"],
        )
        resultado = actualizar_historico(
            [anterior],
            [ResultadoFuente("El País", EstadoFuente.COMPLETADA, [nueva])],
            AHORA,
        )
        self.assertEqual(len(resultado.historico), 1)
        self.assertEqual(resultado.historico[0], anterior)
        self.assertEqual(resultado.repetidas, 1)

    def test_nueva_version_conserva_anterior_y_registra_fecha_utc(self):
        anterior = noticia(
            date="2026-12-06T11:00:00Z",
            body="Cuerpo anterior",
        )
        nueva = noticia(body="Cuerpo nuevo")
        resultado = actualizar_historico(
            [anterior],
            [ResultadoFuente("El País", EstadoFuente.COMPLETADA, [nueva])],
            AHORA,
        )
        self.assertEqual(len(resultado.historico), 2)
        self.assertIn(anterior, resultado.historico)
        self.assertEqual(resultado.historico[0]["date"], "2026-12-06T12:00:00Z")
        self.assertEqual(
            resultado.historico[0]["scraped_at"],
            "2026-12-06T12:00:00Z",
        )
        self.assertIn(resultado.historico[0], resultado.ultimas_24_horas)

    def test_fuente_fallida_sin_noticias_conserva_el_historico(self):
        anterior = [noticia(date="2026-12-06T11:00:00Z")]
        resultado = actualizar_historico(
            anterior,
            [
                ResultadoFuente(
                    "El País",
                    EstadoFuente.FALLIDA,
                    [],
                    errores=["fallo"],
                )
            ],
            AHORA,
        )
        self.assertEqual(resultado.historico, anterior)
        self.assertEqual(resultado.nuevas, 0)

    def test_conserva_versiones_dentro_de_siete_dias_y_excluye_antiguas(self):
        antiguas = [
            noticia(
                "https://ejemplo.test/v",
                date="2026-11-29T12:00:00Z",
                body="Dentro",
            ),
            noticia(
                "https://ejemplo.test/v",
                date="2026-11-29T11:59:59Z",
                body="Fuera",
            ),
        ]
        resultado = actualizar_historico(antiguas, [], AHORA)
        self.assertEqual(len(resultado.historico), 1)
        self.assertEqual(resultado.historico[0]["body"], "Dentro")

    def test_ultimas_24_horas_incluye_nueva_y_version_actualizada(self):
        anterior = noticia(
            "https://ejemplo.test/v",
            date="2026-12-06T11:00:00Z",
            body="Anterior",
        )
        nueva = noticia("https://ejemplo.test/n", body="Nueva")
        actualizada = noticia("https://ejemplo.test/v", body="Actualizada")
        resultado = actualizar_historico(
            [anterior],
            [
                ResultadoFuente(
                    "El País",
                    EstadoFuente.COMPLETADA,
                    [actualizada, nueva],
                )
            ],
            AHORA,
        )
        urls = {item["url"] for item in resultado.ultimas_24_horas}
        self.assertEqual(
            urls,
            {"https://ejemplo.test/v", "https://ejemplo.test/n"},
        )
        self.assertEqual(len(resultado.ultimas_24_horas), 3)

    def test_fallo_de_persistencia_conserva_datos_anteriores(self):
        with tempfile.TemporaryDirectory() as directory:
            base = Path(directory)
            historico_path = base / "historico.json"
            ultimas_path = base / "ultimas.json"
            anterior = [noticia(date="2026-12-06T11:00:00Z")]
            historico_path.write_text(
                json.dumps(anterior, ensure_ascii=False),
                encoding="utf-8",
            )
            ultimas_path.write_text("[]", encoding="utf-8")
            resultado = actualizar_historico(
                [],
                [
                    ResultadoFuente(
                        "El País",
                        EstadoFuente.COMPLETADA,
                        [noticia()],
                    )
                ],
                AHORA,
            )
            original_replace = os.replace
            llamadas = {"total": 0}

            def replace_fallando(src, dst):
                llamadas["total"] += 1
                if llamadas["total"] == 2:
                    raise OSError("fallo simulado")
                return original_replace(src, dst)

            with mock.patch(
                "scraping.history.os.replace",
                side_effect=replace_fallando,
            ):
                with self.assertRaises(OSError):
                    guardar_salidas(historico_path, ultimas_path, resultado)

            self.assertEqual(
                json.loads(historico_path.read_text(encoding="utf-8")),
                anterior,
            )
            self.assertEqual(
                json.loads(ultimas_path.read_text(encoding="utf-8")),
                [],
            )
            self.assertEqual(
                sorted(path.name for path in base.iterdir()),
                ["historico.json", "ultimas.json"],
            )

    def test_bloqueo_impide_ejecucion_concurrente_sin_modificar_datos(self):
        with tempfile.TemporaryDirectory() as directory:
            base = Path(directory)
            historico_path = base / "historico.json"
            ultimas_path = base / "ultimas.json"
            lock_path = base / "scraping.lock"
            historico_path.write_text("[]", encoding="utf-8")
            with BloqueoEjecucion(lock_path):
                with self.assertRaises(RuntimeError):
                    ejecutar_mvp(
                        [],
                        resultados=[],
                        historico_path=historico_path,
                        ultimas_24h_path=ultimas_path,
                        lock_path=lock_path,
                        ahora=AHORA,
                    )
            self.assertEqual(
                json.loads(historico_path.read_text(encoding="utf-8")),
                [],
            )
            self.assertFalse(ultimas_path.exists())
            self.assertFalse(lock_path.exists())

    def test_aplica_ventanas_de_siete_dias_y_24_horas(self):
        dentro_7 = noticia(
            "https://ejemplo.test/7",
            date="2026-11-29T12:00:00Z",
        )
        fuera_7 = noticia(
            "https://ejemplo.test/8",
            date="2026-11-29T11:59:59Z",
        )
        dentro_24 = noticia(
            "https://ejemplo.test/24",
            date="2026-12-05T12:00:00Z",
        )
        fuera_24 = noticia(
            "https://ejemplo.test/25",
            date="2026-12-05T11:59:59Z",
        )
        resultado = actualizar_historico(
            [dentro_7, fuera_7, dentro_24, fuera_24],
            [],
            AHORA,
        )
        urls_7 = {item["url"] for item in resultado.historico}
        urls_24 = {item["url"] for item in resultado.ultimas_24_horas}
        self.assertIn(dentro_7["url"], urls_7)
        self.assertNotIn(fuera_7["url"], urls_7)
        self.assertIn(dentro_24["url"], urls_24)
        self.assertNotIn(fuera_24["url"], urls_24)

    def test_excluye_registros_sin_fecha_valida_de_la_ventana(self):
        sin_fecha = noticia("https://ejemplo.test/sin-fecha", date=None)
        fecha_invalida = noticia(
            "https://ejemplo.test/fecha-invalida",
            date="no-es-una-fecha",
        )
        fecha_futura = noticia(
            "https://ejemplo.test/futura",
            date="2026-12-07T12:00:00Z",
        )
        con_scraped_at = noticia(
            "https://ejemplo.test/scraped-at",
            date=None,
            scraped_at="2026-12-06T10:00:00Z",
        )
        resultado = actualizar_historico(
            [sin_fecha, fecha_invalida, fecha_futura, con_scraped_at],
            [],
            AHORA,
        )
        urls = {item["url"] for item in resultado.historico}
        self.assertEqual(urls, {"https://ejemplo.test/scraped-at"})

    def test_fallo_al_crear_respaldo_conserva_datos_anteriores(self):
        with tempfile.TemporaryDirectory() as directory:
            base = Path(directory)
            historico_path = base / "historico.json"
            ultimas_path = base / "ultimas.json"
            anterior = [noticia(date="2026-12-06T11:00:00Z")]
            historico_path.write_text(
                json.dumps(anterior, ensure_ascii=False),
                encoding="utf-8",
            )
            ultimas_path.write_text("[]", encoding="utf-8")
            resultado = actualizar_historico([], [], AHORA)
            original_copy2 = shutil.copy2
            llamadas = {"total": 0}

            def copy_fallando(src, dst):
                llamadas["total"] += 1
                if llamadas["total"] == 2:
                    raise OSError("fallo simulado al respaldar")
                return original_copy2(src, dst)

            with mock.patch(
                "scraping.history.shutil.copy2",
                side_effect=copy_fallando,
            ):
                with self.assertRaises(OSError) as contexto:
                    guardar_salidas(historico_path, ultimas_path, resultado)

            self.assertEqual(str(contexto.exception), "fallo simulado al respaldar")
            self.assertEqual(
                json.loads(historico_path.read_text(encoding="utf-8")),
                anterior,
            )
            self.assertEqual(
                json.loads(ultimas_path.read_text(encoding="utf-8")),
                [],
            )
            self.assertEqual(
                sorted(path.name for path in base.iterdir()),
                ["historico.json", "ultimas.json"],
            )

    def test_carga_historico_valido_sin_pérdida(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "historico.json"
            datos = [
                noticia("https://ejemplo.test/uno", date="2026-12-06T10:00:00Z"),
                noticia("https://ejemplo.test/dos", date="2026-12-06T11:00:00Z"),
            ]
            path.write_text(
                json.dumps(datos, ensure_ascii=False),
                encoding="utf-8",
            )
            self.assertEqual(cargar_historico(path), datos)

    def test_carga_historico_invalido_falla(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "historico.json"
            path.write_text("{", encoding="utf-8")
            with self.assertRaises(ValueError):
                cargar_historico(path)

    def test_historico_ilegible_no_se_sobrescribe(self):
        with tempfile.TemporaryDirectory() as directory:
            base = Path(directory)
            historico_path = base / "historico.json"
            ultimas_path = base / "ultimas.json"
            historico_path.write_text("{", encoding="utf-8")
            ultimas_path.write_text("original", encoding="utf-8")
            with self.assertRaises(ValueError):
                ejecutar_mvp(
                    [],
                    resultados=[],
                    historico_path=historico_path,
                    ultimas_24h_path=ultimas_path,
                    lock_path=base / "bloqueo",
                    ahora=AHORA,
                    usar_bloqueo=False,
                )
            self.assertEqual(
                historico_path.read_text(encoding="utf-8"),
                "{",
            )
            self.assertEqual(
                ultimas_path.read_text(encoding="utf-8"),
                "original",
            )

    def test_guardado_conserva_contrato_json(self):
        with tempfile.TemporaryDirectory() as directory:
            history_path = Path(directory) / "historico.json"
            recent_path = Path(directory) / "recientes.json"
            resultado = actualizar_historico(
                [],
                [ResultadoFuente("El País", EstadoFuente.COMPLETADA, [noticia()])],
                AHORA,
            )
            guardar_salidas(history_path, recent_path, resultado)
            payload = json.loads(history_path.read_text(encoding="utf-8"))
            self.assertIsInstance(payload, list)
            self.assertEqual(payload[0]["newspaper"], "El País")
            self.assertIsInstance(payload[0]["tags"], list)

    def test_bloqueo_impide_dos_ejecuciones(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "scraping.lock"
            with BloqueoEjecucion(path):
                with self.assertRaises(RuntimeError):
                    with BloqueoEjecucion(path):
                        pass


class ReportingTests(unittest.TestCase):
    def _resumen_con_estados(self):
        completada = ResultadoFuente(
            "Completada",
            EstadoFuente.COMPLETADA,
            [noticia("https://ejemplo.test/completada")],
            invalidas=[
                NoticiaInvalida(
                    noticia("https://ejemplo.test/invalida"),
                    "falta el campo esencial: title",
                )
            ],
        )
        parcial = ResultadoFuente(
            "Parcial",
            EstadoFuente.PARCIAL,
            [noticia("https://ejemplo.test/parcial")],
            errores=["fallo controlado"],
        )
        fallida = ResultadoFuente(
            "Fallida",
            EstadoFuente.FALLIDA,
            [],
            errores=["respuesta vacía"],
        )
        historico = actualizar_historico(
            [],
            [completada, parcial, fallida],
            AHORA,
        )
        return ResumenEjecucion([completada, parcial, fallida], historico)

    def test_resumen_distingue_estados_y_motivos(self):
        resumen = self._resumen_con_estados()
        self.assertEqual(resumen.fuentes_completadas, 1)
        self.assertEqual(resumen.fuentes_parciales, 1)
        self.assertEqual(resumen.fuentes_fallidas, 1)
        self.assertEqual(resumen.validas, 2)
        self.assertEqual(resumen.descartadas, 1)
        self.assertEqual(resumen.estado, "PARCIAL")
        self.assertEqual(resumen.codigo_salida(), 1)

        texto = resumen.texto()
        self.assertIn("Estado: PARCIAL", texto)
        self.assertIn(
            "Fuentes: completadas=1, parciales=1, fallidas=1",
            texto,
        )
        self.assertIn(
            "Noticias: válidas=2, descartadas=1, nuevas=2, versiones=0",
            texto,
        )
        self.assertIn("Histórico: 2", texto)
        self.assertIn("Últimas 24 horas: 2", texto)
        self.assertIn("- Fallida: fallida", texto)
        self.assertIn("Motivo: respuesta vacía", texto)
        self.assertIn(
            "Descartadas (1): falta el campo esencial: title",
            texto,
        )

    def test_resumen_fallido_cuando_todas_las_fuentes_fallan(self):
        fallida = ResultadoFuente(
            "Fallida",
            EstadoFuente.FALLIDA,
            [],
            errores=["error de transporte"],
        )
        historico = actualizar_historico([], [fallida], AHORA)
        resumen = ResumenEjecucion([fallida], historico)
        self.assertEqual(resumen.estado, "FALLIDA")
        self.assertEqual(resumen.codigo_salida(), 1)
        self.assertIn("Estado: FALLIDA", resumen.texto())

    def test_resumen_completado_sin_fallos(self):
        completada = ResultadoFuente(
            "Completada",
            EstadoFuente.COMPLETADA,
            [noticia()],
        )
        historico = actualizar_historico([], [completada], AHORA)
        resumen = ResumenEjecucion([completada], historico)
        self.assertEqual(resumen.estado, "COMPLETADA")
        self.assertEqual(resumen.codigo_salida(), 0)
        self.assertIn("Estado: COMPLETADA", resumen.texto())

    def test_resumen_muestra_nuevas_y_versiones(self):
        anterior = noticia(
            "https://ejemplo.test/v",
            date="2026-12-06T11:00:00Z",
            body="Anterior",
        )
        resultado = ResultadoFuente(
            "El País",
            EstadoFuente.COMPLETADA,
            [
                noticia("https://ejemplo.test/v", body="Nueva"),
                noticia("https://ejemplo.test/n"),
            ],
        )
        historico = actualizar_historico([anterior], [resultado], AHORA)
        resumen = ResumenEjecucion([resultado], historico)
        texto = resumen.texto()
        self.assertIn("nuevas=1, versiones=1", texto)
        self.assertIn("Histórico: 3", texto)
        self.assertIn("Últimas 24 horas: 3", texto)


class TraceabilityTests(unittest.TestCase):
    def test_matriz_cubre_los_doce_requisitos_y_pruebas_existentes(self):
        ruta = ROOT / "specs" / "001-scraping-mvp" / "traceability.md"
        texto = ruta.read_text(encoding="utf-8")
        for rf in range(1, 13):
            with self.subTest(rf=rf):
                self.assertIn(f"RF-{rf}", texto)

        nombres = set()
        for archivo in (
            Path(__file__),
            ROOT / "tests" / "test_tag_enricher.py",
        ):
            nombres.update(
                re.findall(
                    r"def (test_\w+)\(",
                    archivo.read_text(encoding="utf-8"),
                )
            )
        referenciadas = set(re.findall(r"`(test_[^`]+)`", texto))
        self.assertTrue(referenciadas)
        self.assertEqual(referenciadas - nombres, set())


class CliTests(unittest.TestCase):
    def _resumen(self, resultados=None):
        resultados = resultados or []
        return ResumenEjecucion(
            resultados,
            actualizar_historico([], resultados, AHORA),
        )

    def test_fuentes_y_ayuda_no_modifican_datos(self):
        output = io.StringIO()
        self.assertEqual(ejecutar_cli(["fuentes"], salida=output), 0)
        self.assertIn("El Diario", output.getvalue())
        output = io.StringIO()
        self.assertEqual(ejecutar_cli(["ayuda"], salida=output), 0)
        self.assertIn("ejecutar", output.getvalue())

    def test_fuentes_lista_las_nueve(self):
        salida = io.StringIO()
        self.assertEqual(ejecutar_cli(["fuentes"], salida=salida), 0)
        self.assertEqual(
            salida.getvalue().strip().splitlines(),
            nombres_fuentes_mvp(),
        )

    def test_ayuda_explica_comandos_opciones_y_codigos(self):
        salida = io.StringIO()
        self.assertEqual(ejecutar_cli(["ayuda"], salida=salida), 0)
        texto = salida.getvalue()
        for fragmento in (
            "ejecutar",
            "--fuente",
            "Códigos de salida",
            "64",
        ):
            with self.subTest(fragmento=fragmento):
                self.assertIn(fragmento, texto)

    def test_fuente_desconocida_devuelve_64(self):
        error = io.StringIO()
        self.assertEqual(
            ejecutar_cli(
                ["ejecutar", "--fuente", "ABC"],
                error=error,
            ),
            64,
        )
        self.assertIn("desconocida", error.getvalue())

    def test_argumento_invalido_devuelve_64(self):
        self.assertEqual(
            ejecutar_cli(["ejecutar", "--opcion-invalida"]),
            64,
        )

    def test_comando_ejecutar_solicita_todas_las_fuentes(self):
        capturado = {}

        def ejecutar(nombres):
            capturado["nombres"] = nombres
            return self._resumen()

        salida = io.StringIO()
        self.assertEqual(
            ejecutar_cli(
                ["ejecutar"],
                ejecutar_funcion=ejecutar,
                salida=salida,
            ),
            0,
        )
        self.assertIsNone(capturado["nombres"])
        self.assertIn("Estado: COMPLETADA", salida.getvalue())

    def test_comando_ejecutar_una_fuente_solo_procesa_esa(self):
        capturado = {}

        def ejecutar(nombres):
            capturado["nombres"] = nombres
            return self._resumen()

        salida = io.StringIO()
        self.assertEqual(
            ejecutar_cli(
                ["ejecutar", "--fuente", "El País"],
                ejecutar_funcion=ejecutar,
                salida=salida,
            ),
            0,
        )
        self.assertEqual(capturado["nombres"], ["El País"])

    def test_ejecucion_cli_devuelve_salida_y_codigo(self):
        salida = io.StringIO()
        codigo = ejecutar_cli(
            ["ejecutar"],
            ejecutar_funcion=lambda nombres: self._resumen(),
            salida=salida,
        )
        self.assertEqual(codigo, 0)
        self.assertIn("Estado: COMPLETADA", salida.getvalue())

    def test_codigos_de_salida(self):
        completada = ResultadoFuente(
            "Completada",
            EstadoFuente.COMPLETADA,
            [noticia()],
        )
        parcial = ResultadoFuente(
            "Parcial",
            EstadoFuente.PARCIAL,
            [],
            errores=["fallo controlado"],
        )
        for resultados, esperado in (
            ([completada], 0),
            ([parcial], 1),
        ):
            with self.subTest(esperado=esperado):
                resumen = self._resumen(resultados)
                self.assertEqual(
                    ejecutar_cli(
                        ["ejecutar"],
                        ejecutar_funcion=lambda nombres, r=resumen: r,
                        salida=io.StringIO(),
                    ),
                    esperado,
                )

        def fallar_value(nombres):
            raise ValueError("histórico ilegible")

        def fallar_runtime(nombres):
            raise RuntimeError("ejecución activa")

        def fallar_persistencia(nombres):
            raise OSError("no se pudo escribir el histórico")

        for funcion in (fallar_value, fallar_runtime, fallar_persistencia):
            with self.subTest(funcion=funcion.__name__):
                error = io.StringIO()
                self.assertEqual(
                    ejecutar_cli(
                        ["ejecutar"],
                        ejecutar_funcion=funcion,
                        error=error,
                    ),
                    2,
                )
                self.assertIn("Error fatal", error.getvalue())

    def test_fallo_de_persistencia_en_cli_muestra_motivo(self):
        def fallar(nombres):
            raise OSError("no se pudo escribir el histórico")

        error = io.StringIO()
        self.assertEqual(
            ejecutar_cli(
                ["ejecutar"],
                ejecutar_funcion=fallar,
                error=error,
            ),
            2,
        )
        self.assertIn("no se pudo escribir el histórico", error.getvalue())

    def test_ejecucion_no_interactiva_usa_el_mismo_contrato(self):
        resultado = subprocess.run(
            [sys.executable, "-m", "scraping", "ayuda"],
            cwd=ROOT,
            capture_output=True,
            text=True,
        )
        self.assertEqual(resultado.returncode, 0)
        self.assertIn("ejecutar", resultado.stdout)
        self.assertIn("Códigos de salida", resultado.stdout)


if __name__ == "__main__":
    unittest.main()
