import subprocess
import unittest
from pathlib import Path
from unittest import mock

import requests

from scraping.Http_Client.curl_client import obtener_con_curl
from scraping.Http_Client.http_client import CABECERAS_NAVEGADOR, NewsHTTPClient
from scraping.Http_Client.user_agents import (
    AGENTE_USUARIO_NAVEGADOR,
    get_user_agents_by_category,
)
from scraping.Newspapers.api_elmundo import ElMundoScraper


CABECERAS_OBLIGATORIAS = {
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
    "Accept-Language": "es-ES,es;q=0.9,en;q=0.8",
    "Upgrade-Insecure-Requests": "1",
    "Sec-Fetch-Site": "none",
    "Sec-Fetch-Mode": "navigate",
    "Sec-Fetch-User": "?1",
    "Sec-Fetch-Dest": "document",
}


class ClienteHTTPTests(unittest.TestCase):
    def test_agente_usuario_chrome_131_disponible_y_predeterminado(self):
        self.assertEqual(
            AGENTE_USUARIO_NAVEGADOR,
            (
                "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
                "AppleWebKit/537.36 (KHTML, like Gecko) "
                "Chrome/131.0.0.0 Safari/537.36"
            ),
        )
        self.assertEqual(CABECERAS_NAVEGADOR["User-Agent"], AGENTE_USUARIO_NAVEGADOR)
        self.assertIn(AGENTE_USUARIO_NAVEGADOR, get_user_agents_by_category("chrome"))

    @mock.patch("scraping.Http_Client.http_client.time.sleep")
    @mock.patch("scraping.Http_Client.http_client.requests.get")
    def test_peticion_requests_incluye_cabeceras_de_navegacion(
        self, requests_get, _sleep
    ):
        respuesta = requests.Response()
        respuesta.status_code = 200
        requests_get.return_value = respuesta
        cliente = NewsHTTPClient(usar_curl=False)
        cabeceras_llamador = {"accept": "text/plain", "X-Prueba": "conservada"}
        cabeceras_originales = cabeceras_llamador.copy()

        resultado = cliente.get(
            "https://ejemplo.test/noticia",
            headers=cabeceras_llamador,
            params={"pagina": 2},
        )

        self.assertIs(resultado, respuesta)
        requests_get.assert_called_once()
        argumentos, opciones = requests_get.call_args
        self.assertEqual(argumentos, ("https://ejemplo.test/noticia",))
        self.assertEqual(opciones["timeout"], 15)
        self.assertEqual(opciones["allow_redirects"], True)
        self.assertEqual(opciones["params"], {"pagina": 2})
        self.assertEqual(cabeceras_llamador, cabeceras_originales)

        cabeceras = opciones["headers"]
        self.assertEqual(cabeceras["User-Agent"], AGENTE_USUARIO_NAVEGADOR)
        self.assertEqual(cabeceras["Accept"], "text/plain")
        self.assertEqual(cabeceras["X-Prueba"], "conservada")
        for nombre, valor in CABECERAS_OBLIGATORIAS.items():
            if nombre == "Accept":
                continue
            self.assertEqual(cabeceras[nombre], valor)

    @mock.patch("scraping.Http_Client.http_client.time.sleep")
    @mock.patch("scraping.Http_Client.http_client.requests.get")
    def test_conserva_user_agent_y_cabeceras_del_llamador(
        self, requests_get, _sleep
    ):
        requests_get.return_value = requests.Response()
        cliente = NewsHTTPClient(usar_curl=False)
        propias = {
            "user-agent": "Agente propio",
            "accept-language": "ca-ES,ca;q=0.9",
            "sec-fetch-site": "same-origin",
        }

        cliente.get("https://ejemplo.test/", headers=propias)

        cabeceras = requests_get.call_args.kwargs["headers"]
        self.assertEqual(cabeceras["User-Agent"], "Agente propio")
        self.assertEqual(
            [nombre.lower() for nombre in cabeceras].count("user-agent"), 1
        )
        self.assertEqual(cabeceras["Accept-Language"], "ca-ES,ca;q=0.9")
        self.assertEqual(cabeceras["Sec-Fetch-Site"], "same-origin")
        self.assertEqual(cabeceras["Sec-Fetch-Mode"], "navigate")

    @mock.patch("scraping.Http_Client.http_client.time.sleep")
    @mock.patch("scraping.Http_Client.http_client.obtener_con_curl")
    @mock.patch("scraping.Http_Client.http_client.requests.get")
    def test_opciones_de_requests_no_soportadas_por_curl_conservan_respaldo(
        self, requests_get, obtener_curl, _sleep
    ):
        requests_get.return_value = requests.Response()
        cliente = NewsHTTPClient(usar_curl=True)

        cliente.get(
            "https://ejemplo.test/",
            cookies={"sesion": "prueba"},
            params={"q": "noticia"},
            allow_redirects=False,
            verify=False,
            timeout=10,
        )

        obtener_curl.assert_not_called()
        requests_get.assert_called_once()
        opciones = requests_get.call_args.kwargs
        self.assertEqual(opciones["cookies"], {"sesion": "prueba"})
        self.assertEqual(opciones["params"], {"q": "noticia"})
        self.assertEqual(opciones["allow_redirects"], False)
        self.assertEqual(opciones["verify"], False)
        self.assertEqual(opciones["timeout"], 10)
        self.assertIn("Accept", opciones["headers"])

    @mock.patch("scraping.Http_Client.http_client.time.sleep")
    @mock.patch("scraping.Http_Client.http_client.obtener_con_curl")
    def test_transporte_curl_recibe_opciones_y_cabeceras_comunes(
        self, obtener_curl, _sleep
    ):
        obtener_curl.return_value = requests.Response()
        cliente = NewsHTTPClient(timeout=20, usar_curl=True)

        cliente.get(
            "https://ejemplo.test/",
            headers={"User-Agent": "Agente propio"},
            params={"q": "noticia"},
            allow_redirects=True,
            verify=True,
            timeout=30,
        )

        obtener_curl.assert_called_once()
        opciones = obtener_curl.call_args.kwargs
        self.assertEqual(opciones["url"], "https://ejemplo.test/")
        self.assertEqual(opciones["timeout"], 30)
        self.assertEqual(opciones["params"], {"q": "noticia"})
        self.assertEqual(opciones["allow_redirects"], True)
        self.assertEqual(opciones["verify"], True)
        self.assertEqual(opciones["headers"]["User-Agent"], "Agente propio")
        for nombre, valor in CABECERAS_OBLIGATORIAS.items():
            self.assertEqual(opciones["headers"][nombre], valor)


class Reintentos403Tests(unittest.TestCase):
    @staticmethod
    def respuesta(status_code):
        respuesta = requests.Response()
        respuesta.status_code = status_code
        return respuesta

    @mock.patch("scraping.Http_Client.http_client.uniform", return_value=0)
    @mock.patch("scraping.Http_Client.http_client.time.sleep")
    @mock.patch("scraping.Http_Client.http_client.obtener_con_curl")
    def test_reintenta_solo_403_hasta_recuperar_otro_resultado(
        self, obtener_curl, sleep, _uniform
    ):
        obtener_curl.side_effect = [
            self.respuesta(403),
            self.respuesta(403),
            self.respuesta(403),
            self.respuesta(200),
        ]
        cliente = NewsHTTPClient(usar_curl=True)

        respuesta = cliente.get("https://ejemplo.test/")

        self.assertEqual(respuesta.status_code, 200)
        self.assertEqual(obtener_curl.call_count, 4)
        self.assertEqual(sleep.call_args_list.count(mock.call(2)), 3)
        self.assertIn(mock.call(0), sleep.call_args_list)

    @mock.patch("scraping.Http_Client.http_client.time.sleep")
    @mock.patch("scraping.Http_Client.http_client.obtener_con_curl")
    def test_403_permite_8_reintentos_adicionales_y_espera_2_segundos(
        self, obtener_curl, sleep
    ):
        obtener_curl.side_effect = [self.respuesta(403) for _ in range(9)]
        cliente = NewsHTTPClient(usar_curl=True)

        respuesta = cliente.get("https://ejemplo.test/")

        self.assertEqual(respuesta.status_code, 403)
        self.assertEqual(obtener_curl.call_count, 9)
        self.assertEqual(sleep.call_args_list.count(mock.call(2)), 8)

    @mock.patch("scraping.Http_Client.http_client.time.sleep")
    @mock.patch("scraping.Http_Client.http_client.obtener_con_curl")
    def test_no_reintenta_otros_codigos_http(self, obtener_curl, sleep):
        for status_code in (200, 400, 401, 404, 429, 500, 503):
            with self.subTest(status_code=status_code):
                obtener_curl.reset_mock()
                sleep.reset_mock()
                obtener_curl.side_effect = None
                obtener_curl.return_value = self.respuesta(status_code)
                cliente = NewsHTTPClient(usar_curl=True)

                respuesta = cliente.get("https://ejemplo.test/")

                self.assertEqual(respuesta.status_code, status_code)
                self.assertEqual(obtener_curl.call_count, 1)
                self.assertNotIn(mock.call(2), sleep.call_args_list)

    @mock.patch("scraping.Http_Client.http_client.time.sleep")
    @mock.patch("scraping.Http_Client.http_client.obtener_con_curl")
    def test_no_reintenta_excepciones_de_transporte_ni_otros_errores(
        self, obtener_curl, sleep
    ):
        obtener_curl.side_effect = requests.ConnectionError("sin conexión")
        cliente = NewsHTTPClient(usar_curl=True)

        with self.assertRaises(requests.ConnectionError):
            cliente.get("https://ejemplo.test/")

        obtener_curl.assert_called_once()
        self.assertNotIn(mock.call(2), sleep.call_args_list)

    @mock.patch("scraping.Http_Client.http_client.time.sleep")
    @mock.patch("scraping.Http_Client.http_client.requests.get")
    def test_reintentos_403_tambien_cubren_transporte_requests(
        self, requests_get, sleep
    ):
        requests_get.side_effect = [
            self.respuesta(403),
            self.respuesta(403),
            self.respuesta(200),
        ]
        cliente = NewsHTTPClient(usar_curl=False)

        respuesta = cliente.get("https://ejemplo.test/")

        self.assertEqual(respuesta.status_code, 200)
        self.assertEqual(requests_get.call_count, 3)
        self.assertEqual(sleep.call_args_list.count(mock.call(2)), 2)


class CurlClientTests(unittest.TestCase):
    @mock.patch("scraping.Http_Client.curl_client.subprocess.run")
    def test_curl_http2_comprimido_redirecciones_cabeceras_y_respuesta(
        self, ejecutar
    ):
        def ejecucion_falsa(comando, **_opciones):
            ruta_cuerpo = Path(comando[comando.index("--output") + 1])
            ruta_cabeceras = Path(comando[comando.index("--dump-header") + 1])
            ruta_cuerpo.write_bytes("¡Hola, España!".encode("utf-8"))
            ruta_cabeceras.write_bytes(
                (
                    "HTTP/1.1 301 Moved Permanently\r\n"
                    "Location: https://ejemplo.test/final\r\n\r\n"
                    "HTTP/2 200\r\n"
                    "Content-Type: text/html; charset=UTF-8\r\n"
                    "X-Prueba: correcta\r\n\r\n"
                ).encode("latin-1")
            )
            return subprocess.CompletedProcess(
                args=comando,
                returncode=0,
                stdout=b"200\nhttps://ejemplo.test/final\n",
                stderr=b"",
            )

        ejecutar.side_effect = ejecucion_falsa
        cabeceras = {"User-Agent": AGENTE_USUARIO_NAVEGADOR, **CABECERAS_OBLIGATORIAS}

        respuesta = obtener_con_curl(
            "https://ejemplo.test/",
            headers=cabeceras,
            timeout=12,
            params={"q": "noticia"},
        )

        ejecutar.assert_called_once()
        argumentos_llamada, opciones_llamada = ejecutar.call_args
        comando = argumentos_llamada[0]
        self.assertEqual(comando[0], "curl")
        self.assertIn("--http2", comando)
        self.assertIn("--compressed", comando)
        self.assertIn("-L", comando)
        self.assertNotIn("--retry", comando)
        self.assertEqual(comando[comando.index("--max-time") + 1], "12")
        self.assertEqual(
            comando[-1], "https://ejemplo.test/?q=noticia"
        )
        self.assertIs(opciones_llamada["check"], False)
        self.assertEqual(opciones_llamada["stdin"], subprocess.DEVNULL)

        cabeceras_curl = [
            comando[indice + 1]
            for indice, valor in enumerate(comando)
            if valor == "-H"
        ]
        for nombre, valor in cabeceras.items():
            self.assertIn(f"{nombre}: {valor}", cabeceras_curl)

        self.assertEqual(respuesta.status_code, 200)
        self.assertEqual(respuesta.url, "https://ejemplo.test/final")
        self.assertEqual(respuesta.text, "¡Hola, España!")
        self.assertEqual(respuesta.content, "¡Hola, España!".encode("utf-8"))
        self.assertEqual(respuesta.headers["Content-Type"], "text/html; charset=UTF-8")
        self.assertEqual(respuesta.headers["X-Prueba"], "correcta")
        self.assertEqual(respuesta.reason, "OK")
        respuesta.raise_for_status()

    @mock.patch("scraping.Http_Client.curl_client.subprocess.run")
    def test_error_curl_no_reintenta_y_mensaje_espanol(self, ejecutar):
        ejecutar.return_value = subprocess.CompletedProcess(
            args=[],
            returncode=22,
            stdout=b"",
            stderr=b"HTTP error",
        )

        with self.assertRaisesRegex(requests.RequestException, "Falló la petición Curl"):
            obtener_con_curl("https://ejemplo.test/")

        ejecutar.assert_called_once()

    @mock.patch("scraping.Http_Client.curl_client.subprocess.run")
    def test_allow_redirects_false_omite_location(self, ejecutar):
        ejecutar.return_value = subprocess.CompletedProcess(
            args=[], returncode=0, stdout=b"200\nhttps://ejemplo.test/", stderr=b""
        )

        obtener_con_curl("https://ejemplo.test/", allow_redirects=False)

        comando = ejecutar.call_args.args[0]
        self.assertNotIn("-L", comando)


class ElMundoTransporteTests(unittest.TestCase):
    def test_fetch_article_details_usa_cliente_http_comun(self):
        scraper = ElMundoScraper()
        scraper.http = mock.Mock()
        respuesta = mock.Mock()
        respuesta.text = "<html><body></body></html>"
        scraper.http.get.return_value = respuesta
        scraper._scrape_article_details = mock.Mock(return_value={})

        scraper.fetch_article_details("https://www.elmundo.es/noticia")

        scraper.http.get.assert_called_once_with(
            "https://www.elmundo.es/noticia", timeout=10
        )
        respuesta.raise_for_status.assert_called_once_with()
        scraper._scrape_article_details.assert_called_once()


if __name__ == "__main__":
    unittest.main()
