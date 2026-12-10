import json
import tempfile
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path
from unittest import mock

import toon_format

from scraping import scraper_cron
from scraping.scraper_cron import scrape_all


AHORA = datetime(2026, 12, 10, 12, 0, tzinfo=timezone.utc)

CAMPOS_ARTICULO = {
    "id",
    "newspaper",
    "date",
    "tags",
    "title",
    "subtitle",
    "url",
    "author",
    "image",
    "body",
    "hash",
    "scraped_at",
}


def noticia_completa() -> dict:
    """Crea una noticia con contenido que pone a prueba el round-trip."""
    return {
        "id": "noticia-ñ-1",
        "newspaper": "El País",
        "date": "2026-12-10T11:55:00+00:00",
        "tags": [
            "España",
            "España",
            "",
            "  espacios iniciales y finales  ",
            "¿Qué?",
            "Cómo",
            "¿¡ñü!?",
            "«Cita»",
            "“Tipografía”",
            "‘comillas’",
            "—",
            "–",
            "…",
            "tag,comma",
            "a:b",
            "true",
            "123",
            "niño",
            "nino",
        ],
        "title": "¿Noticia completa? ¡Con ñ, ü, «», “”, ‘’, —, –, …!",
        "subtitle": "Subtítulo con acentos, puntuación y espacios, sin perder nada.",
        "url": "https://ejemplo.test/noticia-1",
        "author": "Autora Ángela Núñez",
        "image": {
            "url": "https://ejemplo.test/imagen.jpg",
            "credits": "Foto: Ángela Núñez / Agencia «EFE»",
        },
        "body": (
            " Primera línea con acentos: ¿qué? ¡sí! ñ ü «» “” ‘’ — – …\n"
            "Segunda línea, con comas y dos puntos: valor.\n"
            "Tercera línea con \"comillas\", 'simples', \\barras\\ y [x] {y}.\n"
            "\r\nCuarta línea tras CRLF; [] null true 123 - # inicio.\n"
            "\rQuinta línea tras CR.\tCon tabulador. "
        ),
        "hash": "hash-ñ-1",
        "scraped_at": (AHORA - timedelta(minutes=1)).isoformat(),
    }


def noticia_valida(identificador: str = "valida") -> dict:
    """Crea una noticia válida para pasar por `scrape_all`."""
    ahora = (AHORA - timedelta(minutes=1)).isoformat()
    return {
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


class FormatoToonTests(unittest.TestCase):
    def test_noticias_24h_json_y_toon_tienen_la_misma_informacion(self):
        original = [noticia_completa()]

        with tempfile.TemporaryDirectory() as tmp:
            salida = Path(tmp)
            scraper_cron._escribir_json_y_toon_24h(salida, original)

            ruta_json = salida / "noticias_24h.json"
            ruta_toon = salida / "noticias_24h.toon"
            desde_json = json.loads(ruta_json.read_text(encoding="utf-8"))
            desde_toon = toon_format.loads(ruta_toon.read_text(encoding="utf-8"))
            contenido_toon = ruta_toon.read_bytes()

            self.assertEqual(desde_json, original)
            self.assertEqual(desde_toon, original)
            self.assertEqual(desde_json, desde_toon)
            self.assertEqual(set(desde_json[0]), CAMPOS_ARTICULO)
            self.assertEqual(desde_json[0]["subtitle"], original[0]["subtitle"])
            self.assertEqual(desde_json[0]["tags"], original[0]["tags"])
            self.assertEqual(desde_json[0]["image"], original[0]["image"])
            self.assertNotIn("subtitles", desde_json[0])
            self.assertFalse(contenido_toon.startswith(b"\xef\xbb\xbf"))
            self.assertFalse(contenido_toon.endswith(b"\n"))
            self.assertFalse(contenido_toon.endswith(b"\r"))
            self.assertNotIn(b"\r", contenido_toon)
            self.assertFalse((salida / "noticias_72h.toon").exists())

    def test_scrape_all_regenera_noticias_24h_toon_y_conserva_json_72h(self):
        original = noticia_completa()
        original["body"] = "Cuerpo accesible con información suficiente.\nSegunda línea."
        original["tags"] = ["España", "España", "", "  con espacios  ", "¿Qué?"]

        with tempfile.TemporaryDirectory() as tmp:
            salida = Path(tmp)
            (salida / "noticias_24h.json").write_text(
                json.dumps([original], ensure_ascii=False),
                encoding="utf-8",
            )
            (salida / "noticias_24h.toon").write_text(
                "contenido obsoleto",
                encoding="utf-8",
            )
            (salida / "noticias_72h.json").write_text("[]", encoding="utf-8")

            scrape_all(
                scrapers={},
                urls={},
                data_dir=salida,
                ahora=AHORA,
                sleep_seconds=0,
            )

            json_24h = json.loads(
                (salida / "noticias_24h.json").read_text(encoding="utf-8")
            )
            toon_24h = toon_format.loads(
                (salida / "noticias_24h.toon").read_text(encoding="utf-8")
            )
            json_72h = json.loads(
                (salida / "noticias_72h.json").read_text(encoding="utf-8")
            )

            self.assertEqual(json_24h, toon_24h)
            self.assertEqual(json_24h[0]["id"], original["id"])
            self.assertEqual(json_24h[0]["tags"], original["tags"])
            self.assertIn(original, json_72h)
            self.assertFalse((salida / "noticias_72h.toon").exists())

    def test_lista_vacia_sobrescribe_toon_anterior_y_genera_json_y_toon(self):
        with tempfile.TemporaryDirectory() as tmp:
            salida = Path(tmp)
            (salida / "noticias_24h.json").write_text("[]", encoding="utf-8")
            (salida / "noticias_24h.toon").write_text("obsoleto", encoding="utf-8")

            scrape_all(
                scrapers={},
                urls={},
                data_dir=salida,
                ahora=AHORA,
                sleep_seconds=0,
            )

            self.assertEqual(
                json.loads((salida / "noticias_24h.json").read_text(encoding="utf-8")),
                [],
            )
            self.assertEqual(
                (salida / "noticias_24h.toon").read_text(encoding="utf-8"),
                "[]",
            )

    def test_scrape_all_actualiza_toon_cada_vez_que_actualiza_json_24h(self):
        class FuenteValida:
            def scrape_list_page(self, url):
                return [noticia_valida("nueva")]

        with tempfile.TemporaryDirectory() as tmp:
            salida = Path(tmp)
            (salida / "noticias_24h.json").write_text("[]", encoding="utf-8")

            scrape_all(
                scrapers={},
                urls={},
                data_dir=salida,
                ahora=AHORA,
                sleep_seconds=0,
            )
            primera_json = (salida / "noticias_24h.json").read_bytes()
            primera_toon = (salida / "noticias_24h.toon").read_bytes()

            scrape_all(
                scrapers={"Medio": FuenteValida},
                urls={"Medio": ["https://ejemplo.test"]},
                data_dir=salida,
                ahora=AHORA + timedelta(minutes=1),
                sleep_seconds=0,
            )

            segunda_json = json.loads(
                (salida / "noticias_24h.json").read_text(encoding="utf-8")
            )
            segunda_toon = toon_format.loads(
                (salida / "noticias_24h.toon").read_text(encoding="utf-8")
            )

            self.assertNotEqual(primera_json, (salida / "noticias_24h.json").read_bytes())
            self.assertNotEqual(primera_toon, (salida / "noticias_24h.toon").read_bytes())
            self.assertEqual(segunda_json, segunda_toon)

    def test_fallo_al_escribir_toon_restaura_json_y_toon_anteriores(self):
        with tempfile.TemporaryDirectory() as tmp:
            salida = Path(tmp)
            ruta_json = salida / "noticias_24h.json"
            ruta_toon = salida / "noticias_24h.toon"
            ruta_json.write_bytes(b"json anterior")
            ruta_toon.write_bytes(b"toon anterior")

            escribir_atomico_original = scraper_cron._escribir_atomico
            toon_fallida = False

            def escribir_con_fallo(ruta: Path, contenido: bytes) -> None:
                nonlocal toon_fallida
                if ruta.name == "noticias_24h.toon" and not toon_fallida:
                    toon_fallida = True
                    raise OSError("fallo simulado de escritura TOON")
                escribir_atomico_original(ruta, contenido)

            with mock.patch.object(
                scraper_cron,
                "_escribir_atomico",
                new=escribir_con_fallo,
            ):
                with self.assertRaises(OSError):
                    scraper_cron._escribir_json_y_toon_24h(salida, [])

            self.assertEqual(ruta_json.read_bytes(), b"json anterior")
            self.assertEqual(ruta_toon.read_bytes(), b"toon anterior")
            self.assertTrue(toon_fallida)

    def test_fallo_de_conversion_no_toca_salidas_anteriores(self):
        with tempfile.TemporaryDirectory() as tmp:
            salida = Path(tmp)
            ruta_json = salida / "noticias_24h.json"
            ruta_toon = salida / "noticias_24h.toon"
            ruta_json.write_bytes(b"json anterior")
            ruta_toon.write_bytes(b"toon anterior")

            with mock.patch.object(
                scraper_cron.toon_format,
                "dumps",
                side_effect=ValueError("fallo simulado de conversión"),
            ):
                with self.assertRaisesRegex(ValueError, "sin pérdida"):
                    scraper_cron._escribir_json_y_toon_24h(salida, [])

            self.assertEqual(ruta_json.read_bytes(), b"json anterior")
            self.assertEqual(ruta_toon.read_bytes(), b"toon anterior")

    def test_workflow_publica_noticias_24h_toon(self):
        raiz = Path(__file__).resolve().parents[1]
        workflow = (
            raiz / ".github" / "workflows" / "scrape-news.yml"
        ).read_text(encoding="utf-8")

        self.assertIn("data/noticias_24h.toon", workflow)
        self.assertIn("data/noticias_24h.json", workflow)
        self.assertIn("data/noticias_72h.json", workflow)


if __name__ == "__main__":
    unittest.main()
