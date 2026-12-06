# Instrucciones para agentes de código

## 1. Propósito y prioridad

Este repositorio extrae noticias españolas, calcula tendencias y relaciones
entre tags.
El frontend `elpanorama` es otro repositorio y consume los JSON publicados.

Antes de cambiar código:

1. Lee `docs/constitution.md`.
2. Lee esta guía y la implementación actual.
3. Lee la especificación aplicable en `specs/`.
4. Comprueba los consumidores del archivo o contrato que vas a modificar.

Si una petición contradice la constitución, los contratos de datos o estas
reglas, detente y pide confirmación explícita.

## 2. Especificaciones y decisiones

- `specs/` contiene el comportamiento esperado del producto: qué debe hacer y
  por qué.
- `specs/001-scraping-mvp/spec.md` define el MVP de scraping y es la referencia para
  cualquier cambio funcional en esa área.
- Las especificaciones no deben incluir stack, arquitectura, nombres de
  archivos ni detalles de implementación; esas decisiones pertenecen al plan.
- La implementación debe cumplir la especificación aprobada. Si la
  especificación y el código actual difieren, no inventes una solución:
  documenta la diferencia y pide confirmación cuando el cambio afecte al
  contrato o al alcance.
- Las especificaciones se mantienen separadas de las carpetas de
  implementación. No las muevas a `scraping/` ni `trends_tags/`.

## 3. Mapa y límites del proyecto

```text
scraping/       extracción de artículos y enriquecimiento de tags
trends_tags/    tendencias, ranking y relaciones entre tags
news_json/      noticias persistidas y versionadas
tags_json/      tendencias y relaciones persistidas y versionadas
tests/          pruebas deterministas sin red
```

### Scraping

- `scraping/Newspapers/api_*.py`: un scraper por periódico.
- `scraping/Scraper/Base_Scraper.py`: comportamiento común.
- `scraping/Http_Client/`: transporte HTTP.
- `scraping/Utils/`: fechas, texto, imágenes, IDs y artículos.
- `scraping/scraper_cron.py`: único orquestador de scraping; solo extrae
  información de las webs y persiste noticias base, sin lógica de tags.
- Para el MVP definido en `specs/001-scraping-mvp/spec.md`, ABC queda fuera de alcance y
  su corrección se considera trabajo futuro.

El orquestador escribe `news_json/noticias_completas.json` y
`news_json/noticias_24h.json`. No lo ejecutes durante una validación normal.

### Tendencias y tags

- `tags/` contiene la lógica independiente de tags `001-tags-mvp`; consume JSON
  scrapeado y produce `noticias_enriquecidas.json`, diccionario 24 h y tendencias.
- `trends_tags/trends_scraper.py` genera `tags_json/trends_google&x.json`.
- `trends_tags/analyze_news_tags.py` genera `tags_json/tag_relations.json`.
- Las relaciones de tags son coapariciones, no sinónimos.
- `tag_relations.json` sirve como fuente estadística/catálogo para tendencias,
  pero una relación no autoriza por sí sola a asignar un tag.

Scraping, tags y tendencias no deben importar Streamlit.

## 4. Contrato de datos

El artículo se crea en `scraping/Utils/Article_Utils.py` y contiene, como
mínimo: `id`, `newspaper`, `date`, `tags`, `title`, `subtitle`, `url`,
`author`, `image` y `body`. Los orquestadores añaden `hash` y `scraped_at`.

- `tags` es siempre una lista de strings.
- `subtitle` es el nombre actual; no cambiarlo unilateralmente a `subtitles`.
- `image` es actualmente `{ "url": "...", "credits": "..." }`.
- No añadir, eliminar o renombrar campos sin revisar `elpanorama` y los JSON.
- El productor y el frontend tienen una diferencia conocida en `subtitle` /
  `subtitles` e `image`; cualquier corrección requiere migración compatible.
- Preserva datos existentes salvo que la petición solicite modificarlos.

## 5. Reglas de tags

- Todos los scrapers deben conservar las etiquetas explícitas del periódico;
  no normalizar/filtrar tags ni inferir dentro del scraper.
- Scraping y tags están separados. La etapa `tags` aplica `001-tags-mvp`.
- Para el MVP de scraping, la salida scrapeada no usa inferencia; la inferencia
  conservadora solo existe en la etapa independiente `tags`.
- `specs/001-tags-mvp/spec.md` prevalece para tags; `001-scraping-mvp` sigue
  vigente en lo no contradictorio; no silenciar conflictos.
- Los tags de ruido, newsletters, placeholders y duplicados normalizados se
  descartan.
- Los cambios de reglas deben actualizar
  `.opencode/skills/news-tag-assignment/SKILL.md` y sus pruebas.

## 6. Comandos y validación

Ejecuta desde la raíz:

```bash
python3 -m unittest discover -s tests -v
python3 -m compileall -q scraping tags trends_tags tests
python3 -m scraping.scraper_cron            # solo con autorización
python3 -m tags                            # lee JSON scrapeado, no hace scraping
python3 trends_tags/trends_scraper.py      # requiere red
python3 trends_tags/analyze_news_tags.py   # puede escribir tags_json
```

Las pruebas deben ser deterministas, locales y sin llamadas a periódicos,
GitHub, Playwright ni proveedores LLM. Usa fixtures y datos temporales.
No hagas una recolección completa para validar código: sobrescribe JSON
versionados y depende de servicios externos.

## 7. Seguridad, idioma y estilo

- No añadas claves a código, prompts, logs o JSON.
- Escribe código, nombres públicos, documentación, logs y errores en español.
- Usa timeouts, errores explícitos y aislamiento por periódico o fuente.
- Mantén el stack mínimo y separa lógica de interfaz.
- Tras cada cambio ejecuta tests, revisa `git diff --check` y resume los
  archivos modificados; no ejecutes comandos destructivos amplios.
