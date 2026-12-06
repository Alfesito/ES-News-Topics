"""MVP de tags independiente del scraping.

Lógica pura sobre noticias ya extraídas. No hace red, no importa scrapers,
no modifica noticias de entrada y no añade campos al contrato de noticia.
"""

from __future__ import annotations

import re
import unicodedata
from collections import defaultdict
from copy import deepcopy
from datetime import datetime, timedelta, timezone
from typing import Any, Iterable

# Palabras funcionales en español que no aportan tema editorial como tag aislado.
PALABRAS_FUNCIONALES = {
    "a",
    "al",
    "algo",
    "algun",
    "alguna",
    "algunas",
    "alguno",
    "algunos",
    "ante",
    "antes",
    "asi",
    "aun",
    "aunque",
    "bajo",
    "cada",
    "casi",
    "como",
    "con",
    "contra",
    "cual",
    "cuales",
    "cualquier",
    "cualquiera",
    "cuando",
    "de",
    "del",
    "desde",
    "donde",
    "durante",
    "e",
    "el",
    "ella",
    "ellas",
    "ello",
    "ellos",
    "en",
    "entre",
    "era",
    "eran",
    "es",
    "esa",
    "esas",
    "ese",
    "eso",
    "esos",
    "esta",
    "estaba",
    "estaban",
    "estado",
    "estamos",
    "estan",
    "estar",
    "este",
    "esto",
    "estos",
    "fue",
    "fueron",
    "ha",
    "habia",
    "habian",
    "han",
    "hasta",
    "hay",
    "la",
    "las",
    "le",
    "les",
    "lo",
    "los",
    "mas",
    "me",
    "mi",
    "mis",
    "mucho",
    "mucha",
    "muchas",
    "muchos",
    "muy",
    "nada",
    "ni",
    "no",
    "nos",
    "nosotros",
    "nuestra",
    "nuestro",
    "nuestras",
    "nuestros",
    "o",
    "os",
    "otra",
    "otras",
    "otro",
    "otros",
    "para",
    "pero",
    "por",
    "porque",
    "poco",
    "poca",
    "pocas",
    "pocos",
    "primero",
    "puede",
    "pueden",
    "que",
    "quien",
    "quienes",
    "se",
    "sea",
    "sean",
    "segun",
    "ser",
    "si",
    "sin",
    "sobre",
    "solo",
    "su",
    "sus",
    "tal",
    "tambien",
    "tampoco",
    "tan",
    "tanta",
    "tantas",
    "tanto",
    "tantos",
    "te",
    "tiene",
    "tienen",
    "todo",
    "toda",
    "todas",
    "todos",
    "tras",
    "tu",
    "tus",
    "un",
    "una",
    "uno",
    "unos",
    "y",
    "ya",
}

# Tags de poco valor editorial, placeholders, newsletters y suscripciones.
NOISE_TAGS = {
    "actualidad",
    "desconocido",
    "destacada",
    "destacado",
    "etiqueta destacada",
    "general",
    "n a",
    "na",
    "no etiqueta",
    "no tag",
    "nan",
    "newsletter",
    "none",
    "noticias",
    "null",
    "patrocinado",
    "promocionado",
    "publicidad",
    "sin etiqueta",
    "sin tag",
    "suscripcion",
    "suscripciones",
    "tag destacado",
    "ultima hora",
    "undefined",
    "unknown",
}

NOISE_REGEXES = (
    re.compile(r"\bnewsletter\b", re.IGNORECASE),
    re.compile(r"\bdestacada\b", re.IGNORECASE),
    re.compile(r"\bdestacado\b", re.IGNORECASE),
    re.compile(r"\bsuscripcion\b", re.IGNORECASE),
    re.compile(r"\bsuscripciones\b", re.IGNORECASE),
    re.compile(r"\bpatrocinado\b", re.IGNORECASE),
    re.compile(r"\bpromocionado\b", re.IGNORECASE),
)

DISPLAY_OVERRIDES = {"eeuu": "EE. UU.", "ee uu": "EE. UU."}

# Tags próximos: el par debe coaparecer en nueve periódicos distintos.
UMBRAL_PROXIMOS_PERIODICOS = 9

# Palabras funcionales que pueden ir en minúscula dentro de un tag.
LOWERCASE_WORDS = {
    "a",
    "al",
    "con",
    "de",
    "del",
    "e",
    "el",
    "en",
    "la",
    "las",
    "los",
    "o",
    "para",
    "por",
    "u",
    "un",
    "una",
    "y",
}


def _eliminar_acentos(texto: str) -> str:
    descompuesto = unicodedata.normalize("NFKD", texto)
    return "".join(c for c in descompuesto if unicodedata.category(c) != "Mn")


def _texto_unicode_valido(valor: Any) -> str:
    if not isinstance(valor, str):
        return ""
    texto = valor
    # Normalizar puede fallar con surrogate inválido; en ese caso se descarta.
    try:
        texto = unicodedata.normalize("NFC", texto)
    except (TypeError, ValueError):
        return ""
    return "".join(
        c
        for c in texto
        if unicodedata.category(c) not in {"Cc", "Cf", "Cs", "Zl", "Zp"}
    )


def _limpiar_espacios(texto: str) -> str:
    # Convierte espacios Unicode, NBSP, saltos de línea y tabuladores a espacio.
    return re.sub(r"\s+", " ", texto).strip()


def _limpiar_visible(valor: Any) -> str:
    texto = _texto_unicode_valido(valor)
    texto = _limpiar_espacios(texto)
    texto = texto.strip(" \t\r\n\"'`´«»“”‘’,;!?¿¡")
    texto = re.sub(r"\s+", " ", texto).strip()
    # Puntuación final no editorial; conservar `.NET`, `C++`, `C#`, `EE. UU.`.
    texto = texto.rstrip(".,;!?¿¡").rstrip()
    if not texto:
        return ""
    clave = normalizar_clave_tag(texto)
    if clave in DISPLAY_OVERRIDES:
        return DISPLAY_OVERRIDES[clave]
    return texto


def normalizar_clave_tag(valor: Any) -> str:
    """Clave de comparación determinista, sin caja, tildes ni ruido no editorial."""
    texto = _texto_unicode_valido(valor)
    if not texto:
        return ""
    texto = _limpiar_espacios(texto).casefold()
    texto = _eliminar_acentos(texto)
    texto = "".join(
        c
        for c in texto
        if unicodedata.category(c) not in {"Cc", "Cf", "Cs", "Zl", "Zp"}
    )
    # Comillas y puntuación no editorial en bordes.
    texto = texto.strip(" \t\r\n\"'`´«»“”‘’,;!?¿¡")
    # Puntuación sentencial final no editorial; conservar puntuación interna.
    texto = re.sub(r"(?<=[\w])[!?;,]+$", "", texto).strip()
    # Espacios y guiones no editoriales no fragmentan claves.
    texto = re.sub(r"[_\s]+", " ", texto).strip()
    texto = re.sub(r"(?<=\w)-(?=\w)", "", texto)
    texto = texto.rstrip(".,;!?¿¡").strip()
    # `eeuu`, `EE UU`, `EE. UU.` comparten clave `ee uu`.
    if _eliminar_acentos(texto.strip(".")) == "eeuu" or texto == "ee uu":
        return "ee uu"
    if re.fullmatch(r"ee\.?\s+uu\.?", texto):
        return "ee uu"
    # Variante conservadora: COVID-19 / COVID 19 / COVID19 no se funden con COVID-20.
    texto = re.sub(r"(?<=[a-z]) (?=\d)|(?<=\d) (?=[a-z])", "", texto)
    texto = re.sub(r"\s+", " ", texto).strip()
    return texto


def _es_numero_aislado(clave: str) -> bool:
    if not clave:
        return False
    compacta = clave.replace(" ", "")
    return bool(
        re.fullmatch(r"[+-]?(?:\d+(?:[.,]\d+)?|\.\d+)(?:%)?", compacta)
        or (len(compacta) == 1 and compacta.isnumeric())
        or (compacta.isnumeric() and compacta != compacta.strip())
    )


def es_tag_ruido(valor: Any) -> bool:
    """Ruido mínimo protegido; no elimina tags editoriales reales."""
    clave = normalizar_clave_tag(valor)
    if not clave:
        return True
    if clave in PALABRAS_FUNCIONALES:
        return True
    if clave in NOISE_TAGS:
        return True
    if clave in {"n/a", "n.a", "n/a.", "null", "nan", "none", "undefined"}:
        return True
    if _es_numero_aislado(clave):
        return True
    if any(p.search(clave) for p in NOISE_REGEXES):
        return True
    if re.fullmatch(r"[\W_]+", clave, flags=re.UNICODE):
        return True
    return False


def _calidad_visible(valor: str) -> tuple[int, int, int, int]:
    texto = _limpiar_visible(valor)
    acentos = sum(
        unicodedata.category(c) == "Mn"
        for c in unicodedata.normalize("NFD", texto)
    )
    mayusculas = sum(c.isupper() for c in texto)
    title_case = int(texto == _capitalizar_tag(texto))
    longitud_limpia = len(texto)
    return acentos, title_case, mayusculas, longitud_limpia


def _capitalizar_tag(tag: str) -> str:
    palabras = tag.split(" ")
    if not palabras or not palabras[0]:
        return tag
    salida = []
    for i, palabra in enumerate(palabras):
        if i > 0 and palabra.casefold() in LOWERCASE_WORDS:
            salida.append(palabra.casefold())
        else:
            salida.append(palabra)
    return " ".join(salida)


def _mejor_forma_visible(actual: str | None, candidata: str) -> str:
    candidata = _limpiar_visible(candidata)
    clave_candidata = normalizar_clave_tag(candidata)
    if clave_candidata in DISPLAY_OVERRIDES:
        return DISPLAY_OVERRIDES[clave_candidata]
    if actual is None:
        return candidata
    actual_limpia = _limpiar_visible(actual)
    if not actual_limpia:
        return candidata
    if not candidata:
        return actual_limpia
    if _calidad_visible(candidata) > _calidad_visible(actual_limpia):
        return candidata
    return actual_limpia


def normalizar_tag(valor: Any) -> str:
    """Devuelve forma visible limpia, sin filtrar ruido."""
    return _limpiar_visible(valor)


def _tags_explicitos(noticia: dict[str, Any]) -> list[str]:
    tags = noticia.get("tags")
    if not isinstance(tags, list):
        return []
    resultado: list[str] = []
    for tag in tags:
        if not isinstance(tag, str):
            continue
        if not tag.strip():
            continue
        resultado.append(tag)
    return resultado


def _tokens_matching(texto: Any) -> list[str]:
    return normalizar_clave_tag(texto).split() if normalizar_clave_tag(texto) else []


def _normalizar_texto_matching(texto: Any) -> str:
    if not isinstance(texto, str):
        return ""
    # No inferir desde URLs, código, citas o metadatos; se usan campos editoriales.
    texto = re.sub(r"https?://\S+", " ", texto)
    texto = re.sub(r"`[^`]*`", " ", texto)
    texto = re.sub(r"[\"«»“”‘’'][^\"«»“”‘’']+[\"«»“”‘’']", " ", texto)
    return _limpiar_espacios(texto)


def _coincidencias_en_texto(texto: Any, clave: str) -> list[int]:
    if not clave:
        return []
    tokens = _tokens_matching(_normalizar_texto_matching(texto))
    frase = clave.split()
    if not frase:
        return []
    posiciones: list[int] = []
    for i in range(0, len(tokens) - len(frase) + 1):
        if tokens[i : i + len(frase)] == frase:
            posiciones.append(i)
    return posiciones


def _es_coincidencia_negada(texto: Any, clave: str, posicion: int) -> bool:
    tokens = _tokens_matching(_normalizar_texto_matching(texto))
    prefijo = " ".join(tokens[max(0, posicion - 5) : posicion])
    return bool(
        re.search(
            r"\b(no|nada|sin|contra|nunca|tampoco)\b.*\b(es|sobre|de|del|en|como|por|con)\b$",
            prefijo,
        )
        or re.search(r"\bno\s+(es|se\s+trata\s+de|hay|tiene)\b$", prefijo)
        or re.search(r"\b(no\s+es\s+sobre|nada\s+sobre|sin|contra)\b$", prefijo)
    )


def _primera_coincidencia(
    noticia: dict[str, Any],
    clave: str,
) -> tuple[int, int, dict[str, Any]] | None:
    campos = (
        (0, "titulo", noticia.get("title")),
        (1, "subtitulo", noticia.get("subtitle")),
    )
    for orden_campo, nombre_campo, texto in campos:
        for posicion in _coincidencias_en_texto(texto, clave):
            if _es_coincidencia_negada(texto, clave, posicion):
                continue
            return orden_campo, posicion, {"campo": nombre_campo, "posicion": posicion}
    return None


def _id_noticia(noticia: dict[str, Any]) -> str | None:
    url = noticia.get("url")
    if isinstance(url, str) and url.strip():
        return url.strip()
    id_noticia = noticia.get("id")
    if isinstance(id_noticia, str) and id_noticia.strip():
        return id_noticia.strip()
    if isinstance(id_noticia, (int, float)) and not isinstance(id_noticia, bool):
        return str(id_noticia)
    return None


def _periodico_key(noticia: dict[str, Any]) -> str | None:
    periodico = noticia.get("newspaper")
    if not isinstance(periodico, str) or not periodico.strip():
        return None
    clave = _eliminar_acentos(_limpiar_espacios(periodico).casefold())
    clave = re.sub(r"\s+", " ", clave).strip()
    return clave or None


def _parse_fecha(valor: Any) -> datetime | None:
    if not isinstance(valor, str) or not valor.strip():
        return None
    texto = valor.strip()
    if re.fullmatch(r"\d{4}-\d{2}-\d{2}", texto):
        texto += "T00:00:00+00:00"
    if texto.endswith("Z"):
        texto = texto[:-1] + "+00:00"
    try:
        fecha = datetime.fromisoformat(texto)
    except ValueError:
        return None
    if fecha.tzinfo is None:
        fecha = fecha.replace(tzinfo=timezone.utc)
    return fecha.astimezone(timezone.utc)


def _t_ref_utc(t_ref: Any) -> datetime | None:
    return _parse_fecha(t_ref)


def _en_ventana(fecha: datetime | None, inicio: datetime, fin: datetime, t_ref: datetime) -> bool:
    if fecha is None:
        return False
    if fecha > t_ref:
        return False
    return inicio < fecha <= fin


def _version_confirmada(noticia: dict[str, Any], orden: int) -> tuple[int, int, str]:
    fecha = _parse_fecha(noticia.get("scraped_at"))
    return (
        1 if fecha is not None else 0,
        int(fecha.timestamp()) if fecha is not None else -1,
        # Determinista si scraped_at falta; no se inventa.
        str(noticia.get("scraped_at") or ""),
    )


def _noticia_key_orden(noticia: dict[str, Any]) -> str:
    return _id_noticia(noticia) or ""


def _deduplicar_noticias(noticias: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Deduplica por identidad; conserva primera posición y última versión confirmada."""
    grupos: dict[str, list[tuple[int, dict[str, Any]]]] = defaultdict(list)
    sin_identidad: list[tuple[int, dict[str, Any]]] = []
    for orden, noticia in enumerate(noticias):
        identidad = _id_noticia(noticia)
        if identidad is None:
            sin_identidad.append((orden, noticia))
        else:
            grupos[identidad].append((orden, noticia))

    salida: list[tuple[int, dict[str, Any]]] = list(sin_identidad)
    for items in grupos.values():
        orden_minimo = min(item[0] for item in items)
        _, mejor = max(items, key=lambda item: (_version_confirmada(item[1], item[0])[:2], item[0]))
        salida.append((orden_minimo, mejor))
    return [noticia for _, noticia in sorted(salida, key=lambda item: item[0])]


def _mejores_variantes(noticia: dict[str, Any]) -> dict[str, str]:
    variantes: dict[str, str] = {}
    for tag in _tags_explicitos(noticia):
        if es_tag_ruido(tag):
            continue
        clave = normalizar_clave_tag(tag)
        if not clave:
            continue
        variantes[clave] = _mejor_forma_visible(variantes.get(clave), tag)
    return variantes


def _candidatos_diccionario(noticia: dict[str, Any]) -> list[dict[str, Any]]:
    return [
        {
            "clave": clave,
            "forma_visible": forma,
            "tag": forma,
            "periodico": _periodico_key(noticia),
            "noticia": _id_noticia(noticia),
        }
        for clave, forma in _mejores_variantes(noticia).items()
    ]


def construir_diccionario_tags(
    noticias: Iterable[dict[str, Any]],
    t_ref: Any,
) -> dict[str, Any]:
    """Construye instantánea 24 h determinista con peso y proximidad."""
    referencia = _t_ref_utc(t_ref)
    avisos: list[str] = []
    entradas_salida: list[dict[str, Any]] = []
    if referencia is None:
        return {
            "t_ref": t_ref if isinstance(t_ref, str) else None,
            "instantanea": t_ref if isinstance(t_ref, str) else None,
            "entradas": [],
            "tendencias_activas": [],
            "traza": [],
            "noticias_mas_importantes": [],
            "avisos": ["t_ref inválida; ventanas no calculables"],
            "errores": [],
        }

    noticias_validas = [n for n in noticias if isinstance(n, dict)]
    # Agrupar por noticia y elegir última versión confirmada, sin contar versiones.
    grupos: dict[str, list[tuple[int, dict[str, Any]]]] = defaultdict(list)
    sin_identidad: list[tuple[int, dict[str, Any]]] = []
    for orden, noticia in enumerate(noticias_validas):
        identidad = _id_noticia(noticia)
        if identidad is None:
            sin_identidad.append((orden, noticia))
        else:
            grupos[identidad].append((orden, noticia))

    versiones_unicas: list[tuple[int, dict[str, Any]]] = []
    for identidad, items in grupos.items():
        # `scraped_at` UTC válido; si no, orden de confirmación/entrada determinista.
        mejor_orden, mejor = max(items, key=lambda item: (_version_confirmada(item[1], item[0])[:2], item[0]))
        versiones_unicas.append((mejor_orden, mejor))

    inicio_actual = referencia - timedelta(hours=24)
    inicio_anterior = referencia - timedelta(hours=48)
    fin_anterior = referencia - timedelta(hours=24)

    def ventana(items: list[tuple[int, dict[str, Any]]], inicio: datetime, fin: datetime) -> list[tuple[int, dict[str, Any]]]:
        salida = [
            (orden, noticia)
            for orden, noticia in items
            if _en_ventana(_parse_fecha(noticia.get("date")), inicio, fin, referencia)
        ]
        return sorted(salida, key=lambda item: (_noticia_key_orden(item[1]), item[0]))

    actuales = ventana(versiones_unicas, inicio_actual, referencia)
    anteriores = ventana(versiones_unicas, inicio_anterior, fin_anterior)

    def contar(items: list[tuple[int, dict[str, Any]]]) -> tuple[dict[str, int], dict[str, set[str]], dict[str, str]]:
        pesos: dict[str, int] = defaultdict(int)
        periodicos: dict[str, set[str]] = defaultdict(set)
        variantes: dict[str, str] = {}
        for _, noticia in items:
            if _id_noticia(noticia) is None:
                continue
            candidatos = _candidatos_diccionario(noticia)
            vistas_en_noticia = {c["clave"] for c in candidatos}
            for clave in vistas_en_noticia:
                pesos[clave] += 1
            for candidato in candidatos:
                clave = candidato["clave"]
                variantes[clave] = _mejor_forma_visible(variantes.get(clave), candidato["forma_visible"])
                if candidato["periodico"]:
                    periodicos[clave].add(candidato["periodico"])
        return dict(pesos), periodicos, variantes

    peso_actual, periodicos_por_tag, variantes_actual = contar(actuales)
    peso_anterior, _, variantes_anterior = contar(anteriores)

    # Tags próximos: co-ocurrencia en misma noticia, ≥9 periódicos distintos.
    pares_por_periodico: dict[tuple[str, str], set[str]] = defaultdict(set)
    for _, noticia in actuales:
        periodico = _periodico_key(noticia)
        noticia_id = _id_noticia(noticia)
        if not periodico or not noticia_id:
            continue
        claves = sorted(_mejores_variantes(noticia))
        # Noticia una vez; periódico una vez; par no ordenado; no self.
        for i, a in enumerate(claves):
            for b in claves[i + 1 :]:
                pares_por_periodico[(a, b)].add(periodico)
                pares_por_periodico[(b, a)].add(periodico)

    proximos: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for (tag, relacionado), periodicos in pares_por_periodico.items():
        if tag == relacionado:
            continue
        if len(periodicos) >= UMBRAL_PROXIMOS_PERIODICOS:
            proximos[tag].append({"tag": variantes_actual.get(relacionado, relacionado), "periodicos": len(periodicos)})

    claves = sorted(set(peso_actual) | set(peso_anterior))
    entradas: dict[str, dict[str, Any]] = {}
    for clave in claves:
        forma = _mejor_forma_visible(
            variantes_actual.get(clave) or variantes_anterior.get(clave),
            variantes_actual.get(clave) or variantes_anterior.get(clave) or clave,
        )
        actual = peso_actual.get(clave, 0)
        anterior = peso_anterior.get(clave, 0)
        variacion = actual - anterior
        if variacion > 0:
            estado = "subida"
        elif variacion < 0:
            estado = "bajada"
        else:
            estado = "estable"
        lista_proximos = sorted(
            proximos.get(clave, []),
            key=lambda item: (-item["periodicos"], normalizar_clave_tag(item["tag"])),
        )
        entrada = {
            "tag": forma,
            "forma_visible": forma,
            "clave": clave,
            "fecha_ultima_actualizacion": referencia.isoformat(),
            "peso_actual": actual,
            "peso_anterior": anterior,
            "variacion": variacion,
            "estado": estado,
            "proximos": lista_proximos,
        }
        entradas[clave] = entrada
        entradas_salida.append(entrada)

    ordenadas = sorted(
        entradas.values(),
        key=lambda e: (-e["peso_actual"], -e["variacion"], -e["peso_anterior"], e["clave"]),
    )
    activas = [
        e
        for e in ordenadas
        if e["peso_actual"] > 0 or (e["peso_actual"] == 0 and e["peso_anterior"] > 0 and e["variacion"] < 0)
    ]

    # Noticias más importantes con instantánea inicial; tags finales no añaden evidencia.
    noticias_para_ranking = [
        n
        for _, n in actuales
        if _id_noticia(n) is not None
    ]
    # Incluye tags explícitos normalizados; no cuenta inferidos porque no se usa salida procesada.
    ranking: list[dict[str, Any]] = []
    for noticia in noticias_para_ranking:
        tags_noticia = sorted(_mejores_variantes(noticia))
        pesos = [entradas.get(clave, {}).get("peso_actual", 0) for clave in tags_noticia]
        score = sum(pesos)
        ranking.append(
            {
                "id": noticia.get("id"),
                "url": noticia.get("url"),
                "newspaper": noticia.get("newspaper"),
                "title": noticia.get("title"),
                "date": noticia.get("date"),
                "puntuacion": score,
                "tags": [entradas.get(clave, {}).get("forma_visible", clave) for clave in tags_noticia],
            }
        )
    def _fecha_ranking(noticia: dict[str, Any]) -> float:
        fecha = _parse_fecha(noticia.get("date"))
        return fecha.timestamp() if fecha is not None else 0.0

    ranking.sort(
        key=lambda n: (
            -n["puntuacion"],
            -len(n["tags"]),
            -max([entradas.get(normalizar_clave_tag(t), {}).get("peso_actual", 0) for t in n["tags"]] or [0]),
            -_fecha_ranking(n),
            n["url"] if isinstance(n["url"], str) else "",
            n["id"] if isinstance(n["id"], str) else "",
        ),
    )

    return {
        "t_ref": referencia.isoformat(),
        "instantanea": referencia.isoformat(),
        "entradas": ordenadas,
        "tendencias_activas": activas,
        "traza": ordenadas,
        "noticias_mas_importantes": ranking,
        "avisos": avisos,
        "errores": [],
    }


def procesar_noticia_tags(
    noticia: dict[str, Any],
    diccionario: dict[str, Any],
    t_ref: Any,
    instantanea: str | None = None,
) -> dict[str, Any]:
    """Procesa una noticia sin mutarla ni alterar campos no-tag."""
    salida = deepcopy(noticia)
    errores: list[str] = []
    avisos: list[str] = []
    trazabilidad: list[dict[str, Any]] = []
    explicitos: dict[str, str] = {}
    orden_original: dict[str, int] = {}

    if not isinstance(noticia, dict):
        return {
            "noticia": noticia,
            "tags": [],
            "errores": ["noticia no válida; sin tags"],
            "avisos": [],
            "trazabilidad": [],
        }

    tags_entrada = noticia.get("tags")
    if tags_entrada is None:
        tags_entrada = []
    if not isinstance(tags_entrada, list):
        avisos.append("tags no es lista; se trata como ausente")
        tags_entrada = []

    for indice, tag in enumerate(tags_entrada):
        if not isinstance(tag, str) or not tag.strip():
            avisos.append("entrada de tag no utilizable descartada")
            continue
        if es_tag_ruido(tag):
            continue
        clave = normalizar_clave_tag(tag)
        if not clave:
            continue
        forma = _limpiar_visible(tag)
        explicitos[clave] = _mejor_forma_visible(explicitos.get(clave), forma)
        orden_original.setdefault(clave, indice)
        trazabilidad.append(
            {
                "tag": explicitos[clave],
                "clave": clave,
                "origen": "explicito",
                "evidencia": "periodico",
                "ventana": None,
                "instantanea": instantanea or (t_ref if isinstance(t_ref, str) else None),
                "peso_actual": _peso_diccionario(diccionario, clave, "peso_actual"),
                "peso_anterior": _peso_diccionario(diccionario, clave, "peso_anterior"),
                "variacion": _peso_diccionario(diccionario, clave, "variacion"),
                "estado": _estado_diccionario(diccionario, clave),
                "proximos": _proximos_diccionario(diccionario, clave),
            }
        )

    entradas = diccionario.get("entradas", []) if isinstance(diccionario, dict) else []
    inferidos: list[dict[str, Any]] = []
    if isinstance(entradas, list):
        for entrada in entradas:
            if not isinstance(entrada, dict):
                continue
            clave = entrada.get("clave")
            if not isinstance(clave, str) or not clave or clave in explicitos:
                continue
            candidato = entrada.get("forma_visible") or entrada.get("tag") or clave
            if not isinstance(candidato, str) or es_tag_ruido(candidato):
                continue
            match = _primera_coincidencia(noticia, clave)
            if match is None:
                continue
            orden_campo, posicion, evidencia = match
            inferidos.append(
                {
                    "clave": clave,
                    "forma_visible": _mejor_forma_visible(None, candidato),
                    "orden_campo": orden_campo,
                    "posicion": posicion,
                    "evidencia": evidencia,
                    "peso_actual": entrada.get("peso_actual", 0),
                    "peso_anterior": entrada.get("peso_anterior", 0),
                    "variacion": entrada.get("variacion", 0),
                    "estado": entrada.get("estado", "estable"),
                    "proximos": entrada.get("proximos", []),
                }
            )

    inferidos.sort(key=lambda i: (i["orden_campo"], i["posicion"], i["clave"]))

    tags_salida = [explicitos[c] for c in sorted(explicitos, key=lambda c: (orden_original.get(c, 10**9), c))]
    for inferido in inferidos:
        clave = inferido["clave"]
        if clave in explicitos:
            continue
        if any(normalizar_clave_tag(t) == clave for t in tags_salida):
            continue
        forma = inferido["forma_visible"]
        tags_salida.append(forma)
        trazabilidad.append(
            {
                "tag": forma,
                "clave": clave,
                "origen": "inferido",
                "evidencia": inferido["evidencia"],
                "ventana": {"t_ref": t_ref if isinstance(t_ref, str) else None, "instantanea": instantanea},
                "instantanea": instantanea or (t_ref if isinstance(t_ref, str) else None),
                "peso_actual": inferido["peso_actual"],
                "peso_anterior": inferido["peso_anterior"],
                "variacion": inferido["variacion"],
                "estado": inferido["estado"],
                "proximos": inferido["proximos"],
            }
        )

    # Dedup final sin perder primera aparición; conserva mejor forma visible.
    mejores: dict[str, str] = {}
    orden_final: dict[str, int] = {}
    for indice, tag in enumerate(tags_salida):
        clave = normalizar_clave_tag(tag)
        if not clave or es_tag_ruido(tag):
            continue
        mejores[clave] = _mejor_forma_visible(mejores.get(clave), tag)
        orden_final.setdefault(clave, indice)
    tags_final = [mejores[c] for c in sorted(mejores, key=lambda c: (orden_final.get(c, 10**9), c))]

    salida["tags"] = tags_final
    return {
        "noticia": salida,
        "tags": tags_final,
        "origen": {c: ("explicito" if c in explicitos else "inferido") for c in mejores},
        "trazabilidad": _ordenar_traza(trazabilidad),
        "avisos": avisos,
        "errores": errores,
    }


def _ordenar_traza(traza: list[dict[str, Any]]) -> list[dict[str, Any]]:
    return sorted(
        traza,
        key=lambda t: (
            normalizar_clave_tag(t.get("tag", "")),
            0 if t.get("origen") == "explicito" else 1,
            str(t.get("evidencia")),
        ),
    )


def _entrada_diccionario(diccionario: dict[str, Any], clave: str) -> dict[str, Any]:
    for entrada in diccionario.get("entradas", []) if isinstance(diccionario, dict) else []:
        if isinstance(entrada, dict) and entrada.get("clave") == clave:
            return entrada
    return {}


def _peso_diccionario(diccionario: dict[str, Any], clave: str, campo: str) -> int:
    valor = _entrada_diccionario(diccionario, clave).get(campo, 0)
    return valor if isinstance(valor, int) else 0


def _estado_diccionario(diccionario: dict[str, Any], clave: str) -> str:
    estado = _entrada_diccionario(diccionario, clave).get("estado", "estable")
    return estado if estado in {"subida", "bajada", "estable"} else "estable"


def _proximos_diccionario(diccionario: dict[str, Any], clave: str) -> list[Any]:
    proximos = _entrada_diccionario(diccionario, clave).get("proximos", [])
    return proximos if isinstance(proximos, list) else []


def _calcular_noticias_importantes(
    noticias_procesadas: list[dict[str, Any]],
    diccionario: dict[str, Any],
    t_ref: Any,
) -> list[dict[str, Any]]:
    """Ranking sobre `tags` finales; no contamina el diccionario original."""
    referencia = _t_ref_utc(t_ref)
    if referencia is None:
        return []
    inicio_actual = referencia - timedelta(hours=24)
    entradas = {
        e.get("clave"): e
        for e in diccionario.get("entradas", [])
        if isinstance(e, dict) and isinstance(e.get("clave"), str)
    }
    ranking: list[dict[str, Any]] = []
    for noticia in noticias_procesadas:
        if not isinstance(noticia, dict) or _id_noticia(noticia) is None:
            continue
        if not _en_ventana(_parse_fecha(noticia.get("date")), inicio_actual, referencia, referencia):
            continue
        tags = noticia.get("tags", [])
        if not isinstance(tags, list):
            tags = []
        claves = sorted({normalizar_clave_tag(t) for t in tags if isinstance(t, str) and not es_tag_ruido(t)})
        pesos = [entradas.get(clave, {}).get("peso_actual", 0) for clave in claves]
        pesos = [p if isinstance(p, int) else 0 for p in pesos]
        fecha = _parse_fecha(noticia.get("date"))
        ranking.append(
            {
                "id": noticia.get("id"),
                "url": noticia.get("url"),
                "newspaper": noticia.get("newspaper"),
                "title": noticia.get("title"),
                "date": noticia.get("date"),
                "puntuacion": sum(pesos),
                "peso_maximo": max(pesos or [0]),
                "tags": [entradas.get(clave, {}).get("forma_visible", clave) for clave in claves],
            }
        )
    ranking.sort(
        key=lambda n: (
            -n["puntuacion"],
            -len(n["tags"]),
            -n["peso_maximo"],
            -(_parse_fecha(n["date"]).timestamp() if _parse_fecha(n["date"]) is not None else 0.0),
            n["url"] if isinstance(n["url"], str) else "",
            n["id"] if isinstance(n["id"], str) else "",
        )
    )
    return ranking


def procesar_lote_tags(
    noticias: Iterable[dict[str, Any]],
    t_ref: Any,
    diccionario_entrada: Iterable[dict[str, Any]] | None = None,
) -> dict[str, Any]:
    """Construye snapshot único y procesa lote sin contaminación."""
    lista = _deduplicar_noticias([n for n in noticias if isinstance(n, dict)])
    fuente_diccionario = list(lista if diccionario_entrada is None else diccionario_entrada)
    fuente_diccionario = [n for n in fuente_diccionario if isinstance(n, dict)]
    diccionario = construir_diccionario_tags(fuente_diccionario + lista, t_ref)
    instantanea = diccionario.get("instantanea")

    resultados: list[dict[str, Any]] = []
    trazas: list[dict[str, Any]] = []
    avisos: list[dict[str, Any]] = []
    errores: list[dict[str, Any]] = []

    for indice, noticia in enumerate(lista):
        try:
            resultado = procesar_noticia_tags(noticia, diccionario, t_ref, instantanea)
        except Exception as error:  # noqa: BLE001 - aislamiento por noticia
            resultado = {
                "noticia": deepcopy(noticia),
                "tags": [],
                "origen": {},
                "trazabilidad": [],
                "avisos": [],
                "errores": [f"error procesando tags: {type(error).__name__}"],
            }
            errores.append({"indice": indice, "error": type(error).__name__})
        # No borra noticia ni datos no relacionados.
        noticia_salida = resultado["noticia"]
        if isinstance(noticia_salida, dict):
            noticia_salida["tags"] = resultado["tags"]
        resultados.append(noticia_salida)
        trazas.extend(
            {"indice": indice, **t}
            for t in resultado.get("trazabilidad", [])
        )
        for aviso in resultado.get("avisos", []):
            avisos.append({"indice": indice, "aviso": aviso})
        for error in resultado.get("errores", []):
            errores.append({"indice": indice, "error": error})

    return {
        "noticias": resultados,
        "noticias_enriquecidas": resultados,
        "diccionario": diccionario,
        "tendencias_activas": diccionario.get("tendencias_activas", []),
        "traza": diccionario.get("traza", []),
        "noticias_mas_importantes": _calcular_noticias_importantes(resultados, diccionario, t_ref),
        "trazabilidad": _ordenar_traza(trazas),
        "avisos": diccionario.get("avisos", []) + avisos,
        "errores": diccionario.get("errores", []) + errores,
    }
