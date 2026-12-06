# ES-News-Topics

Recolector y procesador de noticias de medios españoles. Genera JSON de noticias y tendencias que consume el frontend [El Panorama](https://alfesito.github.io/El-Panorama/). Se basa en dos fases:
- Scraping de los periodicos.
- Analisis de tendencias y tags.

## Componentes

- `scraping/`: scrapers específicos e infraestructura HTTP; solo extrae información de las webs.
- `tags/`: lógica independiente de tags, diccionario 24 h y tendencias.
- `trends_tags/`: recogida de tendencias externas y cálculo de relaciones entre etiquetas.
- `scraping/scraper_cron.py`: único orquestador de scraping; actualiza los JSON de noticias base.
- `news_json/`, `tags_json/`: datos JSON versionados que sirven de salida y fuente para el frontend.
- Los prototipos Flask se han retirado; el frontend actual lee JSON estáticos de GitHub.

## Puesta en marcha

Requiere Python compatible con las dependencias del repositorio. Desde la raíz:

```bash
python -m venv .venv
source .venv/bin/activate  # Windows: .venv\Scripts\activate
pip install -r requirements.txt
```

Los scrapers pueden necesitar acceso a Internet y dependen de la estructura cambiante de cada periódico. Ejecuta los scripts desde la raíz porque usan rutas relativas.

```bash
python -m scraping.scraper_cron
python -m tags
python trends_tags/trends_scraper.py
python trends_tags/analyze_news_tags.py
```

## Flujo de datos

1. `scraping/scraper_cron.py` extrae noticias sin lógica de tags.
2. El scraping actualiza `news_json/noticias_completas.json` (ventana histórica de siete días) y `news_json/noticias_24h.json`.
3. `tags/` consume JSON scrapeado y produce `news_json/noticias_enriquecidas.json`, `tags_json/diccionario_tags_24h.json` y `tags_json/tendencias_tags.json`.
4. Las herramientas de tendencias y relaciones de tags producen archivos dentro de `tags_json/`.
5. El frontend `elpanorama` consume desde GitHub `noticias_completas.json` y `trends_google&x.json`.

## Contrato de noticias

El modelo de artículo se construye en `scraping/Utils/Article_Utils.py`. En general incluye identificador, medio, fecha, título, subtítulo, URL, autor, imagen, cuerpo y etiquetas; los scripts añaden `newspaper`, `scraped_at` y `hash`. Antes de modificarlo, comprueba consumidores y ejemplos de los JSON versionados. Conserva campos opcionales/manejo tolerante cuando un medio no los pueda extraer.

## Enriquecimiento y ranking de tags

`tags/tag_mvp.py` aplica `specs/001-tags-mvp/spec.md`: normalización Unicode, filtrado de ruido, deduplicación, inferencia conservadora, diccionario 24 h, peso, tags próximos, tendencias y noticias importantes, sin modificar campos no-tag. Scraping no conoce esta lógica.

`trends_tags/analyze_news_tags.py` cuenta cada tag una vez por noticia, exige dos noticias para crear una relación y ordena tags relacionados por Jaccard con el soporte como desempate. `trends_tags/trends_scraper.py` cuenta noticias distintas y publica `ranking_score` y `ranking_factors`: cobertura 45%, confianza media 25%, diversidad de medios 15%, actualidad 10% y señal de Google/X 5%. La lista `tags` de cada noticia sigue siendo una lista de strings.

## Trabajo seguro y reproducible

- No registres ni publiques claves, cookies, cabeceras privadas o datos sensibles.
- Evita ejecutar scrapers completos durante cambios de documentación o lógica: pueden escribir sobre los JSON versionados y dependen de terceros.
- Las páginas de periódicos cambian con frecuencia; cuando un scraper falle, contrasta HTML/fixtures y limita el cambio a ese medio.
- Los JSON de `news_json/` y `tags_json/` son datos de aplicación, no archivos temporales.

## Más contexto

- [`elpanorama/AGENTS.md`](../elpanorama/AGENTS.md): instrucciones del frontend (si ambos repos están en carpetas hermanas).
