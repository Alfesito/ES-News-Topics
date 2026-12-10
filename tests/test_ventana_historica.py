import json
import tempfile
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path

from scraping.scraper_cron import scrape_all


AHORA = datetime(2026, 12, 10, 12, 0, tzinfo=timezone.utc)


def articulo(
    identificador: str,
    scraped_at: datetime | str | None,
    **cambios,
) -> dict:
    """Crea una noticia válida con una fecha de detección controlada."""
    if isinstance(scraped_at, datetime):
        scraped_at = scraped_at.isoformat()

    noticia = {
        "id": identificador,
        "newspaper": "Medio",
        "date": scraped_at or AHORA.isoformat(),
        "tags": [],
        "title": f"Título {identificador}",
        "subtitle": "Subtítulo con contenido",
        "url": f"https://ejemplo.test/{identificador}",
        "author": "Autora",
        "image": {"url": "", "credits": ""},
        "body": "Cuerpo accesible con información suficiente.",
        "hash": identificador,
        "scraped_at": scraped_at,
    }
    noticia.update(cambios)
    return noticia


def ejecutar(
    salida: Path,
    historico_completas: list[dict] | None = None,
    historico_72h: list[dict] | None = None,
    ahora: datetime = AHORA,
) -> tuple[list[dict], list[dict], Path]:
    """Ejecuta `scrape_all` sin fuentes sobre históricos temporales."""
    salida.mkdir(parents=True, exist_ok=True)
    (salida / "noticias_24h.json").write_text(
        json.dumps(historico_completas or [], ensure_ascii=False),
        encoding="utf-8",
    )
    if historico_72h is not None:
        (salida / "noticias_72h.json").write_text(
            json.dumps(historico_72h, ensure_ascii=False),
            encoding="utf-8",
        )

    scrape_all(
        scrapers={},
        urls={},
        data_dir=salida,
        ahora=ahora,
        sleep_seconds=0,
    )

    completas = json.loads((salida / "noticias_24h.json").read_text(encoding="utf-8"))
    seleccion_72h = json.loads((salida / "noticias_72h.json").read_text(encoding="utf-8"))
    return completas, seleccion_72h, salida


def identificadores(noticias: list[dict]) -> set[str]:
    return {noticia["id"] for noticia in noticias}


class VentanaHistorica24HorasTests(unittest.TestCase):
    def test_aplica_ventana_de_24_horas(self):
        historico = [
            articulo("dentro-24h", AHORA - timedelta(hours=24)),
            articulo("fuera-24h", AHORA - timedelta(hours=25)),
        ]

        with tempfile.TemporaryDirectory() as tmp:
            completas, _, _ = ejecutar(Path(tmp), historico)

        self.assertEqual(identificadores(completas), {"dentro-24h"})

    def test_conserva_registros_detectados_hace_menos_de_24_horas(self):
        historico = [
            articulo("un-minuto", AHORA - timedelta(minutes=1)),
            articulo("veintitres-horas", AHORA - timedelta(hours=23)),
            articulo(
                "limite-casi-24h",
                AHORA - timedelta(hours=24) + timedelta(microseconds=1),
            ),
        ]

        with tempfile.TemporaryDirectory() as tmp:
            completas, _, _ = ejecutar(Path(tmp), historico)

        self.assertEqual(identificadores(completas), {"un-minuto", "veintitres-horas", "limite-casi-24h"})

    def test_excluye_registros_detectados_hace_mas_de_24_horas(self):
        historico = [
            articulo(
                "mas-24h",
                AHORA - timedelta(hours=24) - timedelta(microseconds=1),
            ),
            articulo("veinticinco-horas", AHORA - timedelta(hours=25)),
            articulo("una-semana", AHORA - timedelta(weeks=1)),
        ]

        with tempfile.TemporaryDirectory() as tmp:
            completas, _, _ = ejecutar(Path(tmp), historico)

        self.assertEqual(identificadores(completas), set())

    def test_mantiene_limite_inclusivo_de_24_horas(self):
        historico = [articulo("limite-24h", AHORA - timedelta(hours=24))]

        with tempfile.TemporaryDirectory() as tmp:
            completas, _, _ = ejecutar(Path(tmp), historico)

        self.assertEqual(identificadores(completas), {"limite-24h"})

    def test_conserva_versiones_dentro_de_24_horas_y_excluye_antiguas(self):
        historico = [
            articulo("version-nueva", AHORA - timedelta(hours=1)),
            articulo("version-reciente", AHORA - timedelta(hours=23)),
            articulo("version-limite", AHORA - timedelta(hours=24)),
            articulo("version-antigua", AHORA - timedelta(hours=24, microseconds=1)),
            articulo("noticia-sin-version-dentro", AHORA - timedelta(days=2)),
        ]

        with tempfile.TemporaryDirectory() as tmp:
            completas, _, _ = ejecutar(Path(tmp), historico)

        self.assertEqual(
            identificadores(completas),
            {"version-nueva", "version-reciente", "version-limite"},
        )
        self.assertNotIn("noticia-sin-version-dentro", identificadores(completas))
        self.assertNotIn("version-antigua", identificadores(completas))

    def test_excluye_registros_sin_fecha_valida_de_la_ventana(self):
        historico = [
            articulo("fecha-vacia", ""),
            articulo("fecha-nula", None),
            articulo("fecha-invalida", "no-es-una-fecha"),
            articulo("fecha-mal-formada", "2026-12-10T12:00:00Z+extra"),
        ]
        sin_fecha = articulo("fecha-ausente", AHORA - timedelta(hours=1))
        sin_fecha.pop("scraped_at")
        historico.append(sin_fecha)
        valida = articulo("valida", AHORA - timedelta(hours=1))
        historico.append(valida)

        with tempfile.TemporaryDirectory() as tmp:
            completas, seleccion_72h, _ = ejecutar(Path(tmp), historico)

        self.assertEqual(identificadores(completas), {"valida"})
        self.assertEqual(identificadores(seleccion_72h), {"valida"})

    def test_usa_scraped_at_y_no_date_para_la_ventana(self):
        historico = [
            articulo(
                "detectada-reciente",
                AHORA - timedelta(hours=1),
                date=(AHORA - timedelta(days=30)).isoformat(),
            ),
            articulo(
                "detectada-antigua",
                AHORA - timedelta(hours=25),
                date=(AHORA - timedelta(minutes=1)).isoformat(),
            ),
        ]

        with tempfile.TemporaryDirectory() as tmp:
            completas, _, _ = ejecutar(Path(tmp), historico)

        self.assertEqual(identificadores(completas), {"detectada-reciente"})

    def test_escribe_noticias_24h_json_con_historico_activo_de_24_horas(self):
        historico = [
            articulo("dentro", AHORA - timedelta(hours=1)),
            articulo("fuera", AHORA - timedelta(hours=25)),
        ]

        with tempfile.TemporaryDirectory() as tmp:
            salida = Path(tmp)
            _, _, _ = ejecutar(salida, historico)
            ruta = salida / "noticias_24h.json"
            self.assertTrue(ruta.exists())
            persistido = json.loads(ruta.read_text(encoding="utf-8"))

        self.assertEqual(identificadores(persistido), {"dentro"})


class SeleccionIndependiente72HorasTests(unittest.TestCase):
    def test_escribe_noticias_72h_json_independiente_de_noticias_24h(self):
        historico = [
            articulo("dentro-24h", AHORA - timedelta(hours=24)),
            articulo("dentro-48h", AHORA - timedelta(hours=48)),
            articulo("limite-72h", AHORA - timedelta(hours=72)),
            articulo("fuera-73h", AHORA - timedelta(hours=73)),
        ]

        with tempfile.TemporaryDirectory() as tmp:
            completas, seleccion_72h, salida = ejecutar(Path(tmp), historico)
            ruta = salida / "noticias_72h.json"
            self.assertTrue(ruta.exists())

        ids_completas = identificadores(completas)
        ids_72h = identificadores(seleccion_72h)

        self.assertEqual(ids_completas, {"dentro-24h"})
        self.assertIn("dentro-24h", ids_72h)
        self.assertIn("dentro-48h", ids_72h)
        self.assertIn("limite-72h", ids_72h)
        self.assertNotIn("fuera-73h", ids_72h)
        self.assertNotIn("dentro-48h", ids_completas)

    def test_noticias_72h_reutiliza_salida_anterior_cuando_noticias_24h_solo_tiene_24h(self):
        historico_completas = [articulo("dentro-24h", AHORA - timedelta(hours=1))]
        historico_72h = [
            articulo("dentro-25h", AHORA - timedelta(hours=25)),
            articulo("dentro-48h", AHORA - timedelta(hours=48)),
            articulo("limite-72h", AHORA - timedelta(hours=72)),
            articulo("fuera-73h", AHORA - timedelta(hours=73)),
            articulo("futura", AHORA + timedelta(minutes=1)),
        ]

        with tempfile.TemporaryDirectory() as tmp:
            completas, seleccion_72h, _ = ejecutar(
                Path(tmp),
                historico_completas=historico_completas,
                historico_72h=historico_72h,
            )

        ids_completas = identificadores(completas)
        ids_72h = identificadores(seleccion_72h)

        self.assertEqual(ids_completas, {"dentro-24h"})
        self.assertEqual(
            ids_72h,
            {"dentro-24h", "dentro-25h", "dentro-48h", "limite-72h"},
        )
        self.assertNotIn("dentro-25h", ids_completas)
        self.assertNotIn("fuera-73h", ids_72h)
        self.assertNotIn("futura", ids_72h)

    def test_noticias_72h_permanece_72h_con_limite_inclusivo_y_fuera_de_limite(self):
        historico_72h = [
            articulo("dentro-72h-menos-1m", AHORA - timedelta(hours=72) + timedelta(minutes=1)),
            articulo("limite-72h", AHORA - timedelta(hours=72)),
            articulo("fuera-72h", AHORA - timedelta(hours=72) - timedelta(microseconds=1)),
            articulo("dentro-1h", AHORA - timedelta(hours=1)),
        ]

        with tempfile.TemporaryDirectory() as tmp:
            _, seleccion_72h, _ = ejecutar(Path(tmp), historico_72h=historico_72h)

        self.assertEqual(
            identificadores(seleccion_72h),
            {"dentro-72h-menos-1m", "limite-72h", "dentro-1h"},
        )


if __name__ == "__main__":
    unittest.main()
