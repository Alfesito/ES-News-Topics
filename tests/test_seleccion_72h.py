import json
import tempfile
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path

from scraping.scraper_cron import scrape_all


def articulo(identificador: str, scraped_at: datetime) -> dict:
    return {
        "id": identificador,
        "newspaper": "Medio",
        "date": scraped_at.isoformat(),
        "tags": [],
        "title": f"Título {identificador}",
        "subtitle": "Subtítulo",
        "url": f"https://ejemplo.test/{identificador}",
        "author": "Autora",
        "image": {"url": "", "credits": ""},
        "body": "Cuerpo completo de la noticia.",
        "scraped_at": scraped_at.isoformat(),
        "hash": identificador,
    }


class Seleccion72HorasTests(unittest.TestCase):
    def test_no_excluye_noticias_recolectadas_despues_de_iniciar_ejecucion(self):
        class FuenteConNoticiaNueva:
            def scrape_list_page(self, url):
                return [articulo("nueva", datetime.now(timezone.utc))]

        with tempfile.TemporaryDirectory() as tmp:
            salida = Path(tmp)
            (salida / "noticias_completas.json").write_text("[]", encoding="utf-8")

            scrape_all(
                scrapers={"Medio": FuenteConNoticiaNueva},
                urls={"Medio": ["https://ejemplo.test"]},
                news_json_dir=salida,
                ahora=None,
                sleep_seconds=0,
            )

            seleccion_72h = json.loads((salida / "noticias_24h.json").read_text(encoding="utf-8"))

        ids = {noticia["id"] for noticia in seleccion_72h}
        self.assertIn("nueva", ids)

    def test_seleccion_72h(self):
        ahora = datetime(2026, 12, 7, 12, 0, tzinfo=timezone.utc)
        historico = [
            articulo("dentro-24h", ahora - timedelta(hours=24)),
            articulo("dentro-71h", ahora - timedelta(hours=71)),
            articulo("limite-72h", ahora - timedelta(hours=72)),
            articulo("fuera-73h", ahora - timedelta(hours=73)),
            articulo("futura", ahora + timedelta(minutes=1)),
        ]

        with tempfile.TemporaryDirectory() as tmp:
            salida = Path(tmp)
            (salida / "noticias_completas.json").write_text(
                json.dumps(historico, ensure_ascii=False),
                encoding="utf-8",
            )

            scrape_all(
                scrapers={},
                urls={},
                news_json_dir=salida,
                ahora=ahora,
                sleep_seconds=0,
            )

            seleccion_72h = json.loads((salida / "noticias_24h.json").read_text(encoding="utf-8"))

        ids = {noticia["id"] for noticia in seleccion_72h}
        self.assertIn("dentro-24h", ids)
        self.assertIn("dentro-71h", ids)
        self.assertIn("limite-72h", ids)
        self.assertNotIn("fuera-73h", ids)
        self.assertNotIn("futura", ids)


if __name__ == "__main__":
    unittest.main()
