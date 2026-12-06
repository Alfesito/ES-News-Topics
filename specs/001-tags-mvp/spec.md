# Especificación 001 — MVP de tags

## Contexto y objetivo

El proyecto produce noticias estructuradas para consumidores posteriores de
actualidad y tendencias. Hoy la calidad de `tags` no es suficiente: aparecen
palabras sin valor editorial como «Como», «Cómo», «Sobre» o «De», ruido,
duplicados, variantes equivalentes, números aislados, placeholders,
newsletters, suscripciones y etiquetas promocionales.

Este MVP define una funcionalidad separada de **tags** para noticias procesadas
en su alcance. El objetivo es que cada noticia tratada tenga una lista `tags`
de strings válidos, normalizados, filtrados y sin duplicados; que se construya
un diccionario dinámico de tags recientes con peso y tags próximos; que se
puedan enriquecer noticias con inferencia conservadora desde ese diccionario;
y que se produzca análisis de tendencias basado en el uso real de tags en las
últimas 24 horas.

La funcionalidad preserva el contrato de la noticia. `tags` sigue siendo una
lista de strings, no se añaden campos, no se renombran campos, no se cambian
tipos y no se alteran otros datos de la noticia. Los tags no determinan la
identidad ni el versionado de una noticia; una noticia no se rechaza por tener
tags ausentes, malformados, ruidosos, sin ningún tag válido o por no poder
inferir ninguno. Los tags no son determinantes de versión, `hash`, identidad ni
contenido.

### Precedencia y relación con la especificación de scraping

Esta especificación es una funcionalidad separada que amplía la base previa
sobre tags. No modifica ni intenta reescribir la especificación de scraping.

Se reconoce el conflicto con reglas previas que decían no inferir etiquetas
nuevas, no calcular importancia/ranking/tendencias y excluir eso del alcance.
Queda resuelto para implementar sin ambigüedad: **`001-tags-mvp` prevalece
para tags**; la especificación de scraping sigue vigente en todo lo no
contradictorio; no se reescribe ahora la otra especificación. Esta spec no
silencia el conflicto, sino que fija precedencia explícita.

### No inferencia nueva vs. inferencia conservadora

No se crea ningún tag que no esté ya explícitamente presente en la noticia o
que no exista en el diccionario de tags de 24 h. Un tag no explícito en la
noticia puede aparecer en `tags` solo si está en el diccionario de 24 h y hay
coincidencia normalizada clara. No se crean tags nuevos en el sistema, no se
usan sinónimos, no se usa proximidad como sinónimo, no se infiere por tags
próximos, no se infiere por similitud aproximada, no se infiere por proveedores
externos y no se infiere ante duda.

## Datos utilizados

- **Noticia**: registro con `id`, `newspaper`, `date`, `tags`, `title`,
  `subtitle`, `url`, `author`, `image`, `body`, `scraped_at`, `hash` y
  metadatos ya existentes. Esta funcionalidad usa especialmente `tags`,
  `title`, `subtitle`, `newspaper`, `id`, `url`, `date`, `scraped_at`, `hash` y
  `image`, sin cambiar su contrato. El campo `body` se preserva sin modificar,
  pero no se usa como evidencia para asociar tags, construir diccionario,
  inferir ni calcular tendencias.
- **Campos contractuales:** `subtitle` es el nombre actual; no se crea ni
  renombra a `subtitles`. `image` no se toca; conserva su forma actual. No se
  usa `scrapped_at`; el campo de recolección es `scraped_at`. `tags` sigue
  siendo lista de strings. No se añaden campos de peso, tendencia, proximidad,
  inferencia, trazabilidad, orden ni error a la noticia.
- **Tags originales:** etiquetas explícitamente marcadas por el periódico como
  tags/keywords/temas. No cuentan como tag explícito válido las secciones,
  categorías, migas de navegación, nombres de autor, nombres de periódico,
  enlaces relacionados ni texto arbitrario sin marcación de tag.
- **Tags explícitos normalizados:** tags originales que sobreviven a limpieza,
  normalización y filtrado de ruido. Se conservan aunque no existan en ningún
  catálogo previo, no se traducen y no pierden su idioma.
- **Contenido para verificar inferencia:** título y subtítulo de la noticia,
  comparados con la misma normalización usada para tags. No se considera el
  cuerpo (`body`) ni ningún otro campo para inferencia; `body` se preserva sin
  modificar pero no aporta evidencia. Campo inválido, no texto, vacío, solo
  espacios o ausente se trata como ausente para matching; no impide procesar
  tags explícitos ni rechazar la noticia por tags.
- **Entrada por defecto:** una única instantánea ya scrapeada de noticias de las
  últimas 24 horas sirve tanto para procesar noticias como para construir el
  diccionario; no se añade una segunda fuente histórica. Si la instantánea no
  contiene evidencia de `(t-48h,t-24h]`, `peso_anterior=0`, sin inventar peso.
  Puede requerirse red para obtener la instantánea, pero no para inferir tags;
  no se hace scraping ni se consultan proveedores externos de tags.
- **Diccionario de tags de 24 h:** conjunto de entradas construidas a partir de
  tags explícitos normalizados de noticias publicadas en la ventana actual.
  Cada entrada contiene al menos: `tag` o `forma_visible`, `clave`,
  `fecha_ultima_actualizacion`, `peso_actual`, `peso_anterior`, `variacion`,
  `estado`, `proximos`. Los tags inferidos no se usan como evidencia original
  para construir peso, proximidad ni diccionario.
- **Fecha de publicación:** `date`, interpretada en UTC cuando sea comparable.
  No se usa `scraped_at` como fallback para ventanas. Fecha solo de día se
  interpreta como medianoche UTC. Fecha ausente, inválida o futura no impide
  procesar la noticia, pero la excluye de ventanas temporales del diccionario,
  tendencias e importancia.
- **Instante de referencia `t_ref`:** inicio del lote en UTC. No se calcula por
  noticia, no se actualiza durante el lote y no se usa hora de fin de
  procesamiento.
- **Ventana actual de 24 h:** noticias publicadas con `date` dentro de
  `(t_ref - 24 h, t_ref]`, sin futuras. El límite `t_ref - 24 h` queda fuera.
- **Ventana anterior de 24 h:** noticias publicadas con `date` dentro de
  `(t_ref - 48 h, t_ref - 24 h]`. El límite `t_ref - 48 h` queda fuera; el
  límite `t_ref - 24 h` pertenece a la ventana anterior, no a la actual.
- **Peso actual:** número de noticias distintas de la ventana actual que tienen
  el tag.
- **Peso anterior:** número de noticias distintas de la ventana anterior
  inmediata que tienen el tag. No es acumulado, no es snapshot arbitrario y no
  es peso antes de última actualización.
- **Variación:** `peso_actual - peso_anterior`, numérica absoluta; no
  porcentaje, no infinito.
- **Estado de tendencia:** `subida`, `bajada`, `estable`. `subida` si variación
  `> 0`; `bajada` si variación `< 0`; `estable` si variación `= 0`.
- **Tendencia activa:** entrada con `peso_actual > 0`, o bajada a cero con
  `peso_actual = 0`, `peso_anterior > 0` y variación negativa. `peso_actual=0`
  y `peso_anterior=0` no es tendencia activa, pero se conserva en traza si se
  solicita vista completa. Sin datos no se inventa.
- **Periódico:** `newspaper`, normalizado para contar periódicos distintos. Se
  recorta, colapsan espacios, se ignora caja/tildes y espacios no separables.
  No se inventan alias. Periódico ausente o sin nombre claro no suma para el
  umbral de nueve periódicos, pero no impide procesar sus tags.
- **Noticia distinta:** URL canónica si existe; si no, `id`. No se incluye
  `newspaper` en la identidad. Versiones de la misma noticia no suman varias
  veces. Noticia sin identidad clara no entra en peso, proximidad, tendencias
  ni importancia, pero puede procesarse sus tags. `id` y `url` no se alteran.
- **Noticia reciente:** noticia distinta publicada en la ventana actual con
  datos suficientes para calcular importancia según RF-11.
- **Última versión confirmada:** versión de la misma noticia con `scraped_at`
  UTC válido más reciente; si `scraped_at` falta/es inválido, se usa orden de
  confirmación determinista. `scraped_at` se preserva pero no alimenta ventana
  de publicación. No se inventa; no reescribe histórico. Cualquier regla externa
  de versionado sobre cuerpo/subtítulo no afecta a `body` como evidencia de
  tags; tags no crean versión.

### Normalización

- **Clave de comparación:** Unicode válido en NFC; `casefold`; quitar tildes
  para comparar; recortar bordes; colapsar espacios internos; normalizar
  espacios no separables y saltos de línea a espacio; quitar caracteres
  invisibles/de control para comparar; ignorar puntuación **no editorial** en
  bordes y espaciado; ignorar comillas/puntuación sobrante en bordes.
- **Puntuación editorial protegida:** no se funden tags cuya puntuación interna
  cambia el significado. Ejemplos no exhaustivos: `C` vs. `C++`, `C#`, `.NET`,
  `R&D`, `Rock & roll`, `COVID-19` vs. `COVID-20`, `EE. UU.` vs. otra variante
  no equivalente. Guiones no son equivalentes si cambian el tag editorial.
  `COVID-19`, `COVID 19`, `COVID19`, `covid-19` se comparan como equivalentes
  solo cuando tras remover puntuación no editorial y espacios producen la misma
  clave; no se aplica corrección ortográfica.
- **Salida visible:** Unicode válido en NFC; recortar bordes; colapsar espacios
  internos; quitar comillas/puntuación sobrante en bordes; conservar tildes,
  capitalización correcta, nombres propios, idioma original y puntuación
  editorial. No traducir. No salida canónica en minúsculas. No inventar
  contenido.
- **`eeuu`:** si existe variante `eeuu`, se normaliza como `EE. UU.`; también
  variantes equivalentes `EE UU`, `EE. UU`, `EE. UU.`, `eeuu`, etc. se agrupan
  si producen la misma clave y `EE. UU.` es forma válida; no se elige variante
  peor si existe `EE. UU.`.
- **Equivalencia no léxica:** no se tratan como sinónimos ni equivalentes
  `tag`/`tags`, `noticia`/`noticias`, singular/plural, género, nombres propios,
  variantes con corrección ortográfica, sinónimos ni tags próximos.
- **Mejor forma visible:** entre variantes equivalentes se prefiere Unicode
  válido, tildes correctas, capitalización correcta, puntuación editorial y
  forma limpia; no se usa longitud arbitraria ni diccionario canónico para
  sustituir forma explícita mejor. Empate por primera aparición. Explícito vs.
  inferido no decide forma visible.
- **Ruido protegido mínimo:** vacíos; espacios; puntuación-only; Unicode
  inválido; strings placeholder; «Como»/«Cómo»; «Sobre»; «De»; artículos;
  preposiciones; conjunciones; pronombres; interjecciones; palabras funcionales
  sin valor editorial propio; números aislados; placeholders como «General»,
  «Noticias», «N/A», «n/a», «sin tag», «sin etiqueta», «no tag», «no
  etiqueta», «unknown», «desconocido», string `"null"`, `"undefined"`,
  `"NaN"`, `"None"`, `"sin más"`, etc. cuando no aportan tema editorial;
  newsletters; suscripciones; avisos promocionales; etiquetas destacadas sin
  valor editorial; duplicados normalizados. El conjunto mínimo no autoriza
  eliminar tags editoriales reales; no se añade más ruido a filtrar sin
  aprobación.
- **Número aislado:** `null`, no string y numérico se descartan; string numérico
  aislado (`"2024"`, `"1."`, `"3.14"`, `"+1"`, `"1.000"`, etc.) se descarta si
  no aporta tema editorial; `COVID-19`, `Capítulo 1`, `Copa 2024`, `X-Men` no
  son número aislado.
- **No longitud arbitraria:** no se trunca; no hay mínimo de longitud salvo
  vacío/noise/palabra funcional; no hay máximo de longitud ni de lista sin
  aprobación. Tag de una letra se conserva si es editorial y no palabra
  funcional.
- **Noise no rompe matching:** no se infiere porque un tag ruidoso aparezca en
  texto; noise no entra diccionario; no se cuenta proximidad con noise.
- **Palabra funcional:** filtrado solo si el tag entero es palabra funcional o
  ruido protegido; no se elimina por aparecer dentro de un tag editorial más
  amplio. `De`, `Como`, `Sobre`, etc. no se conservan por coincidir parcial.
- **Nombres propios:** `De`, `Como`, `Sobre`, `General`, `Noticias` como nombre
  propio inequívoco no se eliminan si no corresponden a patrón de ruido
  protegido y no son noise editorial; proximidad no implica sinónimo.

### Instantánea determinista

Para cada lote o ejecución, el diccionario se construye **una vez al inicio** a
partir de los datos ya disponibles, incluida evidencia explícita ya disponible
en el lote, antes de generar resultados. Se pre-escanea la evidencia explícita
sin contar resultados producidos por esta funcionalidad.

La misma instantánea se usa para todas las noticias del lote y para inferencia,
tendencias e importancia. Los tags normalizados o inferidos generados durante
el mismo lote no modifican la instantánea usada para enriquecer otras noticias,
ni la ventana anterior, ni la salida de tendencias. No se re-enriquece en
cascada.

Después, el diccionario se actualiza solo con resultados confirmados, contando
solo tags explícitos normalizados, no inferidos. Si no hay diccionario completo,
se usa la mejor instantánea disponible sin inventar datos; si no hay ninguna,
no se infiere. Si falla construir/actualizar, se conserva diccionario anterior;
no se actualiza parcialmente; no se borra.

## Requisitos funcionales

### RF-1 — Contrato de salida de tags

El sistema deberá producir, para cada noticia tratada, una lista `tags` de
strings válidos, sin `null`, sin objetos, sin entradas vacías y sin duplicados
normalizados, sin alterar el resto del contrato de la noticia.

**Criterios de aceptación (EARS):**

- **Cuando** se procese una noticia, **el sistema deberá** devolver `tags`
  como lista de strings.
- **Cuando** se procese una noticia, **el sistema no deberá** añadir, eliminar,
  renombrar ni cambiar el tipo de ningún otro campo existente.
- **Si** no hay tags explícitos válidos ni inferencia conservadora posible,
  **el sistema deberá** conservar la noticia con `tags` vacío.
- **Si** cambian los tags de una noticia, **el sistema no deberá** crear una
  nueva identidad ni una nueva versión de noticia por ese único cambio.
- **Si** solo cambian tags, **el sistema no deberá** considerar que hay
  versión nueva por tags; no se crea versión por tag explícito, inferido,
  normalización, ruido, deduplicación, orden, diccionario o tendencia.
- **Cuando** una noticia no tenga contenido suficiente para otros procesos,
  **este MVP no deberá** añadir un nuevo motivo de descarte por tags.

### RF-2 — Fuente válida de tags explícitos

El sistema deberá conservar como origen de evidencia únicamente tags
explícitamente marcados por el periódico, tras normalización y filtrado.

**Criterios de aceptación (EARS):**

- **Cuando** una noticia traiga un tag explícito válido, **el sistema deberá**
  conservarlo tras normalizarlo y filtrarlo, aunque no aparezca en el
  diccionario de 24 h ni en ningún catálogo previo.
- **Cuando** una noticia tenga tags explícitos válidos, **el sistema no
  deberá** eliminarlos por añadir tags inferidos.
- **Si** el periódico no marca explícitamente una palabra como tag, **el
  sistema no deberá** convertirla en tag explícito válido.
- **Si** una noticia solo tiene sección, categoría, miga de navegación, autor,
  periódico o texto relacionado sin marcación de tag, **el sistema no deberá**
  tratarlo como tag explícito.
- **Cuando** un tag explícito esté en cualquier idioma o sea un nombre propio,
  **el sistema deberá** conservarlo si no es ruido, sin traducirlo.
- **Cuando** un tag no explícito sea añadido por inferencia, **el sistema no
  deberá** presentarlo como tag explícito en trazabilidad.

### RF-3 — Normalización, Unicode, puntuación y ruido

El sistema deberá normalizar tags sin perder su mejor forma visible, sin fundir
puntuación editorial y sin conservar ruido.

**Criterios de aceptación (EARS):**

- **Cuando** se comparen tags, **el sistema no deberá** distinguir diferencias
  de caja, tildes, puntuación no editorial, espacios no separables, espacios
  repetidos ni puntuación sobrante en bordes.
- **Cuando** se comparen tags, **el sistema deberá** usar Unicode válido en
  NFC, `casefold`, quita de tildes para clave, recorte y colapso de espacios.
- **Cuando** se limpie un tag, **el sistema deberá** eliminar espacios sobrantes
  en bordes, colapsar espacios internos repetidos, quitar comillas o puntuación
  sobrante en bordes, eliminar caracteres invisibles/de control no editoriales
  y conservar puntuación interna relevante.
- **Cuando** se elija la forma visible, **el sistema deberá** conservar la mejor
  representación disponible, preferentemente con tildes y capitalización
  correcta.
- **Cuando** dos variantes sean equivalentes por caja, tildes, puntuación no
  editorial, espacios o guiones no editoriales, **el sistema deberá** producir
  una única entrada.
- **Cuando** una variante cambie puntuación editorial interna, **el sistema no
  deberá** fundirla con otra si cambia el significado.
- **Si** existe la variante `eeuu`, **el sistema deberá** normalizarla como
  `EE. UU.`, agrupando variantes equivalentes como `EE UU`, `EE. UU`, `EE. UU.`
  y `eeuu`.
- **Si** una variante no tiene tildes o capitalización correcta pero otra
  variante equivalente sí la tiene, **el sistema deberá** preferir la variante
  más completa y correcta.
- **Cuando** no pueda determinarse una forma visible mejor, **el sistema deberá**
  conservar una forma limpia derivada del tag original, sin inventar contenido.
- **Si** una entrada está vacía, es solo espacios, es solo puntuación, es `null`,
  no es string, es Unicode inválido o queda vacía tras normalizar, **el sistema
  deberá** descartarla.
- **Cuando** un tag sea `"null"`, `"undefined"`, `"NaN"`, `"None"`, `"N/A"`,
  `"n/a"`, `"sin tag"`, `"sin etiqueta"`, `"no tag"`, `"no etiqueta"`,
  `"unknown"`, `"desconocido"`, `"?"`, `"-"`, `"—"`, `"..."`, comillas vacías o
  placeholder no editorial, **el sistema deberá** descartarlo.
- **Cuando** un tag esté vacío, sea solo espacios, sea solo puntuación, no sea
  texto válido, sea `null`, sea número aislado o placeholder, **el sistema
  deberá** descartarlo.
- **Cuando** una entrada no sea string, sea numérica, booleana, objeto, lista,
  `null`, solo espacios, solo puntuación o solo comillas, **el sistema deberá**
  descartar esa entrada sin descartar la noticia ni el resto de tags válidos.
- **Cuando** un tag sea ruido, palabra funcional, placeholder, newsletter,
  suscripción, aviso promocionado, etiqueta destacada sin valor editorial o
  duplicado normalizado, **el sistema deberá** descartarlo.
- **Cuando** un tag sea «Como», «Cómo», «Sobre», «De», artículo, preposición,
  conjunción, pronombre, interjección u otra palabra funcional sin valor
  editorial propio, **el sistema deberá** descartarlo.
- **Cuando** un placeholder como «General» o «Noticias» no aporte tema
  editorial, **el sistema deberá** descartarlo.
- **Si** una palabra funcional forma parte de un tag editorial más amplio y
  completo, **el sistema no deberá** descartar el tag solo por contenerla.
- **Si** una palabra parece ruido pero es nombre propio, topónimo, entidad,
  obra o tema editorial inequívoco, **el sistema no deberá** descartarla por
  coincidir parcialmente con una palabra funcional.
- **Cuando** no se pueda normalizar una entrada con seguridad, **el sistema
  deberá** descartar esa entrada y no inventar su contenido.
- **Si** no se puede determinar si un tag es ruido, **el sistema no deberá**
  añadirlo como inferido; solo podrá conservarlo como tag explícito normalizado
  si no corresponde a patrón de ruido protegido.
- **Cuando** se evalúe equivalencia, **el sistema no deberá** aplicar sinónimo,
  singular/plural, género, corrección ortográfica, variación léxica, proximidad
  ni semántica.

El conjunto mínimo protegido no autoriza a eliminar tags editoriales reales; no
se añade más ruido a filtrar silenciosamente.

### RF-4 — Deduplicación, orden y selección de variante

El sistema deberá deduplicar tags equivalentes y ordenar la salida de forma
determinista, conservando primero los tags explícitos y después los inferidos.

**Criterios de aceptación (EARS):**

- **Cuando** una noticia tenga varias variantes equivalentes, **el sistema
  deberá** conservar una sola entrada.
- **Cuando** una entrada tenga primera aparición, **el sistema deberá** situarla
  en la posición de esa primera aparición.
- **Cuando** existan varias formas visibles equivalentes, **el sistema deberá**
  elegir la mejor forma visible, no necesariamente la primera, pero la posición
  será la de la primera aparición.
- **Cuando** se conserven tags explícitos, **el sistema deberá** mantener su
  orden original relativo.
- **Cuando** se añadan tags inferidos, **el sistema deberá** colocarlos después
  de los tags explícitos, por primera coincidencia en título, luego subtítulo;
  empate por clave de comparación.
- **Cuando** una coincidencia se repita, **el sistema deberá** usar la primera
  coincidencia para orden.
- **Cuando** un tag inferido coincida con un tag explícito ya presente, **el
  sistema no deberá** añadirlo dos veces.
- **Cuando** haya empate de orden, **el sistema no deberá** depender de
  aleatoriedad, orden de lectura inestable, orden de periódicos ni orden de
  entrada no garantizado.
- **Cuando** haya misma instantánea, mismos datos y mismo orden de entrada
  garantizado, **el sistema deberá** producir misma salida de `tags`.

### RF-5 — Degradación robusta ante datos malformados

El sistema no deberá descartar una noticia ni romper el lote únicamente porque
sus tags sean ausentes o estén malformados.

**Criterios de aceptación (EARS):**

- **Si** `tags` está ausente, es `null`, no es lista, es lista vacía o contiene
  valores no válidos, **el sistema deberá** conservar la noticia y tratar como
  no explícitos los valores no utilizables.
- **Si** una entrada dentro de `tags` no es string, está vacía, es `null`, es
  numérica, booleana, objeto, lista, solo espacios, solo puntuación, Unicode
  inválido o queda vacía tras normalizar, **el sistema deberá** descartar esa
  entrada sin descartar la noticia ni el resto de tags válidos.
- **Si** una noticia no trae tags explícitos válidos, **el sistema deberá**
  comprobar inferencia conservadora contra el diccionario de 24 h y, si no hay
  coincidencia clara, conservarla con `tags` vacío.
- **Si** `title` o `subtitle` falta, es `null`, no es texto válido, está
  vacío, es solo espacios, contiene Unicode inválido o no permite match, **el
  sistema no deberá** inferir desde ese campo; podrá inferir desde el otro
  campo válido; los tags explícitos válidos se conservan. `body` no participa
  en matching; `body` ausente, vacío, `null`, no texto o Unicode inválido no
  impide inferir desde `title` o `subtitle`.
- **Si** `title` o `subtitle` son inválidos, **el sistema no deberá** rechazar
  noticia por tags.
- **Si** una noticia no tiene contenido suficiente para otros procesos, **este
  MVP no deberá** añadir un nuevo motivo de descarte por tags.

### RF-6 — Diccionario dinámico de tags de 24 horas

El sistema deberá construir y actualizar un diccionario de tags recientes a
partir de evidencia explícita normalizada.

**Criterios de aceptación (EARS):**

- **Cuando** se construya el diccionario, **el sistema deberá** incluir tags
  explícitos normalizados y no descartados de noticias distintas publicadas en
  la ventana actual `(t_ref - 24 h, t_ref]`.
- **Cuando** se construya el diccionario, **el sistema no deberá** incluir
  ruido, placeholders, newsletters, suscripciones, números aislados, palabras
  funcionales, duplicados normalizados ni tags inferidos como evidencia
  original.
- **Cuando** una noticia tenga la misma tag varias veces, **el sistema deberá**
  contarla una sola vez para el peso de ese tag.
- **Cuando** una noticia tenga varias versiones, **el sistema no deberá**
  contarla varias veces; usará la última versión confirmada.
- **Cuando** la misma noticia aparezca varias veces en el lote, **el sistema
  deberá** deduplicarla antes de contar.
- **Cuando** una entrada se actualice, **el sistema deberá** conservar
  `forma_visible`, `clave`, `fecha_ultima_actualizacion`, `peso_actual`,
  `peso_anterior`, `variacion`, `estado`, `proximos`.
- **Cuando** se calcule el peso actual, **el sistema deberá** contar noticias
  distintas de la ventana actual con el tag.
- **Cuando** se calcule el peso anterior, **el sistema deberá** contar noticias
  distintas de la ventana anterior `(t_ref - 48 h, t_ref - 24 h]`.
- **Si** no hay noticias con el tag en la ventana, **el sistema deberá** usar
  peso 0 para esa ventana.
- **Si** no hay diccionario disponible o está incompleto, **el sistema no
  deberá** romper el procesamiento de tags explícitos ni inventar entradas.
- **Cuando** se actualice el diccionario tras confirmar resultados, **el
  sistema no deberá** contar tags inferidos como tags explícitos del periódico.
- **Si** no se puede construir diccionario, **el sistema no deberá** impedir
  procesamiento explícito; no se actualiza con resultados no confirmados.
- **Si** falla actualización a mitad, **el sistema deberá** conservar diccionario
  anterior; no actualización parcial; no borrar datos válidos.
- **Cuando** se lea diccionario, **el sistema no deberá** actualizarlo por esa
  lectura.
- **Cuando** haya noticia sin identidad clara, **el sistema no deberá** contarla
  para peso/proximidad/tendencia/importancia, pero podrá procesar sus tags.
- **Cuando** haya `scraped_at` inválido/ausente, **el sistema deberá** preservar
  campo; no afectar ventana de `date`; usar solo orden de confirmación si se
  necesita última versión; no inventar.
- **Cuando** haya `date` inválida/ausente/futura, **el sistema deberá** excluir
  noticia de ventanas sin impedir procesarla.

### RF-7 — Tags próximos por co-ocurrencia

El sistema deberá calcular tags próximos por co-ocurrencia, sin tratarlos como
sinónimos ni como evidencia suficiente para añadir un tag.

**Criterios de aceptación (EARS):**

- **Cuando** dos tags distintos aparezcan juntos en la misma noticia, **el
  sistema deberá** registrar relación entre ambos en ambas direcciones.
- **Cuando** un par de tags aparezca junto en la misma noticia en al menos
  **nueve periódicos distintos** dentro del diccionario de 24 h, **el sistema
  deberá** marcar cada tag como próximo del otro.
- **Cuando** se evalúe un par, **el sistema deberá** considerar solo tags
  explícitos normalizados no-ruido, no inferidos.
- **Cuando** se evalúe un par, **el sistema deberá** tratar par no ordenado,
  no contar tag consigo mismo, contar noticia una vez, contar periódico
  normalizado una vez y no contar versiones.
- **Si** un par aparece varias veces en el mismo periódico pero en menos de
  nueve periódicos distintos, **el sistema no deberá** marcarlo como próximo
  para superar el umbral.
- **Si** un par aparece en periódicos no normalizados o alias no autorizados,
  **el sistema no deberá** contarlos como periódicos distintos.
- **Si** un periódico está ausente, **el sistema no deberá** sumarlo al umbral.
- **Si** una noticia no tiene identidad clara, **el sistema no deberá** usarla
  para proximidad.
- **Si** un tag aparece consigo mismo, **el sistema no deberá** crear relación
  de proximidad consigo mismo.
- **Cuando** haya tags próximos, **el sistema no deberá** fusionarlos, marcarlos
  como sinónimos, eliminarlos como duplicados ni inferirlos por proximidad.
- **Cuando** se listen tags próximos, **el sistema deberá** ordenar por número
  de periódicos coincidentes descendente; empate por clave de comparación.
- **Si** no se alcanza el umbral de nueve periódicos, **el sistema deberá**
  dejar lista de tags próximos vacía.
- **Si** proximidad es transitiva, **el sistema no deberá** inferir; no se exige
  cierre transitivo.

### RF-8 — Inferencia conservadora desde el diccionario

El sistema podrá enriquecer noticias con tags del diccionario de 24 h, siempre
con evidencia clara y sin crear tags arbitrarios.

**Criterios de aceptación (EARS):**

- **Cuando** exista diccionario disponible, **el sistema podrá** añadir tags
  del diccionario a noticias con tags explícitos válidos y a noticias sin tags
  explícitos válidos.
- **Cuando** se añada un tag no explícito, **el sistema deberá** verificar que
  ese tag exista en diccionario de 24 h no-ruido.
- **Cuando** se añada un tag no explícito, **el sistema deberá** verificar
  coincidencia normalizada clara en título o subtítulo. `body` no cuenta como
  evidencia.
- **Cuando** se evalúe coincidencia, **el sistema deberá** aceptar tag o variante
  equivalente como mención completa, no como subcadena dentro de otra palabra.
- **Cuando** se evalúe coincidencia, **el sistema deberá** aplicar misma
  normalización Unicode/caja/tildes/puntuación no editorial; no aplicar
  corrección ortográfica agresiva.
- **Cuando** se evalúe coincidencia multiword, **el sistema deberá** aceptar
  tag completo aunque haya espacios/puntuación separadora no editorial; no
  substring.
- **Cuando** se evalúe coincidencia, **el sistema no deberá** aceptar similitud
  aproximada, inferencia semántica, predicción por modelo, proximidad, sinónimo,
  singular/plural, género, corrección ortográfica ni relevancia vaga como
  evidencia suficiente.
- **Si** el tag está negado, contradicho, solo citado, solo en URL, solo en
  código, solo en nombre de autor, solo en metadato, solo como ejemplo o con
  contexto que lo invalida, **el sistema no deberá** inferirlo.
- **Si** el tag candidato sea ruido, placeholder, newsletter, número aislado o
  palabra funcional, **el sistema no deberá** añadirlo aunque esté en diccionario.
- **Si** hay duda sobre si el tag encaja, **el sistema no deberá** añadirlo.
- **Cuando** un tag sea meramente próximo, **el sistema no deberá** añadirlo
  solo por proximidad; la proximidad no sustituye evidencia propia ni sinónimo.
- **Cuando** `peso_actual`, `peso_anterior`, `proximos` o `estado` sean bajos,
  altos o inexistentes, **el sistema no deberá** exigir umbral adicional ni
  usar peso como requisito para inferir; `peso_actual=0` no impide si existe
  entrada no-ruido y hay match claro.
- **Cuando** una noticia no traiga tags explícitos válidos, **el sistema deberá**
  comprobar si se puede añadir algún tag actual del diccionario; si no, **el
  sistema deberá** mantenerla sin tags.
- **Cuando** una noticia ya tenga tags explícitos válidos, **el sistema podrá**
  complementarla con tags inferidos, pero no deberá quitar ni sustituir
  explícitos.
- **Si** no hay diccionario disponible, está vacío o no hay coincidencia clara,
  **el sistema no deberá** inferir; conservará tags explícitos normalizados o
  lista vacía.
- **Cuando** un tag inferido ya esté presente como explícito normalizado o ya
  haya sido inferido, **el sistema no deberá** duplicarlo.
- **Cuando** se produzca salida `tags`, **el sistema deberá** mantener lista de
  strings; no añadir subcampos a tag; trazabilidad va en salida separada.
- **Cuando** se use peso, `peso_actual` no se cuenta como autoconteo extra ni
  denominador; no se usa peso para filtrar; no se añade scoring adicional.
- **Cuando** se infiera un tag, **el sistema no deberá** contar ese tag inferido
  como evidencia para diccionario, peso, proximidad ni otras inferencias en la
  misma instantánea.

### RF-9 — Análisis de tendencias de tags

El sistema deberá producir análisis de tendencias para tags usando el
diccionario de 24 h, sin modificar el contrato de noticia.

**Criterios de aceptación (EARS):**

- **Cuando** se analice una ventana, **el sistema deberá** producir salida
  separada, no añadir campos a noticia ni mezclar tendencias en `tags`.
- **Cuando** se analice una ventana, **el sistema deberá** ordenar por
  `peso_actual` descendente.
- **Cuando** se analice una ventana, **el sistema deberá** incluir `tag`,
  `peso_actual`, `peso_anterior`, `variacion`, `estado`, `proximos`.
- **Cuando** se analice una ventana, **el sistema deberá** producir
  `tendencias_activas`, `traza`, `noticias_mas_importantes`, `avisos`,
  `errores`, `trazabilidad`.
- **Cuando** `peso_actual - peso_anterior` sea mayor que 0, **el sistema deberá**
  marcar `subida`.
- **Cuando** `peso_actual - peso_anterior` sea menor que 0, **el sistema deberá**
  marcar `bajada`.
- **Cuando** `peso_actual - peso_anterior` sea 0, **el sistema deberá** marcar
  `estable`.
- **Si** `peso_anterior=0` y `peso_actual>0`, **el sistema deberá** marcar
  subida con variación positiva igual a `peso_actual`; no inventar porcentaje
  infinito.
- **Si** `peso_anterior=0` y `peso_actual=0`, **el sistema deberá** marcar
  estable con variación 0; no contarlo como tendencia activa; conservarlo en
  `traza` si vista completa.
- **Si** `peso_actual=0` y `peso_anterior>0`, **el sistema deberá** marcar
  bajada con variación negativa; contarlo como tendencia activa por bajada a
  cero; no eliminar traza.
- **Si** `peso_actual=0` y `peso_anterior=0`, **el sistema no deberá** contarlo
  como activa.
- **Si** tag solo está en ventana anterior, **el sistema deberá** considerar
  `peso_actual=0`; si `peso_anterior>0`, marcar bajada a cero si hay traza;
  no inventar peso actual.
- **Si** tag solo está en ventana actual, **el sistema deberá** considerar
  `peso_anterior=0`; no inventar peso anterior.
- **Cuando** no hay ventana anterior, **el sistema no deberá** inventar peso
  anterior; si no hay noticia previa comparable, `peso_anterior=0`;
  `sin variacion comparable` solo se usa en `traza` si no hay datos suficientes
  para construir comparación, no para ventana anterior vacía; no salida activa
  por 0/0.
- **Si** no hay datos suficientes, ventana anterior, diccionario o tags, **el
  sistema deberá** producir salida vacía o parcial sin variación comparable,
  sin fallar; no inventar valores.
- **Cuando** haya empate de `peso_actual`, **el sistema deberá** ordenar por
  mayor variación, mayor `peso_anterior`, clave de comparación.
- **Cuando** haya tags próximos, **el sistema podrá** incluirlos como contexto;
  no tratarlos como sinónimos ni evidencia suficiente.
- **Cuando** se use diccionario para mejorar tendencias, **el sistema deberá**
  usar peso y proximidad sin inventar evidencia.
- **Cuando** falle análisis de tendencias, **el sistema no deberá** impedir
  procesamiento normal de tags si RF-8 puede operar con datos disponibles.
- **Cuando** se genere salida de tendencias, **el sistema no deberá** cambiar
  `tags`, añadir campos a noticia ni borrar datos.
- **Si** no hay `id`/URL para identidad, **el sistema no deberá** contar
  noticia para tendencia.

### RF-10 — Noticias más importantes

El sistema deberá poder identificar noticias más importantes dentro de la
ventana actual usando el peso de sus tags, sin inventar importancia editorial.

**Criterios de aceptación (EARS):**

- **Cuando** se rankeen noticias, **el sistema deberá** considerar noticias
  distintas de menos de 24 horas en la ventana actual.
- **Cuando** se calcule importancia, **el sistema deberá** usar suma del
  `peso_actual` de los tags válidos de la noticia, contando cada tag una sola
  vez por noticia.
- **Cuando** se calcule importancia, **el sistema no deberá** sumar varias veces
  el mismo tag duplicado dentro de una noticia.
- **Cuando** un tag inferido esté en `tags`, **el sistema podrá** usar su peso
  si existe en diccionario; peso del diccionario sigue construyéndose solo con
  evidencia explícita.
- **Cuando** se calcule importancia, **el sistema deberá** usar la misma
  instantánea inicial usada para inferencia y tendencias; no post-update.
- **Cuando** se calcule importancia, **el sistema no deberá** añadir autoconteo
  extra, denominador, scoring adicional, ponderación adicional ni importancia
  editorial subjetiva.
- **Cuando** una noticia no tenga tags válidos o sus tags tengan peso 0, **el
  sistema deberá** darle importancia 0.
- **Cuando** una noticia tenga importancia 0, **el sistema podrá** incluirla al
  final si hay noticia reciente válida; no se inventa puntuación.
- **Si** no hay noticia en diccionario para un tag, **el sistema no deberá**
  inventar peso; ese tag no suma.
- **Si** no hay `id`/URL canónica para identidad, **el sistema no deberá**
  contar noticia para importancia.
- **Cuando** haya empate de importancia, **el sistema deberá** ordenar por más
  tags válidos, mayor peso máximo de tag, fecha de publicación más reciente,
  URL canónica, `id`, clave de tags; sin `id`/URL al final; sin aleatoriedad.
- **Si** no hay noticias recientes suficientes, **el sistema deberá** producir
  lista vacía sin fallar.

### RF-11 — No reprocesamiento de histórico

El sistema no deberá migrar ni reescribir noticias ya persistidas únicamente
por esta funcionalidad.

**Criterios de aceptación (EARS):**

- **Cuando** se aplique esta funcionalidad, **el sistema deberá** procesar
  noticias nuevas o noticias que entran en este proceso, no reescribir
  histórico.
- **Si** se lean noticias recientes para construir diccionario, **el sistema no
  deberá** modificar esas noticias por esa lectura.
- **Cuando** se construya diccionario, **el sistema podrá** leer evidencia
  reciente, pero no reprocesar ni actualizar noticias antiguas como migración.
- **Cuando** una noticia no sea procesada por esta funcionalidad, **el sistema
  no deberá** cambiar sus tags.
- **Cuando** la misma noticia se repita con misma instantánea, **el sistema no
  deberá** duplicar, acumular ni reescribir.
- **Cuando** la misma noticia se repita en mismo lote, **el sistema deberá**
  deduplicar antes de contar y procesar una vez.
- **Cuando** haya nueva versión confirmada, **el sistema podrá** procesar esa
  noticia sin borrar versión anterior; no reescribir histórico no procesado.
- **Cuando** una noticia ya tratada vuelva a procesarse por entrada repetida,
  **el sistema no deberá** acumular cambios; no se aplica migración.
- **Si** no se persiste resultado, **el sistema no deberá** actualizar diccionario
  con ese resultado no confirmado.

### RF-12 — Preservación de datos y no efectos colaterales

El sistema deberá preservar datos existentes y no cambiar identidad, versionado
ni campos no relacionados.

**Criterios de aceptación (EARS):**

- **Cuando** se normalicen, filtren o infieran tags, **el sistema no deberá**
  modificar `title`, `subtitle`, `body`, `url`, `author`, `image`, `newspaper`,
  `date`, `scraped_at`, `hash`, `id`, ni metadatos existentes fuera de `tags`.
- **Cuando** se produzca análisis de tendencias, **el sistema no deberá**
  añadir campos de tendencia a noticia.
- **Si** una operación de tags o tendencias falla, **el sistema no deberá**
  borrar noticias, tags válidos, diccionario anterior ni datos no relacionados.
- **Cuando** solo cambien tags, **el sistema no deberá** considerar cambio de
  cuerpo, subtítulo, identidad, versión ni `hash`.
- **Cuando** solo cambien tag explícito, inferido, normalización, ruido, dedup,
  orden, diccionario o tendencia, **el sistema no deberá** crear versión.
- **Cuando** se añada trazabilidad, **el sistema no deberá** añadir campo a
  noticia; salida separada.
- **Cuando** se procese `image`, **el sistema no deberá** cambiar forma; no
  migración; no corregir como parte de tags.
- **Cuando** se procese `subtitle`, **el sistema no deberá** renombrar a
  `subtitles`.
- **Cuando** se procese `scraped_at`, **el sistema no deberá** renombrar a
  `scrapped_at` ni usarlo como `date`.
- **Cuando** se procese `tags`, **el sistema no deberá** cambiarlo a otra
  estructura.
- **Si** falla construir/actualizar diccionario, **el sistema no deberá** perder
  diccionario anterior ni datos no relacionados; no actualización parcial.

### RF-13 — Comportamiento ante errores

El sistema deberá degradar con seguridad ante datos incompletos, inconsistentes
o fuentes parcialmente fallidas, sin romper todo el proceso por tags.

**Criterios de aceptación (EARS):**

- **Si** una noticia tiene tags malformados, **el sistema deberá** descartar
  solo valores no utilizables y conservar noticia.
- **Si** no se puede normalizar una entrada con seguridad, **el sistema deberá**
  descartar esa entrada y no inventar contenido.
- **Si** no se puede verificar inferencia, **el sistema no deberá** inferir.
- **Si** no se puede construir diccionario, **el sistema no deberá** impedir
  procesamiento de tags explícitos.
- **Si** no hay datos suficientes para tendencias, **el sistema deberá**
  producir salida vacía o parcial sin variación comparable, no fallo total.
- **Si** falla una noticia o fuente, **el sistema no deberá** impedir por ese
  motivo procesamiento de tags de otras noticias válidas.
- **Si** hay salida parcial, **el sistema deberá** explicitar qué procesó,
  qué omitió, qué infirió y qué no pudo validar, sin borrar datos.
- **Si** se emiten avisos, errores o trazas, **el sistema deberá** redactarlos
  en español, sin secretos, claves, contenido sensible innecesario ni datos
  privados; puede identificar noticia/tag/fuente si no sensible.
- **Si** se actualiza diccionario, **el sistema no deberá** actualizar con
  resultados no confirmados; fallo a mitad conserva estado anterior.
- **Si** se reintenta, **el sistema no deberá** duplicar conteos ni acumular
  cambios sin base.

### RF-14 — Determinismo, concurrencia e idempotencia

El sistema deberá producir resultados reproducibles con la misma instantánea y
no debe duplicar conteos ante duplicados, reintentos o concurrencia.

**Criterios de aceptación (EARS):**

- **Cuando** haya misma instantánea, misma ventana, mismos datos y mismo orden
  garantizado, **el sistema deberá** producir misma salida `tags`, diccionario,
  tendencias, trazabilidad y errores.
- **Cuando** haya duplicado exacto o equivalente, **el sistema no deberá**
  duplicar.
- **Cuando** haya noticia repetida en lote, **el sistema deberá** deduplicar por
  identidad antes de contar.
- **Cuando** haya última versión confirmada, **el sistema deberá** usar orden
  determinista; `scraped_at` UTC válido o confirmación; no aleatoriedad.
- **Cuando** haya empate, **el sistema no deberá** depender de orden de
  periódicos, orden de lectura inestable, concurrencia inestable ni
  aleatoriedad.
- **Cuando** dos ejecuciones usen misma noticia/ventana/instantánea, **el
  sistema deberá** producir mismo resultado.
- **Cuando** se reintente, **el sistema no deberá** duplicar conteo, inferencia,
  cambio o peso.
- **Cuando** haya conflicto, **el sistema no deberá** perder datos válidos ni
  ordenar por aleatoriedad; no se define arquitectura de concurrencia.
- **Cuando** haya reproceso sin nueva instantánea, **el sistema no deberá**
  acumular.
- **Cuando** haya concurrencia, **el sistema no deberá** doble contar ni
  reordenar arbitrariamente.

## Requisitos no funcionales

- **RNF-1 — Determinismo:** con misma instantánea, misma ventana temporal,
  mismos datos, mismo `t_ref`, mismo orden garantizado y sin concurrencia
  inestable, salida `tags`, diccionario, tendencias, trazabilidad y errores
  debe ser idéntica. No usar aleatoriedad, orden inestable de fuentes ni
  proveedor externo para construir la instantánea.
- **RNF-2 — Idempotencia práctica:** reprocesar misma noticia con misma
  instantánea no crea duplicados, nuevos campos, cambios acumulativos no
  justificados, doble conteo ni reescritura histórica.
- **RNF-3 — Conservación:** no sobrescribir datos válidos anteriores con
  resultados vacíos, parciales no confirmados o fallidos; no alterar datos no
  relacionados; no borrar diccionario anterior; no actualización parcial.
- **RNF-4 — Compatibilidad:** preservar contrato actual; `tags` lista de
  strings; no renombrar/eliminar/añadir/migrar campos; no cambiar tipos; no
  cambiar identidad ni versionado; `subtitle`, no `subtitles`; `scraped_at`,
  no `scrapped_at`; `image` intacto.
- **RNF-5 — Robustez:** datos ausentes, `null`, no listas, no strings,
  puntuación vacía, números aislados, ruido, duplicados, Unicode inválido,
  fechas inválidas, campos no esenciales inválidos, fuentes parciales o fallos
  de análisis no deben romper todo el proceso.
- **RNF-6 — Precisión conservadora:** ante duda no se añade tag inferido; es
  preferible lista vacía o menos enriquecimiento a tag incorrecto; proximidad
  no equivale a sinónimo; no inventar pesos, variaciones, tendencias,
  evidencia, matching ni importancia.
- **RNF-7 — Trazabilidad:** salida separada permite saber `origen`
  (`explicito`/`inferido`), `evidencia`, `ventana`, `instantanea`, `clave`,
  `forma_visible`, `peso_actual`, `peso_anterior`, `variacion`, `estado`,
  `proximos`, `avisos`, `errores`, sin añadir campo a noticia; no exponer datos
  sensibles.
- **RNF-8 — Separación QUÉ/POR QUÉ:** esta spec no define stack, arquitectura,
  proveedores, formatos de transporte, nombres de módulos, persistencia concreta
  ni detalles de implementación; eso corresponde al plan.
- **RNF-9 — Idioma único:** documentación, mensajes, errores, nombres públicos
  nuevos, criterios y campos nuevos en español; campos contratuales existentes
  no se renombran; tags no se traducen; `Pair`, `scrapped_at`, `subtitles` no
  se usan; `scoring` no se añade.
- **RNF-10 — Fechas:** comparaciones en UTC; `t_ref` inicio lote UTC; ventanas
  semicerradas; fecha-only midnight UTC; fechas inválidas/ausentes/futuras
  excluidas de ventanas sin impedir procesar noticia; no fallback `scraped_at`
  para `date`; `scraped_at` preservado.
- **RNF-11 — Aislamiento:** noticia, tag, fuente o periódico problemático no
  contamina tags de otras noticias ni rompe lote; ruido no entra diccionario;
  no se contamina con inferidos; error aislado.
- **RNF-12 — Pruebas sin red:** todo comportamiento funcional probable con
  datos controlados, sin periódicos reales, servicios externos, proveedores de
  IA, LLM, aleatoriedad ni red; criterios EARS verificables; implementación
  posterior incluye pruebas deterministas sin red.
- **RNF-13 — Stack mínimo:** no añadir dependencias, servicios, capas ni
  fuentes sin necesidad demostrable; no contrato de noticia nuevo; salidas
  separadas no añaden campo; no arquitectura en esta spec; cualquier necesidad
  adicional requiere justificación.
- **RNF-14 — Seguridad:** no registrar secretos, claves, datos sensibles ni
  contenido innecesario; errores no exponen contenido privado; no modificar
  datos no relacionados.
- **RNF-15 — Constitución:** se respeta constitución; no código ahora; tras
  aprobar spec, cambio funcional debe reflejarse en código y tests deterministas
  sin red; spec aprobada no implica implementación inmediata; no migración sin
  compatibilidad y validación.
- **RNF-16 — Eficiencia sin alterar semántica:** procesar un lote no debe
  cambiar `tags`, diccionario, tendencias, proximidad, trazabilidad, avisos ni
  errores por optimizar. Cuando haya mismos datos, misma instantánea, mismo
  `t_ref` y mismo orden garantizado, resultado y desempates son idénticos.
  Repetir normalización, matching, conteo o relaciones con los mismos datos no
  crea duplicados, re-enriquecimiento en cascada, reprocesamiento histórico ni
  contaminación con tags inferidos. No se sacrifica precisión conservadora,
  conservación, aislamiento, robustez ni determinismo; no se añade scoring; no
  se truncan tags ni listas; no se cuenta ruido, noise, duplicados, versiones
  ni identidad no confirmada; no se usa `body` como evidencia. No se exige
  objetivo numérico de tiempo o memoria; un límite de rendimiento requiere
  criterio verificable sin red y sin evidencia adicional.

## Casos límite

- Noticia sin `tags`, con `tags` `null`, no lista, vacía, mixta, string en vez
  de lista, lista anidada o valores no válidos.
- Entrada no string, `null`, booleana, numérica, objeto, lista, vacía, solo
  espacios, solo puntuación, solo comillas, Unicode inválido o que queda vacía
  tras normalizar.
- Tag repetido exacto o equivalente por caja, tildes, puntuación no editorial,
  espacios, guiones no editoriales, comillas, Unicode NFC/NFD.
- Tag con espacios sobrantes, espacios internos repetidos, saltos de línea,
  `\r`, `\n`, tab, NBSP, NNBSP, puntuación sobrante en bordes, puntuación
  interna relevante, caracteres invisibles, zero-width, soft hyphen, emojis,
  variation selectors, RTL, bidi, NUL, surrogate inválido, `\uFFFD`.
- Tag que tras normalizar queda vacío.
- Unicode `ß`/`ss`, `İ`, locale no española, homoglifos, nombre propio en otro
  idioma; no inventar equivalencia no clara.
- Variantes `EE. UU.`, `eeuu`, `EE UU`, `EE. UU`, etc.
- Puntuación editorial: `C`, `C++`, `C#`, `.NET`, `R&D`, `Rock & roll`,
  `COVID-19` vs. `COVID-20`, `X-Men`, `S.A.`, `C.I.A.`, `Q&A`.
- Variantes no léxicas equivalentes cuando producen misma clave:
  `COVID-19`, `COVID 19`, `COVID19`, `covid-19`.
- Palabra funcional aislada: «Como», «Cómo», «Sobre», «De», artículos,
  preposiciones, conjunciones, pronombres, interjecciones; caja, tildes,
  puntuación/espacios; `DeLorean`, `Sobremesa`, `Comodín`, `Como si`,
  `no obstante`, `sin más`, `así como`, `de la`, `del`, `al`, `a la`.
- Palabra funcional dentro de tag editorial completo.
- Nombre propio, topónimo, entidad, obra, surname o tema que coincida parcial
  con palabra funcional.
- Tag `"null"`, `"undefined"`, `"NaN"`, `"None"`, `"N/A"`, `"n/a"`,
  `"sin tag"`, `"sin etiqueta"`, `"no tag"`, `"no etiqueta"`, `"unknown"`,
  `"desconocido"`, `"?"`, `"-"`, `"—"`, `"..."`, comillas vacías.
- Placeholder «General», «Noticias», localizado o no editorial; newsletter;
  suscripción; aviso promocional; etiqueta destacada; número aislado.
- Número aislado `"2024"`, `"1"`, `"1."`, `"3.14"`, `"+1"`, `"1.000"`, ordinal,
  Unicode numérico; no confundir `COVID-19`, `Capítulo 1`, `Copa 2024`.
- Tag explícito en español, otro idioma, nombre propio o no presente en
  diccionario.
- Tag en una letra; tag muy largo; lista `tags` muy grande; no truncar sin
  aprobación.
- Noticia sin tags explícitos pero con match claro en diccionario; sin match
  claro; con diccionario vacío/incompleto/no disponible; peso 0; sin evidencia;
  tag candidato ruido; tag candidato ya explícito; tag candidato ya inferido.
- Noticia con tags explícitos válidos y posible complemento inferido; no se
  quitan explícitos; no duplicados.
- Match como subcadena dentro de otra palabra; no cuenta; match completo;
  puntuación/caso/tildes no rompen; multiword; match repetido; orden match.
- Negación, contradicción, `no es sobre`, `sin`, `contra`, `nada sobre`,
  `no se trata de`, `supuesto`, `ejemplo`, cita, código, URL, alt, metadato,
  autor, periódico, bloque entrecomillado; no inferir.
- Tag próximo sin evidencia propia; proximidad no sinónimo; proximidad no
  inferencia; transitividad no inferida; reciprocidad; self no; noise no;
  par en una noticia no alcanza; mismo periódico no alcanza; nueve periódicos
  sí; alias no suman; periódico ausente no suma; variantes visibles no duplican.
- `peso_actual=0`, `peso_anterior=0`, `0/0`, bajada a cero, subida desde 0,
  estable con peso >0, estable 0/0, variación negativa/positiva, empates,
  tag solo anterior, tag solo actual, sin ventana anterior, sin datos.
- Salida activa vs. `traza`; `sin variacion comparable`; salida parcial;
  salida vacía; no inventar porcentaje infinito; no scoring adicional.
- Noticia reciente sin tags válidos; score 0; noticia sin identidad; tag no en
  diccionario; no autoconteo extra; no denominador; inferido con peso; no sumar
  duplicado; no sumar versión.
- Empates de peso, variación, importancia, proximidad, forma visible, orden,
  `id`, URL; sin `id`; sin URL; `id` ausente/duplicado; no aleatoriedad.
- `date` ausente, inválida, futura, solo día, zona horaria, offsets, DST,
  leap seconds, `t_ref`, justo `t_ref`, justo `t_ref-24h`, justo `t_ref-48h`,
  fuera de ventana; no fallback a `scraped_at`.
- `scraped_at` ausente, inválido, futuro; preservar; no ventana; orden última
  versión; no `scrapped_at`.
- Fecha última actualización inválida; no inventar; actualizar solo por cambio
  confirmado UTC; no actualizar por lectura.
- `newspaper` ausente, vacío, no claro, caja/tildes/espacios, alias no
  autorizado; no sumar periódico; no identidad.
- `id` ausente/duplicado; `url` ausente; URL canónica; sin identidad clara no
  contar; no renombrar; no inventar.
- `title`, `subtitle` ausentes, `null`, no texto, vacíos, espacios, HTML,
  Unicode inválido; matching no infiere desde ausente; explícitos siguen.
  `body` ausente, `null`, no texto, vacío, Unicode inválido o HTML no
  participa en matching; se preserva; explícitos siguen.
- Noticia no procesada; noticia repetida; misma `id`; misma URL; mismo contenido
  distinta URL; misma `id` distinto periódico; `id` null; repetida misma
  instantánea; repetida en lote; procesamiento concurrente; reintento.
- Noticia con varias versiones; solo tags cambian; noise cambia; orden cambia;
  duplicado cambia; inferido cambia; body/subtitle no cambia; latest confirmed;
  no contar varias veces; no version por tags; no reescribir.
- Fallo noticia; fallo tag; fallo fuente; fallo diccionario; fallo tendencia;
  salida parcial; fallo actualización a mitad; reintento; concurrencia; no
  borrar; no contaminar; no datos no-confirmados; no partial update.
- Histórico con datos incompletos; no migración; no reescribir; no reprocesar
  antiguo; no cambiar `tags` no procesadas.
- `subtitle` vs. `subtitles`; `scraped_at` vs. `scrapped_at`; `image`;
  `hash`; `date`; `scraped_at`; `id`; `url`; `newspaper`; `author`; `title`;
  metadatos no relacionados.
- Mensaje de error en español; sin secretos; sin datos sensibles; sin
  contenido innecesario; no silencio cuando salida parcial.
- Conflicto con especificación previa de scraping; precedencia resuelta;
  no silencio; no editar otra spec aquí.

## Fuera de alcance

- No escribir código como parte de esta tarea; entrega solo especificación.
- No definir stack, arquitectura, nombres de módulos, formatos de transporte,
  persistencia concreta, plan de migración ni detalles de implementación; plan.
- No añadir dependencias, servicios, capas, proveedores externos, LLM ni nueva
  capacidad sin necesidad demostrable; leer la instantánea `noticias_24h` ya
  scrapeada no es scraping ni proveedor de tags externo.
- No modificar especificación de scraping ni sus contratos; conflicto resuelto
  por precedencia para tags sin editarla.
- No reprocesar, migrar ni reescribir noticias históricas ya persistidas.
- No renombrar, añadir, eliminar ni cambiar tipos de campos; no añadir campos
  de peso, tendencia, proximidad, inferencia, trazabilidad o error a noticia.
- No cambiar `tags` de lista de strings a otra estructura; no subcampos por tag.
- No cambiar `subtitle` a `subtitles`; no usar `scrapped_at`; no tocar `image`;
  no cambiar `scraped_at`, `date`, `id`, `url`, `hash`, `newspaper`, `author`,
  `title`, `body`, metadatos.
- No cambiar identidad ni versionado; tags no determinan versión; no `hash` por
  tags; no versión por explícito, inferido, normalización, noise, dedup, orden,
  diccionario o tendencia.
- No cambiar frontend ni consumidores; no migración de `subtitle`/`subtitles` o
  `image`; no contrato nuevo.
- No corregir extracción de tags originales del periódico más allá de recibir
  etiquetas explícitas ya disponibles; no arreglar fuentes externas.
- No añadir secciones, categorías, autores, periódicos o migas como tag
  explícito.
- No traducir tags; no forzar idioma; no sinónimo; no singular/plural; no género;
  no corrección ortográfica agresiva; no variación léxica no listada.
- No usar inferencia semántica, similitud aproximada agresiva, proveedores de
  IA, red externa, LLM ni predicción por modelo para añadir tags.
- No crear tags que no estén ya explícitos o no estén en diccionario de 24 h.
- No crear tag fuera de diccionario; no inferir desde `peso`; no inferir desde
  proximidad; no inferir desde solo `proximos`.
- No tratar proximidad como sinónimo; no fusionar; no cerrar transitividad; no
  contar inferidos como evidencia original.
- No contar inferidos como evidencia para peso, proximidad, diccionario ni
  tendencia; no autoconteo extra.
- No añadir ruido, placeholders, newsletters, suscripciones, números aislados,
  palabras funcionales, puntuación-only, Unicode inválido ni duplicados al
  diccionario.
- No exigir `peso>0`, tendencia, ventana anterior o proximidad para inferencia;
  no añadir scoring, ponderación, umbral adicional, denominador, límite
  arbitrario de tags ni umbral distinto al de nueve periódicos.
- No implementar análisis de tendencias externas, temas no relacionados,
  ranking externo, importancia editorial subjetiva ni scoring complejo.
- No inventar variación porcentual, porcentaje infinito, peso anterior, peso
  actual, tendencia, matching, evidencia ni importancia; `sin variacion
  comparable` solo se marca si no hay datos comparables, no si hay evidencia.
- No emitir salida activa por 0/0; no silenciar salida parcial; no añadir
  métricas no especificadas.
- No definir frecuencia de ejecución ni programación operativa.
- No definir arquitectura de concurrencia, persistencia atómica concreta ni
  migración; solo garantías funcionales.
- No relajar constitución, contratos, tests sin red, idioma español,
  conservación ni persistencia protegida.
- No añadir nombres públicos nuevos en inglés; no `Pair`, `scrapped_at`,
  `subtitles`, `scoring`.

## Criterios de finalización

- Especificación separada de MVP de tags con QUÉ y POR QUÉ, sin stack,
  arquitectura ni nombres de archivos; no se escribe código.
- Estructura completa: contexto/objetivo, datos, RF numerados con EARS español,
  RNF, casos límite, fuera de alcance, criterios finalización, dudas abiertas.
- `001-tags-mvp` prevalece para tags; conflicto con scraping documentado;
  scraping sigue vigente no contradictorio; no se edita otra spec; no silencio.
- No quedan contradicciones internas entre RF/RNF/casos/fuera de alcance;
  no se restauran `[NECESITA ACLARACIÓN]` resueltos.
- Cada noticia tratada devuelve `tags` lista de strings válidos, sin ruido,
  sin duplicados normalizados; no aparecen «Como», «Cómo», «Sobre», «De» solos.
- Contrato actual preservado; no nuevos campos; no renombrar; no migración;
  no `subtitles`; no `scrapped_at`; `subtitle`; `scraped_at`; `image` intacto;
  no `Pair`; español; tags no se traducen.
- Tags explícitos válidos conservados; no eliminados por inferidos; no sección/
  categoría/autor/periódico; idioma/nombre propio; no sinónimo.
- Normalización determinista Unicode NFC/casefold/clave sin tildes/espacios;
  puntuación no editorial vs. editorial; `EE. UU.`; ruido mínimo; no léxico
  extra; no truncar; no límite arbitrario.
- Orden explícitos original + inferidos por match + clave; no duplicados; forma
  visible mejor; empates sin aleatoriedad; orden tendencias/proximos.
- Noticia sin tags explícitos válidos se analiza; si no match claro `tags`
  vacío; datos malformados no rompen; salida parcial; errores español seguros.
- Diccionario 24 h snapshot inicial; `t_ref` inicio lote UTC; ventanas
  `(t-24h,t]`, `(t-48h,t-24h]`; `date` UTC; no `scraped_at` fallback; inválida/
  ausente/futura excluida; `peso_actual`, `peso_anterior`, variación, estado;
  actualizar solo confirmado explícito; no inferido; no parcial; preservar
  anterior.
- Noticia distinta por URL canónica o `id`; versiones no suman; latest
  confirmed; duplicados no; periódico normalizado; proximidad ≥9 periódicos;
  no self; reciproco; no sinónimo; no proximidad como evidencia.
- Inferencia conservadora: tag en diccionario no-ruido + match completo
  normalizado claro en título/subtítulo; no `body`; no substring; no
  negado/citado/código/URL/contradicho; no fuzzy/sinónimo/semántica; no peso
  extra; no proximidad; no tag fuera diccionario; explicitos conservados; no
  duplicado.
- `tags` no se usa como evidencia inferida; dictionary solo explícitos; no
  scoring extra; no contaminación.
- Tendencias: salida separada `tendencias_activas`, `traza`,
  `noticias_mas_importantes`, `avisos`, `errores`, `trazabilidad`; `tag`,
  `peso_actual`, `peso_anterior`, `variacion`, `estado`, `proximos`; orden;
  subida/bajada/estable; `peso_anterior=0`; `peso_actual=0`; bajada a cero; 0/0
  no activa; sin datos no inventa; no noticia field.
- Noticias importantes: noticias <24h; suma `peso_actual` tags válidos no
  duplicados; inferidos con peso si existen; dictionary explícito; snapshot;
  sin autoconteo; sin denominador; score0; orden total; no identidad no cuenta.
- No reprocesamiento; no reescritura; no acumulación; no duplicado; no versión
  por tags; no cambio hash/id/version; no datos no relacionados.
- Trazabilidad separada; `origen`, `evidencia`, `ventana`, `instantanea`; no
  campo noticia; no sensible.
- Determinismo; idempotencia; concurrencia no duplica; reintento no acumula;
  no orden inestable; no aleatoriedad; misma instantánea produce misma salida;
  obtener la instantánea puede requerir red.
- No esquema nuevo; no stack; no deps; no servicios; no capas; no proveedor
  externo para tags; no secretos; español.
- Constitución respetada: no código ahora; tras aprobar, funcionalidad
  documentada + código + tests deterministas sin red; persistencia protegida;
  no migración sin compatibilidad y validación; no dependencias sin necesidad;
  no conflicto silencioso.
- Antes de implementar, reconciliar con scraping sin cambiar QUÉ; actualizar
  reglas de tags y pruebas aplicables; no escribir código en esta tarea.

## Dudas abiertas

- No quedan dudas funcionales abiertas `[NECESITA ACLARACIÓN]` para el alcance
  de esta spec. Se incorporan todas las aclaraciones de la revisión QA y los
  cierres respondidos: precedencia, normalización Unicode, puntuación editorial,
  ruido, orden, matching, inferencia, proximidad, ventanas, fechas, identidad,
  versiones, duplicados, peso, tendencias, importancia, trazabilidad, errores,
  concurrencia, persistencia, esquema, idioma, `scraped_at`, `subtitle`, `image`,
  constitución y no reprocesamiento.
- No se añade ninguna lista exhaustiva extra de stopwords, placeholders,
  newsletters, variantes de ruido, alias de periódicos ni sinónimos. El conjunto
  mínimo protegido queda cerrado; añadir más ruido, alias, sinónimos, scoring,
  campos, migración, stack, arquitectura o servicio requiere nueva
  especificación/aprobación explícita.
