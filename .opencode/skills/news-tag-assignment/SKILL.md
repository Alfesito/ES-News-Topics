---
name: News Tag Assignment
description: Contexto, reglas y pruebas para normalizar y asignar tags a noticias españolas
---

# Asignación de tags de noticias

## Alcance

Esta skill debe cargarse antes de modificar la asignación de tags, el
enriquecimiento de artículos o el análisis de relaciones entre tags.

El flujo de noticias está en este repositorio. Los scrapers de
`scraping/Newspapers/api_*.py` extraen tags del medio y deben llamar a
`TagEnricher.enrich_tags(tags, title, subtitle, body)`. El resultado debe ser
una lista de strings compatible con `scraping/Utils/Article_Utils.py` y con los lectores
de `elpanorama`.

## Fuente de verdad del enriquecimiento

- La implementación está en `scraping/Newspapers/TagEnricher.py`.
- `tags_json/tag_relations.json` se genera con `analyze_news_tags.py`.
- Las relaciones de `tag_relations.json` son coapariciones, no sinónimos.
- Por eso las relaciones sirven para construir candidatos frecuentes, pero no
  deben convertir automáticamente todos los tags relacionados en candidatos.
- El enriquecedor prioriza el fichero local y solo usa la URL remota como
  fallback. No se debe depender de una descarga de red en las pruebas.

## Contrato de normalización

1. Se comparan tags sin diferencias de caja, tildes, puntuación o espacios.
2. `eeuu` se normaliza como `EE. UU.`.
3. Las variantes equivalentes deben producir un único tag.
4. Se conserva la mejor representación visible disponible, preferentemente
   con tildes y capitalización correcta.
5. Se descartan tags de poco valor editorial, como newsletters, tags
   destacados, suscripciones, números aislados y placeholders como
   `General` o `Noticias`.
6. Los tags explícitos del periódico tienen prioridad, incluso si no aparecen
   en el catálogo inferible; no obstante, se limpian y deduplican.

## Inferencia textual

- El catálogo inferible solo usa tags con frecuencia mínima 2 cuando el JSON
  proporciona estadísticas.
- Se buscan frases completas por tokens; no se usan subcadenas parciales.
- Una frase larga oculta la coincidencia de su subfrase cuando ambas aparecen
  en el mismo texto. Por ejemplo, `Gobierno de España` prevalece sobre
  `España`.
- El título aporta la evidencia más fuerte; subtítulo y cuerpo aportan
  evidencia adicional.
- Los tags genéricos (`Política`, `España`, `Internacional`, etc.) requieren
  evidencia en al menos dos campos.
- Las abreviaturas de tres caracteres o menos requieren más de un campo,
  salvo las abreviaturas explícitamente permitidas como `ONU`, `IA`, `PP`,
  `PSOE`, `UE` y `OTAN`.
- Los tags inferidos están limitados para evitar que una noticia reciba todo
  el catálogo.

## Integración de periódicos

Todos los scrapers de `scraping/Newspapers/api_*.py` deben:

1. Extraer sus tags originales.
2. Construir título, subtítulo y cuerpo antes de enriquecer.
3. Llamar a `self.tag_enricher.enrich_tags(tags, title, subtitle, body)`.
4. Devolver `enriched_tags` en el campo `tags`.

No se debe dejar ningún scraper con una firma de tres argumentos ni devolver
los tags sin enriquecer. La prueba AST de
`tests/test_tag_enricher.py` verifica este contrato.

## Pruebas y validación

Ejecutar desde la raíz:

```bash
python3 -m unittest discover -s tests -v
```

Las pruebas deben ser deterministas y no hacer scraping ni llamadas HTTP.
Para probar vocabularios pequeños se debe usar un `tag_relations.json`
temporal mediante `relations_path`.

No ejecutar una recolección completa para validar cambios: puede sobrescribir
los JSON versionados. Primero ejecutar las pruebas unitarias, revisar casos
representativos y usar fixtures locales. Si cambia el contrato de tags,
 revisar también `objective_view`, `trends_tags/trends_scraper.py`,
`trends_tags/analyze_news_tags.py` y los lectores de `elpanorama`.

No añadir claves, secretos o nuevos campos al esquema de artículos sin una
migración coordinada.
