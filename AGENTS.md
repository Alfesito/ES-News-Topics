# Instrucciones para agentes de código

## 1. Propósito y prioridad

Este repositorio extrae noticias españolas, calcula tendencias y relaciones
entre tags, y permite generar síntesis comparativas asistidas por Groq.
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
  implementación. No las muevas a `scraping/`, `trends_tags/` u
  `objective_view/`.

## 3. Mapa y límites del proyecto

```text
scraping/       extracción de artículos y enriquecimiento de tags
trends_tags/    tendencias, ranking y relaciones entre tags
objective_view/ UI Streamlit, Groq y contexto Topic
news_json/      noticias persistidas y versionadas
tags_json/      tendencias y relaciones persistidas y versionadas
tests/          pruebas deterministas sin red
```

### Scraping

- `scraping/Newspapers/api_*.py`: un scraper por periódico.
- `scraping/Scraper/Base_Scraper.py`: comportamiento común.
- `scraping/Http_Client/`: transporte HTTP.
- `scraping/Utils/`: fechas, texto, imágenes, IDs y artículos.
- `scraping/Newspapers/TagEnricher.py`: normalización, filtrado e inferencia
  determinista de tags.
- `scraping/scraper_cron_lv1.py`: El Diario, El País, La Razón, Público,
  El Español y La Voz de Galicia.
- `scraping/scraper_cron_lv2.py`: ABC, El Mundo, La Vanguardia y 20 Minutos.
- Para el MVP definido en `specs/001-scraping-mvp/spec.md`, ABC queda fuera de alcance y
  su corrección se considera trabajo futuro.

Los dos orquestadores escriben `news_json/noticias_completas.json` y
`news_json/noticias_24h.json`. No los ejecutes durante una validación normal.

### Tendencias y tags

- `trends_tags/trends_scraper.py` genera `tags_json/trends_google&x.json`.
- `trends_tags/analyze_news_tags.py` genera `tags_json/tag_relations.json`.
- Las relaciones de tags son coapariciones, no sinónimos.
- `tag_relations.json` sirve como fuente estadística/catálogo del
  `TagEnricher`, pero una relación no autoriza por sí sola a asignar un tag.

### Objective View

- `objective_view/app.py` contiene la interfaz Streamlit.
- `objective_view/utils_groq.py` contiene carga, filtrado, estadísticas,
  prompt, llamada a Groq y persistencia del histórico.
- `objective_view/visualization_utils.py` contiene solo visualización.
- `objective_view/topic.py` define `Topic`, que agrupa título, tags, artículos,
  fuentes derivadas, prompt y resultado.
- `objective_view/analisis_historico.json` es persistencia local del histórico.

Scraping y tendencias no deben importar Streamlit. Objective View no debe
scrapear ni modificar directamente la lógica de extracción.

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

- Todos los scrapers deben conservar las etiquetas explícitas del periódico
  después de normalizarlas y filtrarlas.
- Para el MVP de scraping, la normalización de etiquetas es obligatoria y la
  inferencia de etiquetas nuevas no forma parte del contrato funcional.
- La lógica histórica de inferencia, si existe en la implementación, no debe
  ampliarse ni convertirse en requisito del MVP sin una especificación
  aprobada.
- Los tags de ruido, newsletters, placeholders y duplicados normalizados se
  descartan.
- Los cambios de reglas deben actualizar
  `.opencode/skills/news-tag-assignment/SKILL.md` y sus pruebas.

## 6. Comandos y validación

Ejecuta desde la raíz:

```bash
python3 -m unittest discover -s tests -v
python3 -m compileall -q scraping trends_tags objective_view tests
python3 scraping/scraper_cron_lv1.py       # solo con autorización
python3 scraping/scraper_cron_lv2.py       # solo con autorización
python3 trends_tags/trends_scraper.py      # requiere red
python3 trends_tags/analyze_news_tags.py   # puede escribir tags_json
streamlit run objective_view/app.py        # requiere objective_view/.env
```

Las pruebas deben ser deterministas, locales y sin llamadas a periódicos,
GitHub, Playwright ni proveedores LLM. Usa fixtures y `relations_path` temporal.
No hagas una recolección completa para validar código: sobrescribe JSON
versionados y depende de servicios externos.

## 7. Seguridad, idioma y estilo

- No leas, muestres, registres ni confirmes secretos de `objective_view/.env`.
- No añadas claves a código, prompts, logs o JSON.
- Escribe código, nombres públicos, documentación, logs y errores en español.
- Presenta las salidas de Groq como análisis o síntesis asistidos, nunca como
  objetividad garantizada ni como hechos no presentes en las fuentes.
- Usa timeouts, errores explícitos y aislamiento por periódico o fuente.
- Mantén el stack mínimo y separa lógica de interfaz.
- Tras cada cambio ejecuta tests, revisa `git diff --check` y resume los
  archivos modificados; no ejecutes comandos destructivos amplios.
