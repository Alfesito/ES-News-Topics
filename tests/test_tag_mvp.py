import unittest

from tags.tag_mvp import (
    construir_diccionario_tags,
    es_tag_ruido,
    normalizar_clave_tag,
    normalizar_tag,
    procesar_lote_tags,
    procesar_noticia_tags,
)

T_REF = "2026-12-06T12:00:00+00:00"


def noticia(
    id_="n1",
    newspaper="El País",
    date="2026-12-06T10:00:00+00:00",
    tags=None,
    title="Madrid",
    subtitle="",
    body="",
    url=None,
    scraped_at="2026-12-06T10:00:00+00:00",
):
    return {
        "id": id_,
        "newspaper": newspaper,
        "date": date,
        "tags": [] if tags is None else tags,
        "title": title,
        "subtitle": subtitle,
        "url": url or f"https://example.test/{id_}",
        "author": "Redacción",
        "image": {"url": "", "credits": ""},
        "body": body,
        "scraped_at": scraped_at,
        "hash": "hash",
    }


class TagMvpTests(unittest.TestCase):
    def test_no_devuelve_palabras_funcionales_como_tags(self):
        for tag in ["Como", "Cómo", "Sobre", "De", "El", "La", "Un", "Y", "O", "En", "Con", "Por", "Para", "Sin"]:
            with self.subTest(tag=tag):
                self.assertTrue(es_tag_ruido(tag))

        resultado = procesar_noticia_tags(
            noticia(tags=["Como", "Sobre", "De", "Madrid", "Como"]),
            {"entradas": []},
            T_REF,
        )
        self.assertEqual(resultado["tags"], ["Madrid"])

    def test_normaliza_sin_perder_tildes_ni_puntuacion_editorial(self):
        self.assertEqual(normalizar_tag("  pedro   sánchez  "), "pedro sánchez")
        self.assertEqual(normalizar_tag("eeuu"), "EE. UU.")
        self.assertEqual(normalizar_clave_tag("Pedro Sánchez"), normalizar_clave_tag("PEDRO SANCHEZ"))
        self.assertEqual(normalizar_clave_tag("COVID-19"), normalizar_clave_tag("COVID 19"))
        self.assertEqual(normalizar_clave_tag("COVID-19"), normalizar_clave_tag("COVID19"))
        self.assertNotEqual(normalizar_clave_tag("C"), normalizar_clave_tag("C++"))
        self.assertNotEqual(normalizar_clave_tag("C"), normalizar_clave_tag("C#"))
        self.assertNotEqual(normalizar_clave_tag("COVID-19"), normalizar_clave_tag("COVID-20"))

    def test_dedup_conserva_orden_y_mejor_forma_visible(self):
        resultado = procesar_noticia_tags(
            noticia(tags=["pedro sanchez", "Pedro Sánchez", "Madrid", "madrid", "De"]),
            {"entradas": []},
            T_REF,
        )
        self.assertEqual(resultado["tags"], ["Pedro Sánchez", "Madrid"])

    def test_datos_malformados_no_rompen_ni_descartan_noticia(self):
        base = noticia(tags="no es lista")
        original = dict(base)
        resultado = procesar_noticia_tags(base, {"entradas": []}, T_REF)
        self.assertEqual(resultado["tags"], [])
        self.assertIn("title", resultado["noticia"])
        self.assertEqual(base, original)

        resultado = procesar_noticia_tags(
            noticia(tags=["Madrid", None, 3, True, {}, [], "", "   ", "Sobre"]),
            {"entradas": []},
            T_REF,
        )
        self.assertEqual(resultado["tags"], ["Madrid"])

    def test_no_modifica_campos_no_tag_ni_muta_entrada(self):
        base = noticia(tags=["madrid", "Madrid"], title="Madrid", body="Cuerpo")
        copia = {k: (v.copy() if isinstance(v, (dict, list)) else v) for k, v in base.items()}
        resultado = procesar_noticia_tags(base, {"entradas": []}, T_REF)
        self.assertEqual(resultado["noticia"]["title"], base["title"])
        self.assertEqual(resultado["noticia"]["body"], base["body"])
        self.assertEqual(resultado["noticia"]["url"], base["url"])
        self.assertEqual(resultado["noticia"]["hash"], base["hash"])
        self.assertEqual(resultado["noticia"]["scraped_at"], base["scraped_at"])
        self.assertEqual(base, copia)

    def test_inferencia_conservadora_desde_diccionario(self):
        diccionario = {
            "entradas": [
                {"clave": "madrid", "forma_visible": "Madrid", "peso_actual": 3, "peso_anterior": 1, "variacion": 2, "estado": "subida", "proximos": []}
            ]
        }
        resultado = procesar_noticia_tags(
            noticia(tags=[], title="Crónica sobre Madrid hoy"),
            diccionario,
            T_REF,
        )
        self.assertEqual(resultado["tags"], ["Madrid"])
        self.assertEqual(resultado["origen"]["madrid"], "inferido")

    def test_no_infiere_si_negado_o_sin_coincidencia_completa(self):
        diccionario = {"entradas": [{"clave": "madrid", "forma_visible": "Madrid"}]}
        for title in ["No es sobre Madrid", "Nada sobre Madrid", "Madrileño", "Contra Madrid", "Sin Madrid", "El título no habla de eso"]:
            with self.subTest(title=title):
                resultado = procesar_noticia_tags(noticia(tags=[], title=title), diccionario, T_REF)
                self.assertEqual(resultado["tags"], [])

    def test_no_infiere_desde_body(self):
        diccionario = {"entradas": [{"clave": "madrid", "forma_visible": "Madrid"}]}
        resultado = procesar_noticia_tags(
            noticia(tags=[], title="Crónica local", subtitle="", body="Madrid"),
            diccionario,
            T_REF,
        )
        self.assertEqual(resultado["tags"], [])
        self.assertEqual(resultado["noticia"]["body"], "Madrid")

    def test_no_contamina_diccionario_con_inferidos(self):
        noticias = [
            noticia(id_="a", newspaper="El País", tags=["Madrid"], title="Madrid Barcelona"),
            noticia(id_="b", newspaper="El Mundo", tags=[], title="Madrid Barcelona"),
            noticia(id_="c", newspaper="La Razón", tags=[], title="Madrid Barcelona"),
            noticia(id_="d", newspaper="Público", tags=[], title="Madrid Barcelona"),
            noticia(id_="e", newspaper="ABC", tags=[], title="Madrid Barcelona"),
        ]
        resultado = procesar_lote_tags(noticias, T_REF)
        # Solo hay una noticia con evidencia explícita.
        self.assertEqual(resultado["diccionario"]["entradas"][0]["peso_actual"], 1)
        # No hay 9 periódicos con tag explícito; no proximidad inventada.
        self.assertEqual(resultado["diccionario"]["entradas"][0]["proximos"], [])

    def test_peso_proximidad_y_tendencias(self):
        periodicos = [
            "El País",
            "El Mundo",
            "La Razón",
            "Público",
            "El Diario",
            "El Español",
            "La Voz de Galicia",
            "La Vanguardia",
            "20 Minutos",
        ]
        noticias = [
            noticia(id_=f"n{i}", newspaper=p, tags=["Madrid", "Barcelona"], title="Madrid Barcelona", date="2026-12-06T10:00:00+00:00")
            for i, p in enumerate(periodicos)
        ]
        diccionario = construir_diccionario_tags(noticias, T_REF)
        entradas = {e["clave"]: e for e in diccionario["entradas"]}
        self.assertEqual(entradas["madrid"]["peso_actual"], 9)
        self.assertEqual(entradas["barcelona"]["peso_actual"], 9)
        self.assertEqual(entradas["madrid"]["peso_anterior"], 0)
        self.assertEqual(entradas["madrid"]["variacion"], 9)
        self.assertEqual(entradas["madrid"]["estado"], "subida")
        self.assertTrue(any(p["tag"] == "Barcelona" and p["periodicos"] == 9 for p in entradas["madrid"]["proximos"]))
        self.assertTrue(diccionario["tendencias_activas"])
        self.assertTrue(diccionario["noticias_mas_importantes"])

    def test_proximidad_no_se_marca_con_ocho_periodicos(self):
        periodicos = [
            "El País",
            "El Mundo",
            "La Razón",
            "Público",
            "El Diario",
            "El Español",
            "La Voz de Galicia",
            "La Vanguardia",
        ]
        noticias = [
            noticia(id_=f"n{i}", newspaper=p, tags=["Madrid", "Barcelona"], title="Madrid Barcelona", date="2026-12-06T10:00:00+00:00")
            for i, p in enumerate(periodicos)
        ]
        diccionario = construir_diccionario_tags(noticias, T_REF)
        entradas = {e["clave"]: e for e in diccionario["entradas"]}
        self.assertEqual(entradas["madrid"]["peso_actual"], 8)
        self.assertEqual(entradas["madrid"]["proximos"], [])

    def test_ventana_24h_y_48h(self):
        noticias = [
            noticia(id_="actual", date="2026-12-06T10:00:00+00:00", tags=["Madrid"]),
            noticia(id_="anterior", date="2026-12-05T10:00:00+00:00", tags=["Madrid"]),
            noticia(id_="fuera", date="2026-12-04T10:00:00+00:00", tags=["Madrid"]),
            noticia(id_="futura", date="2026-12-06T13:00:00+00:00", tags=["Madrid"]),
            noticia(id_="invalida", date="no-fecha", tags=["Madrid"]),
        ]
        diccionario = construir_diccionario_tags(noticias, T_REF)
        entrada = next(e for e in diccionario["entradas"] if e["clave"] == "madrid")
        self.assertEqual(entrada["peso_actual"], 1)
        self.assertEqual(entrada["peso_anterior"], 1)
        self.assertEqual(entrada["variacion"], 0)

    def test_snapshot_unico_y_sin_reenriquecimiento_cascada(self):
        noticias = [
            noticia(id_="a", newspaper="El País", tags=["Madrid"], title="Barcelona"),
            noticia(id_="b", newspaper="El Mundo", tags=[], title="Madrid Barcelona"),
        ]
        resultado = procesar_lote_tags(noticias, T_REF)
        # `a` no recibe Barcelona por tag explícito de otra noticia si no hay evidencia propia.
        self.assertEqual(resultado["noticias"][0]["tags"], ["Madrid"])
        # El diccionario no cuenta inferidos.
        self.assertNotIn("barcelona", {e["clave"] for e in resultado["diccionario"]["entradas"]})

    def test_palabras_funcionales_y_ruido_no_entran_en_diccionario(self):
        noticias = [
            noticia(id_="a", tags=["Como", "Sobre", "De", "General", "Noticias", "Newsletter", "1", "Madrid"]),
        ]
        diccionario = construir_diccionario_tags(noticias, T_REF)
        claves = {e["clave"] for e in diccionario["entradas"]}
        self.assertEqual(claves, {"madrid"})


if __name__ == "__main__":
    unittest.main()
