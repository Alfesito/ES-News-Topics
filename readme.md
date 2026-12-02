# ES-News-Topics

Recolector y procesador de noticias de medios españoles. Genera JSON de noticias y tendencias que consume el frontend [El Panorama](https://alfesito.github.io/El-Panorama/). Incluye además una interfaz Streamlit para comparar cobertura y generar análisis asistidos por IA.

## Componentes

- `Newspapers/`: scrapers específicos por medio y enriquecimiento de etiquetas.
- `Scraper/`, `Http_Client/`, `Utils/`: infraestructura compartida de extracción, HTTP y normalización.
- `scraper_cron_lv1.py` y `scraper_cron_lv2.py`: scrapers de grupos distintos de medios; ambos actualizan los JSON de noticias. Revisa sus listas `SCRAPERS` antes de cambiar cobertura.
- `trends_scraper.py`: recoge tendencias y genera `tags_json/trends_google&x.json`.
- `analyze_news_tags.py`: calcula relaciones entre etiquetas.
- `Objective View/`: UI Streamlit y clientes/modelos para análisis asistido por Groq o Gemini.
- `news_json/`, `tags_json/`: datos JSON versionados que sirven de salida y fuente para el frontend.
- `news_api_app.py` y `Flask_App/`: prototipos de API Flask; el frontend actual lee JSON estáticos de GitHub, no esta API.

## Puesta en marcha

Requiere Python compatible con las dependencias del repositorio. Desde la raíz:

```bash
python -m venv .venv
source .venv/bin/activate  # Windows: .venv\Scripts\activate
pip install -r requirements.txt
```

Los scrapers pueden necesitar acceso a Internet y dependen de la estructura cambiante de cada periódico. Ejecuta los scripts desde la raíz porque usan rutas relativas.

```bash
python scraper_cron_lv1.py
python scraper_cron_lv2.py
python trends_scraper.py
python analyze_news_tags.py
```

Para la interfaz de análisis, configura `GROQ_API_KEY` en un `.env` local (no lo subas) e instala sus dependencias si hace falta:

```bash
pip install -r "Objective View/requirements.txt"
streamlit run "Objective View/app.py"
```

`Objective View/utils_groq.py` puede exigir la clave Groq al importarse. `utils_gemini.py` es una ruta alternativa; comprueba su configuración y dependencias antes de usarla.

## Flujo de datos

1. Los scrapers de `scraper_cron_lv1.py` y `scraper_cron_lv2.py` extraen, normalizan y enriquecen noticias.
2. Los scripts actualizan `news_json/noticias_completas.json` (ventana histórica de siete días) y `news_json/noticias_24h.json`.
3. Las herramientas de tendencias y relaciones de tags producen archivos dentro de `tags_json/`.
4. `Objective View/app.py` permite seleccionar noticias y pedir una síntesis comparativa a un modelo; los resultados se guardan en `Objective View/analisis_historico.json`.
5. El frontend `elpanorama` consume desde GitHub `noticias_completas.json` y `trends_google&x.json`; su copia local de análisis se gestiona aparte.

## Contrato de noticias

El modelo de artículo se construye en `Utils/Article_Utils.py`. En general incluye identificador, medio, fecha, título, subtítulo, URL, autor, imagen, cuerpo y etiquetas; los scripts añaden `newspaper`, `scraped_at` y `hash`. Antes de modificarlo, comprueba consumidores y ejemplos de los JSON versionados. Conserva campos opcionales/manejo tolerante cuando un medio no los pueda extraer.

## Enriquecimiento y ranking de tags

`Newspapers/TagEnricher.py` normaliza tildes y caja, busca frases desde un índice cargado una vez por proceso y conserva una sola forma canónica por tag. Mantiene los tags explícitos del medio y ordena las sugerencias con estos puntos iniciales: tag del medio +35, título +30, subtítulo +18, cuerpo +8 y coincidencia con el vocabulario +10. Los tags genéricos reciben −25; los términos cortos ambiguos, −20. Las sugerencias necesitan 30 puntos. Los fragmentos cubiertos por una entidad más larga no se añaden por separado.

`analyze_news_tags.py` cuenta cada tag una vez por noticia, exige dos noticias para crear una relación y ordena tags relacionados por Jaccard con el soporte como desempate. `trends_scraper.py` cuenta noticias distintas y publica `ranking_score` y `ranking_factors`: cobertura 45%, confianza media 25%, diversidad de medios 15%, actualidad 10% y señal de Google/X 5%. La lista `tags` de cada noticia sigue siendo una lista de strings.

## Trabajo seguro y reproducible

- No afirmes que el análisis de un LLM es neutral, objetivo o un hecho verificado. Preséntalo como síntesis asistida y conserva enlaces/fuentes.
- No registres ni publiques claves, cookies, cabeceras privadas o datos sensibles. Mantén `.env` local.
- Evita ejecutar scrapers completos durante cambios de documentación o lógica: pueden escribir sobre los JSON versionados y dependen de terceros.
- Las páginas de periódicos cambian con frecuencia; cuando un scraper falle, contrasta HTML/fixtures y limita el cambio a ese medio.
- Los JSON de `news_json/` y `tags_json/` son datos de aplicación, no archivos temporales.

## Más contexto

- [`Objective View/`](Objective%20View/): código del análisis asistido por IA.
- [`PROXIMOS_PASOS.md`](PROXIMOS_PASOS.md): prioridades recomendadas para este recolector y el frontend.
- [`elpanorama/AGENTS.md`](../elpanorama/AGENTS.md): instrucciones del frontend (si ambos repos están en carpetas hermanas).
