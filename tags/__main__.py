"""CLI: procesa JSON scrapeado y escribe salidas de tags sin tocar noticia base."""

from __future__ import annotations

import argparse
import json
import os
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from tags.tag_mvp import procesar_lote_tags

PROJECT_ROOT = Path(__file__).resolve().parents[1]
NEWS_JSON_DIR = PROJECT_ROOT / "news_json"
TAGS_JSON_DIR = PROJECT_ROOT / "tags_json"


def _leer_json(ruta: Path, por_defecto: Any) -> Any:
    try:
        with ruta.open("r", encoding="utf-8") as archivo:
            return json.load(archivo)
    except FileNotFoundError:
        return por_defecto


def _escribir_json_atomico(ruta: Path, datos: Any) -> None:
    ruta.parent.mkdir(parents=True, exist_ok=True)
    temporal = ruta.with_suffix(ruta.suffix + ".tmp")
    with temporal.open("w", encoding="utf-8") as archivo:
        json.dump(datos, archivo, ensure_ascii=False, indent=2)
        archivo.write("\n")
    os.replace(temporal, ruta)


def _como_lista(datos: Any) -> list[dict[str, Any]]:
    if isinstance(datos, list):
        return [n for n in datos if isinstance(n, dict)]
    if isinstance(datos, dict):
        for clave in ("noticias", "articles", "news", "data", "noticias_24h"):
            valor = datos.get(clave)
            if isinstance(valor, list):
                return [n for n in valor if isinstance(n, dict)]
    return []


def main() -> None:
    parser = argparse.ArgumentParser(description="Procesa tags de noticias ya scrapeadas.")
    parser.add_argument("--entrada", type=Path, default=NEWS_JSON_DIR / "noticias_24h.json")
    parser.add_argument("--diccionario-entrada", type=Path, default=NEWS_JSON_DIR / "noticias_completas.json")
    parser.add_argument("--salida", type=Path, default=NEWS_JSON_DIR / "noticias_enriquecidas.json")
    parser.add_argument("--diccionario-salida", type=Path, default=TAGS_JSON_DIR / "diccionario_tags_24h.json")
    parser.add_argument("--tendencias-salida", type=Path, default=TAGS_JSON_DIR / "tendencias_tags.json")
    parser.add_argument("--t-ref", default=datetime.now(timezone.utc).isoformat())
    args = parser.parse_args()

    noticias = _como_lista(_leer_json(args.entrada, []))
    diccionario_entrada = _como_lista(_leer_json(args.diccionario_entrada, []))
    resultado = procesar_lote_tags(
        noticias,
        args.t_ref,
        diccionario_entrada=diccionario_entrada,
    )

    _escribir_json_atomico(args.salida, resultado["noticias_enriquecidas"])
    _escribir_json_atomico(args.diccionario_salida, resultado["diccionario"])
    _escribir_json_atomico(
        args.tendencias_salida,
        {
            "t_ref": resultado["diccionario"].get("t_ref"),
            "tendencias_activas": resultado["tendencias_activas"],
            "traza": resultado["traza"],
            "noticias_mas_importantes": resultado["noticias_mas_importantes"],
            "trazabilidad": resultado["trazabilidad"],
            "avisos": resultado["avisos"],
            "errores": resultado["errores"],
        },
    )


if __name__ == "__main__":
    main()
