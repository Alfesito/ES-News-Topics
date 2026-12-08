"""Transporte HTTP basado en Curl para peticiones de periódicos."""

from http import HTTPStatus
from pathlib import Path
import subprocess
import tempfile

import requests
from requests.structures import CaseInsensitiveDict


def _mensaje_cabecera(nombre, valor):
    """Convierte una cabecera al formato ``Nombre: valor`` de Curl."""
    if valor is None:
        raise ValueError(f"El valor de la cabecera {nombre!r} no puede ser nulo")

    nombre_texto = str(nombre)
    valor_texto = str(valor)

    if not nombre_texto or nombre_texto.strip() != nombre_texto:
        raise ValueError(f"Nombre de cabecera inválido: {nombre_texto!r}")
    if any(caracter in nombre_texto for caracter in ("\r", "\n", ":")):
        raise ValueError(f"Nombre de cabecera inválido: {nombre_texto!r}")
    if any(caracter in valor_texto for caracter in ("\r", "\n")):
        raise ValueError(f"Valor de cabecera inválido para {nombre_texto!r}")

    return f"{nombre_texto}: {valor_texto}"


def _url_con_params(url, params):
    """Añade parámetros de consulta usando la misma codificación que requests."""
    if params is None:
        return url

    peticion = requests.Request(method="GET", url=url, params=params).prepare()
    return peticion.url


def _comando_curl(
    url,
    headers,
    timeout,
    ruta_cuerpo,
    ruta_cabeceras,
    allow_redirects=True,
    verify=True,
):
    """Construye el comando Curl sin ejecutarlo ni exponer cabeceras en logs."""
    comando = [
        "curl",
        "--http2",
        "--compressed",
        "--silent",
        "--show-error",
        "--output",
        str(ruta_cuerpo),
        "--dump-header",
        str(ruta_cabeceras),
        "--write-out",
        "%{http_code}\n%{url_effective}",
    ]

    if allow_redirects:
        comando.insert(3, "-L")

    if timeout is not None:
        comando.extend(["--max-time", str(timeout)])

    if verify is False:
        comando.append("--insecure")
    elif isinstance(verify, (str, Path)):
        comando.extend(["--cacert", str(verify)])

    for nombre, valor in (headers or {}).items():
        comando.extend(["-H", _mensaje_cabecera(nombre, valor)])

    comando.extend(["--", url])
    return comando


def _cabeceras_finales_curl(texto):
    """Extrae las cabeceras del último bloque HTTP devuelto por Curl."""
    bloques = []
    bloque_actual = []

    for linea in texto.replace("\r\n", "\n").replace("\r", "\n").split("\n"):
        if not linea:
            if bloque_actual:
                bloques.append(bloque_actual)
                bloque_actual = []
            continue
        bloque_actual.append(linea)

    if bloque_actual:
        bloques.append(bloque_actual)

    for bloque in reversed(bloques):
        if not bloque or not bloque[0].startswith("HTTP/"):
            continue

        partes_estado = bloque[0].split(None, 2)
        if len(partes_estado) >= 2 and partes_estado[1] == "100":
            continue

        cabeceras = CaseInsensitiveDict()
        for linea in bloque[1:]:
            if ":" not in linea or linea.startswith((" ", "\t")):
                continue
            nombre, valor = linea.split(":", 1)
            nombre = nombre.strip()
            valor = valor.strip()
            if not nombre:
                continue
            if nombre in cabeceras:
                cabeceras[nombre] = f"{cabeceras[nombre]}, {valor}"
            else:
                cabeceras[nombre] = valor

        motivo = partes_estado[2] if len(partes_estado) >= 3 else ""
        return cabeceras, motivo

    return CaseInsensitiveDict(), ""


def _respuesta_curl(
    contenido,
    status_code,
    url,
    headers=None,
    reason="",
):
    """Construye una ``requests.Response`` con el contenido devuelto por Curl."""
    if not reason:
        try:
            reason = HTTPStatus(status_code).phrase
        except ValueError:
            reason = ""

    respuesta = requests.Response()
    respuesta.status_code = status_code
    respuesta.url = url
    respuesta.headers = CaseInsensitiveDict(headers or {})
    respuesta.reason = reason or None
    respuesta._content = contenido
    respuesta._content_consumed = True
    respuesta.encoding = requests.utils.get_encoding_from_headers(respuesta.headers)
    respuesta.request = requests.Request(method="GET", url=url).prepare()
    return respuesta


def obtener_con_curl(
    url,
    headers=None,
    timeout=15,
    params=None,
    allow_redirects=True,
    verify=True,
):
    """Realiza una petición GET con Curl HTTP/2, compresión y redirecciones.

    Devuelve una respuesta compatible con ``requests.Response``. No realiza
    reintentos propios; `NewsHTTPClient` gestiona el reintento selectivo por
    HTTP 403. Los errores de transporte se informan en español.
    """
    url = _url_con_params(url, params)

    with tempfile.TemporaryDirectory(prefix="scraping-curl-") as directorio_temporal:
        ruta_cuerpo = Path(directorio_temporal) / "cuerpo"
        ruta_cabeceras = Path(directorio_temporal) / "cabeceras"
        comando = _comando_curl(
            url=url,
            headers=headers,
            timeout=timeout,
            ruta_cuerpo=ruta_cuerpo,
            ruta_cabeceras=ruta_cabeceras,
            allow_redirects=allow_redirects,
            verify=verify,
        )

        try:
            proceso = subprocess.run(
                comando,
                stdin=subprocess.DEVNULL,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                check=False,
                timeout=(float(timeout) + 5) if timeout is not None else None,
            )
        except subprocess.TimeoutExpired as error:
            raise requests.Timeout(
                f"Curl superó el límite de tiempo para {url}."
            ) from error
        except OSError as error:
            raise requests.RequestException(
                f"No se pudo ejecutar Curl para {url}: {error}"
            ) from error

        salida = proceso.stdout.decode("utf-8", errors="replace").strip()
        error_curl = proceso.stderr.decode("utf-8", errors="replace").strip()

        if proceso.returncode != 0:
            detalle = error_curl or f"código de salida {proceso.returncode}"
            raise requests.RequestException(
                f"Falló la petición Curl a {url}: {detalle}"
            )

        lineas_metadatos = salida.splitlines()
        try:
            status_code = int(lineas_metadatos[0]) if lineas_metadatos else 0
        except ValueError as error:
            raise requests.RequestException(
                f"Curl devolvió metadatos inválidos para {url}."
            ) from error

        url_final = (
            lineas_metadatos[1]
            if len(lineas_metadatos) >= 2 and lineas_metadatos[1]
            else url
        )
        contenido = ruta_cuerpo.read_bytes() if ruta_cuerpo.exists() else b""

        cabeceras_respuesta = CaseInsensitiveDict()
        motivo = ""
        if ruta_cabeceras.exists():
            cabeceras_respuesta, motivo = _cabeceras_finales_curl(
                ruta_cabeceras.read_bytes().decode("latin-1")
            )

        return _respuesta_curl(
            contenido=contenido,
            status_code=status_code,
            url=url_final,
            headers=cabeceras_respuesta,
            reason=motivo,
        )
