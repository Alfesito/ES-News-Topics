"""Orquestador único de scraping.

Scraping solo obtiene información de las webs y persiste noticias base.
No construye diccionario, no infiere, no analiza tendencias ni llama a ninguna
lógica de procesamiento; las etiquetas originales se transportan sin alterar.
"""

from __future__ import annotations

import hashlib
import json
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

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
NEWS_JSON_DIR = PROJECT_ROOT / "news_json"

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


def _scrape_scrapers(
    scrapers: dict[str, type],
    urls_base: dict[str, list[str]],
    urls: dict[str, list[str]] | None,
    sleep_seconds: float,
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
                        results = [
                            scraper.article.create_ordered_article(
                                scraper.name,
                                article_id,
                                date_str,
                                details.get("tags", []),
                                details.get("title", ""),
                                details.get("subtitle", ""),
                                url,
                                details.get("author", "Redacción"),
                                details.get("image", {"url": "", "credits": ""}),
                                details.get("body", ""),
                            )
                        ]
                    except Exception:
                        print("     ❌ Fallback artículo individual falló")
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
    news_json_dir: Path | None = None,
    ahora: datetime | None = None,
    sleep_seconds: float = 2.0,
) -> list[dict[str, Any]]:
    """Scrapea, persiste noticias base y devuelve histórico reciente."""
    output_dir = news_json_dir or NEWS_JSON_DIR
    output_dir.mkdir(parents=True, exist_ok=True)
    ahora = ahora or datetime.now(timezone.utc)

    if scrapers is None:
        scrapers = SCRAPERS
        base_urls = URLS
    else:
        base_urls = {}

    print("🚀 INICIO SCRAPING (unificado, solo extracción)")
    all_articles = _scrape_scrapers(scrapers, base_urls, urls, sleep_seconds)
    print(f"\n📊 BRUTO: {len(all_articles)} artículos")

    old_articles = load_article_history(output_dir / "noticias_completas.json")
    print(f"📂 Histórico: {len(old_articles)} artículos")

    old_hashes = {art.get("hash") for art in old_articles}
    new_articles = [art for art in all_articles if art["hash"] not in old_hashes]
    print(f"➕ Nuevos únicos: {len(new_articles)}")

    combined = old_articles + new_articles
    cutoff_date = ahora - timedelta(days=7)
    recent_articles: list[dict[str, Any]] = []
    deleted = 0
    for art in combined:
        try:
            art_date = datetime.fromisoformat(str(art["scraped_at"]).replace("Z", "+00:00"))
            if art_date.tzinfo is None:
                art_date = art_date.replace(tzinfo=timezone.utc)
            if art_date.astimezone(timezone.utc) >= cutoff_date.astimezone(timezone.utc):
                recent_articles.append(art)
            else:
                deleted += 1
        except Exception:
            recent_articles.append(art)

    print(f"🗑️ Eliminados: {deleted} (>7 días)")
    recent_articles.sort(key=lambda x: x.get("scraped_at", ""), reverse=True)

    with (output_dir / "noticias_completas.json").open("w", encoding="utf-8") as file:
        json.dump(recent_articles, file, ensure_ascii=False, indent=2)

    cutoff_72h = ahora - timedelta(hours=72)
    articles_72h: list[dict[str, Any]] = []
    for art in recent_articles:
        try:
            art_date = datetime.fromisoformat(str(art["scraped_at"]).replace("Z", "+00:00"))
            if art_date.tzinfo is None:
                art_date = art_date.replace(tzinfo=timezone.utc)
            art_date = art_date.astimezone(timezone.utc)
            if (
                art_date >= cutoff_72h.astimezone(timezone.utc)
                and art_date <= ahora.astimezone(timezone.utc)
            ):
                articles_72h.append(art)
        except Exception:
            continue

    # `noticias_24h` conserva su nombre por compatibilidad; la ventana es de 72 horas.
    with (output_dir / "noticias_24h.json").open("w", encoding="utf-8") as file:
        json.dump(articles_72h, file, ensure_ascii=False, indent=2)

    print(f"\n⏰ ÚLTIMAS 72H: {len(articles_72h)} noticias")
    print(f"\n🎉 FINAL: {len(recent_articles)} noticias (7 días)")
    return recent_articles


if __name__ == "__main__":
    scrape_all()
