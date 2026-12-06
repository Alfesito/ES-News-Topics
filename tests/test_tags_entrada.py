import json
import tempfile
import unittest
from pathlib import Path

from tags.__main__ import NOTICIAS_24H_URL, _leer_json


class TagsEntradaTests(unittest.TestCase):
    def test_entrada_raw_main_noticias_24h(self):
        self.assertEqual(
            NOTICIAS_24H_URL,
            "https://raw.githubusercontent.com/Alfesito/ES-News-Topics/"
            "refs/heads/main/news_json/noticias_24h.json",
        )

    def test_lee_json_local_sin_red(self):
        with tempfile.TemporaryDirectory() as tmp:
            ruta = Path(tmp) / "noticias_24h.json"
            ruta.write_text(json.dumps([{"id": "1"}]), encoding="utf-8")

            self.assertEqual(_leer_json(str(ruta), []), [{"id": "1"}])
            self.assertEqual(_leer_json(Path(tmp) / "no-existe.json", []), [])


if __name__ == "__main__":
    unittest.main()
