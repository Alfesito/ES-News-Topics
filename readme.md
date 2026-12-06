# ES-News-Topics

Recolector y procesador de noticias de medios españoles. Genera JSON de noticias y tendencias que consume el frontend [El Panorama](https://alfesito.github.io/El-Panorama/). Se basa en dos fases:
- Scraping de los periodicos.
- Analisis de tendencias y tags.

## Componentes

- `scraping/`: scrapers específicos e infraestructura HTTP; solo extrae información de las webs.
- `tags/`: lógica independiente de tags, diccionario 24 h y tendencias.
- `tags.trends_scraper`: recogida de tendencias externas dentro del paquete `tags`.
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
python -m tags.trends_scraper
```

## Flujo de datos

1. `scraping/scraper_cron.py` extrae noticias sin lógica de tags.
2. El scraping actualiza `news_json/noticias_completas.json` (ventana histórica de siete días) y `news_json/noticias_24h.json`.
3. `python -m tags` consume `noticias_24h.json` de `main` (URL raw) por defecto, o una ruta local explícita; usa una única instantánea para noticias y diccionario, no hace scraping ni usa `noticias_completas`, y produce `news_json/noticias_enriquecidas.json`, `tags_json/diccionario_tags_24h.json` y `tags_json/tendencias_tags.json`. `peso_anterior` es 0 si la instantánea no incluye evidencia previa.
4. `tags.trends_scraper`, ejecutado después de `python -m tags`, usa `tendencias_tags.json` y `proximos`, consume `noticias_24h.json` de `main` para contrastar noticias y produce `tags_json/trends_google&x.json`.
5. El frontend `elpanorama` consume desde GitHub `noticias_completas.json` y `trends_google&x.json`.

## Contrato de noticias

El modelo de artículo se construye en `scraping/Utils/Article_Utils.py`. En general incluye identificador, medio, fecha, título, subtítulo, URL, autor, imagen, cuerpo y etiquetas; los scripts añaden `newspaper`, `scraped_at` y `hash`. Antes de modificarlo, comprueba consumidores y ejemplos de los JSON versionados. Conserva campos opcionales/manejo tolerante cuando un medio no los pueda extraer.

## Enriquecimiento y ranking de tags

`tags/tag_mvp.py` aplica `specs/001-tags-mvp/spec.md`: normalización Unicode, filtrado de ruido, deduplicación, inferencia conservadora, diccionario 24 h, peso, tags próximos, tendencias y noticias importantes, sin modificar campos no-tag. Scraping no conoce esta lógica.

No se genera `tag_relations.json`; las relaciones de proximidad están en `proximos` dentro de `tendencias_tags.json`, son coapariciones y no sinónimos ni evidencia para inferir tags. `tags/trends_scraper.py`, ejecutado con `python -m tags.trends_scraper`, conserva el schema `trends_google&x`, añade tendencias `news_tags` desde `tendencias_tags`, no recalcula `peso_actual`, cuenta noticias distintas para tendencias externas y publica `ranking_score`/`ranking_factors`: cobertura 45%, confianza media 25%, diversidad de medios 15%, actualidad 10% y señal de Google/X 5%. `python -m tags` puede requerir red para obtener la instantánea, pero no usa proveedores externos de tags. La lista `tags` de cada noticia sigue siendo una lista de strings.

## Trabajo seguro y reproducible

- No registres ni publiques claves, cookies, cabeceras privadas o datos sensibles.
- Evita ejecutar scrapers completos durante cambios de documentación o lógica: pueden escribir sobre los JSON versionados y dependen de terceros.
- Las páginas de periódicos cambian con frecuencia; cuando un scraper falle, contrasta HTML/fixtures y limita el cambio a ese medio.
- Los JSON de `news_json/` y `tags_json/` son datos de aplicación, no archivos temporales.

## Más contexto

- [`elpanorama/AGENTS.md`](../elpanorama/AGENTS.md): instrucciones del frontend (si ambos repos están en carpetas hermanas).
