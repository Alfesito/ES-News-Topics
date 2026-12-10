# ES-News-Scraping

Recolector de noticias de medios españoles. Extrae información estructurada y
persiste JSON versionado, además de una salida TOON derivada para
`noticias_24h`. No añade análisis ni procesamiento; el contrato incluye una
lista `tags` de strings con las etiquetas originales, sin inferencia ni
normalización en el scraper.

El frontend [El Panorama](https://alfesito.github.io/El-Panorama/) u otros
consumidores leen los JSON publicados. El procesamiento posterior vive en otro
repositorio.

## Componentes

- `scraping/`: scrapers específicos e infraestructura HTTP; solo extrae
  información de las webs.
- `scraping/scraper_cron.py`: único orquestador de scraping; actualiza las
  salidas de noticias base.
- `scraping/Utils/Article_Utils.py`: construcción del artículo con contrato
  compatible.
- `data/`: datos JSON versionados y salida TOON adicional; el JSON es canónico.

## Puesta en marcha

Requiere Python compatible con las dependencias del repositorio. Desde la raíz:

```bash
python -m venv .venv
source .venv/bin/activate  # Windows: .venv\Scripts\activate
pip install -r requirements.txt
```

Los scrapers pueden necesitar acceso a Internet y dependen de la estructura
cambiante de cada periódico. Ejecuta los scripts desde la raíz porque usan
rutas relativas.

```bash
python -m scraping.scraper_cron
```

## Flujo de datos

1. `scraping/scraper_cron.py` extrae noticias sin procesamiento adicional.
2. El scraping actualiza `data/noticias_24h.json`, histórico activo
   de 24 horas, y `data/noticias_24h.toon`, representación TOON sin pérdida
   de la misma lista. `.toon` se regenera cada vez que se actualiza
   `noticias_24h`. El formato TOON no cambia campos, tipos ni contenido;
   `noticias_24h.json` permanece canónico.
3. El scraping actualiza `data/noticias_72h.json`, selección independiente
   de noticias detectadas en las últimas 72 horas. No se crea
   `noticias_72h.toon`.
4. No se generan salidas de diagnóstico, tendencias, ni archivos de relaciones.

## Contrato de noticias

El modelo de artículo incluye `id`, `newspaper`, `date`, `tags`, `title`,
`subtitle`, `url`, `author`, `image`, `body`, `scraped_at` y `hash`.

- `tags` sigue siendo lista de strings; no se renombran, añaden, eliminan ni
  migran campos.
- `tags` conserva etiquetas explícitas originales; no se normalizan, filtran,
  deduplican, infieren ni traducen en scraping.
- `subtitle`, no `subtitles`.
- `image` conserva forma actual `{ "url": "...", "credits": "..." }`.
- `scraped_at`, no `scrapped_at`.
- `hash`, identidad, versionado y campos no relacionados no cambian.
- `data/noticias_24h.toon` usa **TOON** con encoding UTF-8. La verificación es
  `toon_format.loads(toon_texto) == json_cargado`, conservando lista, objetos,
  strings, espacios, saltos de línea, Unicode, `tags`, `subtitle`, `image` y
  todos los metadatos. No se añaden, eliminan ni renombran campos.

## Trabajo seguro y reproducible

- No registres ni publiques claves, cookies, cabeceras privadas ni datos
  sensibles.
- Evita ejecutar scrapers completos durante cambios de documentación o lógica:
  pueden escribir sobre los JSON versionados y dependen de terceros.
- Las páginas de periódicos cambian con frecuencia; cuando un scraper falle,
  contrasta HTML/fixtures y limita el cambio a ese medio.
- Los JSON de `data/` son datos de aplicación, no archivos temporales.
- Las pruebas locales son deterministas y sin red.

```bash
python3 -m unittest discover -s tests -v
python3 -m compileall -q scraping tests
git diff --check
```

## Más contexto

- `docs/constitution.md`
- `specs/001-scraping-mvp/spec.md`
- `AGENTS.md`
- `.opencode/skills/scraping-newspaper/SKILL.md`: skill para analizar webs de
  periódicos y añadir scrapers para periódicos futuros.
- [`elpanorama/AGENTS.md`](../elpanorama/AGENTS.md): instrucciones del frontend
  (si ambos repos están en carpetas hermanas).
