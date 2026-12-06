---
name: News Tag Assignment
description: Contexto, reglas y pruebas para normalizar y asignar tags a noticias españolas
---

# Asignación de tags de noticias

## Alcance

Esta skill debe cargarse antes de modificar la asignación de tags, el
enriquecimiento de artículos, tendencias o proximidad entre tags.

El flujo de noticias está en este repositorio. Scraping y tags están
**independientes**. Los scrapers de `scraping/Newspapers/api_*.py` solo extraen
tags explícitos del medio y no llaman a ninguna lógica de tags, no consultan
tendencias ni proximidad, no infieren y no analizan tendencias. La etapa `tags` consume
JSON scrapeado y produce salida enriquecida sin modificar campos no-tag. El
resultado mantiene `tags` como lista de strings compatible con
`scraping/Utils/Article_Utils.py` y con los lectores de `elpanorama`.

## Fuente de verdad

- Scraping unicamente obtiene información de las webs y persiste noticias base.
- `scrape-news` usa `scraper_cron.py`, el único orquestador de scraping.
- La lógica de tags vive fuera de `scraping`, en `tags/tag_mvp.py`.
- `specs/001-tags-mvp/spec.md` prevalece para tags. `specs/001-scraping-mvp`
  sigue vigente en lo no contradictorio; no silenciar conflictos.
- `tags_json/tendencias_tags.json` se genera con `python -m tags`, usando una
  única instantánea `noticias_24h.json` raw `main` por defecto; no hace scraping
  ni usa `noticias_completas`, y `peso_anterior=0` sin evidencia previa.
- No se genera `tags_json/tag_relations.json`; no existe `analyze_news_tags.py`
  ni `trends_tags/`.
- `python -m tags` puede requerir red para obtener la instantánea, pero no usa
  proveedores externos de tags; `--entrada` permite ruta local explícita.
- `tags.trends_scraper`, ejecutado con `python -m tags.trends_scraper` después
  de `python -m tags`, conserva `trends_google&x`, usa `tendencias_activas`, no
  recalcula `peso_actual`, y publica `proximos` dentro de `tendencias_tags`.
- Las relaciones `proximos` son coapariciones, no sinónimos, y no autorizan
  por sí solas asignar un tag. Proximidad no es evidencia suficiente.
- No existe `TagEnricher` dentro de `scraping`; no debe volver a insertarlo.
- Las pruebas no deben depender de una descarga de red.

## Contrato de normalización

1. Se comparan tags con Unicode válido NFC, `casefold`, sin tildes para clave,
   sin puntuación no editorial, sin espacios sobrantes ni caracteres invisibles.
2. No fundir puntuación editorial que cambia significado: `C` vs `C++`, `C#`,
   `.NET`, `R&D`, `COVID-19` vs `COVID-20`.
3. `eeuu`, `EE UU`, `EE. UU`, `EE. UU.` se normalizan como `EE. UU.`.
4. Variantes equivalentes producen un único tag; orden determinista.
5. Se conserva la mejor representación visible, preferentemente con tildes,
   capitalización correcta y puntuación editorial; no forzar minúsculas ni
   `unidecode` sobre tags.
6. Se descartan vacíos, puntuación-only, Unicode inválido, noise, placeholders,
   palabras funcionales (`Como`, `Cómo`, `Sobre`, `De`, artículos,
   preposiciones, conjunciones...), números aislados, newsletters, suscripciones,
   promocionados/destacados, duplicados normalizados, `General`, `Noticias`.
7. Tags explícitos válidos se conservan aunque no estén en diccionario; no se
   pierden por inferidos; no se traducen.
8. Noticia sin tags se conserva; si no hay tag válido ni inferencia, `tags=[]`.
9. No añadir campos; no renombrar; `subtitle`, no `subtitles`; `scraped_at`, no
   `scrapped_at`; `image` intacto; `tags` lista de strings.
10. No cambio de identidad/versionado por tags; no `hash` por tags.

## MVP `001-tags-mvp`

- Scraping no infiere. La etapa `tags` puede inferencia conservadora desde
  diccionario de 24 h solo si tag existe no-ruido y hay match normalizado claro
  en título/subtítulo; `body` se preserva pero no se usa como evidencia; no
  substring, no negado/citado/código/URL, no fuzzy, no sinónimo, no semántica,
  no peso extra, no proximidad, no tag fuera diccionario, no scoring adicional.
- Eficiencia sin alterar semántica: misma instantánea/orden/`t_ref` produce
  misma salida; no duplicados, noise, versiones, inferidos, scoring nuevo,
  truncados, re-enriquecimiento en cascada, reprocesamiento histórico ni
  contaminación; `body` no aporta evidencia.
- Diccionario 24 h snapshot inicial `t_ref`; `(t-24h,t]` y `(t-48h,t-24h]`;
  `date` UTC; no `scraped_at` fallback; inválida/ausente/futura excluida.
- Peso actual/anterior = noticias distintas; no contar inferidos, noise,
  duplicados ni versiones; `peso_anterior=0`; variación `peso_actual-peso_anterior`;
  subida/bajada/estable; bajada a cero; 0/0 no activa.
- Noticia distinta por URL canónica o `id`; latest confirmed; no identidad no
  cuenta; periódico normalizado; no aliases.
- Tags próximos: co-ocurrencia misma noticia, ≥9 periódicos distintos, solo
  explícitos no-ruido, no self, reciproco, no sinónimo, no inferencia.
- Salidas separadas `noticias_enriquecidas`, `diccionario`, `tendencias_activas`,
  `traza`, `noticias_mas_importantes`, `trazabilidad`, `avisos`, `errores`; no
  añadir a noticia.
- No reprocesamiento histórico; no migración; no partial update; preservar
  anterior; no datos no confirmados; errores aislados; determinismo; no concurrencia
  duplicada; no reintento acumulativo.
- No noise/catálogo usado como evidencia inferida; no contar inferidos.

## Integración de periódicos

Todos los scrapers `scraping/Newspapers/api_*.py` deben:

1. Extraer tags originales explícitos, sin `.lower()`, sin `unidecode`, sin
   noise artificial `General`.
2. Construir título, subtítulo y cuerpo antes de la etapa de tags.
3. No llamar `enrich_tags`.
4. No volver a scrapear para tags.
5. Devolver tags explícitos en `tags`; final etapa `tags` devuelve `tags`.
6. No modificar campos no-tag por tags.

Prueba AST `tests/test_tag_separation.py` verifica no `enrich_tags`, no
`TagEnricher`, `'tags': tags`, no `enriched_tags`. `tests/test_tag_mvp.py`
cubre normalización, noise, matching, inferencia, diccionario, proximidad,
tendencias, idempotencia, errores, conservación y no contaminación.

## Pruebas y validación

Ejecutar desde la raíz:

```bash
python3 -m unittest discover -s tests -v
python3 -m compileall -q scraping tags tests
git diff --check
```

Pruebas deterministas locales sin scraping, HTTP, APIs externas ni proveedores
LLM. No ejecutar recolección completa para validar; no sobrescribir JSON
versionados. Si cambia contrato de tags, revisar `tags/trends_scraper.py`, lectores
`elpanorama`, workflows `scrape-news`, `tags`, `trends`, spec `001-tags-mvp`, y
esta skill + tests.

No añadir claves, secretos o nuevos campos sin migración coordinada.
