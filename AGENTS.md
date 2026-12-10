# Instrucciones para agentes de código

## 1. Propósito y prioridad

Este repositorio extrae noticias españolas y persiste JSON con el contrato
actual. El frontend `elpanorama` es otro repositorio y consume los JSON
publicados.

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
- `specs/001-scraping-mvp/spec.md` define el MVP de scraping y es la referencia
  para cualquier cambio funcional en esa área.
- Las especificaciones no deben incluir stack, arquitectura, nombres de
  archivos ni detalles de implementación; esas decisiones pertenecen al plan.
- La implementación debe cumplir la especificación aprobada. Si la
  especificación y el código actual difieren, no inventes una solución:
  documenta la diferencia y pide confirmación cuando el cambio afecte al
  contrato o al alcance.
- Las especificaciones se mantienen separadas de las carpetas de
  implementación. No las muevas a `scraping/`.

## 3. Mapa y límites del proyecto

```text
scraping/       extracción de artículos
data/         noticias persistidas y versionadas
tests/          pruebas deterministas sin red
specs/          especificaciones del producto
```

### Scraping

- `scraping/Newspapers/api_*.py`: un scraper por periódico.
- `scraping/Scraper/Base_Scraper.py`: comportamiento común.
- `scraping/Http_Client/`: transporte HTTP.
- `scraping/Utils/`: fechas, texto, imágenes, IDs y artículos.
- `scraping/scraper_cron.py`: único orquestador de scraping; solo extrae
  información de las webs y persiste noticias base.
- Para el MVP definido en `specs/001-scraping-mvp/spec.md`, ABC forma parte de
  las diez fuentes incluidas.

El orquestador escribe `data/noticias_24h.json`, `data/noticias_24h.toon`
y `data/noticias_72h.json`. `noticias_24h.json` conserva el contrato JSON
canónico. `noticias_24h.toon` es una salida adicional en formato TOON, sin
pérdida de información, derivada de la misma lista; se regenera siempre que se
actualiza `noticias_24h`. La salida `noticias_72h` contiene la selección
de las últimas 72 horas. No lo ejecutes durante una validación normal.

No añadir lógica de procesamiento, tendencias, ranking, diccionario, inferencia,
ni integraciones con otros repositorios. La serialización TOON no cambia
campos, tipos ni contenido. No se crea `noticias_72h.toon`. No importar
Streamlit.

## 4. Contrato de datos

El artículo se crea en `scraping/Utils/Article_Utils.py` y contiene, como
mínimo: `id`, `newspaper`, `date`, `tags`, `title`, `subtitle`, `url`,
`author`, `image` y `body`. Los orquestadores añaden `hash` y `scraped_at`.

- `tags` es siempre una lista de strings; no se añaden, eliminan ni renombran
  campos.
- Conservar las etiquetas explícitas del periódico; no normalizar, filtrar,
  deduplicar, inferir ni traducir dentro del scraper. El procesamiento posterior
  pertenece a otro repositorio.
- `subtitle` es el nombre actual; no cambiarlo unilateralmente a `subtitles`.
- `image` es actualmente `{ "url": "...", "credits": "..." }`.
- No añadir, eliminar o renombrar campos sin revisar `elpanorama` y los JSON.
- La salida `data/noticias_24h.toon` es derivada del mismo JSON y no introduce
  campos nuevos; los JSON existentes no se convierten ni se renombran.
- El productor y el frontend tienen una diferencia conocida en `subtitle` /
  `subtitles` e `image`; cualquier corrección requiere migración compatible.
- Preserva datos existentes salvo que la petición solicite modificarlos.

## 5. Comandos y validación

Ejecuta desde la raíz:

```bash
python3 -m unittest discover -s tests -v
python3 -m compileall -q scraping tests
git diff --check
python3 -m scraping.scraper_cron            # solo con autorización
```

Las pruebas deben ser deterministas, locales y sin llamadas a periódicos,
GitHub, Playwright ni proveedores LLM. Usa fixtures y datos temporales.
No hagas una recolección completa para validar código: sobrescribe JSON
versionados y depende de servicios externos.

## 6. Seguridad, idioma y estilo

- No añadas claves a código, prompts, logs o JSON.
- Escribe código, nombres públicos, documentación, logs y errores en español.
- Usa timeouts, errores explícitos y aislamiento por periódico o fuente.
- Mantén el stack mínimo y separa lógica de interfaz.
- Tras cada cambio ejecuta tests, revisa `git diff --check` y resume los
  archivos modificados; no ejecutes comandos destructivos amplios.
