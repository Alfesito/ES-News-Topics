"""Orquestador único de scraping.

Scraping solo obtiene información de las webs y persiste noticias base.
No construye diccionario, no infiere, no analiza tendencias ni llama a ninguna
lógica de procesamiento; las etiquetas originales se transportan sin alterar.
"""

from __future__ import annotations

import hashlib
import json
import os
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

import toon_format

from scraping.Newspapers.api_20minutos import VeinteMinutosScraper
from scraping.Newspapers.api_abc import ABCScraper
from scraping.Newspapers.api_eldiario import ElDiarioScraper
from scraping.Newspapers.api_elespanol import ElEspanolScraper
from scraping.Newspapers.api_elmundo import ElMundoScraper
from scraping.Newspapers.api_elpais import ElPaisScraper
from scraping.Newspapers.api_larazon import LaRazonScraper
from scraping.Newspapers.api_lavanguardia import LaVanguardiaScraper
from scraping.Newspapers.api_lavozdegalicia import LaVozDeGaliciaScraper
from scraping.Newspapers.api_publico import PublicoScraper

PROJECT_ROOT = Path(__file__).resolve().parents[1]
DATA_DIR = PROJECT_ROOT / "data"

SCRAPERS = {
    "El Diario": ElDiarioScraper,
    "El País": ElPaisScraper,
    "La Razón": LaRazonScraper,
    "Público": PublicoScraper,
    "El Español": ElEspanolScraper,
    "La Voz De Galicia": LaVozDeGaliciaScraper,
    "ABC": ABCScraper,
    "El Mundo": ElMundoScraper,
    "La Vanguardia": LaVanguardiaScraper,
    "20 Minutos": VeinteMinutosScraper,
}

URLS = {
    "El Diario": [
        "https://www.eldiario.es",
        "https://www.eldiario.es/politica/",
        "https://www.eldiario.es/internacional/",
    ],
    "El País": [
        "https://elpais.com",
        "https://elpais.com/internacional/",
        "https://elpais.com/espana/",
    ],
    "La Razón": [
        "https://www.larazon.es",
        "https://www.larazon.es/politica/",
        "https://www.larazon.es/internacional/",
    ],
    "Público": [
        "https://www.publico.es",
        "https://www.publico.es/politica",
        "https://www.publico.es/internacional",
    ],
    "El Español": [
        "https://www.elespanol.com",
        "https://www.elespanol.com/espana/",
        "https://www.elespanol.com/mundo/",
    ],
    "La Voz De Galicia": [
        "https://www.lavozdegalicia.es",
        "https://www.lavozdegalicia.es/internacional/",
        "https://www.lavozdegalicia.es/espana/",
    ],
    "ABC": [
        "https://www.abc.es",
        "https://www.abc.es/internacional/",
        "https://www.abc.es/espana/",
    ],
    "El Mundo": [
        "https://www.elmundo.es",
        "https://www.elmundo.es/internacional.html",
        "https://www.elmundo.es/espana.html",
    ],
    "La Vanguardia": [
        "https://www.lavanguardia.com",
        "https://www.lavanguardia.com/internacional",
        "https://www.lavanguardia.com/politica",
    ],
    "20 Minutos": [
        "https://www.20minutos.es/nacional/",
        "https://www.20minutos.es/internacional/",
    ],
}


def load_article_history(path: Path) -> list[dict[str, Any]]:
    """Carga histórico y normaliza listas u objetos contenedores a lista."""
    try:
        with path.open("r", encoding="utf-8") as history_file:
            data = json.load(history_file)
    except FileNotFoundError:
        return []
    except json.JSONDecodeError as error:
        raise ValueError(f"El histórico no contiene JSON válido: {path}") from error

    if isinstance(data, list):
        articles = data
    elif isinstance(data, dict):
        articles = next(
            (
                data[key]
                for key in ("articles", "news", "noticias", "data")
                if isinstance(data.get(key), list)
            ),
            None,
        )
        if articles is None:
            if not data:
                return []
            if any(key in data for key in ("title", "url", "hash")):
                articles = [data]
            else:
                raise ValueError(f"Formato de histórico no reconocido: {path}")
    else:
        raise ValueError(f"Formato de histórico no reconocido: {path}")

    invalid_items = sum(not isinstance(article, dict) for article in articles)
    if invalid_items:
        print(f"⚠️ Histórico: se omiten {invalid_items} entradas que no son artículos")
    return [article for article in articles if isinstance(article, dict)]


def _a_utc(valor: datetime) -> datetime:
    """Convierte una fecha a UTC, tratando las fechas sin zona como UTC."""
    if valor.tzinfo is None:
        valor = valor.replace(tzinfo=timezone.utc)
    return valor.astimezone(timezone.utc)


CAMPOS_ESENCIALES = ("url", "title", "subtitle", "body", "author")

FRASES_ACCESO_RESTRINGIDO = (
    "suscríbete para leer",
    "suscribete para leer",
    "suscríbete para leer el artículo",
    "suscribete para leer el artículo",
    "suscríbete para ver",
    "suscribete para ver",
    "suscribirse para acceder",
    "suscribirse para leer",
    "suscripción para leer",
    "suscripcion para leer",
    "para leer esta noticia, suscríbete",
    "para leer esta noticia, suscribete",
    "para leer el artículo completo",
    "para ver el resto de la noticia",
    "para seguir leyendo",
    "para seguir leyendo, suscríbete",
    "para seguir leyendo, suscribete",
    "solo para suscriptores",
    "sólo para suscriptores",
    "contenido exclusivo para suscriptores",
    "este contenido es exclusivo para suscriptores",
    "este artículo es para suscriptores",
    "este artículo es exclusivo para suscriptores",
    "contenido exclusivo. suscríbete",
    "contenido exclusivo. suscribete",
    "estamos trabajando en la ampliación de esta información",
)

MARCADORES_SIN_CONTENIDO = {
    "",
    "none",
    "null",
    "n/a",
    "nan",
    "no disponible",
    "contenido no disponible",
    "sin contenido",
    "síguenos",
    "para suscriptores",
    "solo para suscriptores",
    "sólo para suscriptores",
    "suscríbete para leer",
    "suscribete para leer",
    "suscríbete para leer el artículo",
    "suscribete para leer el artículo",
    "para leer esta noticia, suscríbete",
    "para leer esta noticia, suscribete",
    "para seguir leyendo",
    "contenido exclusivo para suscriptores",
    "este contenido es exclusivo para suscriptores",
}


def _tiene_contenido(valor: Any) -> bool:
    return isinstance(valor, str) and bool(valor.strip())


def _noticia_valida(articulo: Any) -> bool:
    """Comprueba los campos esenciales sin alterar la noticia conservada."""
    if not isinstance(articulo, dict):
        return False
    if not all(_tiene_contenido(articulo.get(campo)) for campo in CAMPOS_ESENCIALES):
        return False

    cuerpo_normalizado = " ".join(articulo["body"].split()).strip().casefold()
    if cuerpo_normalizado in MARCADORES_SIN_CONTENIDO:
        return False
    if any(frase in cuerpo_normalizado for frase in FRASES_ACCESO_RESTRINGIDO):
        return False

    titulo = articulo["title"].strip().casefold()
    if cuerpo_normalizado == titulo:
        return False

    return True


def _serializar_toon(noticias: list[dict[str, Any]]) -> str:
    """Convierte noticias a TOON y comprueba que la información no se pierde."""
    try:
        contenido = toon_format.dumps(noticias)
        restaurado = toon_format.loads(contenido)
    except Exception as error:
        raise ValueError(
            "No se pudo convertir noticias_24h a TOON sin pérdida"
        ) from error

    if restaurado != noticias:
        raise ValueError("La conversión TOON no conserva toda la información")

    return contenido


def _escribir_atomico(ruta: Path, contenido: bytes) -> None:
    """Escribe un archivo en el mismo directorio y lo sustituye atómicamente."""
    temporal = ruta.with_name(
        f".{ruta.name}.{os.getpid()}.{time.time_ns()}.tmp"
    )
    try:
        with temporal.open("xb") as archivo:
            archivo.write(contenido)
        os.replace(temporal, ruta)
    except Exception as error:
        raise OSError(f"No se pudo escribir el archivo {ruta}") from error
    finally:
        try:
            temporal.unlink(missing_ok=True)
        except OSError:
            pass


def _leer_bytes_si_existe(ruta: Path) -> bytes | None:
    """Devuelve el contenido previo para poder restaurarlo ante un fallo."""
    try:
        return ruta.read_bytes()
    except FileNotFoundError:
        return None


def _restaurar(ruta: Path, contenido: bytes | None) -> None:
    """Restaura una salida anterior o elimina una salida recién creada."""
    if contenido is None:
        ruta.unlink(missing_ok=True)
    else:
        _escribir_atomico(ruta, contenido)


def _escribir_json_y_toon_24h(
    output_dir: Path,
    noticias: list[dict[str, Any]],
) -> None:
    """Actualiza conjuntamente las salidas JSON y TOON de noticias_24h."""
    output_dir.mkdir(parents=True, exist_ok=True)
    ruta_json = output_dir / "noticias_24h.json"
    ruta_toon = output_dir / "noticias_24h.toon"

    contenido_json = json.dumps(
        noticias,
        ensure_ascii=False,
        indent=2,
    ).encode("utf-8")
    contenido_toon = _serializar_toon(noticias).encode("utf-8")

    anterior_json = _leer_bytes_si_existe(ruta_json)
    anterior_toon = _leer_bytes_si_existe(ruta_toon)

    try:
        _escribir_atomico(ruta_json, contenido_json)
        _escribir_atomico(ruta_toon, contenido_toon)
    except Exception as error:
        fallos_restauracion: list[str] = []
        for ruta, contenido in (
            (ruta_json, anterior_json),
            (ruta_toon, anterior_toon),
        ):
            try:
                _restaurar(ruta, contenido)
            except Exception as restauracion_error:
                fallos_restauracion.append(f"{ruta}: {restauracion_error}")

        if fallos_restauracion:
            detalle = "; ".join(fallos_restauracion)
            raise RuntimeError(
                "No se pudo actualizar noticias_24h y no se pudo restaurar "
                f"toda la salida anterior: {detalle}"
            ) from error
        raise


def _scrape_scrapers(
    scrapers: dict[str, type],
    urls_base: dict[str, list[str]],
    urls: dict[str, list[str]] | None,
    sleep_seconds: float,
    contadores_descartadas: dict[str, int] | None = None,
) -> list[dict[str, Any]]:
    all_articles: list[dict[str, Any]] = []
    for domain, scraper_class in scrapers.items():
        scraper = scraper_class()
        scraper_urls = (urls or urls_base).get(domain, [f"https://www.{domain}"])
        if isinstance(scraper_urls, str):
            scraper_urls = [scraper_urls]

        print(f"\n📰 {domain}: {len(scraper_urls)} secciones")
        for url in scraper_urls:
            print(f"  🔍 [{len(all_articles)} total] {url}")
            try:
                time.sleep(sleep_seconds)
                results = scraper.scrape_list_page(url)

                if not results:
                    try:
                        details = scraper.scrape_article_details(url)
                        date_str = scraper.date.normalizedatetime()
                        article_id = scraper.idgen.generate_id_from_url(url)
                        articulo_individual = scraper.article.create_ordered_article(
                            scraper.name,
                            article_id,
                            date_str,
                            details.get("tags", []),
                            details.get("title", ""),
                            details.get("subtitle", ""),
                            url,
                            details.get("author", ""),
                            details.get("image", {"url": "", "credits": ""}),
                            details.get("body", ""),
                        )
                        if _noticia_valida(articulo_individual):
                            results = [articulo_individual]
                        else:
                            print("     ❌ Fallback artículo individual no válido")
                            if contadores_descartadas is not None:
                                contadores_descartadas["fallback"] = (
                                    contadores_descartadas.get("fallback", 0) + 1
                                )
                            continue
                    except Exception:
                        print("     ❌ Fallback artículo individual falló")
                        if contadores_descartadas is not None:
                            contadores_descartadas["fallback"] = (
                                contadores_descartadas.get("fallback", 0) + 1
                            )
                        continue

                for art in results:
                    content_hash = hashlib.md5(
                        f"{art.get('title', '')}{art.get('url', '')}".encode("utf-8")
                    ).hexdigest()
                    art["hash"] = content_hash
                    art["newspaper"] = domain
                    art["scraped_at"] = datetime.now(timezone.utc).isoformat()

                all_articles.extend(results)
                print(f"     ✅ +{len(results)} → {len(all_articles)} total")
            except Exception as error:
                print(f"     ❌ {str(error)[:80]}")
    return all_articles


def scrape_all(
    scrapers: dict[str, type] | None = None,
    urls: dict[str, list[str]] | None = None,
    data_dir: Path | None = None,
    ahora: datetime | None = None,
    sleep_seconds: float = 2.0,
) -> list[dict[str, Any]]:
    """Scrapea, persiste noticias base y devuelve histórico reciente."""
    output_dir = data_dir or DATA_DIR
    output_dir.mkdir(parents=True, exist_ok=True)
    ahora_proporcionado = ahora
    ahora = _a_utc(ahora or datetime.now(timezone.utc))

    if scrapers is None:
        scrapers = SCRAPERS
        base_urls = URLS
    else:
        base_urls = {}

    print("🚀 INICIO SCRAPING (unificado, solo extracción)")
    contadores_descartadas: dict[str, int] = {"fallback": 0}
    articulos_extraidos = _scrape_scrapers(
        scrapers,
        base_urls,
        urls,
        sleep_seconds,
        contadores_descartadas=contadores_descartadas,
    )
    all_articles = [art for art in articulos_extraidos if _noticia_valida(art)]
    numero_descartadas = (
        len(articulos_extraidos) - len(all_articles) + contadores_descartadas["fallback"]
    )
    print(f"\n📊 BRUTO: {len(articulos_extraidos)} artículos")
    print(f"⚠️ Descartadas por no ser válidas: {numero_descartadas}")

    if numero_descartadas:
        print(
            "::warning title=Noticias no válidas::"
            f"Se han descartado {numero_descartadas} noticias no válidas. "
            "Revisa la salida del scraping para conocer las causas."
        )

    historico_anterior = load_article_history(output_dir / "noticias_24h.json")
    old_articles = [art for art in historico_anterior if _noticia_valida(art)]
    print(f"📂 Histórico: {len(old_articles)} artículos")
    print(f"⚠️ Histórico inválido descartado: {len(historico_anterior) - len(old_articles)}")

    old_hashes = {art.get("hash") for art in old_articles}
    new_articles = [art for art in all_articles if art["hash"] not in old_hashes]
    print(f"➕ Nuevos únicos: {len(new_articles)}")

    combined = old_articles + new_articles
    cutoff_date = ahora - timedelta(hours=24)
    recent_articles: list[dict[str, Any]] = []
    deleted = 0
    for art in combined:
        try:
            art_date = _a_utc(
                datetime.fromisoformat(str(art["scraped_at"]).replace("Z", "+00:00"))
            )
        except Exception:
            deleted += 1
            continue

        if art_date >= cutoff_date:
            recent_articles.append(art)
        else:
            deleted += 1

    print(f"🗑️ Eliminados: {deleted} (fuera de 24 horas o fecha inválida)")
    recent_articles.sort(key=lambda x: x.get("scraped_at", ""), reverse=True)

    historico_72h_anterior = load_article_history(output_dir / "noticias_72h.json")
    combined_72h = combined + [
        art for art in historico_72h_anterior if _noticia_valida(art)
    ]

    _escribir_json_y_toon_24h(output_dir, recent_articles)

    ahora_seleccion = _a_utc(
        ahora_proporcionado or datetime.now(timezone.utc)
    )
    cutoff_72h = ahora_seleccion - timedelta(hours=72)
    articles_72h: list[dict[str, Any]] = []
    claves_registros_72h = set()
    for art in combined_72h:
        try:
            art_date = datetime.fromisoformat(str(art["scraped_at"]).replace("Z", "+00:00"))
            art_date = _a_utc(art_date)
            if art_date < cutoff_72h or art_date > ahora_seleccion:
                continue
        except Exception:
            continue

        clave_registro = json.dumps(art, ensure_ascii=False, sort_keys=True)
        if clave_registro in claves_registros_72h:
            continue
        claves_registros_72h.add(clave_registro)
        articles_72h.append(art)

    articles_72h.sort(key=lambda x: x.get("scraped_at", ""), reverse=True)

    # Selección independiente de las noticias detectadas en las últimas 72 horas.
    with (output_dir / "noticias_72h.json").open("w", encoding="utf-8") as file:
        json.dump(articles_72h, file, ensure_ascii=False, indent=2)

    print(f"\n⏰ ÚLTIMAS 72H: {len(articles_72h)} noticias")
    print(f"\n🎉 FINAL: {len(recent_articles)} noticias (24 horas)")
    return recent_articles


if __name__ == "__main__":
    scrape_all()
