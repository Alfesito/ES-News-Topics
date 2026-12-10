# Tareas de implementación — MVP de scraping

Todas las tareas están estimadas en un máximo de una hora. Deben ejecutarse en
el orden indicado. No se debe ejecutar una recolección real para validar una
tarea.

## 1. Preparación y contratos

- [ ] **T001 — Fijar el contrato JSON vigente** (≤ 1 h)
  - RF: RF-3, RF-12.
  - Hecho cuando: existe una referencia de los campos, tipos, valores por
    defecto y metadatos que no pueden cambiar.

- [x] **T002 — Preparar fixtures de artículos válidos** (≤ 1 h)
  - RF: RF-2, RF-3, RF-4, RF-8.
  - Hecho cuando: hay fixtures locales con una noticia completa, una noticia
    con campos opcionales ausentes y dos versiones de la misma URL.

- [ ] **T003 — Preparar fixtures de respuestas de fuentes** (≤ 1 h)
  - RF: RF-1, RF-5, RF-6.
  - Hecho cuando: existen respuestas controladas para éxito, respuesta vacía,
    respuesta inválida, fallo parcial y fallo completo.

- [x] **T004 — Definir el registro de fuentes del MVP** (≤ 1 h)
  - RF: RF-1, RF-11.
  - Hecho cuando: las diez fuentes del MVP están identificadas y ABC puede
    ejecutarse como fuente activa.

- [ ] **T005 — Definir estados y resultado de una fuente** (≤ 1 h)
  - RF: RF-5, RF-6, RF-7.
  - Hecho cuando: los estados `completada`, `parcialmente fallida` y `fallida`
    distinguen resultados válidos, inválidos y motivos.

- [ ] **T006 — Fijar el reloj lógico en UTC** (≤ 1 h)
  - RF: RF-8, RF-9, RF-10.
  - Hecho cuando: las pruebas pueden fijar la hora actual y todas las
    comparaciones temporales usan UTC.

- [ ] **T007 — Preparar el aislamiento del entorno de tests** (≤ 1 h)
  - RF: RF-1 a RF-13.
  - Hecho cuando: las pruebas pueden usar fixtures y persistencia temporal sin
    llamadas a periódicos, APIs externas, GitHub, Playwright o proveedores LLM.

## 2. Extracción y transporte

- [ ] **T008 — Definir el contrato común de los adaptadores** (≤ 1 h)
  - RF: RF-1, RF-2, RF-5, RF-11.
  - Hecho cuando: cada adaptador entrega artículos, inválidos y estado de
    extracción sin contener lógica de histórico ni códigos de salida.

- [ ] **T009 — Aislar el transporte web común** (≤ 1 h)
  - RF: RF-1, RF-5, RF-6.
  - Hecho cuando: los errores de red, respuestas vacías e inválidas se
    convierten en estados explícitos y no se realizan reintentos automáticos.

- [ ] **T010 — Validar el adaptador de El Diario** (≤ 1 h)
  - RF: RF-1, RF-2, RF-5.
  - Hecho cuando: su fixture produce todas las noticias accesibles en el
    contrato común y clasifica correctamente un fallo.

- [ ] **T011 — Validar el adaptador de El País** (≤ 1 h)
  - RF: RF-1, RF-2, RF-5.
  - Hecho cuando: su fixture produce todas las noticias accesibles en el
    contrato común y clasifica correctamente un fallo.

- [ ] **T012 — Validar el adaptador de La Razón** (≤ 1 h)
  - RF: RF-1, RF-2, RF-5.
  - Hecho cuando: su fixture produce todas las noticias accesibles en el
    contrato común y clasifica correctamente un fallo.

- [ ] **T013 — Validar el adaptador de Público** (≤ 1 h)
  - RF: RF-1, RF-2, RF-5.
  - Hecho cuando: su fixture produce todas las noticias accesibles en el
    contrato común y clasifica correctamente un fallo.

- [ ] **T014 — Validar el adaptador de El Español** (≤ 1 h)
  - RF: RF-1, RF-2, RF-5.
  - Hecho cuando: su fixture produce todas las noticias accesibles en el
    contrato común y clasifica correctamente un fallo.

- [ ] **T015 — Validar el adaptador de La Voz de Galicia** (≤ 1 h)
  - RF: RF-1, RF-2, RF-5.
  - Hecho cuando: su fixture produce todas las noticias accesibles en el
    contrato común y clasifica correctamente un fallo.

- [ ] **T016 — Validar el adaptador de El Mundo** (≤ 1 h)
  - RF: RF-1, RF-2, RF-5.
  - Hecho cuando: su fixture produce todas las noticias accesibles en el
    contrato común y clasifica correctamente un fallo.

- [ ] **T017 — Validar el adaptador de La Vanguardia** (≤ 1 h)
  - RF: RF-1, RF-2, RF-5.
  - Hecho cuando: su fixture produce todas las noticias accesibles en el
    contrato común y clasifica correctamente un fallo.

- [ ] **T018 — Validar el adaptador de 20 Minutos** (≤ 1 h)
  - RF: RF-1, RF-2, RF-5.
  - Hecho cuando: su fixture produce todas las noticias accesibles en el
    contrato común y clasifica correctamente un fallo.

- [ ] **T019 — Crear el coordinador de ejecución por fuente** (≤ 1 h)
  - RF: RF-1, RF-5, RF-6, RF-11.
  - Hecho cuando: un fallo de una fuente no evita que se procesen las otras
    nueve y se conservan los resultados válidos obtenidos antes del fallo.

## 3. Validación y normalización

- [ ] **T020 — Normalizar la URL canónica** (≤ 1 h)
  - RF: RF-2, RF-8, RF-12.
  - Hecho cuando: cada noticia válida tiene una URL canónica comparable y las
    noticias sin URL se clasifican como inválidas.

- [ ] **T021 — Validar los campos esenciales** (≤ 1 h)
  - RF: RF-2, RF-5, RF-7.
  - Hecho cuando: título, subtítulo, cuerpo y autor vacíos, nulos, espacios o
    placeholders provocan descarte con motivo.

- [ ] **T022 — Aplicar valores compatibles a campos opcionales** (≤ 1 h)
  - RF: RF-2, RF-3, RF-12.
  - Hecho cuando: una noticia válida con un campo opcional ausente se conserva
    sin cambiar tipos ni nombres del contrato.

- [x] **T023 — Conservar etiquetas explícitas** (≤ 1 h)
  - RF: RF-4.
  - Hecho cuando: etiquetas con diferencias de mayúsculas, tildes, espacios,
    formato o duplicados se transportan sin normalizar ni deduplicar.

- [ ] **T024 — Impedir inferencia de etiquetas en el MVP** (≤ 1 h)
  - RF: RF-4, RF-12.
  - Hecho cuando: una noticia no recibe etiquetas que no estuvieran
    proporcionadas explícitamente por su fuente.

- [ ] **T025 — Eliminar duplicados dentro de una ejecución** (≤ 1 h)
  - RF: RF-2, RF-8.
  - Hecho cuando: dos resultados con la misma URL, cuerpo y subtítulo producen
    un único registro.

## 4. Histórico y persistencia

- [ ] **T026 — Cargar y validar el histórico existente** (≤ 1 h)
  - RF: RF-3, RF-6, RF-12.
  - Hecho cuando: el histórico válido se carga sin pérdida y un formato
    ilegible produce error fatal sin sobrescribir datos.

- [ ] **T027 — Indexar versiones por URL** (≤ 1 h)
  - RF: RF-8, RF-9.
  - Hecho cuando: todas las versiones activas de una URL se pueden localizar y
    ordenar por fecha de detección UTC.

- [ ] **T028 — Comparar cuerpo y subtítulo** (≤ 1 h)
  - RF: RF-8.
  - Hecho cuando: se distinguen sin ambigüedad una versión idéntica, una con
    cambio de cuerpo, una con cambio de subtítulo y una con ambos cambios.

- [ ] **T029 — Ignorar cambios no determinantes** (≤ 1 h)
  - RF: RF-8, RF-12.
  - Hecho cuando: cambios aislados de título, autor, imagen o etiquetas no crean
    una versión ni modifican el registro anterior.

- [ ] **T030 — Crear nuevas versiones** (≤ 1 h)
  - RF: RF-8, RF-9, RF-10.
  - Hecho cuando: un cambio de cuerpo o subtítulo conserva la versión anterior,
    añade la nueva con fecha UTC y mantiene ambas dentro de la ventana.

- [ ] **T031 — Fusionar resultados completos y parciales** (≤ 1 h)
  - RF: RF-5, RF-6, RF-7, RF-8.
  - Hecho cuando: los resultados válidos parciales se añaden y la ausencia de
    resultados no elimina datos anteriores.

- [ ] **T032 — Aplicar la ventana histórica de 24 horas** (≤ 1 h)
  - RF: RF-6, RF-9.
  - Hecho cuando: se conservan registros dentro del límite inclusivo y se
    excluyen versiones anteriores a 24 horas.

- [ ] **T033 — Generar la selección de últimas 72 horas** (≤ 1 h)
  - RF: RF-9, RF-10.
  - Hecho cuando: se incluyen noticias y versiones dentro del límite inclusivo
    de 72 horas y se excluyen las anteriores.

- [ ] **T034 — Proteger la escritura de resultados** (≤ 1 h)
  - RF: RF-6, RF-7, RF-12.
  - Hecho cuando: un fallo durante la persistencia deja intactos los datos
    anteriores y no produce salidas parcialmente escritas.

- [ ] **T035 — Evitar ejecuciones concurrentes destructivas** (≤ 1 h)
  - RF: RF-6, RF-11, RF-12.
  - Hecho cuando: una segunda ejecución no puede sustituir datos mientras otra
    actualiza el histórico y devuelve un resultado controlado.

## 5. Resumen y CLI

- [ ] **T036 — Construir el resumen por fuente** (≤ 1 h)
  - RF: RF-5, RF-7.
  - Hecho cuando: el resumen distingue fuentes completadas, parcialmente
    fallidas y fallidas, con motivos y recuentos.

- [ ] **T037 — Añadir recuentos globales al resumen** (≤ 1 h)
  - RF: RF-6, RF-7, RF-9, RF-10.
  - Hecho cuando: el resumen muestra válidas, descartadas, nuevas, versiones,
    histórico y últimas 72 horas.

- [ ] **T038 — Definir el comando de ejecución completa** (≤ 1 h)
  - RF: RF-1, RF-5, RF-6, RF-7, RF-9, RF-10, RF-11.
  - Hecho cuando: `scraping ejecutar` procesa las diez fuentes y emite el
    resumen final.

- [ ] **T039 — Definir ejecución de una fuente** (≤ 1 h)
  - RF: RF-5, RF-6, RF-7, RF-11.
  - Hecho cuando: `scraping ejecutar --fuente NOMBRE` solo procesa la fuente
    solicitada y conserva intactos los datos de las demás.

- [ ] **T040 — Añadir listado de fuentes y ayuda** (≤ 1 h)
  - RF: RF-1, RF-11.
  - Hecho cuando: `scraping fuentes` lista las diez fuentes y `scraping ayuda`
    explica comandos, opciones y códigos sin modificar datos.

- [ ] **T041 — Aplicar códigos de salida** (≤ 1 h)
  - RF: RF-5, RF-6, RF-7, RF-11, RF-12.
  - Hecho cuando: éxito devuelve `0`, resultado parcial `1`, error fatal `2` y
    argumentos inválidos `64`.

- [ ] **T042 — Integrar la ejecución programada** (≤ 1 h)
  - RF: RF-1, RF-5, RF-6, RF-7, RF-11.
  - Hecho cuando: la ejecución automática utiliza el mismo comando, reglas,
    salida y códigos que la ejecución bajo demanda.

## 6. Tests y aceptación

- [ ] **T043 — Probar extracción y aislamiento de fuentes** (≤ 1 h)
  - RF: RF-1, RF-5, RF-6.
  - Hecho cuando: las pruebas cubren diez fuentes, paginación, fuente vacía,
    fallo parcial, fallo completo y continuidad de las demás.

- [ ] **T044 — Probar validación y contrato de artículos** (≤ 1 h)
  - RF: RF-2, RF-3, RF-12.
  - Hecho cuando: las pruebas cubren URL, campos esenciales, campos opcionales,
    metadatos y conservación de nombres, tipos y estructura.

- [ ] **T045 — Probar transporte de etiquetas** (≤ 1 h)
  - RF: RF-4.
  - Hecho cuando: las pruebas cubren duplicados, formatos equivalentes,
    etiquetas vacías, conservación original y ausencia de inferencia.

- [ ] **T046 — Probar deduplicación y versionado** (≤ 1 h)
  - RF: RF-8, RF-12.
  - Hecho cuando: las pruebas cubren repetición idéntica, cambio de cuerpo,
    cambio de subtítulo, cambios combinados y cambios no determinantes.

- [ ] **T047 — Probar conservación ante fallos de persistencia** (≤ 1 h)
  - RF: RF-6, RF-7.
  - Hecho cuando: una persistencia fallida conserva los datos anteriores y
    genera el estado y motivo esperados.

- [ ] **T048 — Probar ventanas temporales** (≤ 1 h)
  - RF: RF-9, RF-10.
  - Hecho cuando: se prueban fechas dentro, fuera y exactamente en los límites
    UTC de 24 horas y 72 horas.

- [ ] **T049 — Probar concurrencia controlada** (≤ 1 h)
  - RF: RF-6, RF-11.
  - Hecho cuando: una ejecución concurrente no elimina, mezcla parcialmente ni
    sustituye datos válidos.

- [ ] **T050 — Probar la CLI completa** (≤ 1 h)
  - RF: RF-5, RF-6, RF-7, RF-11, RF-12.
  - Hecho cuando: se verifican comandos, salida en español, recuentos y códigos
    `0`, `1`, `2` y `64`.

- [ ] **T051 — Ejecutar la matriz de trazabilidad RF** (≤ 1 h)
  - RF: RF-1 a RF-13.
  - Hecho cuando: cada RF tiene al menos una prueba determinista y un criterio
    de aceptación verificable.

- [ ] **T052 — Validar documentación y límites del MVP** (≤ 1 h)
  - RF: RF-1 a RF-13.
  - Hecho cuando: la documentación coincide con spec y plan, ABC forma parte
    del MVP, no se han añadido dependencias innecesarias y `git diff --check`
    no muestra errores.

- [x] **T053 — Validar adaptador ABC** (≤ 1 h)
  - RF: RF-1, RF-2, RF-4.
  - Hecho cuando: `test_abc_extrae_noticias`, `test_abc_conserva_etiquetas_originales`
    y el adaptador incluido en `test_los_diez_adaptadores_extraen_dos_noticias_de_la_lista`
    pasan con fixture local; se detecta la estructura `article`, `h2`, `.v-a-s-t`,
    `.v-d-p`, `.v-op`, `article:tag`, imagen vigente y `article:tag` sin
    filtrar ni normalizar etiquetas.
  - Implementación: `scraping/Newspapers/api_abc.py`; `ABC` permanece registrado
    en `scraping/scraper_cron.py`.

- [x] **T054 — Conservar tildes y tipografía española** (≤ 1 h)
  - RF: RF-3, RF-4.
  - Hecho cuando: `test_conserva_tildes_y_tipografia_espanola`,
    `test_conserva_tildes_y_tipografia_espanola_en_noticias`,
    `test_unicode_nfc_pero_no_ascii` pasan; no se usa `unidecode`; no se
    convierte a ASCII; se conservan `á`, `é`, `í`, `ó`, `ú`, `ñ`, `ü`, `¿`, `¡`,
    `«`, `»`, `“`, `”`, `‘`, `’`, `—`, `–`, `…`; `cleantext` solo recorta
    bordes, colapsa espacios y aplica Unicode NFC; `unidecode==1.3.8` no está en
    `requirements.txt`.

- [x] **T055 — Conservar tags originales sin normalización** (≤ 1 h)
  - RF: RF-4.
  - Hecho cuando: `test_tags_se_conservan_tal_como_aparecen`,
    `test_no_normaliza_etiquetas_en_ningun_scraper`, `test_abc_conserva_etiquetas_originales`
    pasan; `tags` no se `.lower()`, `.casefold()`, `.strip()`, `.rstrip()`,
    `.strip(...)`, `unidecode`, reemplaza, filtra, unifica, deduplica ni infiere;
    `get_text(..., strip=...)` usa `strip=False` en extracción de etiquetas.

- [x] **T056 — Generar `noticias_24h.toon` sin pérdida** (≤ 1 h)
  - RF: RF-12, RF-13.
  - Hecho cuando: cada actualización de `data/noticias_24h.json` crea o
    regenera `data/noticias_24h.toon` con la misma lista; `.json`, `.toon` y
    `noticias_72h.json` existentes no pierden información; no se crea
    `noticias_72h.toon`; no se añaden, eliminan ni renombran campos.
  - Implementación: `scraping/scraper_cron.py`, dependencia `toon-format==1.2.0`.
  - Verificación: `toon_format.loads(toon_texto) == json_cargado`.

- [x] **T057 — Probar sincronización, esquema y recuperación TOON** (≤ 1 h)
  - RF: RF-3, RF-4, RF-6, RF-12, RF-13.
  - Hecho cuando: `tests/test_formato_toon.py` prueba lista vacía, Unicode,
    espacios, saltos `\n`, `\r`, `\r\n`, `\t`, comillas, comas, dos puntos,
    `[`, `]`, `{`, `}`, `#`, `-`, `[]`, `null`, `true`, `123`, `tags`
    duplicados/vacíos/originales, `subtitle`, `image`, campos, contenido no
    alterado, lista `[]`, restauración anterior y conversión fallida sin
    pérdida; no hay red ni scraping real.

- [x] **T058 — Publicar `.toon` y actualizar documentación** (≤ 1 h)
  - RF: RF-12, RF-13.
  - Hecho cuando: `.github/workflows/scrape-news.yml` incluye
    `data/noticias_24h.toon` en `file_pattern`; `AGENTS.md`, `readme.md`,
    `docs/constitution.md`, `specs/001-scraping-mvp/spec.md`,
    `specs/001-scraping-mvp/plan.md`,
    `specs/001-scraping-mvp/tasks.md`,
    `specs/001-scraping-mvp/traceability.md` y
    `.opencode/skills/scraping-newspaper/SKILL.md` reflejan la salida
    adicional; `data/noticias_24h.toon` contiene la conversión sin pérdida del
    snapshot actual `data/noticias_24h.json`.
