# Especificación 001 — MVP de scraping

## Contexto y objetivo

El proyecto recopila noticias publicadas por periódicos españoles para
proporcionar datos estructurados, conservar su evolución y alimentar análisis
posteriores de actualidad y tendencias.

El objetivo del MVP es obtener, en cada ejecución, todas las noticias
accesibles mediante llamadas web de diez periódicos, validar los datos
esenciales, conservar sus etiquetas explícitas, conservar versiones relevantes y
notificar los resultados sin impedir la extracción de las demás fuentes.

## Datos utilizados

- Fuentes incluidas: ABC, El Diario, El País, La Razón, Público, El Español,
  La Voz de Galicia, El Mundo, La Vanguardia y 20 Minutos.
- Cada noticia puede contener `id`, `newspaper`, `date`, `tags`, `title`,
  `subtitle`, `url`, `author`, `image` y `body`, además de metadatos ya
  existentes en el contrato.
- Los campos de contenido esenciales son título, subtítulo, cuerpo y autor.
- La URL canónica es obligatoria para identificar y conservar una noticia.
- Las etiquetas proporcionadas por cada periódico se conservan sin
  normalizar, filtrar, deduplicar, inferir ni traducir; `tags` siempre contiene
  strings.
- La fecha de una versión representa el momento en que esa versión fue
  detectada. Las fechas se interpretan en UTC.
- Se conserva un histórico activo de 24 horas.
- Se produce una selección independiente con las noticias detectadas en las
  últimas 72 horas. La salida se escribe en `noticias_72h.json`.
- El formato, los campos y los tipos del JSON existente deben mantenerse
  compatibles con sus consumidores actuales.

## Requisitos funcionales

### RF-1 — Extracción de las fuentes incluidas

El sistema deberá procesar de forma independiente las diez fuentes incluidas
en el MVP y obtener todas las noticias que cada fuente exponga durante la
ejecución.

**Criterios de aceptación (EARS):**

- **Cuando** se solicite una ejecución, **el sistema deberá** intentar obtener
  noticias de cada una de las diez fuentes incluidas.
- **Cuando** una fuente exponga resultados paginados o distribuidos en varias
  respuestas accesibles durante la ejecución, **el sistema deberá** procesar
  todos esos resultados accesibles.
- **Cuando** no existan más resultados accesibles para una fuente, **el sistema
  deberá** considerar completada su extracción.

### RF-2 — Identificación y validación de noticias

El sistema deberá identificar cada noticia mediante su URL canónica y validar
los campos necesarios para conservarla.

**Criterios de aceptación (EARS):**

- **Si** una noticia no contiene una URL canónica, **el sistema deberá**
  descartarla y notificarla como inválida.
- **Si** una noticia carece de título, subtítulo, cuerpo o autor con contenido
  útil, **el sistema deberá** descartarla y notificarla como inválida.
- **Si** una noticia contiene todos los campos obligatorios y la URL canónica,
  **el sistema deberá** considerarla válida.
- **Si** falta un campo no esencial, **el sistema deberá** conservar la noticia
  con un valor vacío o por defecto compatible con su tipo.

### RF-3 — Conservación de la información disponible

El sistema deberá conservar toda la información disponible que forme parte del
contrato vigente, sin renombrar campos ni cambiar sus tipos. Las noticias en
español se conservan con tildes, `ñ`, `ü`, `¿`, `¡`, `«`, `»`, comillas
tipográficas, guiones, puntos suspensivos y demás tipografía española; no se
normalizan a ASCII ni se eliminan signos diacríticos. Salvo los `tags`, que se
transportan sin procesar, se puede aplicar normalización Unicode NFC, recorte
de bordes y colapso de espacios, sin cambiar letras, signos ni puntuación
editorial.

**Criterios de aceptación (EARS):**

- **Cuando** una noticia válida contenga un campo opcional, **el sistema deberá**
  conservar su valor.
- **Cuando** una noticia válida no contenga un campo opcional, **el sistema
  deberá** conservar el registro con el valor vacío o por defecto compatible.
- **Cuando** una noticia contenga tildes o tipografía española, **el sistema no
  deberá** convertirla a ASCII, quitar tildes, cambiar `ñ`, `¿`, `¡`, `«`, `»`,
  comillas tipográficas, `—`, `–`, `…` ni traducirla.
- **El sistema no deberá** añadir campos nuevos únicamente para resolver una
  ausencia de información.

### RF-4 — Conservación de etiquetas explícitas

El sistema deberá transportar las etiquetas proporcionadas por cada periódico
sin procesarlas.

**Criterios de aceptación (EARS):**

- **Cuando** una noticia contenga etiquetas, **el sistema deberá** devolverlas
  como lista de strings sin normalizar, filtrar, unificar, deduplicar, inferir
  ni traducir.
- **Si** una noticia no contiene etiquetas, **el sistema deberá** conservarla
  sin descartarla con `tags=[]`.
- **Si** dos etiquetas representan el mismo valor, **el sistema no deberá**
  eliminar duplicados.
- **El sistema no deberá** añadir etiquetas nuevas como parte de este MVP.

### RF-5 — Aislamiento de fallos entre fuentes

El fallo de una fuente no deberá impedir el procesamiento de las demás.

**Criterios de aceptación (EARS):**

- **Si** una fuente no responde, devuelve una respuesta inválida, cambia su
  estructura o no permite completar su extracción, **el sistema deberá**
  marcarla como fallida y continuar con las demás.
- **Si** una petición web recibe HTTP 403, **el sistema deberá** reintentar
  esa petición hasta 8 veces adicionales, esperando 2 segundos antes de cada
  reintento; si finalmente obtiene otro resultado, devolverlo de inmediato; si
  no, devolver el último 403. El máximo es de 9 peticiones por URL.
- **Si** una petición web no recibe HTTP 403 pero falla, o recibe otro código
  HTTP, **el sistema deberá** marcar el intento como fallido sin realizar
  reintentos automáticos. No se reintentarán errores de transporte, respuestas
  inválidas ni excepciones distintas de una respuesta con estado 403.
- **Si** una fuente proporciona resultados válidos antes de fallar, **el sistema
  deberá** conservar esos resultados válidos y marcar la fuente como
  parcialmente fallida.
- **Si** una fuente entrega noticias válidas e inválidas, **el sistema deberá**
  conservar las válidas, descartar las inválidas y notificar ambas cantidades.

### RF-6 — Conservación ante resultados incompletos

El sistema no deberá eliminar ni sustituir datos anteriores cuando una
ejecución no represente una extracción completa y válida de una fuente.

**Criterios de aceptación (EARS):**

- **Si** una fuente falla antes de completar su extracción, **el sistema deberá**
  conservar sus datos anteriores y añadir únicamente los resultados válidos
  obtenidos, sin borrar datos por ausencia temporal.
- **Si** una fuente no obtiene ninguna noticia válida, **el sistema deberá**
  conservar íntegramente sus datos anteriores.
- **Si** falla la persistencia de una actualización, **el sistema deberá**
  conservar los datos anteriores y notificar que la actualización no se
  completó.
- **Cuando** una fuente complete correctamente su extracción, **el sistema
  deberá** actualizar sus datos conforme a las reglas de identidad y
  versionado.

### RF-7 — Notificación de la ejecución

El sistema deberá generar un resumen de resultados en español al finalizar cada
ejecución.

**Criterios de aceptación (EARS):**

- **Cuando** finalice una ejecución, **el sistema deberá** indicar el estado de
  cada fuente: completada, parcialmente fallida o fallida.
- **Cuando** una fuente falle, **el sistema deberá** indicar la fuente y el
  motivo conocido del fallo.
- **Cuando** se descarten noticias, **el sistema deberá** indicar la fuente,
  el número de noticias descartadas y el motivo de descarte.
- **Si** hay noticias no válidas, **el sistema deberá** emitir un aviso visible
  en el workflow con el número de noticias descartadas, sin impedir conservar
  las noticias válidas ni fallar el workflow.
- **Si** una fuente no obtiene ninguna noticia válida, **el sistema deberá**
  notificarlo expresamente.
- **El sistema no deberá** impedir la conservación de resultados válidos por
  un fallo al emitir el resumen.

### RF-8 — Identidad y versionado por URL

El sistema deberá conservar una sola versión de una noticia sin cambios y una
nueva versión cuando cambie su cuerpo o subtítulo.

**Criterios de aceptación (EARS):**

- **Si** una noticia con la misma URL canónica mantiene el mismo cuerpo y
  subtítulo, **el sistema deberá** conservar únicamente la versión existente
  con su fecha original.
- **Si** cambia el cuerpo, el subtítulo o ambos en una noticia con la misma URL
  canónica, **el sistema deberá** conservar la versión anterior dentro de la
  ventana histórica y crear un nuevo registro.
- **Cuando** se cree una nueva versión, **el sistema deberá** conservar el
  contenido recibido en esa ejecución y registrar su fecha de detección en UTC.
- **Si** solo cambia el título, el autor, la imagen, las etiquetas u otro campo
  no determinante, **el sistema deberá** conservar el registro anterior sin
  modificarlo.
- **Si** cambia el cuerpo o el subtítulo y también cambian otros campos, **el
  sistema deberá** crear una nueva versión con los datos disponibles de esa
  ejecución.

### RF-9 — Ventana histórica de 24 horas

El sistema deberá conservar en el histórico activo únicamente las versiones
cuya fecha de detección esté dentro de las últimas 24 horas.

**Criterios de aceptación (EARS):**

- **Cuando** se actualicen los datos, **el sistema deberá** mantener las
  noticias y versiones detectadas dentro de las últimas 24 horas.
- **Si** una versión supera las 24 horas desde su fecha de detección, **el
  sistema deberá** dejar de incluirla en el histórico activo.
- **Si** una noticia solo tiene versiones fuera de la ventana, **el sistema
  deberá** excluirla del histórico activo.

### RF-10 — Selección de las últimas 72 horas

El sistema deberá producir una selección independiente de las noticias y
versiones detectadas durante las últimas 72 horas. La salida se escribe en
`noticias_72h.json`.

**Criterios de aceptación (EARS):**

- **Cuando** se actualicen los datos, **el sistema deberá** incluir las noticias
  y nuevas versiones cuya fecha de detección esté dentro de las últimas 72
  horas.
- **Si** una noticia no tiene una detección dentro de las últimas 72 horas,
  **el sistema deberá** excluirla de esa selección.
- **El sistema no deberá** calcular importancia, ranking ni tendencias como
  parte de este MVP.

### RF-11 — Ejecución bajo demanda y programada

El sistema deberá admitir ejecuciones iniciadas bajo demanda y ejecuciones
automáticas programadas.

**Criterios de aceptación (EARS):**

- **Cuando** se solicite una ejecución bajo demanda, **el sistema deberá**
  aplicar las mismas reglas de extracción, validación, persistencia y
  notificación.
- **Cuando** se active una ejecución programada, **el sistema deberá** aplicar
  las mismas reglas que en una ejecución bajo demanda.
- **Cuando** se use programación recurrente, **el sistema deberá** iniciar una
  ejecución cada hora; no se pierde la ejecución bajo demanda.
- **Si** se inicia una ejecución mientras otra sigue activa, **el sistema
  deberá** evitar que una ejecución incompleta elimine o sustituya datos
  válidos de la otra.

### RF-12 — Compatibilidad del formato de salida

El sistema deberá conservar la compatibilidad con el formato JSON existente.

**Criterios de aceptación (EARS):**

- **Siempre que** se genere o actualice información, **el sistema deberá**
  conservar los campos, tipos y estructura del formato vigente.
- **El sistema no deberá** renombrar, eliminar ni cambiar unilateralmente los
  campos existentes.
- **Cuando** se cree una nueva versión, **el sistema deberá** representarla
  usando el mismo contrato que una noticia normal.

### RF-13 — Salida adicional TOON sin pérdida para noticias de 24 horas

El sistema deberá producir, además de la salida JSON existente de noticias de
24 horas, una representación **TOON** con la misma información. El JSON
existente permanece y continúa siendo canónico; no se añade salida TOON para
noticias de 72 horas ni se altera su contenido.

**Criterios de aceptación (EARS):**

- **Cuando** la salida JSON de noticias de 24 horas se cree o actualice, **el
  sistema deberá** crear o actualizar simultáneamente una salida TOON de las
  mismas noticias.
- **Cuando** se compare el valor decodificado de la salida TOON con el valor
  JSON correspondiente, **el sistema deberá** obtener la misma lista, objetos,
  valores y metadatos, sin normalizar etiquetas, Unicode, espacios, saltos de
  línea ni contenido editorial.
- **El sistema no deberá** añadir, eliminar, renombrar ni cambiar el tipo de
  ningún campo; `subtitle`, `image`, `tags`, `hash`, `scraped_at` y el resto
  del contrato vigente se conservan.
- **Si** la conversión o la persistencia no puede completarse, **el sistema
  no deberá** dejar silenciosamente una salida TOON obsoleta presentándola
  como actualizada; las salidas anteriores se conservan o se restauran ante un
  fallo.
- **El sistema no deberá** procesar, inferir, traducir, deduplicar, filtrar ni
  enriquecer noticias únicamente para producir la salida TOON.

## Requisitos no funcionales

- **RNF-1 — Escalabilidad funcional:** la incorporación futura de nuevos
  periódicos no deberá exigir cambiar el contrato de datos ni las reglas
  generales de validación.
- **RNF-2 — Independencia:** un fallo de una fuente deberá estar aislado y no
  comprometer los resultados válidos de las demás.
- **RNF-3 — Integridad:** nunca se deberán sobrescribir datos válidos anteriores
  con un resultado vacío, parcial no confirmado o fallido.
- **RNF-4 — Determinismo:** las pruebas deberán poder ejecutarse localmente con
  datos controlados, sin depender de periódicos reales, servicios externos ni
  proveedores de IA.
- **RNF-5 — Compatibilidad:** los cambios deberán preservar el contrato de datos
  consumido actualmente.
- **RNF-6 — Trazabilidad:** cada ejecución deberá permitir distinguir fuentes
  completadas, parcialmente fallidas y fallidas, así como noticias válidas e
  inválidas.
- **RNF-7 — Idioma:** las notificaciones, errores y mensajes del proceso
  deberán estar redactados en español.
- **RNF-8 — Fechas:** las fechas utilizadas para versionado y ventanas
  temporales deberán ser comparables y expresarse en UTC.

## Casos límite

- Una fuente no responde.
- Una llamada web devuelve un error, una respuesta vacía o datos inválidos.
- Una fuente cambia su estructura.
- Una fuente devuelve resultados parciales y falla después.
- Una fuente devuelve cero noticias.
- Una fuente devuelve cero noticias válidas.
- Fallan varias fuentes en la misma ejecución.
- Falta la URL.
- Falta uno o más campos esenciales.
- Un campo opcional falta, es nulo o tiene un valor vacío.
- Un campo esencial contiene solo espacios o un placeholder.
- Una noticia en español contiene tildes, `ñ`, `ü`, `¿`, `¡`, `«`, `»`, comillas
  tipográficas, `—`, `–`, `…`, mayúsculas, signos y puntuación editorial.
- Una etiqueta contiene tildes, typografía española, mayúsculas, espacios,
  puntuación, duplicados o formato original que no debe alterar.
- La misma noticia aparece varias veces en una ejecución.
- La misma URL aparece sin cambios en cuerpo y subtítulo.
- La misma URL aparece con cambios en cuerpo, subtítulo o ambos.
- Solo cambia el título, autor, imagen, etiquetas u otro campo no determinante.
- La URL tiene fragmentos, parámetros, redirecciones o variantes de formato.
- Dos URLs distintas apuntan a la misma noticia.
- El cuerpo cambia solo por espacios, HTML, publicidad o contenido dinámico.
- Existen etiquetas duplicadas, vacías o con diferencias de formato.
- La fecha de una noticia falta, es inválida o está en el futuro.
- Una versión coincide exactamente con el límite de 72 horas o 24 horas.
- Una noticia tiene versiones dentro y fuera de la ventana histórica.
- Una actualización falla durante la persistencia.
- Una ejecución manual coincide con una ejecución programada.
- Una ejecución se interrumpe después de obtener solo parte de las fuentes.
- Una fuente falla en la primera ejecución y no tiene datos anteriores.
- Los datos históricos contienen registros antiguos que no cumplen los campos
  obligatorios actuales.

## Fuera de alcance

- Añadir periódicos adicionales más allá de las diez fuentes incluidas.
- Establecer un límite global de duración de una ejecución.
- Calcular importancia, ranking o tendencias.
- Procesar etiquetas, inferir etiquetas nuevas o establecer relaciones entre
  etiquetas.
- Reintentar automáticamente llamadas web fallidas por causas distintas de
  HTTP 403. Las respuestas HTTP 403 admiten hasta 8 reintentos adicionales con
  una espera de 2 segundos por petición, como se define en RF-5.
- Añadir, renombrar o migrar campos del contrato JSON.
- Crear una interfaz de usuario específica para visualizar los resultados.
- Cambiar la estructura o el contrato de datos consumido por el frontend.
- Conservar un histórico activo superior a 24 horas.
- Garantizar la disponibilidad o estabilidad de páginas de terceros.
- Resolver automáticamente dos URLs distintas que apunten a la misma noticia.

## Criterios de finalización

- Las diez fuentes incluidas intentan obtener todos sus resultados accesibles.
- ABC debe obtener sus noticias y etiquetas explícitas sin impedir la extracción
  de las demás.
- Las noticias sin URL, título, subtítulo, cuerpo o autor se descartan y
  notifican.
- Los campos opcionales ausentes se conservan con valores compatibles.
- Las etiquetas explícitas se conservan sin normalización, filtrado,
  deduplicación, inferencia ni traducción.
- Un fallo de una fuente no detiene las demás.
- Los resultados válidos obtenidos antes de un fallo se conservan.
- Los datos anteriores se conservan cuando una fuente falla o queda sin
  resultados válidos.
- Las versiones se crean cuando cambia el cuerpo, el subtítulo o ambos.
- Los cambios aislados de título, autor, imagen o etiquetas no modifican el
  registro anterior.
- Las fechas de detección y las ventanas temporales usan UTC.
- Se mantienen el histórico activo de 24 horas y la selección independiente de 72 horas.
- Se admiten ejecuciones bajo demanda y programadas.
- Las ejecuciones concurrentes no eliminan datos válidos.
- El resumen de resultados identifica estados, fallos y descartes.
- Se mantiene la compatibilidad del formato JSON existente.
- `noticias_24h` tiene una salida adicional TOON sin pérdida, sincronizada con
  `noticias_24h.json` en cada actualización; `noticias_72h.json` no cambia.
- Existen pruebas deterministas para cada requisito funcional y para los casos
  límite relevantes.

## Dudas abiertas

No quedan dudas funcionales abiertas para el alcance de este MVP. La ejecución
programada es cada hora. El límite global de duración pertenece al plan
operativo, no a esta especificación.
