"""Elección do idioma do OCR cando a ruta de Tesseract leva acentos.

`tesseract --list-langs` empeza cunha liña coa ruta de tessdata na páxina de
códigos de Windows. Dende un cartafol con acentos non se podía ler e o OCR
pasaba a usar só inglés sen avisar."""
import contextlib
import io
import subprocess
import sys
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from anonimizador import lector_imaxes, pdf

# Bytes tal como saen en Windows: o «ó» é 0xF3, que non é UTF-8 válido.
_SAIDA = (b'List of available languages in "C:\\Xesti\xf3n\\tessdata/" (3):\r\n'
          b'eng\r\nglg\r\nspa\r\n')


class TestIdiomaDoOcr(unittest.TestCase):
    def setUp(self):
        pdf._idiomas_instalados.cache_clear()
        self.addCleanup(pdf._idiomas_instalados.cache_clear)

    def _tesseract(self, saida=_SAIDA, codigo=0):
        resultado = subprocess.CompletedProcess(["tesseract"], codigo, saida)
        return mock.patch.object(lector_imaxes.pytesseract.pytesseract.subprocess, "run", return_value=resultado)

    def test_ruta_con_acentos_non_pasa_a_ingles(self):
        with self._tesseract():
            self.assertEqual(pdf._idioma_dispoñible(), "spa+glg")

    def test_a_lista_pidese_unha_soa_vez(self):
        with self._tesseract() as run:
            pdf._idioma_dispoñible()
            pdf._idioma_dispoñible()
        self.assertEqual(run.call_count, 1)

    def test_se_tesseract_falla_non_segue_en_ingles_e_volve_tentalo(self):
        with self._tesseract(b"erro", codigo=3) as run, mock.patch.object(lector_imaxes, "_PAUSA", 0):
            with contextlib.redirect_stderr(io.StringIO()), self.assertRaises(lector_imaxes.OcrFallido):
                pdf._idioma_dispoñible()
        self.assertEqual(run.call_count, 2)
        with self._tesseract():
            self.assertEqual(pdf._idioma_dispoñible(), "spa+glg")


if __name__ == "__main__":
    unittest.main()
