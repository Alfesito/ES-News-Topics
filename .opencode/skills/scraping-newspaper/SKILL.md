---
name: Scraping de periódicos
description: Facilita analizar una web de periódico español y añadir o corregir un scraper para periódicos futuros siguiendo el contrato de scraping, selectores HTML, extracción robusta, pruebas locales sin red y registro en scraper_cron.
---

# Skill: scraping-newspaper

## Alcance

Usar cuando se quiera añadir un periódico nuevo, reparar un adaptador
`scraping/Newspapers/api_*.py`, analizar una web de noticias o crear pruebas para
una fuente. No usar para procesar tags, tendencias, ranking, diccionario,
proximidad ni enriquecimiento; esas partes viven fuera del scraping.

El idioma de código, documentación, logs y errores es español. No añadir
dependencias, servicios, capas ni campos para adaptadores de periódicos; la
salida TOON adicional `noticias_24h.toon`, ya integrada, usa `toon-format`.
No registrar secretos, cookies, cabeceras privadas ni contenido sensible.

## Requisitos iniciales

1. Leer `docs/constitution.md`, `AGENTS.md`, `specs/001-scraping-mvp/spec.md`
   y la implementación actual.
2. Leer `scraping/Scraper/Base_Scraper.py`, `scraping/Utils/Article_Utils.py`,
   `scraping/scraper_cron.py` y uno o dos adaptadores análogos.
3. Comprobar consumidores del contrato `news_json` antes de cambiar nada.
4. No ejecutar scraping real ni sobrescribir JSON versionado para validar.
5. Si la petición exige renombrar, añadir, eliminar o migrar campos, o cambiar
   tipos, detenerse y pedir confirmación explícita.

## Contrato de noticia

Cada artículo contiene como mínimo:

```text
id
newspaper
date
tags
title
subtitle
url
author
image
body
```

Los orquestadores añaden:

```text
hash
scraped_at
```

Condiciones:

- `tags` es lista de strings con etiquetas explícitas originales.
- No `.lower()`, `.casefold()`, `.strip()`, `.rstrip()`, `.strip(...)`,
  `unidecode`, traducción, corrección ortográfica, normalización, filtrado,
  deduplicación ni inferencia sobre `tags`.
- No usar `subtitles`; usar `subtitle`.
- `image` es `{ "url": "...", "credits": "..." }`.
- `scraped_at`, no `scrapped_at`.
- No usar `body` para inferir o filtrar etiquetas.
- `subtitle`, `image`, `body`, `tags`, `author`, `title`, `date`, `url`, `id`,
  `newspaper`, `hash`, `scraped_at`, metadatos no relacionados no se alteran
  salvo que sea el campo que se está extrayendo.
- `data/noticias_24h.toon` es una salida derivada TOON sin pérdida de la misma
  lista que `data/noticias_24h.json`; no es una entrada del scraper, no se
  normaliza su contenido y no se cambia `subtitle`, `image` ni `tags`. Cada
  actualización de `noticias_24h` regenera `.toon`; `noticias_72h` no genera
  `.toon`. El JSON sigue siendo canónico.
- No añadir noise artificial `General`, `Noticias`, ni otra etiqueta inventada.

## Conservar tildes y tipografía española

No convertir a ASCII. Preservar:

```text
á é í ó ú Á É Í Ó Ú
ñ Ñ ü Ü
¿ ¡
« »
“ ”
‘ ’
— –
…
```

También preservar mayúsculas, minúsculas, puntuación editorial, comillas,
acentos, signos diacríticos y Unicode original. No aplicar `unidecode`.
Se puede aplicar Unicode NFC, recorte de bordes y colapso de espacios a texto
narrativo si es necesario; **no** aplicarlo a `tags`. No usar `.lower()` para
"limpiar" etiquetas. No quitar `.rstrip('.')`, `.strip`, `.lower`, `unidecode`
ni puntuación original de etiquetas.

## Adaptador mínimo

Crear `scraping/Newspapers/api_<periodico>.py`, con nombres públicos en español
salvo patrones existentes. Reutilizar `NewsScraperBase`.

Métodos a implementar:

```python
class PeriodicoScraper(NewsScraperBase):
    def __init__(self):
        super().__init__("Nombre del periódico")

    def _scrape_list_articles(self, soup, base_url):
        # Devuelve lista de artículos del contrato común.
        ...

    def _scrape_article_details(self, soup):
        # Devuelve title, subtitle, author, body, tags, image, ...
        ...
```

Usar `self.article.create_ordered_article(...)` o el patrón de adaptadores
existentes. No reimplementar normalización global si `Base_Scraper` ya la
proporciona.

### Entradas y paginación

- Identificar URLs canónicas de noticias, no URLs de sección, autor, categoría,
  vídeo, podcast, publicidad ni enlaces relacionados.
- URLs relativas: `urljoin(base_url, enlace)`.
- Convertir `href=""`, `href="#"`, `javascript:`, `mailto:` en descartes
  controlados.
- No incluir duplicados accidentales si la fuente los muestra repetidos; no
  fusionar versiones silenciosamente.
- No descartar noticia por tags ausentes, tags malformados, noise, duplicados,
  inferencia imposible o tags vacíos.
- No descartar noticia por `body`/`subtitle` ausentes si la fuente no los trae.
- Si hay paginación, procesar todas las respuestas accesibles sin reintentos
  automáticos; no inventar páginas.
- No truncar tags. No truncar contenido salvo requisito explícito aprobado.
- No contar sección, categoría, miga de navegación, autor, periódico,
  etiqueta promocional ni texto arbitrario como tag explícito.

### Selectores HTML

Antes de escribir selectores, inspeccionar HTML real o fixture real; no
inventar clases. Guardar HTML mínimo local como fixture. Registrar variantes si
son necesarias con fallbacks seguros.

Campos a localizar por periódico:

- título principal `h1` o clase específica
- subtítulo / bajada
- cuerpo / párrafos de artículo
- autor / redacción
- fecha de publicación UTC o convertible
- imagen principal + `og:image` fallback + `alt`
- créditos / `figcaption`
- etiquetas explícitas `article:tag`, `.tags`, `.etiquetas`, `ul.tags`,
  `.voc-topics`, clase específica, o equivalente real
- paginación, si existe

No tratar `article:section`, `article:category`, `og:type`, `keywords` si no son
etiquetas explícitas del periódico, `author`, `newspaper`, breadcrumbs,
related links ni metadatos arbitrarios como `tags`.

### Campos

- `title`: título real sin inventar.
- `subtitle`: bajada real o `""`.
- `body`: cuerpo real o `""`.
- `author`: autor real, `Redacción` solo si es fallback del periódico o patrón
  existente, no inventar nombre.
- `date`: fecha UTC si es convertible; no inventar. Usar `DateUtils` cuando
  corresponda.
- `id`: identificador existente; preferir `IDUtils.generate_id_from_url(url)`
  si no hay id del periódico.
- `url`: URL canónica obligatoria.
- `newspaper`: nombre del periódico consistente con `SCRAPERS`.
- `tags`: lista de strings originales; `[]` si no hay.
- `image`: `{"url": ..., "credits": ...}`; `{"url": "", "credits": ""}` si no hay.

## Registro en `scraper_cron`

Añadir a `SCRAPERS`:

```python
"Nombre del periódico": PeriodicoScraper,
```

Añadir a `URLS` el mismo nombre con secciones reales:

```python
"Nombre del periódico": [
    "https://www.ejemplo.es",
],
```

- El nombre de `SCRAPERS`, `URLS`, `name`, `newspaper`, tests y spec debe ser
  consistente.
- No añadir `ABC`-style exclusion si la fuente está incluida.
- No cambiar otras fuentes.
- Aislar errores por periódico y por URL; una fuente fallida no impide las
  demás.
- Timeouts, errores explícitos, no secretos, no red en tests.

## Tests obligatorios

Crear `tests/test_<periodico>.py`. Usar `unittest`, fixtures locales,
directorios temporales y `get_page` inyectado o `scrape_article_details`
inyectado. No `requests`, Playwright, red, APIs externas, LLM ni scraping real.

Fixtures recomendadas:

```text
tests/fixtures/newspapers/<periodico>_lista.html
tests/fixtures/newspapers/<periodico>_articulo.html
```

Cubrir:

1. lista: al menos dos noticias, URLs correctas, no URLs relacionadas.
2. artículo completo: `title`, `subtitle`, `body`, `author`, `date`, `tags`,
   `image`.
3. artículo con campos opcionales ausentes: no romper; `tags=[]`, imagen
   compatible. Si falta algún campo esencial (`url`, `title`, `subtitle`,
   `body`, `author`) o `body` no es accesible, `scrape_all` no lo persiste.
4. `tags` original conservado sin `.lower`, `.strip`, `.rstrip`, `unidecode`,
   normalización, filtrado, deduplicación, inferencia, traducción.
5. tildes y tipografía española: `áéíóú`, `ñ`, `ü`, `¿¡`, `«»`, `“”`, `‘’`,
   `—`, `–`, `…`, mayúsculas, puntuación.
6. contrato: campos, tipos, `subtitle`, `image`, no `subtitles`, no `scrapped_at`.
7. URL relativa → `urljoin`; URL inválida/no noticia → no contaminar.
8. fallo HTML cambiante o respuesta vacía: no romper otras noticias.
9. paginación si aplica.
10. no categorías, autores, periódico, noise, promocionales ni relacionados
    como `tags`.
11. `body` no se usa como evidencia de etiquetas.
12. no se infiere nada.
13. no se llama procesamiento externo de tags.
14. no se registra contenido sensible.

Patrón para lista con `_scrape_list_articles`:

```python
scraper = PeriodicoScraper()
scraper.scrape_article_details = lambda link: detalles.copy()
noticias = scraper._scrape_list_articles(
    BeautifulSoup(html_lista, "html.parser"),
    "https://www.ejemplo.es/",
)
```

Patrón para artículo:

```python
detalles = scraper._scrape_article_details(
    BeautifulSoup(html_articulo, "html.parser")
)
```

También probar integración mínima `scrape_list_page` con `get_page` inyectado,
no scraping real.

## Validación

Desde la raíz, con dependencias instaladas y sin ejecutar scraping real:

```bash
python3 -m unittest discover -s tests -v
python3 -m compileall -q scraping tests
git diff --check
```

Comando de scraping real `python3 -m scraping.scraper_cron` solo con autorización
explícita; no usarlo para validar. No sobrescribir `news_json`. No hacer push
salvo que el usuario lo pida.

## Checklist final

- [ ] Spec/plan actualizados si cambia comportamiento aprobado.
- [ ] Contrato intacto.
- [ ] Scraping solo extrae; no procesamiento adicional.
- [ ] `noticias_24h.json` + `noticias_24h.toon` sincronizados si se actualiza
      `noticias_24h`; `.toon` round-trip sin pérdida; `noticias_72h` intacto.
- [ ] `tags` original, lista de strings.
- [ ] Tildes + tipografía española.
- [ ] No `unidecode`, no conversión ASCII, no `.lower`, no `.strip`, no
      `.rstrip` sobre etiquetas.
- [ ] `SCRAPERS` + `URLS` registrados.
- [ ] Fixtures locales + tests deterministas sin red.
- [ ] `python3 -m unittest discover -s tests -v`.
- [ ] `python3 -m compileall -q scraping tests`.
- [ ] `git diff --check`.
- [ ] Resumen de archivos modificados.
