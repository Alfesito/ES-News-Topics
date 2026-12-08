import shutil
import time
from random import uniform

import requests
from requests.structures import CaseInsensitiveDict

from .curl_client import obtener_con_curl
from .user_agents import (
    AGENTE_USUARIO_NAVEGADOR,
    get_random_user_agent,
    mutate_user_agent_prefix,
)


REINTENTOS_403 = 8
ESPERA_REINTENTO_403 = 2


# Cabeceras de navegación comunes para todas las peticiones de los periódicos.
CABECERAS_NAVEGADOR = {
    "User-Agent": AGENTE_USUARIO_NAVEGADOR,
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
    "Accept-Language": "es-ES,es;q=0.9,en;q=0.8",
    "Upgrade-Insecure-Requests": "1",
    "Sec-Fetch-Site": "none",
    "Sec-Fetch-Mode": "navigate",
    "Sec-Fetch-User": "?1",
    "Sec-Fetch-Dest": "document",
}


class NewsHTTPClient:
    """Cliente HTTP con cabeceras de navegador y transporte Curl cuando está disponible."""

    def __init__(self, timeout=15, delay=0.5, usar_curl=None):
        self.timeout = timeout
        self.delay = delay  # Máximo 0.5s, pero usamos random(0, 0.5)
        self.usar_curl = (
            shutil.which("curl") is not None if usar_curl is None else usar_curl
        )

    def get(self, url, headers=None, ua_category: str = None,
            mutate_ua_prefix: bool = False, allow_bots: bool = False, **kwargs):
        """Realiza una GET; reintenta solo HTTP 403 hasta 8 veces con espera de 2 s."""

        cabeceras_llamador = CaseInsensitiveDict(headers or {})
        cabeceras = CaseInsensitiveDict(CABECERAS_NAVEGADOR)
        cabeceras.update(cabeceras_llamador)

        categoria_bot = bool(
            ua_category and ua_category.lower() in ("bot", "bots")
        )

        # Si el usuario solicita explícitamente categoría 'bot' y no está permitido, fallar rápido
        if categoria_bot and not allow_bots:
            raise ValueError(
                "ua_category 'bot' está deshabilitado. "
                "Pasa allow_bots=True para habilitarlo."
            )

        # Si el usuario no aporta User-Agent, usar el agente de navegador o el solicitado.
        if "User-Agent" not in cabeceras_llamador:
            if ua_category:
                ua = get_random_user_agent("bot" if categoria_bot else ua_category)
                if mutate_ua_prefix:
                    ua = mutate_user_agent_prefix(ua)
                cabeceras["User-Agent"] = ua
            elif mutate_ua_prefix:
                ua = mutate_user_agent_prefix(get_random_user_agent())
                cabeceras["User-Agent"] = ua
            else:
                cabeceras["User-Agent"] = AGENTE_USUARIO_NAVEGADOR

        # Delay ALEATORIO entre 0 y 0.5 segundos
        time.sleep(uniform(0, 0.5))

        tiempo_espera = kwargs.pop("timeout", self.timeout)
        reintentos_403 = 0

        while True:
            respuesta = self._realizar_peticion(
                url=url,
                cabeceras=cabeceras,
                tiempo_espera=tiempo_espera,
                kwargs=kwargs,
            )

            if respuesta.status_code != 403:
                return respuesta
            if reintentos_403 >= REINTENTOS_403:
                return respuesta

            reintentos_403 += 1
            time.sleep(ESPERA_REINTENTO_403)

    def _realizar_peticion(self, url, cabeceras, tiempo_espera, kwargs):
        """Ejecuta una sola petición; el reintento selectivo se gestiona en `get`."""
        kwargs_llamada = kwargs.copy()

        if self.usar_curl:
            kwargs_restantes = kwargs_llamada.copy()
            opciones_curl = {}
            for clave in ("params", "allow_redirects", "verify"):
                if clave in kwargs_restantes:
                    opciones_curl[clave] = kwargs_restantes.pop(clave)

            if not kwargs_restantes:
                return obtener_con_curl(
                    url=url,
                    headers=cabeceras,
                    timeout=tiempo_espera,
                    **opciones_curl,
                )

            kwargs_llamada = kwargs_restantes | opciones_curl

        kwargs_llamada.setdefault("allow_redirects", True)
        return requests.get(
            url,
            headers=cabeceras,
            timeout=tiempo_espera,
            **kwargs_llamada,
        )
