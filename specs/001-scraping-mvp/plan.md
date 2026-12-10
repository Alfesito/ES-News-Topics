# Plan de implementación — MVP de scraping

## 1. Criterios de diseño

Este plan convierte el comportamiento definido en
`specs/001-scraping-mvp/spec.md` en responsabilidades técnicas pequeñas y
verificables.

- Se reutilizarán los scrapers y utilidades existentes antes de crear módulos
  nuevos.
- La lógica de extracción, validación, normalización estructural, persistencia
  y notificación será independiente de Streamlit. No se normalizarán letras,
  tildes, `ñ`, tipografía española, puntuación editorial ni etiquetas a ASCII.
- La ejecución será independiente por periódico y no se detendrá por un fallo
  aislado.
- La persistencia conservará el contrato JSON actual y no introducirá una base
  de datos.
- `data/noticias_24h.toon` se generará como salida adicional sin pérdida a
  partir de la misma lista que `data/noticias_24h.json`; `.toon` no sustituye
  ni modifica el JSON canónico ni los schemas existentes. No se crea
  `noticias_72h.toon`.
- Todas las fechas de control se tratarán en UTC.

**Cubre:** RF-1, RF-5, RF-6, RF-7, RF-9, RF-11, RF-12 y RF-13; principios 1, 3
y 5 de la constitución.

## 2. Estructura de módulos

### 2.1. Adaptadores de periódicos

Se mantendrá un adaptador independiente por periódico dentro del área de
scraping. Cada adaptador será responsable únicamente de:

- acceder a las entradas y páginas que expone su fuente;
- transformar la respuesta de la fuente al contrato común;
- indicar si la extracción terminó, fue parcial o falló;
- no decidir sobre el histórico global ni sobre los códigos de salida.

La configuración del MVP incluirá diez periódicos. ABC forma parte del
registro activo; su adaptador deberá detectar la estructura vigente, extraer
todas las noticias accesibles y transportar sus etiquetas explícitas sin
procesarlas.

**Cubre:** RF-1, RF-2, RF-5 y RF-11.

### 2.2. Transporte web

El transporte común gestionará llamadas web, respuestas vacías, respuestas
inválidas y errores de comunicación. Cada llamada tendrá un límite operativo
definido en la implementación. Una respuesta HTTP 403 se reintentará hasta 8
veces adicionales, con una espera de 2 segundos antes de cada reintento; no se
reintentará ningún otro error, código HTTP, respuesta inválida ni excepción.

Todas las peticiones incorporarán cabeceras de navegación compatibles,
incluido un User-Agent de Chrome actualizado, `Accept`, `Accept-Language`,
`Upgrade-Insecure-Requests` y `Sec-Fetch-*`. Las respuestas seguirán
redirecciones y se descomprimen; el transporte usa HTTP/2 con `curl` cuando
está disponible, con respaldo al transporte HTTP disponible. Las cabeceras
explícitas de cada llamada prevalecen sobre los valores predeterminados.

**Cubre:** RF-1, RF-5 y RF-6.

### 2.3. Coordinador de ejecución

Un coordinador será el único punto que:

1. seleccione las fuentes solicitadas;
2. ejecute cada adaptador de forma aislada;
3. reúna noticias válidas e inválidas;
4. acumule el estado de cada fuente;
5. entregue los resultados al normalizador y al repositorio;
6. solicite el resumen final y determine el código de salida.

El coordinador no contendrá selectores HTML, reglas específicas de periódicos ni
componentes visuales.

**Cubre:** RF-1, RF-5, RF-6, RF-7 y RF-11.

### 2.4. Validador y normalizador de artículos

Este módulo aplicará las reglas comunes:

- URL canónica obligatoria;
- título, subtítulo, cuerpo y autor con contenido útil;
- valores compatibles para campos opcionales ausentes;
- etiquetas explícitas conservadas sin normalización, filtrado ni duplicados
  eliminados;
- contenido español conservado con tildes, `ñ`, `¿`, `¡`, `«`, `»`, comillas
  tipográficas, guiones, puntos suspensivos y puntuación original; no se pasa
  por `unidecode`, `.lower()`, conversión ASCII ni correcciones ortográficas;
  `tags` tampoco se `.strip()`, `.rstrip()`, `.lower()`, `unidecode`, unifica,
  filtra ni reemplaza;
- ninguna inferencia de etiquetas en este MVP.

Las reglas de una fuente no podrán relajar las reglas comunes de validez.

**Cubre:** RF-2, RF-3 y RF-4.

### 2.5. Repositorio de histórico JSON y salida TOON

El repositorio será responsable de:

- cargar el histórico actual;
- validar que su estructura sea recuperable;
- indexar versiones por URL canónica;
- aplicar deduplicación y versionado;
- eliminar únicamente versiones fuera de la ventana de 24 horas;
- generar la selección de últimas 72 horas;
- serializar las mismas noticias de 24 horas a JSON y TOON sin pérdida;
- conservar los datos anteriores si la ejecución es incompleta o falla;
- publicar los resultados solo cuando la actualización sea válida.

El repositorio no hará llamadas web ni emitirá mensajes de interfaz.

**Cubre:** RF-3, RF-6, RF-8, RF-9, RF-10, RF-12 y RF-13.

### 2.6. Resumen de ejecución

Este módulo construirá un resumen en español con:

- estado de cada fuente;
- motivo conocido de cada fallo;
- noticias válidas;
- noticias descartadas por motivo;
- nuevas noticias;
- nuevas versiones;
- total del histórico;
- total de las últimas 72 horas.

El resumen será independiente de la persistencia: un fallo al mostrarlo no
deberá deshacer resultados ya guardados.

**Cubre:** RF-5, RF-6, RF-7 y RF-11.

### 2.7. Interfaz de línea de comandos

La CLI solo coordinará argumentos, invocará el caso de uso y traducirá el
resultado a salida y código de salida. No contendrá lógica de scraping ni de
versionado.

**Cubre:** RF-7 y RF-11; indirectamente RF-1 a RF-6.

## 3. Modelo de datos JSON

### 3.1. Estructura de salida

Cada salida será una lista JSON de artículos. Se mantendrá el contrato existente
sin cambiar nombres, tipos ni estructura.

Campos:

- `id`: identificador existente del artículo.
- `newspaper`: periódico de origen.
- `date`: fecha UTC de detección de esa versión.
- `tags`: lista de strings con etiquetas originales.
- `title`: título.
- `subtitle`: subtítulo.
- `url`: URL canónica.
- `author`: autor.
- `image`: objeto de imagen existente.
- `body`: cuerpo.
- `hash`: metadato existente; no será la identidad funcional de la noticia.
- `scraped_at`: instante UTC de la ejecución que obtuvo el registro.

`date` determina el versionado y las ventanas temporales. `scraped_at` permite
trazar la ejecución que obtuvo el registro. Si el contrato actual contiene
otros metadatos compatibles, se conservarán.

**Cubre:** RF-2, RF-3, RF-4, RF-8, RF-9, RF-10 y RF-12.

### 3.2. Ejemplo de artículo

```json
{
  "id": "ejemplo-001",
  "newspaper": "El País",
  "date": "2026-12-05T12:19:05Z",
  "tags": ["Política", "España"],
  "title": "Título de ejemplo",
  "subtitle": "Subtítulo de ejemplo",
  "url": "https://ejemplo.es/noticia/001",
  "author": "Nombre del autor",
  "image": {
    "url": "https://ejemplo.es/imagen.jpg",
    "credits": "Medio"
  },
  "body": "Cuerpo completo de la noticia.",
  "hash": "metadato-existente",
  "scraped_at": "2026-12-05T12:19:22Z"
}
```

El ejemplo no introduce campos nuevos. La salida de últimas 72 horas usa el
mismo modelo y contiene únicamente registros cuya `date` esté dentro de la
ventana correspondiente.

**Cubre:** RF-3, RF-4, RF-8, RF-9, RF-10 y RF-12.

### 3.3. Salida TOON de noticias_24h

- **Decisión de formato:** generar `data/noticias_24h.toon` a partir de la lista
  idéntica pasada a `data/noticias_24h.json`; no aplicar ninguna transformación
  de contenido ni de schema.
- **Representación:** usar la implementación `toon-format`, versión fijada
  `1.2.0`, módulo `toon_format`; `toon_format.dumps` genera TOON UTF-8 sin
  salida parcial y `toon_format.loads(toon_format.dumps(datos)) == datos`
  verifica round-trip. No se añade Streamlit, servicios ni salida TOON para
  `noticias_72h`.
- **Escritura:** preparar JSON y TOON en memoria antes de sustituir; escribir
  cada archivo temporal en el mismo directorio y sustituirlo atómicamente;
  ante un fallo restaurar las salidas anteriores de `noticias_24h`. La salida
  `.json` conserva `ensure_ascii=False`, `indent=2`; `.toon` contiene LF,
  Unicode, no añade BOM ni salto final. Cada ejecución sobrescribe `.toon`,
  nunca lo acumula; una lista vacía produce `[]`.
- **Publicación:** incluir `data/noticias_24h.toon` en `file_pattern` del
  workflow junto con los JSON existentes.
- **Validación:** pruebas temporales sin red sobre round-trip, schema,
  Unicode, `tags`, `subtitle`, `image`, `body`, lista vacía, restauración ante
  fallo y actualización conjunta.

**Cubre:** RF-3, RF-4, RF-12 y RF-13.

## 4. Algoritmo de deduplicación y versionado

### 4.1. Reglas

- La identidad funcional es la URL canónica.
- Dos registros con la misma URL, cuerpo y subtítulo representan la misma
  versión.
- Un cambio en cuerpo, subtítulo o ambos crea una nueva versión.
- Cambios únicamente en título, autor, imagen, etiquetas u otros campos no
  determinantes se ignoran.
- Las versiones se conservan hasta que su fecha de detección supera 24 horas.
- Dos URLs distintas no se fusionan automáticamente.
- Las noticias duplicadas dentro de la misma ejecución se resuelven con las
  mismas reglas.

**Cubre:** RF-6, RF-8, RF-9, RF-10 y RF-12.

### 4.2. Pseudocódigo

```text
función actualizar_historico(registros_anteriores, resultados_por_fuente, ahora_utc, historico_72h_anterior):
    validar_estructura(registros_anteriores)
    histórico = copiar(registros_anteriores)
    estados = []

    para cada resultado_de_fuente:
        estados.agregar(resultado_de_fuente.estado)

        para cada noticia inválida:
            registrar_descartada(noticia, motivo)

        para cada noticia válida:
            url = obtener_url_canónica(noticia)
            noticia.date = ahora_utc
            noticia.scraped_at = ahora_utc

            versiones = buscar_por_url(histórico, url)
            versión_actual = seleccionar_versión_más_reciente(versiones)

            si no existe versión_actual:
                histórico.agregar(noticia)
                registrar_nueva(noticia)
                continuar

            si cuerpo_y_subtitulo_iguales(versión_actual, noticia):
                registrar_repetida(noticia)
                continuar

            si cuerpo_o_subtitulo_diferentes(versión_actual, noticia):
                histórico.agregar(noticia)
                registrar_nueva_versión(noticia)
                continuar

            registrar_cambio_no_determinante(noticia)

    histórico_24h = conservar_solo_versiones_desde(
        histórico,
        ahora_utc - 24 horas,
        límite_inferior_inclusivo
    )
    histórico_72h = historico_72h_anterior + histórico

    últimas_72_horas = filtrar(
        histórico_72h,
        scraped_at >= ahora_utc - 72 horas
        y scraped_at <= ahora_utc
    )

    devolver histórico_24h, últimas_72_horas, estados, resumen
```

Si una fuente es parcial o falla, el algoritmo no elimina registros antiguos
por ausencia de resultados. Solo añade noticias válidas obtenidas y aplica la
limpieza temporal por fecha.

Si la actualización no puede persistirse, se conserva la versión anterior y se
devuelve un resultado fatal sin reemplazar los datos válidos.

**Cubre:** RF-2, RF-3, RF-4, RF-5, RF-6, RF-7, RF-8, RF-9, RF-10 y RF-12.

## 5. Contrato de la CLI

### 5.1. Comandos

#### Ejecución completa

`scraping ejecutar`

- Ejecuta las diez fuentes del MVP.
- Conserva resultados válidos aunque una fuente falle.
- Actualiza el histórico de 24 horas y la selección independiente de 72 horas.
- Emite el resumen final.

**Cubre:** RF-1, RF-5, RF-6, RF-7, RF-9, RF-10 y RF-11.

#### Ejecución de una fuente

`scraping ejecutar --fuente "Nombre del periódico"`

- Ejecuta únicamente la fuente indicada.
- No elimina ni sustituye datos de las demás fuentes.
- Sirve para diagnóstico y ejecución manual controlada.
- ABC puede ejecutarse como fuente activa.

**Cubre:** RF-5, RF-6, RF-7, RF-8 y RF-11.

#### Consulta de fuentes

`scraping fuentes`

- Muestra las diez fuentes activas del MVP.
- No realiza llamadas web ni modifica datos.

**Cubre:** RF-1 y RF-11.

#### Ayuda

`scraping ayuda`

- Muestra comandos, opciones y códigos de salida.
- No realiza llamadas web ni modifica datos.

### 5.2. Salida normal

La salida será texto en español. Durante la ejecución podrá mostrar progreso por
fuente y al finalizar incluirá, como mínimo:

```text
Estado: COMPLETADA | PARCIAL | FALLIDA
Fuentes: completadas=N, parciales=N, fallidas=N
Noticias: válidas=N, descartadas=N, nuevas=N, versiones=N
Histórico: N
Últimas 72 horas: N
```

Para cada fallo se indicará la fuente y el motivo conocido. Para cada descarte
se indicará la fuente, el motivo y el número de registros afectados.

**Cubre:** RF-5, RF-6, RF-7 y RF-11.

### 5.3. Códigos de salida

- `0`: todas las fuentes solicitadas terminaron correctamente y la persistencia
  se completó. Puede haber noticias inválidas descartadas.
- `1`: ejecución parcial o fallida de una o más fuentes, pero los resultados
  válidos y la persistencia segura se conservaron.
- `2`: error fatal de contrato, histórico ilegible, persistencia o coordinación;
  no se reemplazan datos anteriores.
- `64`: comando, opción o nombre de fuente inválido; no se realizan cambios.

Una ejecución programada usará el mismo contrato que una ejecución bajo
demanda. La ejecución programada recurrente es **cada hora**.

**Cubre:** RF-5, RF-6, RF-7, RF-11 y RF-12.

## 6. Decisiones técnicas

### 6.1. Un coordinador común para las diez fuentes

**Decisión:** centralizar el ciclo de ejecución, validación, persistencia y
notificación en un coordinador común, manteniendo adaptadores separados por
periódico.

**Justificación:** elimina la duplicación entre grupos, garantiza las mismas
reglas para todas las fuentes y permite incorporar nuevos periódicos sin
duplicar el histórico.

**Alternativa descartada:** conservar dos orquestadores independientes con
lógica duplicada. Aumenta el riesgo de comportamientos distintos y contradice
la escalabilidad funcional.

**Cubre:** RF-1, RF-5, RF-6, RF-7, RF-11 y RF-12.

### 6.2. URL canónica más cuerpo y subtítulo

**Decisión:** usar la URL canónica como identidad y comparar cuerpo y subtítulo
para decidir si existe una nueva versión.

**Justificación:** refleja directamente la especificación y detecta
actualizaciones reales aunque el título o el autor cambien. El hash existente
se conserva como metadato, no como criterio de negocio.

**Alternativa descartada:** deduplicar solo por hash de título y URL. No detecta
correctamente cambios de cuerpo o subtítulo y puede crear duplicados ante
cambios de título.

**Cubre:** RF-2, RF-3, RF-8, RF-12.

### 6.3. JSON existente en lugar de una base de datos

**Decisión:** mantener el JSON como persistencia del MVP.

**Justificación:** conserva la compatibilidad con el frontend, respeta la
constitución y evita una dependencia o servicio adicional.

**Alternativa descartada:** introducir una base de datos para resolver
versionado. Añadiría complejidad, migración y un nuevo contrato sin ser
necesario para la ventana de 24 horas.

**Cubre:** RF-3, RF-6, RF-8, RF-9, RF-10 y RF-12; principios 1 y 5.

### 6.4. Actualización por fuente y conservación de datos anteriores

**Decisión:** una fuente puede aportar resultados válidos aunque termine en
estado parcial; la ausencia temporal nunca elimina datos anteriores.

**Justificación:** cumple el aislamiento de fallos y evita perder noticias por
un error transitorio o una respuesta incompleta.

**Alternativa descartada:** hacer la ejecución completamente transaccional y
descartar todos los resultados si falla una fuente. Impediría aprovechar
resultados válidos y contradice RF-5 y RF-6.

**Cubre:** RF-5, RF-6, RF-7.

### 6.5. Fechas UTC y límites inclusivos

**Decisión:** usar UTC para detección, versionado y ventanas; incluir los
registros que coincidan exactamente con el límite inferior de 24 horas o 72
horas.

**Justificación:** evita diferencias entre ejecuciones y entornos con distintas
zonas horarias, y evita perder registros en los límites.

**Alternativa descartada:** usar la zona horaria local del entorno de ejecución.
Produciría resultados distintos según el lugar o el programador que ejecute el
proceso.

**Cubre:** RF-8, RF-9, RF-10.

### 6.6. Reintentos limitados únicamente por HTTP 403

**Decisión:** una respuesta HTTP 403 se reintenta hasta 8 veces adicionales por
petición, con una espera de 2 segundos antes de cada reintento. Cualquier otro
resultado devuelve inmediatamente; agotar los reintentos devuelve el último
403. Una llamada fallida no bloquea los resultados válidos ya obtenidos ni la
continuación de la fuente.

**Justificación:** es el comportamiento explícito de RF-5 y permite superar
rechazos anti-bot intermitentes sin multiplicar reintentos sobre errores de
transporte, respuestas inválidas, excepciones ni otros códigos HTTP.

**Alternativa descartada:** reintentos automáticos generales. Añadirían carga y
tiempos impredecibles sobre terceros; los reintentos restantes no están
autorizados por la especificación.

**Cubre:** RF-5, RF-6 y RF-7.

### 6.7. CLI textual y sin dependencia de interfaz visual

**Decisión:** emitir resumen textual en español y usar códigos de salida para
automatización.

**Justificación:** sirve tanto para ejecución manual como programada, es fácil
de inspeccionar y mantiene la lógica separada de Streamlit.

**Alternativa descartada:** notificar exclusivamente mediante una interfaz
visual o mediante un proveedor externo. Añadiría acoplamiento y dependencias
innecesarias.

**Cubre:** RF-7 y RF-11; principio 3 de la constitución.

### 6.8. Escritura segura y exclusión de ejecuciones concurrentes

**Decisión:** preparar los resultados completos antes de sustituir las salidas
y rechazar una segunda ejecución mientras exista una actualización activa.

**Justificación:** evita archivos parcialmente escritos y que una ejecución
incompleta elimine resultados válidos de otra.

**Alternativa descartada:** escribir cada resultado directamente sobre la salida
compartida y permitir ejecuciones simultáneas. Puede producir corrupción o
pérdida de datos.

**Cubre:** RF-6, RF-7, RF-11 y RF-12; principio 5 de la constitución.

## 7. Estrategia de tests

### 7.1. Principios

- Las pruebas serán locales, deterministas y sin llamadas a periódicos, GitHub,
  Playwright o proveedores LLM.
- Las respuestas de fuentes se representarán mediante fixtures controlados.
- El reloj y la fecha actual se podrán fijar para probar límites temporales.
- La persistencia se probará en ubicaciones temporales.
- Cada prueba verificará resultado, datos conservados, resumen y código de
  salida cuando corresponda.

**Cubre:** todos los RF; principios 2 y 4 de la constitución.

### 7.2. Pruebas por requisito

- **RF-1:** diez fuentes ejecutadas; paginación completa; ABC incluida; fuente
  individual seleccionada.
- **RF-2:** URL ausente; cada campo esencial ausente, nulo, vacío o con
  placeholder; noticia válida.
- **RF-3:** campos opcionales ausentes y presentes; tipos y nombres
  conservados; metadatos existentes conservados; noticias españolas con tildes,
  `ñ`, `¿`, `¡`, `«`, `»`, comillas tipográficas, `—`, `–`, `…`, mayúsculas,
  puntuación y Unicode NFC/NFD conservados sin convertir a ASCII.
- **RF-4:** mayúsculas, tildes, espacios, duplicados, etiquetas vacías y
  ausencia total de etiquetas; no se crean etiquetas nuevas; no se normalizan,
  filtran ni deduplican etiquetas originales; se conserva toda tipografía
  española y puntuación original.
- **RF-5:** fallo de transporte, respuesta inválida, cambio de estructura,
  resultados válidos antes de fallar y varias fuentes fallidas. Un HTTP 403 se
  reintenta hasta 8 veces con espera de 2 segundos y sale inmediatamente ante
  cualquier otro resultado; ningún otro error se reintenta; se agota el máximo;
  pruebas fallidas y pruebas que recuperan un 200.
- **RF-6:** fallo parcial sin borrado; fuente sin resultados válidos; histórico
  ilegible; error de persistencia; datos anteriores intactos.
- **RF-7:** resumen completo, parcial y fallido; motivos y contadores; fallo del
  resumen sin pérdida de datos.
- **RF-8:** misma URL sin cambios; cambio de cuerpo; cambio de subtítulo; cambio
  de ambos; cambios solo en título, autor, imagen o etiquetas; duplicados en
  una misma ejecución.
- **RF-9:** registros dentro, fuera y exactamente en el límite de 24 horas;
  versiones antiguas y nuevas de una misma URL.
- **RF-10:** registros dentro, fuera y exactamente en el límite de 72 horas;
  noticia nueva frente a versión actualizada.
- **RF-11:** ejecución completa, fuente individual, ejecución concurrente y
  equivalencia entre ejecución manual y programada.
- **RF-12:** comparación del contrato antes y después; campos, tipos, estructura
  y representación de una nueva versión.
- **RF-13:** JSON + TOON con idéntica información; regeneración conjunta;
  lista vacía; Unicode, `tags`, `subtitle`, `image`, `body`; no salida para
  `noticias_72h`; restauración ante conversión o persistencia fallida.

### 7.3. Pruebas de CLI

- Comando completo con código `0`.
- Fuente parcialmente fallida con código `1`.
- Error fatal sin modificación de datos con código `2`.
- Argumento o fuente desconocida con código `64`.
- Ayuda y listado de fuentes sin llamadas web ni cambios persistidos.
- Salida en español con estados, motivos y contadores.

**Cubre:** RF-5, RF-6, RF-7, RF-11 y RF-12.

### 7.4. Criterio de aceptación de tests

No se considerará terminado el plan hasta que exista al menos una prueba
determinista para cada RF y para cada decisión de persistencia que pueda
provocar pérdida, duplicación o modificación incorrecta de datos.

**Cubre:** RF-1 a RF-13; principios 2, 4 y 5 de la constitución.

## 8. Trazabilidad completa

| Parte del plan | RF cubiertos |
|---|---|
| Estructura de módulos | RF-1 a RF-13 |
| Modelo JSON, ejemplo y salida TOON | RF-2, RF-3, RF-4, RF-8, RF-9, RF-10, RF-12, RF-13 |
| Algoritmo de deduplicación y versionado | RF-2, RF-3, RF-4, RF-5, RF-6, RF-7, RF-8, RF-9, RF-10, RF-12, RF-13 |
| Contrato de CLI | RF-1, RF-5, RF-6, RF-7, RF-11, RF-12, RF-13 |
| Decisiones técnicas | RF-1, RF-2, RF-3, RF-5, RF-6, RF-7, RF-8, RF-9, RF-10, RF-11, RF-12, RF-13 |
| Estrategia de tests | RF-1 a RF-13 |
