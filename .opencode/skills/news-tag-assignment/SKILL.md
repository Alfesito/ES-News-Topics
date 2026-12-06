---
name: News Tag Assignment
description: Contexto, reglas y pruebas para normalizar y asignar tags a noticias españolas
---

# Asignación de tags de noticias

## Alcance

Esta skill debe cargarse antes de modificar la asignación de tags, el
enriquecimiento de artículos o el análisis de relaciones entre tags.

El flujo de noticias está en este repositorio. Los scrapers de
`scraping/Newspapers/api_*.py` extraen los tags explícitos del medio y llaman a
`TagEnricher.enrich_tags(tags, title, subtitle, body)` por compatibilidad con
la firma histórica. El resultado debe ser una lista de strings compatible con
`scraping/Utils/Article_Utils.py` y con los lectores de `elpanorama`.

## Fuente de verdad de la normalización

- La implementación está en `scraping/Newspapers/TagEnricher.py`.
- `tags_json/tag_relations.json` se genera con `analyze_news_tags.py` y se usa
  para tendencias y análisis históricos.
- Las relaciones de `tag_relations.json` son coapariciones, no sinónimos, y no
  autorizan por sí solas a asignar un tag.
- En el MVP de scraping, `TagEnricher.enrich_tags` solo normaliza y filtra los
  tags explícitos. No consulta relaciones ni infiere etiquetas nuevas.
- Las pruebas no deben depender de una descarga de red.

## Contrato de normalización

1. Se comparan tags sin diferencias de caja, tildes, puntuación o espacios.
2. `eeuu` se normaliza como `EE. UU.`.
3. Las variantes equivalentes deben producir un único tag.
4. Se conserva la mejor representación visible disponible, preferentemente
   con tildes y capitalización correcta.
5. Se descartan tags de poco valor editorial, como newsletters, tags
   destacados, suscripciones, números aislados y placeholders como
   `General` o `Noticias`.
6. Los tags explícitos del periódico se conservan aunque no aparezcan en el
   catálogo histórico; se limpian y deduplican.
7. Si una noticia no trae tags, se conserva con una lista vacía.

## Límites del MVP

- No se infieren etiquetas a partir del título, subtítulo, cuerpo ni del
  catálogo de relaciones.
- Los cambios en el texto de una noticia no añaden tags por sí mismos.
- La infraestructura histórica de inferencia no forma parte del contrato del
  MVP y no debe ampliarse sin una especificación aprobada.
- Los tags no determinan la identidad ni el versionado de una noticia; solo el
  cuerpo y el subtítulo lo hacen.

## Integración de periódicos

Todos los scrapers de `scraping/Newspapers/api_*.py` deben:

1. Extraer sus tags originales.
2. Construir título, subtítulo y cuerpo antes de normalizar.
3. Llamar a `self.tag_enricher.enrich_tags(tags, title, subtitle, body)`.
4. Devolver el resultado en el campo `tags`.

No se debe dejar ningún scraper con una firma de tres argumentos. La prueba AST
de `tests/test_tag_enricher.py` verifica este contrato. El cuerpo se pasa por
compatibilidad, pero el MVP no lo usa para inferir etiquetas.

## Pruebas y validación

Ejecutar desde la raíz:

```bash
python3 -m unittest discover -s tests -v
```

Las pruebas deben ser deterministas y no hacer scraping ni llamadas HTTP.
Las pruebas de normalización del MVP no necesitan catálogo; si se conserva
`relations_path` en una prueba, debe apuntar a un fichero temporal y no a la
red.

No ejecutar una recolección completa para validar cambios: puede sobrescribir
los JSON versionados. Primero ejecutar las pruebas unitarias, revisar casos
representativos y usar fixtures locales. Si cambia el contrato de tags,
 revisar también `objective_view`, `trends_tags/trends_scraper.py`,
`trends_tags/analyze_news_tags.py` y los lectores de `elpanorama`.

No añadir claves, secretos o nuevos campos al esquema de artículos sin una
migración coordinada.
