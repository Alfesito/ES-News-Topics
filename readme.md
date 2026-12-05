# ES-News-Topics

Recolector y procesador de noticias de medios españoles. Genera JSON de noticias y tendencias que consume el frontend [El Panorama](https://alfesito.github.io/El-Panorama/). Se basa en tres fases:
- Scraping de los periodicos.
- Analisis de tendencias y tags.
- Objective view, que agrupa las noticias y da una vision objetiva de ellas a partir de los distintos periodicos.

## Componentes

- `scraping/`: scrapers específicos, infraestructura HTTP y normalización compartida.
- `trends_tags/`: recogida de tendencias y cálculo de relaciones entre etiquetas.
- `objective_view/`: UI Streamlit, proveedor Groq y contexto `Topic` para análisis asistido.
- `scraping/scraper_cron_lv1.py` y `scraping/scraper_cron_lv2.py`: orquestadores de los dos grupos de medios; ambos actualizan los JSON de noticias.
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
python scraping/scraper_cron_lv1.py
python scraping/scraper_cron_lv2.py
python trends_tags/trends_scraper.py
python trends_tags/analyze_news_tags.py
```

Para la interfaz de análisis, configura `GROQ_API_KEY` en `objective_view/.env` (no lo subas) e instala las dependencias raíz:

```bash
pip install -r requirements.txt
streamlit run objective_view/app.py
```

`objective_view/utils_groq.py` puede exigir la clave Groq al importarse.

## Flujo de datos

1. Los scrapers de `scraping/scraper_cron_lv1.py` y `scraping/scraper_cron_lv2.py` extraen, normalizan y enriquecen noticias.
2. Los scripts actualizan `news_json/noticias_completas.json` (ventana histórica de siete días) y `news_json/noticias_24h.json`.
3. Las herramientas de tendencias y relaciones de tags producen archivos dentro de `tags_json/`.
4. `objective_view/app.py` permite seleccionar noticias y pedir una síntesis comparativa a un modelo mediante un contexto `Topic`; los resultados se guardan en `objective_view/analisis_historico.json`.
5. El frontend `elpanorama` consume desde GitHub `noticias_completas.json` y `trends_google&x.json`; su copia local de análisis se gestiona aparte.

## Contrato de noticias

El modelo de artículo se construye en `scraping/Utils/Article_Utils.py`. En general incluye identificador, medio, fecha, título, subtítulo, URL, autor, imagen, cuerpo y etiquetas; los scripts añaden `newspaper`, `scraped_at` y `hash`. Antes de modificarlo, comprueba consumidores y ejemplos de los JSON versionados. Conserva campos opcionales/manejo tolerante cuando un medio no los pueda extraer.

## Enriquecimiento y ranking de tags

`scraping/Newspapers/TagEnricher.py` normaliza tildes y caja, busca frases desde un índice cargado una vez por proceso y conserva una sola forma canónica por tag. Mantiene los tags explícitos del medio, filtra ruido y exige evidencia textual para inferir tags. El catálogo local usa frecuencia mínima 2; los tags genéricos y abreviaturas ambiguas requieren evidencia en varios campos. Los fragmentos cubiertos por una entidad más larga no se añaden por separado.

`trends_tags/analyze_news_tags.py` cuenta cada tag una vez por noticia, exige dos noticias para crear una relación y ordena tags relacionados por Jaccard con el soporte como desempate. `trends_tags/trends_scraper.py` cuenta noticias distintas y publica `ranking_score` y `ranking_factors`: cobertura 45%, confianza media 25%, diversidad de medios 15%, actualidad 10% y señal de Google/X 5%. La lista `tags` de cada noticia sigue siendo una lista de strings.

## Trabajo seguro y reproducible

- No afirmes que el análisis de un LLM es neutral, objetivo o un hecho verificado. Preséntalo como síntesis asistida y conserva enlaces/fuentes.
- No registres ni publiques claves, cookies, cabeceras privadas o datos sensibles. Mantén `objective_view/.env` local.
- Evita ejecutar scrapers completos durante cambios de documentación o lógica: pueden escribir sobre los JSON versionados y dependen de terceros.
- Las páginas de periódicos cambian con frecuencia; cuando un scraper falle, contrasta HTML/fixtures y limita el cambio a ese medio.
- Los JSON de `news_json/` y `tags_json/` son datos de aplicación, no archivos temporales.

## Más contexto

- [`objective_view/`](objective_view/): código del análisis asistido por IA.
- [`PROXIMOS_PASOS.md`](PROXIMOS_PASOS.md): prioridades recomendadas para este recolector y el frontend.
- [`elpanorama/AGENTS.md`](../elpanorama/AGENTS.md): instrucciones del frontend (si ambos repos están en carpetas hermanas).
