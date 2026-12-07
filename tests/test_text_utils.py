import unicodedata
import unittest

from scraping.Utils.Text_Utils import TextUtils


class TextUtilsTests(unittest.TestCase):
    def test_conserva_tildes_y_tipografia_espanola(self):
        original = (
            '  ¡Qué! ¿Cómo? ÁÉÍÓÚ áéíóú Ññ Üü; '
            '«así» “así” ‘sí’, canción… —día— –noche–.  '
        )

        resultado = TextUtils.cleantext(original)

        self.assertEqual(
            resultado,
            '¡Qué! ¿Cómo? ÁÉÍÓÚ áéíóú Ññ Üü; '
            '«así» “así” ‘sí’, canción… —día— –noche–.',
        )
        for caracter in (
            'á', 'é', 'í', 'ó', 'ú', 'ñ', 'ü',
            '¿', '¡', '«', '»', '“', '”', '‘', '’', '…', '—', '–',
        ):
            self.assertIn(caracter, resultado)

        sin_ascii = unicodedata.normalize('NFKD', resultado).encode('ascii', 'ignore').decode()
        self.assertNotEqual(resultado, sin_ascii)

    def test_conserva_tildes_y_tipografia_espanola_en_noticias(self):
        noticia = (
            'Señorita Ángel publicó «¿Cómo están? ¡Bien!» sobre año nuevo; '
            'las comillas “tipográficas” y el punto… permanecen.'
        )

        resultado = TextUtils.cleantext(noticia)

        self.assertEqual(resultado, noticia)

    def test_unicode_nfc_pero_no_ascii(self):
        descompuesto = 'Café'.replace('é', 'e\u0301')

        resultado = TextUtils.cleantext(descompuesto)

        self.assertEqual(resultado, 'Café')
        self.assertEqual(unicodedata.normalize('NFC', resultado), resultado)


if __name__ == '__main__':
    unittest.main()
