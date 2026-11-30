"""Sinaturas manuscritas: as pegadas coma imaxe, as dun escaneo e as
debuxadas con trazos teñen que saír do PDF (30/11/2026). Todas as sinaturas
das probas son garabatos xerados aquí."""

import io
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

import cv2
import fitz  # PyMuPDF
import numpy as np
from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from anonimizador import sinaturas_manuscritas
from anonimizador.pipeline import anonimizar_e_gardar
from anonimizador.registry import RexistroCorrespondencias

_TESSERACT_DISPOÑIBLE = shutil.which("tesseract") is not None

BASE = "Texto normal del expediente judicial numero uno de Lugo."
AZUL = (30, 40, 170)
NEGRO = (20, 20, 20)
CAIXA = fitz.Rect(80, 300, 220, 362)  # onde vai a sinatura na páxina
# Coa letra pequena, a pista vai xusto por riba da sinatura.
ENCIMA = (80, 290)


def _puntos() -> np.ndarray:
    """Un garabato con voltas e unha rúbrica por debaixo, en 0..1."""
    t = np.linspace(0, 1, 1500)
    x = 0.06 + 0.8 * t + 0.07 * np.sin(2 * np.pi * 9 * t)
    y = 0.45 + 0.28 * np.sin(2 * np.pi * 4 * t) * (1 - 0.5 * t) + 0.1 * np.cos(2 * np.pi * 9 * t)
    u = np.linspace(0, 1, 500)
    rubrica_x = 0.9 - 0.85 * u
    rubrica_y = 0.45 + 0.45 * u - 0.25 * np.sin(np.pi * u)
    return np.column_stack([np.concatenate([x, rubrica_x]), np.concatenate([y, rubrica_y])])


def _imaxe_firma(cor, ancho=600, alto=260) -> np.ndarray:
    imaxe = np.full((alto, ancho, 3), 255, np.uint8)
    puntos = (_puntos() * (ancho, alto)).astype(np.int32)
    cv2.polylines(imaxe, [puntos], False, cor, 3, cv2.LINE_AA)
    return imaxe


def _codificar(imaxe, formato="JPEG") -> bytes:
    saida = io.BytesIO()
    Image.fromarray(imaxe).save(saida, formato)
    return saida.getvalue()


def _png_transparente(cor) -> bytes:
    imaxe = _imaxe_firma(NEGRO)
    alfa = 255 - imaxe[:, :, 0]
    rgba = np.dstack([np.full_like(imaxe, cor), alfa])
    saida = io.BytesIO()
    Image.fromarray(rgba.astype(np.uint8), "RGBA").save(saida, "PNG")
    return saida.getvalue()


def _debuxar_firma_vectorial(pagina, caixa, cor=(0, 0, 0)) -> None:
    puntos = [fitz.Point(caixa.x0 + x * caixa.width, caixa.y0 + y * caixa.height) for x, y in _puntos()[::3]]
    forma = pagina.new_shape()
    forma.draw_polyline(puntos)
    forma.finish(color=cor, width=0.8, closePath=False)
    forma.commit()


def _paxina(pista: str | None = None):
    documento = fitz.open()
    pagina = documento.new_page()
    pagina.insert_text((72, 60), BASE, fontsize=11)
    if pista:
        pagina.insert_text(ENCIMA, pista, fontsize=10)
    return documento, pagina


def _tinta(ruta, caixa=CAIXA) -> float:
    """Fracción de píxeles escuros na caixa (sen a liña da etiqueta)."""
    with fitz.open(str(ruta)) as documento:
        pix = documento[0].get_pixmap(dpi=150, clip=caixa + (0, 14, 0, 0), colorspace=fitz.csRGB)
    datos = np.frombuffer(pix.samples, np.uint8).reshape(pix.height, pix.width, 3)
    return float((datos.min(axis=2) < 170).mean())


@unittest.skipUnless(_TESSERACT_DISPOÑIBLE, "precisa Tesseract")
class TestSinaturaSaeDoPdf(unittest.TestCase):
    def setUp(self):
        temporal = tempfile.TemporaryDirectory()
        self.addCleanup(temporal.cleanup)
        self.dir = Path(temporal.name)

    def _procesar(self, documento, nome: str) -> Path:
        entrada, saida = self.dir / f"{nome}.pdf", self.dir / f"{nome}.saida.pdf"
        documento.save(str(entrada))
        documento.close()
        self.assertGreater(_tinta(entrada), 0.02, "a proba precisa tinta na caixa")
        anonimizar_e_gardar(str(entrada), str(saida), RexistroCorrespondencias(str(self.dir / "rexistro")))
        return saida

    def _sen_tinta(self, saida):
        self.assertLess(_tinta(saida), 0.002, "a sinatura segue á vista")
        with fitz.open(str(saida)) as documento:
            texto = documento[0].get_text()
            self.assertIn("expediente", texto)
            self.assertIn(sinaturas_manuscritas.ETIQUETA, texto)
            for imaxe in documento[0].get_images(full=True):
                self.assertLess(documento.extract_image(imaxe[0])["width"], 10, "a imaxe segue no ficheiro")

    def test_imaxe_pegada_en_tinta_azul(self):
        documento, pagina = _paxina()
        pagina.insert_image(CAIXA, stream=_codificar(_imaxe_firma(AZUL)))
        self._sen_tinta(self._procesar(documento, "azul"))

    def test_imaxe_pegada_en_negro_xunto_a_fdo(self):
        documento, pagina = _paxina("Fdo.:")
        pagina.insert_image(CAIXA, stream=_codificar(_imaxe_firma(NEGRO)))
        saida = self._procesar(documento, "negro")
        self._sen_tinta(saida)
        with fitz.open(str(saida)) as resultado:
            self.assertIn("Fdo.:", resultado[0].get_text())

    def test_imaxe_transparente(self):
        documento, pagina = _paxina("Firmado:")
        pagina.insert_image(CAIXA, stream=_png_transparente(NEGRO))
        self._sen_tinta(self._procesar(documento, "transparente"))

    def test_trazos_vectoriais_xunto_a_fdo(self):
        documento, pagina = _paxina("Fdo.:")
        _debuxar_firma_vectorial(pagina, CAIXA + (2, 4, -2, -2))
        saida = self._procesar(documento, "vectorial")
        self.assertLess(_tinta(saida), 0.002, "a sinatura segue á vista")
        with fitz.open(str(saida)) as resultado:
            self.assertIn("Fdo.:", resultado[0].get_text())
            self.assertEqual(resultado[0].get_drawings(), [], "quedan os trazos no ficheiro")

    def test_nunha_imaxe_con_máis_cousas_só_se_borra_a_sinatura(self):
        """Un anaco escaneado pegado na páxina, con texto e unha firma: o
        texto da imaxe non se perde."""
        anaco = np.full((700, 900, 3), 255, np.uint8)
        for i in range(6):
            cv2.putText(anaco, "Registro de entrada de la oficina de Lugo", (20, 60 + 60 * i),
                        cv2.FONT_HERSHEY_SIMPLEX, 1.2, NEGRO, 3, cv2.LINE_AA)
        anaco[430:690, 100:700] = _imaxe_firma(AZUL)
        documento, pagina = _paxina()
        caixa = fitz.Rect(72, 100, 372, 333)  # menos de media páxina
        pagina.insert_image(caixa, stream=_codificar(anaco, "PNG"))
        sinaturas = sinaturas_manuscritas.detectar(pagina, [], [])
        self.assertEqual([s.tipo for s in sinaturas], ["escaneo"])
        sinaturas_manuscritas.retirar(pagina, sinaturas)

        def tinta(rect):
            pix = pagina.get_pixmap(dpi=150, clip=rect, colorspace=fitz.csRGB)
            datos = np.frombuffer(pix.samples, np.uint8).reshape(pix.height, pix.width, 3)
            return float((datos.min(axis=2) < 170).mean())

        self.assertGreater(tinta(fitz.Rect(72, 100, 372, 215)), 0.03, "perdeuse o texto da imaxe")
        self.assertLess(tinta(fitz.Rect(110, 245, 300, 328)), 0.002, "a sinatura segue á vista")

    def test_imaxe_xirada_na_páxina(self):
        documento, pagina = _paxina()
        xirada = np.ascontiguousarray(np.rot90(_imaxe_firma(AZUL)))
        pagina.insert_image(CAIXA, stream=_codificar(xirada), rotate=270)
        self._sen_tinta(self._procesar(documento, "xirada"))

    def test_tinta_azul_nun_escaneo(self):
        folla = np.full((1754, 1240, 3), 255, np.uint8)  # A4 a 150 ppp
        cv2.putText(folla, "Texto normal del expediente judicial de Lugo.", (150, 130),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.8, NEGRO, 2, cv2.LINE_AA)
        escala = 1240 / 595
        x0, y0, x1, y1 = (int(v * escala) for v in CAIXA)
        folla[y0:y1, x0:x1] = _imaxe_firma(AZUL, x1 - x0, y1 - y0)
        documento = fitz.open()
        pagina = documento.new_page(width=595, height=842)
        pagina.insert_image(pagina.rect, stream=_codificar(folla))
        saida = self._procesar(documento, "escaneo")

        self.assertLess(_tinta(saida), 0.002, "a sinatura segue á vista")
        with fitz.open(str(saida)) as resultado:
            self.assertIn(sinaturas_manuscritas.ETIQUETA, resultado[0].get_text())
            datos = resultado.extract_image(resultado[0].get_images(full=True)[0][0])["image"]
        gardada = np.array(Image.open(io.BytesIO(datos)).convert("RGB"))
        caixa = gardada[y0 + 10:y1 - 10, x0 + 10:x1 - 10]
        self.assertLess(float((caixa.min(axis=2) < 170).mean()), 0.002, "os píxeles seguen no ficheiro")


class TestNonESinatura(unittest.TestCase):
    """Contrapeso: nada disto se toca, nin con pista cerca."""

    def _detectar(self, documento) -> list:
        pagina = documento[0]
        return sinaturas_manuscritas.detectar(pagina, [fitz.Rect(pagina.rect)], [])

    def _con_imaxe(self, imaxe) -> list:
        documento, pagina = _paxina()
        pagina.insert_image(CAIXA, stream=_codificar(imaxe, "PNG"))
        return self._detectar(documento)

    def test_logotipo_cheo(self):
        imaxe = np.full((260, 600, 3), 255, np.uint8)
        cv2.circle(imaxe, (90, 130), 70, AZUL, -1)
        cv2.putText(imaxe, "LOGO", (200, 170), cv2.FONT_HERSHEY_SIMPLEX, 4, AZUL, 18, cv2.LINE_AA)
        self.assertEqual(self._con_imaxe(imaxe), [])

    def test_grafico_de_barras_e_táboa(self):
        imaxe = np.full((260, 600, 3), 255, np.uint8)
        for x in range(20, 600, 110):
            cv2.rectangle(imaxe, (x, 20), (x + 90, 240), NEGRO, 2)
        for y in range(20, 260, 55):
            cv2.line(imaxe, (20, y), (580, y), NEGRO, 2)
        self.assertEqual(self._con_imaxe(imaxe), [])

    def test_texto_impreso_nunha_imaxe(self):
        imaxe = np.full((260, 600, 3), 255, np.uint8)
        for i, liña in enumerate(("Registro de entrada numero 4521", "Oficina de Lugo", "15 de enero")):
            cv2.putText(imaxe, liña, (20, 60 + 70 * i), cv2.FONT_HERSHEY_SIMPLEX, 1, NEGRO, 2, cv2.LINE_AA)
        self.assertEqual(self._con_imaxe(imaxe), [])

    def test_negro_sen_ningunha_pista(self):
        documento, pagina = _paxina()
        pagina.insert_image(CAIXA, stream=_codificar(_imaxe_firma(NEGRO)))
        self.assertEqual(sinaturas_manuscritas.detectar(documento[0], [], []), [])

    def test_subliñado_e_recadro_vectoriais(self):
        documento, pagina = _paxina()
        pagina.draw_rect(CAIXA, color=(0, 0, 0))
        pagina.draw_line(fitz.Point(80, 400), fitz.Point(500, 400))
        self.assertEqual(self._detectar(documento), [])

    def test_palabras_de_sinatura(self):
        for si in ("Fdo.:", "(Asdo.)", "Firmado", "Sinatura:", "rúbrica"):
            self.assertTrue(sinaturas_manuscritas.e_palabra_de_sinatura(si), si)
        for non in ("Fondo", "Lugo", "expediente", "confirma"):
            self.assertFalse(sinaturas_manuscritas.e_palabra_de_sinatura(non), non)


if __name__ == "__main__":
    unittest.main()
